"""
测试 CSV 汇总表生成器
"""

import csv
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


class TestCSVReportGenerator:
    """CSV 汇总表生成器测试类"""

    def setup_method(self):
        """每个测试方法前的设置"""
        self.generator = ReportGenerator(version="0.1.0")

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
            expected_headers = ['chart_id', 'status', 'expected_pages', 'actual_files',
                               'missing_count', 'blurry_count', 'tamper_count',
                               'corrupt_count', 'total_issues']
            for h in expected_headers:
                assert h in header, f"Header missing: {h}"

            # 检查数据行数（3 条数据 + 1 表头 = 4 行）
            assert len(lines) == 4

    def test_generate_csv_summary_content(self, sample_results):
        """测试 CSV 数据内容正确性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"

            self.generator.generate_csv_summary(sample_results, output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                reader = list(csv.DictReader(f))

            # CHART001 - OK
            assert reader[0]['chart_id'] == 'CHART001'
            assert reader[0]['status'] == 'OK'
            assert reader[0]['missing_count'] == '0'
            assert reader[0]['blurry_count'] == '0'
            assert reader[0]['tamper_count'] == '0'

            # CHART002 - 多项问题（缺页+模糊）
            assert reader[1]['chart_id'] == 'CHART002'
            assert reader[1]['missing_count'] == '2'
            assert reader[1]['blurry_count'] == '1'

            # CHART003 - 翻拍嫌疑
            assert reader[2]['chart_id'] == 'CHART003'
            assert reader[2]['status'] == '翻拍嫌疑'
            assert reader[2]['tamper_count'] == '2'

    def test_generate_csv_empty_results(self):
        """测试空结果的 CSV 生成"""
        empty_results = {
            'total_charts': 0,
            'total_files': 0,
            'charts': [],
            'errors': []
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"

            self.generator.generate_csv_summary(empty_results, output_path)

            assert output_path.exists()

            with open(output_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            # 只有表头，无数据行
            assert len(lines) == 1

    def test_csv_importable(self, sample_results):
        """验证 CSV 文件可被其他系统导入"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summary.csv"

            self.generator.generate_csv_summary(sample_results, output_path)

            # 尝试用 csv.DictReader 读取
            with open(output_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            assert len(rows) == 3
            # 验证每行都有必需字段
            for row in rows:
                assert 'chart_id' in row
                assert 'status' in row
                assert 'total_issues' in row


if __name__ == '__main__':
    pytest.main([__file__, '-v'])