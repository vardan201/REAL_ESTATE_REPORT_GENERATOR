# 🏗️ DDR Report Generation — Applied AI Builder

An end-to-end AI pipeline that reads raw building inspection PDFs and thermal imaging reports, and automatically generates a structured, client-ready **Detailed Diagnostic Report (DDR)** as a professional PDF.

Built with **LangGraph**, **Multimodal LLM (Kimi-K2.5 via HuggingFace/Novita)**, and **ReportLab**.

---

## 📋 Table of Contents

- [Overview](#overview)
- [Workflow Architecture](#workflow-architecture)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [How to Run](#how-to-run)
- [Output](#output)
- [Node-by-Node Explanation](#node-by-node-explanation)
- [Tech Stack](#tech-stack)

---

## Overview

Given two input documents:
- **Inspection Report PDF** — site observations, issue descriptions, photos
- **Thermal Report PDF** — temperature readings, hotspot/coldspot findings, thermal images

The system automatically:
- Extracts text, tables, bounding boxes, and images from both PDFs
- Reconstructs document layout using heuristics (no LLM guessing)
- Routes data intelligently — only calls LLM when needed
- Synthesizes visual + thermal + textual findings per area
- Detects conflicts between inspection and thermal data
- Assigns severity levels with reasoning
- Identifies probable root causes
- Generates corrective action recommendations
- Produces a fully formatted, client-ready PDF report

---

## Workflow Architecture
```
START
  ↓
Document Parser          → Extracts raw text, tables, bounding boxes
  ↓
Image Extractor          → Extracts all embedded images from both PDFs
  ↓
Layout Reconstruction    → Maps headings → issues → images (heuristic, no LLM)
  ↓
LLM Router               → Decides when to invoke LLM (cost-efficient)
  ↓
[PARALLEL PROCESSING]
  ├── Inspection Extractor       → Structured observations per area
  ├── Thermal Extractor          → Hotspot/coldspot findings
  ├── Table Understanding (LLM)  → Conditional — only if table is broken
  ├── Image Understanding (LLM)  → Visual analysis of each photo
  └── Ambiguity Resolver (LLM)   → Fallback for unclear image mappings
  ↓
Image-Text Linker        → Attaches correct images to correct observations
  ↓
Normalization Engine     → Standardizes terminology (seepage → dampness, etc.)
  ↓
Deduplication Engine     → Removes repeated/near-duplicate findings
  ↓
Cross-Modal Reasoning    → Merges inspection + thermal + image data per area
  ↓
Conflict Detection       → Flags contradictions between data sources
  ↓
Severity Assessment      → HIGH / MEDIUM / LOW with full reasoning
  ↓
Root Cause Analysis      → Probable cause per area
  ↓
Recommendation Agent     → 2–4 corrective actions per area
  ↓
DDR Structuring Agent    → Assembles all 7 DDR sections
  ↓
PDF Report Generator     → Client-ready PDF with embedded images
  ↓
END → output/reports/Detailed_Diagnostic_Report.pdf
```

---

## Project Structure
```
ASSIGNMENT/
├── .env                          # Environment variables (API keys, paths)
├── requirements.txt              # Python dependencies
├── main.py                       # Entry point — CLI runner
├── config.py                     # Central config loader
│
├── data/
│   ├── inspection_report.pdf     # ← Place your inspection PDF here
│   └── thermal_report.pdf        # ← Place your thermal PDF here
│
├── parsers/
│   ├── document_parser.py        # Node 1: PDF text + table + bbox extraction
│   ├── image_extractor.py        # Node 2: Embedded image extraction
│   ├── layout_reconstruction.py  # Node 3: Area → issue → image mapping
│   └── __init__.py
│
├── routers/
│   ├── llm_router.py             # Node 4: Rule-based LLM routing flags
│   └── __init__.py
│
├── extractors/
│   ├── inspection_extractor.py   # Node 5A: Structured inspection observations
│   ├── thermal_extractor.py      # Node 5B: Thermal findings + temperature values
│   ├── table_understanding.py    # Node 5C: LLM table reconstruction (conditional)
│   ├── image_understanding.py    # Node 5D: Multimodal LLM image analysis
│   ├── ambiguity_resolver.py     # Node 5E: LLM fallback for unclear mappings
│   └── __init__.py
│
├── agents/
│   ├── image_text_linker.py      # Node 6: Link images to observations
│   ├── normalization_engine.py   # Node 7: Standardize terminology
│   ├── deduplication_engine.py   # Node 8: Remove duplicate findings
│   ├── cross_modal_reasoning.py  # Node 9: Merge all data sources per area
│   ├── conflict_detection.py     # Node 10: Detect inspection vs thermal conflicts
│   ├── severity_assessment.py    # Node 11: HIGH / MEDIUM / LOW assessment
│   ├── root_cause_analysis.py    # Node 12: Probable root cause per area
│   ├── recommendation_agent.py   # Node 13: Corrective action suggestions
│   ├── ddr_structuring_agent.py  # Node 14: Assemble final DDR structure
│   └── __init__.py
│
├── output/
│   ├── pdf_generator.py          # Node 15: ReportLab PDF generation
│   ├── __init__.py
│   └── reports/                  # ← Generated PDFs appear here
│
├── utils/
│   ├── image_utils.py            # Base64 encoding, resizing, saving helpers
│   ├── logger.py                 # Loguru console + file logger
│   └── __init__.py
│
├── graph/
│   ├── workflow.py               # LangGraph StateGraph — all 15 nodes wired
│   └── __init__.py
│
└── logs/
    └── pipeline.log              # Auto-created at runtime
```

---

## Setup & Installation

### 1. Clone / Download the project

Place all files in a folder on your machine (e.g., `ASSIGNMENT/`).

### 2. Create a Python virtual environment (recommended)
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Add your input PDFs

Create a `data/` folder in the project root and place your documents inside:
```
data/
├── inspection_report.pdf
└── thermal_report.pdf
```

### 5. Configure your `.env` file

Open `.env` and add your HuggingFace token:
```env
HF_TOKEN=your_huggingface_token_here
```

Everything else is pre-configured with sensible defaults.

---

## Configuration

All settings live in `.env`. Here is the full reference:
```env
# ── LLM ──────────────────────────────────────────────────────
HF_TOKEN=your_huggingface_token_here
LLM_MODEL=moonshotai/Kimi-K2.5:novita

# ── Input Documents ───────────────────────────────────────────
INSPECTION_REPORT_PATH=data/inspection_report.pdf
THERMAL_REPORT_PATH=data/thermal_report.pdf

# ── Output ────────────────────────────────────────────────────
OUTPUT_DIR=output/reports
OUTPUT_PDF_NAME=Detailed_Diagnostic_Report.pdf

# ── Image Storage ─────────────────────────────────────────────
IMAGE_EXTRACT_DIR=output/extracted_images
IMAGE_BASE_URL=file://output/extracted_images/

# ── LLM Router Thresholds ─────────────────────────────────────
TABLE_PARSE_CONFIDENCE_THRESHOLD=0.75
AMBIGUITY_CONFIDENCE_THRESHOLD=0.70

# ── Logging ───────────────────────────────────────────────────
LOG_LEVEL=INFO
LOG_FILE=logs/pipeline.log

# ── Pipeline Flags ────────────────────────────────────────────
ENABLE_PARALLEL_PROCESSING=true
MAX_PARALLEL_WORKERS=4
```

---

## How to Run

### Default run (uses paths from `.env`)
```bash
python main.py
```

### With explicit PDF paths
```bash
python main.py --inspection data/inspection_report.pdf --thermal data/thermal_report.pdf
```

### Expected console output
```
============================================================
   DDR Report Generation Pipeline - Starting
============================================================
2025-01-01 10:00:00 | INFO     | Starting DDR Pipeline...
2025-01-01 10:00:01 | INFO     | === NODE: Parse Documents ===
2025-01-01 10:00:03 | INFO     | === NODE: Extract Images ===
...
2025-01-01 10:01:30 | INFO     | === NODE: PDF Generator ===
2025-01-01 10:01:32 | INFO     | PDF report saved: output/reports/Detailed_Diagnostic_Report.pdf

✅ DDR Report generated successfully!
   📄 Output: output/reports/Detailed_Diagnostic_Report.pdf
```

---

## Output

The generated PDF (`Detailed_Diagnostic_Report.pdf`) contains all 7 required DDR sections:

| # | Section | Description |
|---|---------|-------------|
| 1 | **Property Issue Summary** | Executive summary — total areas, severity counts, key issues |
| 2 | **Area-wise Observations** | Per-area findings with severity badge, description, and embedded photos |
| 3 | **Probable Root Cause** | Most likely underlying cause per area |
| 4 | **Severity Assessment** | Table with HIGH / MEDIUM / LOW rating and reasoning |
| 5 | **Recommended Actions** | 2–4 practical corrective steps per area |
| 6 | **Additional Notes** | Conflict flags, thermal summary, urgent items |
| 7 | **Missing / Unclear Information** | Explicitly states "Not Available" for any gaps |

Images from both PDFs are automatically placed under their corresponding area observations.

---

## Node-by-Node Explanation

| Node | File | Role |
|------|------|------|
| 1 | `parsers/document_parser.py` | Deterministic PDF extraction using pdfplumber + PyMuPDF |
| 2 | `parsers/image_extractor.py` | Extracts all embedded images, filters out tiny icons |
| 3 | `parsers/layout_reconstruction.py` | Rebuilds area → issue → image structure using heuristics |
| 4 | `routers/llm_router.py` | Rule-based routing — only calls LLM when necessary |
| 5A | `extractors/inspection_extractor.py` | Segments observations, detects issue type + severity hint |
| 5B | `extractors/thermal_extractor.py` | Extracts hotspot/coldspot data and temperature values |
| 5C | `extractors/table_understanding.py` | LLM reconstructs broken tables (conditional) |
| 5D | `extractors/image_understanding.py` | Multimodal LLM analyzes each photo for visible defects |
| 5E | `extractors/ambiguity_resolver.py` | LLM resolves unclear image-to-area mappings |
| 6 | `agents/image_text_linker.py` | Attaches enriched image data to correct observations |
| 7 | `agents/normalization_engine.py` | Canonical vocabulary (seepage/leakage → dampness, etc.) |
| 8 | `agents/deduplication_engine.py` | Removes near-duplicate findings by area + issue type |
| 9 | `agents/cross_modal_reasoning.py` | LLM synthesizes unified finding from all data sources |
| 10 | `agents/conflict_detection.py` | Flags contradictions (e.g., visual dampness but no thermal anomaly) |
| 11 | `agents/severity_assessment.py` | Rule-based HIGH / MEDIUM / LOW with multi-factor reasoning |
| 12 | `agents/root_cause_analysis.py` | LLM identifies probable root cause per area |
| 13 | `agents/recommendation_agent.py` | LLM generates 2–4 practical corrective actions |
| 14 | `agents/ddr_structuring_agent.py` | Assembles all 7 DDR sections into final dict |
| 15 | `output/pdf_generator.py` | ReportLab generates client-ready PDF with images |

---

## Tech Stack

| Library | Purpose |
|---------|---------|
| `langgraph` | Orchestrates all 15 pipeline nodes as a state graph |
| `huggingface-hub` | Inference client for Kimi-K2.5 multimodal LLM |
| `pymupdf (fitz)` | PDF parsing — bounding boxes, image extraction |
| `pdfplumber` | PDF parsing — clean text and table extraction |
| `reportlab` | PDF generation — styled, image-embedded output |
| `Pillow` | Image resizing and encoding |
| `loguru` | Structured logging to console and file |
| `python-dotenv` | Loads environment variables from `.env` |

---

## Important Notes

- **No hallucination** — the pipeline never invents facts. If data is missing, it writes `"Not Available"` explicitly.
- **Conflict transparency** — when inspection text and thermal data contradict each other, the conflict is noted in the report rather than silently resolved.
- **LLM is used sparingly** — only invoked for image understanding, synthesis, root cause, and recommendations. All structural parsing is deterministic.
- **Works on any similar report** — the layout reconstruction and extraction logic is pattern-based, not hardcoded to one specific document.
