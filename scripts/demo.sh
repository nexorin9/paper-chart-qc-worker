#!/bin/bash
# Demo script for Paper Chart QC Worker
# Linux/Mac - run with: ./demo.sh

echo "============================================================"
echo "  病案扫描质检工具 - 演示脚本"
echo "  Paper Chart QC Worker - Demo"
echo "============================================================"
echo ""

# Check Python installation
if ! command -v python &> /dev/null; then
    echo "[错误] 未找到 Python，请先安装 Python 3.10+"
    echo "下载地址: https://www.python.org/downloads/"
    exit 1
fi

# Check if we're in the right directory
if [ ! -d "data/samples" ]; then
    echo "[错误] 未找到样例数据目录 data/samples"
    echo "请确保在 paper-chart-qc-worker 目录下运行此脚本"
    exit 1
fi

# Check if expected pages CSV exists
if [ ! -f "data/samples/EXPECTED_PAGES.csv" ]; then
    echo "[错误] 未找到期望页数配置文件 data/samples/EXPECTED_PAGES.csv"
    exit 1
fi

echo "[步骤 1/3] 扫描样例目录..."
echo ""
python -m paper_chart_qc_worker --scan-dir data/samples --expected-csv data/samples/EXPECTED_PAGES.csv --verbose

echo ""
echo "[步骤 2/3] 生成 JSON 报告..."
echo ""
python -m paper_chart_qc_worker --scan-dir data/samples --expected-csv data/samples/EXPECTED_PAGES.csv --output data/demo_results.json

if [ -f "data/demo_results.json" ]; then
    echo "[成功] JSON 报告已生成: data/demo_results.json"
    echo ""
    echo "[步骤 3/3] 显示报告内容..."
    echo ""
    cat data/demo_results.json
else
    echo "[警告] JSON 报告未生成，可能存在错误"
fi

echo ""
echo "============================================================"
echo "  演示完成！"
echo "============================================================"
echo ""
echo "提示:"
echo "  - 查看更多选项: python -m paper_chart_qc_worker --help"
echo "  - 调整阈值: --blur-threshold, --tamper-threshold"
echo "  - 多进程加速: --workers 4"
echo ""