# Paper Chart QC Worker - Medical Record Scan Quality Checker

A quality inspection tool for medical record scanning batches in filing rooms. Automatically detects missing pages, blurry pages, and traces of unauthorized re-photography, outputting quality inspection reports.

## Core Features

- **Missing Page Detection**: Compares expected page count with actual scanned files to locate missing pages
- **Blurriness Detection**: Uses OpenCV Laplacian operator to automatically identify blurry images
- **Re-photography Trace Detection**: Edge anomaly + brightness analysis to detect unauthorized re-photography
- **Multi-format Support**: JSON reports, CSV summaries, CLI color output
- **Offline Operation**: CLI ready to use, works in offline environments

## Use Cases

- Filing room scan quality inspectors: Run once after completing each batch of 50-100 medical record scans
- Trigger scenario: After batch scanning is complete, the inspector runs the tool to check for missing, blurry, or re-photographed pages

## Tech Stack

- Python 3.10+
- OpenCV (blurriness detection)
- Pillow (image integrity validation)
- pytesseract (OCR page number recognition, optional)
- PyYAML (configuration management)
- pytest (testing)

## Installation

### Requirements

- Python 3.10 or higher
- Runs on Windows/Linux/macOS

### Install Dependencies

```bash
# After cloning the project, go to project directory
cd paper-chart-qc-worker

# Install dependencies
pip install -r requirements.txt

# Optional: Install Tesseract OCR (for page number recognition)
# Windows: Download tesseract-ocr installer and add to PATH
# Linux: sudo apt-get install tesseract-ocr
# Mac: brew install tesseract
```

### Dependency Reference

| Package | Version | Purpose |
|---------|---------|---------|
| opencv-python | >=4.5 | Image blurriness detection (Laplacian operator) |
| Pillow | >=9.0 | Image metadata reading, integrity validation |
| pytesseract | >=0.3 | OCR page number recognition (optional) |
| PyYAML | >=6.0 | YAML configuration file reading |
| pytest | >=7.0 | Unit testing framework |
| tqdm | >=4.0 | Progress bar display |

## Quick Start

### Prepare Sample Data

Sample data is included in the `data/samples/` directory:

```
data/samples/
├── normal_chart_a/      # Normal medical record, 10 pages
├── normal_chart_b/      # Normal medical record, 10 pages
├── missing_chart_c/     # Medical record with missing pages (pages 3, 7 missing), 8 pages
├── blurry_chart_d/      # Blurry medical record (page 5 blurry), 10 pages
├── tamper_chart_e/      # Suspected re-photographed medical record, 10 pages
└── EXPECTED_PAGES.csv   # Expected page count reference table
```

### Run Detection

```bash
# Full parameter example
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --output data/results.json \
  --format json

# Use CLI color output (default)
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv

# Custom thresholds
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --blur-threshold 80 \
  --edge-threshold 40

# Multi-process acceleration (4 workers)
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --workers 4
```

## Command Line Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `--scan-dir` | Scan directory path (required) | - |
| `--expected-csv` | Expected page count CSV file path (required) | - |
| `--output` | JSON report output path | `data/results.json` |
| `--format` | Output format: `json`/`csv`/`cli`/`all` | `cli` |
| `--blur-threshold` | Blurriness variance threshold | `100` |
| `--edge-threshold` | Re-photography edge threshold | `50` |
| `--brightness-threshold` | Brightness anomaly threshold | `30` |
| `--workers` | Number of parallel worker processes | `1` |
| `--verbose` | Show detailed progress info | `False` |
| `--config` | Custom configuration file path | - |

### Exit Code Conventions

| Exit Code | Meaning |
|-----------|---------|
| `0` | All normal, no issues |
| `1` | Issues detected (missing/blurry/re-photographed) |
| `2` | Invalid arguments or configuration |
| `3` | Directory does not exist or inaccessible |
| `4` | File read error |

## Configuration

### Expected Page Count Configuration (CSV Format)

CSV file contains two columns: `chart_id` and `expected_count`

```csv
chart_id,expected_count
CHART_001,10
CHART_002,15
CHART_003,8
```

Supported column name variants (auto-detected):
- `chart_id`, `ChartID`, `CHART_ID`, `病案号`
- `expected_count`, `ExpectedCount`, `EXPECTED_COUNT`, `期望页数`, `pages`

### Threshold Configuration (YAML Format)

Create a `config.yaml` configuration file:

```yaml
# Blurriness detection threshold (Laplacian variance)
# Values below this are considered blurry, recommended range 50-150
blur_threshold: 100

# Re-photography edge detection threshold
# Values above this are flagged as suspected re-photography, recommended range 30-80
edge_threshold: 50

# Brightness anomaly detection threshold
# Values outside this range are flagged as abnormal, recommended range 20-50
brightness_threshold: 30

# Number of parallel worker processes
workers: 4

# Output format (json/csv/cli/all)
output_format: all
```

### Environment Variable Configuration

| Environment Variable | Description | Default |
|----------------------|-------------|---------|
| `EXPECTED_PAGES_DEFAULT` | Default expected page count (when CSV not provided) | `10` |
| `BLUR_THRESHOLD` | Blurriness threshold | `100` |
| `EDGE_THRESHOLD` | Edge threshold | `50` |
| `BRIGHTNESS_THRESHOLD` | Brightness threshold | `30` |

## Output Formats

### JSON Report

Output file example: `data/results.json`

```json
{
  "version": "1.0.0",
  "timestamp": "2026-05-13T12:00:00",
  "summary": {
    "total_charts": 5,
    "total_issues": 4,
    "charts_with_issues": 2
  },
  "results": [
    {
      "chart_id": "CHART_001",
      "expected_pages": 10,
      "actual_files": 10,
      "missing_pages": [],
      "blurry_pages": [],
      "tamper_flags": [],
      "corrupted_files": [],
      "total_issues": 0,
      "status": "PASS"
    },
    {
      "chart_id": "CHART_003",
      "expected_pages": 8,
      "actual_files": 6,
      "missing_pages": [3, 7],
      "blurry_pages": [],
      "tamper_flags": [],
      "corrupted_files": [],
      "total_issues": 2,
      "status": "FAIL"
    }
  ]
}
```

### CSV Summary

Output file example: `data/summary.csv`

```csv
chart_id,status,missing_count,blurry_count,tamper_count,corrupted_count,total_issues
CHART_001,PASS,0,0,0,0,0
CHART_002,PASS,0,0,0,0,0
CHART_003,FAIL,2,0,0,0,2
CHART_004,FAIL,0,1,0,0,1
CHART_005,WARN,0,0,1,0,1
```

### CLI Color Output

```
============================================================
  Medical Record Scan QC Report - 2026-05-13 12:00:00
============================================================

✓ CHART_001: Normal (10/10 pages)
✓ CHART_002: Normal (10/10 pages)
✗ CHART_003: Missing pages [3, 7] (6/8 pages)
⚠ CHART_004: Blurry pages [5]
⚠ CHART_005: Suspected re-photography [2]

------------------------------------------------------------
Summary: 5 records, 2 with issues, 4 total issues
============================================================
```

## Troubleshooting

### Common Errors

#### 1. `ModuleNotFoundError: No module named 'cv2'`

**Cause**: OpenCV not installed

**Solution**:
```bash
pip install opencv-python
```

#### 2. `FileNotFoundError: [Errno 2] No such file or directory: 'tesseract'`

**Cause**: Tesseract OCR not installed or not added to PATH

**Solution**:
```bash
# Windows: Download installer from https://github.com/UB-Mannheim/tesseract/wiki
# Linux: sudo apt-get install tesseract-ocr
# Mac: brew install tesseract

# Verify installation
tesseract --version
```

#### 3. `ValueError: Invalid chart ID format`

**Cause**: CSV file format incorrect

**Solution**: Ensure CSV contains both `chart_id` and `expected_count` columns, or use supported column name variants

#### 4. `IsADirectoryError: [Errno 21] Is a directory: 'data/samples'`

**Cause**: Scan directory configured incorrectly, pointing to a directory instead of files

**Solution**: Check if `--scan-dir` parameter points to a directory containing image files

#### 5. `PermissionError: [Errno 13] Permission denied`

**Cause**: Output directory not writable

**Solution**: Ensure you have write permission for the output directory, or use a different path with proper permissions

### Debug Mode

Enable verbose output to see more information:

```bash
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --verbose
```

### Verify Installation

```bash
# Verify all dependencies
python -c "import cv2, PIL, yaml, tqdm; print('All dependencies OK')"

# Verify CLI is available
python -m paper_chart_qc_worker --help

# Run built-in tests
pytest tests/ -v
```

## Project Structure

```
paper-chart-qc-worker/
├── README.md
├── requirements.txt
├── .gitignore
├── buymeacoffee.png
├── data/
│   └── samples/
├── templates/
└── src/
    └── paper_chart_qc_worker/
```