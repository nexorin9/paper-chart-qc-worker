"""
测试 CLI 彩色输出格式化
"""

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


class TestCLIOutput:
    """CLI 彩色输出测试类"""

    def setup_method(self):
        """每个测试方法前的设置"""
        self.generator = ReportGenerator(version="0.1.0")

    def test_format_cli_output_contains_header(self, sample_results):
        """测试输出包含报告头"""
        output = self.generator.format_cli_output(sample_results)

        assert "病案扫描质检报告" in output
        assert "=" in output

    def test_format_cli_output_contains_summary(self, sample_results):
        """测试输出包含汇总信息"""
        output = self.generator.format_cli_output(sample_results)

        assert "总计病案数: 3" in output
        assert "总计文件数: 30" in output
        assert "有问题病案: 2" in output

    def test_format_cli_output_contains_all_charts(self, sample_results):
        """测试输出包含所有病案"""
        output = self.generator.format_cli_output(sample_results)

        assert "CHART001" in output
        assert "CHART002" in output
        assert "CHART003" in output

    def test_format_cli_output_table_format(self, sample_results):
        """测试输出表格格式"""
        output = self.generator.format_cli_output(sample_results)

        lines = output.split('\n')
        # 检查是否有分隔符行
        assert any('-' in line for line in lines)

    def test_format_cli_output_status_display(self, sample_results):
        """测试状态显示"""
        output = self.generator.format_cli_output(sample_results)

        # CHART001 是 OK 状态
        assert "OK" in output
        # CHART002 有缺页和模糊
        assert "缺页" in output
        # CHART003 有翻拍嫌疑
        assert "翻拍" in output

    def test_format_cli_output_empty_results(self):
        """测试空结果的输出"""
        empty_results = {
            'total_charts': 0,
            'total_files': 0,
            'charts': [],
            'errors': []
        }

        output = self.generator.format_cli_output(empty_results)

        assert "病案扫描质检报告" in output
        assert "总计病案数: 0" in output

    def test_format_cli_output_all_ok(self):
        """测试全部正常的输出"""
        all_ok_results = {
            'total_charts': 2,
            'total_files': 20,
            'charts': [
                {
                    'chart_id': 'A001',
                    'expected_pages': 10,
                    'actual_files': 10,
                    'missing_pages': [],
                    'blurry_pages': [],
                    'tamper_flags': [],
                    'corrupt_files': [],
                    'total_issues': 0
                },
                {
                    'chart_id': 'A002',
                    'expected_pages': 10,
                    'actual_files': 10,
                    'missing_pages': [],
                    'blurry_pages': [],
                    'tamper_flags': [],
                    'corrupt_files': [],
                    'total_issues': 0
                }
            ],
            'errors': []
        }

        output = self.generator.format_cli_output(all_ok_results)

        assert "有问题病案: 0" in output
        # 所有状态应该是 OK
        assert output.count("OK") >= 2


if __name__ == '__main__':
    pytest.main([__file__, '-v'])