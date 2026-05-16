# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-05-13

### Added
- Initial release of Paper Chart QC Worker
- **Core Features**:
  - Missing page detection (file count based)
  - Blur detection using OpenCV Laplacian variance
  - Tamper detection (edge anomaly + brightness analysis)
  - Image integrity verification
  - OCR-based page number recognition (optional, requires tesseract)
  - Multi-format configuration support (CSV, JSON, YAML)
  - Configurable thresholds for blur/tamper detection
- **Output Formats**:
  - JSON detailed report
  - CSV summary table
  - CLI colored terminal output
- **Integration Features**:
  - Parallel processing support (multi-worker)
  - Large directory scanning optimization (lazy mode)
  - Progress callback for batch processing
  - Comprehensive test suite (293 tests, 79% coverage)
- **Documentation**:
  - Complete README in Chinese
  - CLI help with usage examples
  - Demo scripts (demo.bat, demo.sh)
  - Sample data for validation

### Technical Stack
- Python 3.10+
- OpenCV (image processing)
- Pillow (image metadata)
- pytesseract (OCR, optional)
- PyYAML (configuration)
- pytest (testing)
- ruff + black (code quality)

### Project Structure
```
paper-chart-qc-worker/
├── README.md
├── requirements.txt
├── setup.py
├── .gitignore
├── buymeacoffee.png
├── scripts/
│   ├── demo.bat
│   └── demo.sh
├── data/
│   └── samples/
└── src/
    └── paper_chart_qc_worker/
        ├── __init__.py
        ├── __main__.py
        ├── cli.py
        ├── blur_detector.py
        ├── tamper_detector.py
        ├── data_scanner.py
        ├── integrity_checker.py
        ├── missing_page_detector.py
        ├── auto_detect.py
        ├── ocr.py
        ├── report_generator.py
        ├── threshold_config.py
        ├── config_loader.py
        ├── config_validation.py
        ├── integration.py
        ├── detect_report.py
        └── models.py
```