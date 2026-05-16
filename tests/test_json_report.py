"""
测试 JSON 报告生成器
"""

import csv
import json
import tempfile
from pathlib import Path
import pytest

from paper_chart_qc_worker.report_generator import ReportGenerator


@pytest.fixture
def sample_results():
    """样例质检结果"""
    return {
        'total_charts': 3,
        'total_files': 30,
        'charts': [
            {
                'chart_id': 'CHART001',
                'expected_pages': 10,
                'actual_files': 10,
                'missing_pages': [],
                'blurry_pages': [],
                'tamper_flags': [],
                'corrupt_files': [],
                'total_issues': 0
            },
            {
                'chart_id': 'CHART002',
                'expected_pages': 10,
                'actual_files': 8,
                'missing_pages': [3, 7],
                'blurry_pages': [5],
                'tamper_flags': [],
                'corrupt_files': [],
                'total_issues': 3
            },
            {
                'chart_id': 'CHART003',
                'expected_pages': 10,
                'actual_files': 10,
                'missing_pages': [],
                'blurry_pages': [],
                'tamper_flags': [2, 8],
                'corrupt_files': [],
                'total_issues': 2
            }
        ],
        'errors': []
    }


class TestReportGenerator:
    """ReportGenerator 测试类"""

    def setup_method(self):
        """每个测试方法前的设置"""
        self.generator = ReportGenerator(version="0.1.0")

    def test_generate_json_report_basic(self, sample_results):
        """测试基本 JSON 报告生成"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.json"

            self.generator.generate_json_report(sample_results, output_path)

            assert output_path.exists()

            with open(output_path, 'r', encoding='utf-8') as f:
                report = json.load(f)

            assert 'version' in report
            assert 'timestamp' in report
            assert report['version'] == "0.1.0"
            assert report['summary']['total_charts'] == 3
            assert len(report['results']) == 3

    def test_generate_json_report_without_summary(self, sample_results):
        """测试不带汇总信息的 JSON 报告"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.json"

            self.generator.generate_json_report(
                sample_results,
                output_path,
                include_summary=False
            )

            assert output_path.exists()

            with open(output_path, 'r', encoding='utf-8') as f:
                report = json.load(f)

            assert 'summary' not in report
            assert 'results' in report

    def test_generate_json_report_counts(self, sample_results):
        """测试汇总计数的正确性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.json"

            self.generator.generate_json_report(sample_results, output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                report = json.load(f)

            summary = report['summary']
            assert summary['total_charts'] == 3
            assert summary['charts_with_issues'] == 2  # CHART002 and CHART003
            assert summary['total_missing_pages'] == 2  # CHART002: [3, 7]
            assert summary['total_blurry_pages'] == 1   # CHART002: [5]
            assert summary['total_tamper_flags'] == 2   # CHART003: [2, 8]

    def test_generate_csv_summary_basic(self, sample_results):
        """测试基本 CSV 汇总生成"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"

            self.generator.generate_csv_summary(sample_results, output_path)

            assert output_path.exists()

            with open(output_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            # 检查表头
            header = lines[0].strip()
            assert 'chart_id' in header
            assert 'status' in header

            # 检查数据行数（3 条数据 + 1 表头 = 4 行）
            assert len(lines) == 4

    def test_generate_csv_summary_status(self, sample_results):
        """测试 CSV 状态列的正确性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"

            self.generator.generate_csv_summary(sample_results, output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                reader = list(csv.DictReader(f))

            # CHART001 - OK
            assert reader[0]['chart_id'] == 'CHART001'
            assert reader[0]['status'] == 'OK'

            # CHART002 - 多项问题
            assert reader[1]['chart_id'] == 'CHART002'
            assert reader[1]['status'] == '多项问题'

            # CHART003 - 翻拍嫌疑
            assert reader[2]['chart_id'] == 'CHART003'
            assert reader[2]['status'] == '翻拍嫌疑'

    def test_format_cli_output(self, sample_results):
        """测试 CLI 输出格式化"""
        output = self.generator.format_cli_output(sample_results)

        assert "病案扫描质检报告" in output
        assert "CHART001" in output
        assert "CHART002" in output
        assert "CHART003" in output
        assert "总计病案数: 3" in output


if __name__ == '__main__':
    pytest.main([__file__, '-v'])