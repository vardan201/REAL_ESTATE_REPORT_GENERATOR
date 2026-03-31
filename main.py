import argparse
import os
import sys

from config import config
from utils.logger import app_logger


def main():
    parser = argparse.ArgumentParser(description="DDR Report Generation Pipeline")
    parser.add_argument("--inspection", type=str, help="Path to inspection PDF", default=None)
    parser.add_argument("--thermal", type=str, help="Path to thermal PDF", default=None)
    args = parser.parse_args()

    # Validate config
    inspection_path = args.inspection or config.INSPECTION_REPORT_PATH
    thermal_path = args.thermal or config.THERMAL_REPORT_PATH

    if not os.path.exists(inspection_path):
        print(f"ERROR: Inspection PDF not found: {inspection_path}")
        sys.exit(1)
    if not os.path.exists(thermal_path):
        print(f"ERROR: Thermal PDF not found: {thermal_path}")
        sys.exit(1)

    # Create required directories
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    os.makedirs(config.IMAGE_EXTRACT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(config.LOG_FILE) if os.path.dirname(config.LOG_FILE) else "logs", exist_ok=True)

    app_logger.info("=" * 60)
    app_logger.info("   DDR Report Generation Pipeline - Starting")
    app_logger.info("=" * 60)

    from graph.workflow import run_pipeline
    output_path = run_pipeline(inspection_path, thermal_path)

    if output_path and os.path.exists(output_path):
        print(f"\n✅ DDR Report generated successfully!")
        print(f"   📄 Output: {output_path}")
    else:
        print(f"\n❌ Report generation failed. Check logs at: {config.LOG_FILE}")
        sys.exit(1)


if __name__ == "__main__":
    main()