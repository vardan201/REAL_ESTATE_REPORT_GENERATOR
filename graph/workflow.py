# graph/workflow.py
# LangGraph workflow — orchestrates all 15 nodes end-to-end

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypedDict

from langgraph.graph import StateGraph, END

from config import config
from utils.logger import app_logger

# Parsers
from parsers.document_parser import parse_document
from parsers.image_extractor import extract_images
from parsers.layout_reconstruction import reconstruct_layout

# Router
from routers.llm_router import route

# Extractors
from extractors.inspection_extractor import extract_inspection_observations
from extractors.thermal_extractor import extract_thermal_observations
from extractors.image_understanding import understand_images
from extractors.table_understanding import understand_tables
from extractors.ambiguity_resolver import resolve_ambiguities

# Agents
from agents.image_text_linker import link_images_to_observations
from agents.normalization_engine import normalize_observations
from agents.deduplication_engine import deduplicate_observations
from agents.cross_modal_reasoning import cross_modal_reasoning
from agents.conflict_detection import detect_conflicts
from agents.severity_assessment import assess_severity
from agents.root_cause_analysis import analyze_root_causes
from agents.recommendation_agent import generate_recommendations
from agents.ddr_structuring_agent import structure_ddr

# Output
from output.pdf_generator import generate_pdf


# ── State Schema ──────────────────────────────────────────────────────────────

class PipelineState(TypedDict, total=False):
    # Inputs
    inspection_pdf_path: str
    thermal_pdf_path: str

    # Node 1: Parsed documents
    parsed_inspection: dict
    parsed_thermal: dict

    # Node 2: Extracted images
    inspection_images: list
    thermal_images: list
    all_images: list

    # Node 3: Layout
    inspection_layout: dict
    thermal_layout: dict

    # Node 4: Routing flags
    routing: dict

    # Node 5 (parallel): Extractors
    inspection_observations: list
    thermal_findings: list
    image_understanding_results: list
    reconstructed_tables: list
    ambiguity_resolution: dict

    # Node 6: Linked
    linked_observations: list
    linked_thermal_findings: list

    # Node 7: Normalized
    normalized_observations: list
    normalized_thermal: list

    # Node 8: Deduplicated
    deduped_observations: list
    deduped_thermal: list

    # Node 9: Unified
    unified_findings: list

    # Node 10: Conflicts added
    # Node 11: Severity added
    # Node 12: Root cause added
    # Node 13: Recommendations added
    # (all in-place on unified_findings)

    # Node 14: DDR
    ddr: dict

    # Node 15: Final output path
    output_pdf_path: str

    # Error tracking
    errors: list


# ── Node Functions ────────────────────────────────────────────────────────────

def node_parse_documents(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Parse Documents ===")
    state["errors"] = state.get("errors", [])
    try:
        state["parsed_inspection"] = parse_document(state["inspection_pdf_path"])
        state["parsed_thermal"] = parse_document(state["thermal_pdf_path"])
    except Exception as e:
        app_logger.error(f"Document parsing failed: {e}")
        state["errors"].append(f"Document parsing: {e}")
        state["parsed_inspection"] = {"pages": [], "total_pages": 0, "source_path": state["inspection_pdf_path"]}
        state["parsed_thermal"] = {"pages": [], "total_pages": 0, "source_path": state["thermal_pdf_path"]}
    return state


def node_extract_images(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Extract Images ===")
    try:
        state["inspection_images"] = extract_images(state["inspection_pdf_path"], "inspection")
        state["thermal_images"] = extract_images(state["thermal_pdf_path"], "thermal")
        state["all_images"] = state["inspection_images"] + state["thermal_images"]
    except Exception as e:
        app_logger.error(f"Image extraction failed: {e}")
        state["errors"].append(f"Image extraction: {e}")
        state["inspection_images"] = []
        state["thermal_images"] = []
        state["all_images"] = []
    return state


def node_reconstruct_layout(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Reconstruct Layout ===")
    try:
        state["inspection_layout"] = reconstruct_layout(
            state["parsed_inspection"], state["inspection_images"]
        )
        state["thermal_layout"] = reconstruct_layout(
            state["parsed_thermal"], state["thermal_images"]
        )
    except Exception as e:
        app_logger.error(f"Layout reconstruction failed: {e}")
        state["errors"].append(f"Layout reconstruction: {e}")
        state["inspection_layout"] = {"areas": [], "unassigned_images": [], "unassigned_text_blocks": []}
        state["thermal_layout"] = {"areas": [], "unassigned_images": [], "unassigned_text_blocks": []}
    return state


def node_llm_router(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: LLM Router ===")
    try:
        state["routing"] = route(state["inspection_layout"], state["parsed_inspection"])
    except Exception as e:
        app_logger.error(f"LLM routing failed: {e}")
        state["errors"].append(f"LLM routing: {e}")
        state["routing"] = {
            "use_llm_for_tables": False,
            "use_llm_for_images": True,
            "use_llm_for_ambiguity": False,
            "areas_needing_table_llm": [],
            "areas_needing_ambiguity_resolution": [],
            "image_ids_for_understanding": []
        }
    return state


def node_parallel_processing(state: PipelineState) -> PipelineState:
    """Run all 5 parallel extractors concurrently."""
    app_logger.info("=== NODE: Parallel Processing Layer ===")
    routing = state.get("routing", {})

    results = {}

    def run_inspection():
        return extract_inspection_observations(state["inspection_layout"])

    def run_thermal():
        return extract_thermal_observations(state["thermal_layout"])

    def run_image_understanding():
        if routing.get("use_llm_for_images"):
            images_to_understand = [
                img for img in state["all_images"]
                if img["image_id"] in routing.get("image_ids_for_understanding", [])
            ]
            return understand_images(images_to_understand)
        return []

    def run_table_understanding():
        if routing.get("use_llm_for_tables"):
            return understand_tables(state["parsed_inspection"])
        return []

    def run_ambiguity():
        if routing.get("use_llm_for_ambiguity"):
            return resolve_ambiguities(
                state["inspection_layout"],
                state["all_images"],
                routing.get("areas_needing_ambiguity_resolution", [])
            )
        return {}

    max_workers = config.MAX_PARALLEL_WORKERS if config.ENABLE_PARALLEL_PROCESSING else 1

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        f_inspection = executor.submit(run_inspection)
        f_thermal = executor.submit(run_thermal)
        f_images = executor.submit(run_image_understanding)
        f_tables = executor.submit(run_table_understanding)
        f_ambiguity = executor.submit(run_ambiguity)

        try:
            state["inspection_observations"] = f_inspection.result()
        except Exception as e:
            app_logger.error(f"Inspection extractor failed: {e}")
            state["inspection_observations"] = []

        try:
            state["thermal_findings"] = f_thermal.result()
        except Exception as e:
            app_logger.error(f"Thermal extractor failed: {e}")
            state["thermal_findings"] = []

        try:
            state["image_understanding_results"] = f_images.result()
        except Exception as e:
            app_logger.error(f"Image understanding failed: {e}")
            state["image_understanding_results"] = []

        try:
            state["reconstructed_tables"] = f_tables.result()
        except Exception as e:
            app_logger.error(f"Table understanding failed: {e}")
            state["reconstructed_tables"] = []

        try:
            state["ambiguity_resolution"] = f_ambiguity.result()
        except Exception as e:
            app_logger.error(f"Ambiguity resolver failed: {e}")
            state["ambiguity_resolution"] = {}

    return state


def node_image_text_linker(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Image-Text Linker ===")
    try:
        linked_obs, linked_thermal = link_images_to_observations(
            state["inspection_observations"],
            state["thermal_findings"],
            state["image_understanding_results"],
            state["ambiguity_resolution"]
        )
        state["linked_observations"] = linked_obs
        state["linked_thermal_findings"] = linked_thermal
    except Exception as e:
        app_logger.error(f"Image-text linking failed: {e}")
        state["errors"].append(f"Image-text linking: {e}")
        state["linked_observations"] = state["inspection_observations"]
        state["linked_thermal_findings"] = state["thermal_findings"]
    return state


def node_normalization(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Normalization ===")
    try:
        norm_obs, norm_thermal = normalize_observations(
            state["linked_observations"],
            state["linked_thermal_findings"]
        )
        state["normalized_observations"] = norm_obs
        state["normalized_thermal"] = norm_thermal
    except Exception as e:
        app_logger.error(f"Normalization failed: {e}")
        state["normalized_observations"] = state["linked_observations"]
        state["normalized_thermal"] = state["linked_thermal_findings"]
    return state


def node_deduplication(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Deduplication ===")
    try:
        deduped_obs, deduped_thermal = deduplicate_observations(
            state["normalized_observations"],
            state["normalized_thermal"]
        )
        state["deduped_observations"] = deduped_obs
        state["deduped_thermal"] = deduped_thermal
    except Exception as e:
        app_logger.error(f"Deduplication failed: {e}")
        state["deduped_observations"] = state["normalized_observations"]
        state["deduped_thermal"] = state["normalized_thermal"]
    return state


def node_cross_modal_reasoning(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Cross-Modal Reasoning ===")
    try:
        state["unified_findings"] = cross_modal_reasoning(
            state["deduped_observations"],
            state["deduped_thermal"]
        )
    except Exception as e:
        app_logger.error(f"Cross-modal reasoning failed: {e}")
        state["unified_findings"] = []
    return state


def node_conflict_detection(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Conflict Detection ===")
    try:
        state["unified_findings"] = detect_conflicts(state["unified_findings"])
    except Exception as e:
        app_logger.error(f"Conflict detection failed: {e}")
    return state


def node_severity_assessment(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Severity Assessment ===")
    try:
        state["unified_findings"] = assess_severity(state["unified_findings"])
    except Exception as e:
        app_logger.error(f"Severity assessment failed: {e}")
    return state


def node_root_cause_analysis(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Root Cause Analysis ===")
    try:
        state["unified_findings"] = analyze_root_causes(state["unified_findings"])
    except Exception as e:
        app_logger.error(f"Root cause analysis failed: {e}")
    return state


def node_recommendation(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: Recommendation Agent ===")
    try:
        state["unified_findings"] = generate_recommendations(state["unified_findings"])
    except Exception as e:
        app_logger.error(f"Recommendation agent failed: {e}")
    return state


def node_ddr_structuring(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: DDR Structuring ===")
    try:
        state["ddr"] = structure_ddr(
            state["unified_findings"],
            state["deduped_observations"],
            state["deduped_thermal"],
            state["parsed_inspection"],
            state["parsed_thermal"]
        )
    except Exception as e:
        app_logger.error(f"DDR structuring failed: {e}")
        state["ddr"] = {
            "metadata": {"generated_on": "Error", "report_title": "DDR"},
            "property_issue_summary": "Report generation encountered an error.",
            "area_wise_observations": [],
            "probable_root_causes": [],
            "severity_assessment": [],
            "recommended_actions": [],
            "additional_notes": str(e),
            "missing_or_unclear_information": ["DDR structuring failed — see logs."]
        }
    return state


def node_pdf_generator(state: PipelineState) -> PipelineState:
    app_logger.info("=== NODE: PDF Generator ===")
    try:
        output_path = generate_pdf(state["ddr"])
        state["output_pdf_path"] = output_path
    except Exception as e:
        app_logger.error(f"PDF generation failed: {e}")
        state["output_pdf_path"] = ""
        state["errors"].append(f"PDF generation: {e}")
    return state


# ── Build Graph ───────────────────────────────────────────────────────────────

def build_workflow() -> StateGraph:
    graph = StateGraph(PipelineState)

    # Add all nodes
    graph.add_node("parse_documents", node_parse_documents)
    graph.add_node("extract_images", node_extract_images)
    graph.add_node("reconstruct_layout", node_reconstruct_layout)
    graph.add_node("llm_router", node_llm_router)
    graph.add_node("parallel_processing", node_parallel_processing)
    graph.add_node("image_text_linker", node_image_text_linker)
    graph.add_node("normalization", node_normalization)
    graph.add_node("deduplication", node_deduplication)
    graph.add_node("cross_modal_reasoning", node_cross_modal_reasoning)
    graph.add_node("conflict_detection", node_conflict_detection)
    graph.add_node("severity_assessment", node_severity_assessment)
    graph.add_node("root_cause_analysis", node_root_cause_analysis)
    graph.add_node("recommendation", node_recommendation)
    graph.add_node("ddr_structuring", node_ddr_structuring)
    graph.add_node("pdf_generator", node_pdf_generator)

    # Set entry point
    graph.set_entry_point("parse_documents")

    # Linear edges
    graph.add_edge("parse_documents", "extract_images")
    graph.add_edge("extract_images", "reconstruct_layout")
    graph.add_edge("reconstruct_layout", "llm_router")
    graph.add_edge("llm_router", "parallel_processing")
    graph.add_edge("parallel_processing", "image_text_linker")
    graph.add_edge("image_text_linker", "normalization")
    graph.add_edge("normalization", "deduplication")
    graph.add_edge("deduplication", "cross_modal_reasoning")
    graph.add_edge("cross_modal_reasoning", "conflict_detection")
    graph.add_edge("conflict_detection", "severity_assessment")
    graph.add_edge("severity_assessment", "root_cause_analysis")
    graph.add_edge("root_cause_analysis", "recommendation")
    graph.add_edge("recommendation", "ddr_structuring")
    graph.add_edge("ddr_structuring", "pdf_generator")
    graph.add_edge("pdf_generator", END)

    return graph.compile()


# ── Entry Point ───────────────────────────────────────────────────────────────

def run_pipeline(inspection_pdf: str = None, thermal_pdf: str = None) -> str:
    """
    Run the full DDR pipeline.

    Args:
        inspection_pdf: override path for inspection PDF
        thermal_pdf: override path for thermal PDF

    Returns:
        Path to the generated PDF report
    """
    app = build_workflow()

    initial_state: PipelineState = {
        "inspection_pdf_path": inspection_pdf or config.INSPECTION_REPORT_PATH,
        "thermal_pdf_path": thermal_pdf or config.THERMAL_REPORT_PATH,
        "errors": []
    }

    app_logger.info("Starting DDR Pipeline...")
    final_state = app.invoke(initial_state)
    app_logger.info(f"Pipeline complete. Output: {final_state.get('output_pdf_path', 'N/A')}")

    if final_state.get("errors"):
        app_logger.warning(f"Pipeline completed with {len(final_state['errors'])} error(s):")
        for err in final_state["errors"]:
            app_logger.warning(f"  - {err}")

    return final_state.get("output_pdf_path", "")