# Paper Chart QC Worker - 病案扫描质检工具

病案室扫描批次质量检查工具，自动检测缺页、模糊页、翻拍留痕，输出质检报告。

## 核心功能

- **缺页检测**：对比期望页数与实际扫描文件，定位缺失页面
- **模糊度检测**：基于 OpenCV 拉普拉斯算子，自动识别模糊图像
- **翻拍留痕检测**：边缘异常 + 亮度分析，检测非授权翻拍
- **多格式支持**：JSON 报告、CSV 汇总、CLI 彩色输出
- **离线运行**：CLI 即开即用，断网环境也能跑

## 适用场景

- 病案室扫描质检员：每批次 50-100 份病案扫描完成后执行一次
- 触发场景：批次扫描完成后，质检员运行工具检查缺页、模糊页、翻拍留痕

## 技术栈

- Python 3.10+
- OpenCV（模糊度检测）
- Pillow（图像完整性校验）
- pytesseract（OCR 页码识别，备选）
- PyYAML（配置管理）
- pytest（测试）

## 安装说明

### 环境要求

- Python 3.10 或更高版本
- Windows/Linux/macOS 均可运行

### 安装依赖

```bash
# 克隆项目后，进入项目目录
cd paper-chart-qc-worker

# 安装依赖
pip install -r requirements.txt

# 可选：安装 Tesseract OCR（用于页码识别）
# Windows: 下载 tesseract-ocr 安装包并添加到 PATH
# Linux: sudo apt-get install tesseract-ocr
# Mac: brew install tesseract
```

### 依赖说明

| 依赖包 | 版本 | 用途 |
|--------|------|------|
| opencv-python | >=4.5 | 图像模糊度检测（拉普拉斯算子） |
| Pillow | >=9.0 | 图像元数据读取、完整性校验 |
| pytesseract | >=0.3 | OCR 页码识别（可选） |
| PyYAML | >=6.0 | YAML 配置文件读取 |
| pytest | >=7.0 | 单元测试框架 |
| tqdm | >=4.0 | 进度条显示 |

## 快速开始

### 准备样例数据

样例数据已包含在 `data/samples/` 目录中：

```
data/samples/
├── normal_chart_a/      # 正常病案，10页
├── normal_chart_b/      # 正常病案，10页
├── missing_chart_c/     # 缺页病案（缺第3、7页），8页
├── blurry_chart_d/      # 模糊病案（第5页模糊），10页
├── tamper_chart_e/      # 翻拍嫌疑病案，10页
└── EXPECTED_PAGES.csv   # 期望页数对照表
```

### 运行检测

```bash
# 完整参数示例
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --output data/results.json \
  --format json

# 使用 CLI 彩色输出（默认）
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv

# 自定义阈值
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --blur-threshold 80 \
  --edge-threshold 40

# 多进程加速（4 workers）
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --workers 4
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--scan-dir` | 扫描目录路径（必填） | - |
| `--expected-csv` | 期望页数 CSV 文件路径（必填） | - |
| `--output` | JSON 报告输出路径 | `data/results.json` |
| `--format` | 输出格式：`json`/`csv`/`cli`/`all` | `cli` |
| `--blur-threshold` | 模糊度方差阈值 | `100` |
| `--edge-threshold` | 翻拍边缘阈值 | `50` |
| `--brightness-threshold` | 亮度异常阈值 | `30` |
| `--workers` | 并行处理的工作进程数 | `1` |
| `--verbose` | 显示详细进度信息 | `False` |
| `--config` | 自定义配置文件路径 | - |

### 退出码约定

| 退出码 | 含义 |
|--------|------|
| `0` | 全部正常，无问题 |
| `1` | 检测到问题（缺页/模糊/翻拍） |
| `2` | 参数错误或配置无效 |
| `3` | 目录不存在或无法访问 |
| `4` | 文件读取错误 |

## 配置说明

### 期望页数配置（CSV 格式）

CSV 文件包含两列：`chart_id` 和 `expected_count`

```csv
chart_id,expected_count
CHART_001,10
CHART_002,15
CHART_003,8
```

支持的列名变体（自动识别）：
- `chart_id`, `ChartID`, `CHART_ID`, `病案号`
- `expected_count`, `ExpectedCount`, `EXPECTED_COUNT`, `期望页数`, `pages`

### 阈值配置（YAML 格式）

创建 `config.yaml` 配置文件：

```yaml
# 模糊度检测阈值（拉普拉斯方差）
# 低于此值判定为模糊，建议范围 50-150
blur_threshold: 100

# 翻拍边缘检测阈值
# 高于此值判定为翻拍嫌疑，建议范围 30-80
edge_threshold: 50

# 亮度异常检测阈值
# 超出此范围判定为异常，建议范围 20-50
brightness_threshold: 30

# 并行处理工作进程数
workers: 4

# 输出格式（json/csv/cli/all）
output_format: all
```

### 环境变量配置

| 环境变量 | 说明 | 默认值 |
|----------|------|--------|
| `EXPECTED_PAGES_DEFAULT` | 默认期望页数（当 CSV 未提供时） | `10` |
| `BLUR_THRESHOLD` | 模糊度阈值 | `100` |
| `EDGE_THRESHOLD` | 边缘阈值 | `50` |
| `BRIGHTNESS_THRESHOLD` | 亮度阈值 | `30` |

## 输出格式

### JSON 报告

输出文件示例：`data/results.json`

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

### CSV 汇总表

输出文件示例：`data/summary.csv`

```csv
chart_id,status,missing_count,blurry_count,tamper_count,corrupted_count,total_issues
CHART_001,PASS,0,0,0,0,0
CHART_002,PASS,0,0,0,0,0
CHART_003,FAIL,2,0,0,0,2
CHART_004,FAIL,0,1,0,0,1
CHART_005,WARN,0,0,1,0,1
```

### CLI 彩色输出

```
============================================================
  病案扫描质检报告 - 2026-05-13 12:00:00
============================================================

✓ CHART_001: 正常 (10/10 页)
✓ CHART_002: 正常 (10/10 页)
✗ CHART_003: 缺页 [3, 7] (6/8 页)
⚠ CHART_004: 模糊页 [5]
⚠ CHART_005: 翻拍嫌疑 [2]

------------------------------------------------------------
汇总: 5 份病案, 2 份有问题, 4 个问题点
============================================================
```

## 故障排查

### 常见错误

#### 1. `ModuleNotFoundError: No module named 'cv2'`

**原因**：OpenCV 未安装

**解决**：
```bash
pip install opencv-python
```

#### 2. `FileNotFoundError: [Errno 2] No such file or directory: 'tesseract'`

**原因**：Tesseract OCR 未安装或未添加到 PATH

**解决**：
```bash
# Windows: 下载安装包 https://github.com/UB-Mannheim/tesseract/wiki
# Linux: sudo apt-get install tesseract-ocr
# Mac: brew install tesseract

# 验证安装
tesseract --version
```

#### 3. `ValueError: Invalid chart ID format`

**原因**：CSV 文件格式不正确

**解决**：确保 CSV 包含 `chart_id` 和 `expected_count` 两列，或使用支持的列名变体

#### 4. `IsADirectoryError: [Errno 21] Is a directory: 'data/samples'`

**原因**：扫描目录配置错误，指向了目录而非文件

**解决**：检查 `--scan-dir` 参数是否指向包含图像文件的目录

#### 5. `PermissionError: [Errno 13] Permission denied`

**原因**：输出目录无写权限

**解决**：确保对输出目录有写权限，或使用其他有权限的路径

### 调试模式

启用详细输出查看更多信息：

```bash
python -m paper_chart_qc_worker \
  --scan-dir data/samples \
  --expected-csv data/samples/EXPECTED_PAGES.csv \
  --verbose
```

### 验证安装

```bash
# 验证所有依赖
python -c "import cv2, PIL, yaml, tqdm; print('All dependencies OK')"

# 验证 CLI 可用
python -m paper_chart_qc_worker --help

# 运行内置测试
pytest tests/ -v
```

## 项目结构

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

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |