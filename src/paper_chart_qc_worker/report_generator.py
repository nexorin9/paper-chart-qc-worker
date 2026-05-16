"""
报告生成模块 - 生成 JSON 和 CSV 格式的质检报告
"""

import csv
import datetime
import json
from pathlib import Path
from typing import Dict, Any


class ReportGenerator:
    """质检报告生成器"""

    def __init__(self, version: str = "0.1.0"):
        self.version = version

    def generate_json_report(
        self,
        results: Dict[str, Any],
        output_path: Path,
        include_summary: bool = True
    ) -> None:
        """
        生成 JSON 格式报告

        Args:
            results: 质检结果字典
            output_path: 输出文件路径
            include_summary: 是否包含汇总信息
        """
        report = {
            'version': self.version,
            'timestamp': datetime.datetime.now().isoformat(),
        }

        if include_summary:
            report['summary'] = {
                'total_charts': results.get('total_charts', 0),
                'total_files': results.get('total_files', 0),
                'charts_with_issues': sum(
                    1 for c in results.get('charts', [])
                    if c.get('total_issues', 0) > 0
                ),
                'total_missing_pages': sum(
                    len(c.get('missing_pages', []))
                    for c in results.get('charts', [])
                ),
                'total_blurry_pages': sum(
                    len(c.get('blurry_pages', []))
                    for c in results.get('charts', [])
                ),
                'total_tamper_flags': sum(
                    len(c.get('tamper_flags', []))
                    for c in results.get('charts', [])
                ),
            }

        report['results'] = results.get('charts', [])

        if results.get('errors'):
            report['errors'] = results['errors']

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    def generate_csv_summary(
        self,
        results: Dict[str, Any],
        output_path: Path
    ) -> None:
        """
        生成 CSV 格式汇总表

        CSV 格式：chart_id, status, expected_pages, actual_files,
                  missing_count, blurry_count, tamper_count, total_issues

        Args:
            results: 质检结果字典
            output_path: 输出文件路径
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                'chart_id',
                'status',
                'expected_pages',
                'actual_files',
                'missing_count',
                'blurry_count',
                'tamper_count',
                'corrupt_count',
                'total_issues'
            ])

            # 写入数据行
            for chart in results.get('charts', []):
                chart_id = chart.get('chart_id', '')
                missing_pages = chart.get('missing_pages', [])
                blurry_pages = chart.get('blurry_pages', [])
                tamper_flags = chart.get('tamper_flags', [])
                corrupt_files = chart.get('corrupt_files', [])
                total_issues = chart.get('total_issues', 0)

                # 判断状态
                if total_issues == 0:
                    status = 'OK'
                elif len(missing_pages) > 0 and len(blurry_pages) == 0 and len(tamper_flags) == 0:
                    status = '缺页'
                elif len(blurry_pages) > 0 and len(missing_pages) == 0 and len(tamper_flags) == 0:
                    status = '模糊'
                elif len(tamper_flags) > 0 and len(missing_pages) == 0 and len(blurry_pages) == 0:
                    status = '翻拍嫌疑'
                else:
                    status = '多项问题'

                writer.writerow([
                    chart_id,
                    status,
                    chart.get('expected_pages', 0),
                    chart.get('actual_files', 0),
                    len(missing_pages),
                    len(blurry_pages),
                    len(tamper_flags),
                    len(corrupt_files),
                    total_issues
                ])

    def format_cli_output(self, results: Dict[str, Any]) -> str:
        """
        格式化 CLI 彩色输出

        Args:
            results: 质检结果字典

        Returns:
            格式化的字符串
        """
        lines = []
        lines.append("=" * 60)
        lines.append("病案扫描质检报告")
        lines.append("=" * 60)

        # 汇总信息 - 支持直接传入或通过 summary key 传入
        if 'summary' in results:
            summary = results['summary']
        else:
            summary = {
                'total_charts': results.get('total_charts', 0),
                'total_files': results.get('total_files', 0),
                'charts_with_issues': sum(
                    1 for c in results.get('charts', [])
                    if c.get('total_issues', 0) > 0
                )
            }
        lines.append(f"\n总计病案数: {summary.get('total_charts', 0)}")
        lines.append(f"总计文件数: {summary.get('total_files', 0)}")
        lines.append(f"有问题病案: {summary.get('charts_with_issues', 0)}")
        lines.append("")

        # 表头
        lines.append(f"{'病案号':<12} {'状态':<10} {'期望页':<6} {'实页':<6} {'缺页':<6} {'模糊':<6} {'翻拍':<6}")
        lines.append("-" * 60)

        # 每条病案
        for chart in results.get('charts', []):
            chart_id = chart.get('chart_id', '')
            expected = chart.get('expected_pages', 0)
            actual = chart.get('actual_files', 0)
            missing = len(chart.get('missing_pages', []))
            blurry = len(chart.get('blurry_pages', []))
            tamper = len(chart.get('tamper_flags', []))
            total_issues = chart.get('total_issues', 0)

            # 状态判断
            if total_issues == 0:
                status = "OK"
            elif missing > 0:
                status = "缺页"
            elif blurry > 0:
                status = "模糊"
            elif tamper > 0:
                status = "翻拍"
            else:
                status = "问题"

            lines.append(
                f"{chart_id:<12} {status:<10} {expected:<6} {actual:<6} "
                f"{missing:<6} {blurry:<6} {tamper:<6}"
            )

        lines.append("=" * 60)
        return "\n".join(lines)