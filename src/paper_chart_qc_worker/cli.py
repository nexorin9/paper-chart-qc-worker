"""CLI module for Paper Chart QC Worker."""

import argparse
import json
import sys
import logging
from pathlib import Path

from .data_scanner import scan_and_group
from .blur_detector import BlurDetector
from .tamper_detector import TamperDetector
from .integrity_checker import verify_image_integrity

logger = logging.getLogger(__name__)


class QCWorkerCLI:
    """CLI for paper chart quality control worker."""

    def __init__(self):
        self.args = None
        self.blur_detector = BlurDetector()
        self.tamper_detector = TamperDetector()

    def parse_args(self, argv=None):
        """Parse command line arguments."""
        parser = argparse.ArgumentParser(
            prog='paper-chart-qc-worker',
            description='Paper Chart QC Worker - 病案扫描质检工具\n\n'
                        '自动检测病案扫描文件中的缺页、模糊页、翻拍留痕等问题，\n'
                        '输出详细的质检报告，帮助病案室工作人员快速定位问题。',
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog='''
使用示例:
  # 基本用法（JSON 报告）
  paper-chart-qc-worker --scan-dir ./scans --expected-csv expected.csv --output report.json

  # CLI 彩色输出（默认）
  paper-chart-qc-worker --scan-dir ./scans --expected-csv expected.csv

  # 自定义模糊度阈值
  paper-chart-qc-worker --scan-dir ./scans --expected-csv expected.csv --blur-threshold 80

  # 多进程并行加速
  paper-chart-qc-worker --scan-dir ./scans --expected-csv expected.csv --workers 4

  # 详细输出模式
  paper-chart-qc-worker --scan-dir ./scans --expected-csv expected.csv --verbose

退出码:
  0 - 质检完成，未发现问题
  1 - 质检完成，发现问题（缺页/模糊/翻拍）
  2 - 参数错误或文件不存在
  3 - 目录不存在或无法访问
  4 - 文件读取错误

更多信息请访问: https://github.com/your-repo/paper-chart-qc-worker
            '''
        )

        parser.add_argument(
            '--scan-dir',
            required=True,
            metavar='目录路径',
            help='扫描目录路径（包含病案图像文件，支持递归子目录）'
        )

        parser.add_argument(
            '--expected-csv',
            required=True,
            metavar='CSV文件路径',
            help='期望页数 CSV 文件路径（格式：chart_id,expected_count）'
        )

        parser.add_argument(
            '--output',
            default='data/results.json',
            metavar='输出路径',
            help='输出报告路径（默认：data/results.json）'
        )

        parser.add_argument(
            '--blur-threshold',
            type=float,
            default=100.0,
            metavar='阈值',
            help='模糊度阈值，低于此值判定为模糊（默认：100.0，建议范围：50-150）'
        )

        parser.add_argument(
            '--tamper-threshold',
            type=float,
            default=0.25,
            metavar='阈值',
            help='翻拍检测阈值，高于此值判定为翻拍（默认：0.25，建议范围：0.15-0.40）'
        )

        parser.add_argument(
            '--workers',
            type=int,
            default=1,
            metavar='进程数',
            help='并行处理的工作进程数（默认：1，设为 0 则使用所有 CPU 核心）'
        )

        parser.add_argument(
            '--verbose',
            action='store_true',
            help='显示详细进度信息，包括每个文件的检测结果'
        )

        parser.add_argument(
            '--version',
            action='version',
            version='%(prog)s 1.0.0'
        )

        self.args = parser.parse_args(argv)
        return self.args

    def load_expected_pages(self, csv_path: Path) -> dict:
        """Load expected page counts from CSV file."""
        expected = {}
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV 文件不存在: {csv_path}")

        with open(csv_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                parts = line.split(',')
                if len(parts) >= 2:
                    chart_id = parts[0].strip()
                    try:
                        count = int(parts[1].strip())
                        expected[chart_id] = count
                    except ValueError:
                        logger.warning(f"无法解析行: {line}")

        return expected

    def run_quality_check(self, scan_dir: Path, expected_pages: dict) -> dict:
        """Run quality check on scanned charts."""
        from tqdm import tqdm

        # Scan directory
        scan_result = scan_and_group(str(scan_dir))

        results = {
            'total_charts': scan_result.total_charts,
            'total_files': scan_result.total_files,
            'charts': [],
            'errors': scan_result.errors
        }

        # Process each chart with progress bar
        chart_ids = sorted(scan_result.charts.keys())
        for chart_id in tqdm(chart_ids, desc="质检进度", disable=not self.args.verbose):
            chart_files = scan_result.charts[chart_id]
            chart_result = self._check_single_chart(chart_id, chart_files, expected_pages)
            results['charts'].append(chart_result)

        return results

    def _check_single_chart(self, chart_id: str, chart_files, expected_pages: dict) -> dict:
        """Check quality for a single chart."""
        sorted_files = sorted(chart_files.files, key=lambda f: (f.page_number or 0, str(f.path)))

        blurry_pages = []
        tamper_flags = []
        corrupt_files = []
        issues = []

        # Check each file
        for file_meta in sorted_files:
            path = file_meta.path

            # Check integrity
            if not verify_image_integrity(path):
                corrupt_files.append(str(path))
                issues.append({
                    'path': str(path),
                    'issue_type': 'corrupt',
                    'severity': 'high',
                    'message': '文件损坏或无法读取'
                })
                continue

            # Check blur
            variance, is_blurry = self.blur_detector.compute_laplacian_variance(path)
            if is_blurry:
                page_num = file_meta.page_number
                blurry_pages.append(page_num or 0)
                issues.append({
                    'path': str(path),
                    'issue_type': 'blur',
                    'severity': 'medium',
                    'value': variance,
                    'message': f'模糊度方差={variance:.2f}'
                })

            # Check tampering
            score, is_tampered = self.tamper_detector.detect_tampering(path)
            if is_tampered:
                page_num = file_meta.page_number
                tamper_flags.append(page_num or 0)
                issues.append({
                    'path': str(path),
                    'issue_type': 'tamper',
                    'severity': 'high',
                    'value': score,
                    'message': f'翻拍分数={score:.3f}'
                })

        # Check missing pages
        expected_count = expected_pages.get(chart_id, len(sorted_files))
        actual_count = len(sorted_files)
        missing_pages = []

        if chart_files.files:
            page_numbers = [f.page_number for f in sorted_files if f.page_number is not None]
            if page_numbers:
                # Has page numbers, check for gaps
                expected_pages_set = set(range(1, expected_count + 1))
                actual_pages_set = set(page_numbers)
                missing = expected_pages_set - actual_pages_set
                missing_pages = sorted(missing)

        result = {
            'chart_id': chart_id,
            'expected_pages': expected_count,
            'actual_files': actual_count,
            'missing_pages': missing_pages,
            'blurry_pages': blurry_pages,
            'tamper_flags': tamper_flags,
            'corrupt_files': corrupt_files,
            'total_issues': len(issues)
        }

        return result

    def generate_json_report(self, results: dict, output_path: Path):
        """Generate JSON report."""
        import datetime

        report = {
            'version': '1.0.0',
            'timestamp': datetime.datetime.now().isoformat(),
            'summary': {
                'total_charts': results['total_charts'],
                'total_files': results['total_files'],
                'charts_with_issues': sum(1 for c in results['charts'] if c['total_issues'] > 0)
            },
            'results': results['charts'],
            'errors': results.get('errors', [])
        }

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    def main(self, argv=None) -> int:
        """Main entry point."""
        try:
            args = self.parse_args(argv)

            # Setup logging
            log_level = logging.DEBUG if args.verbose else logging.WARNING
            logging.basicConfig(level=log_level, format='%(levelname)s: %(message)s')

            # Validate paths
            scan_dir = Path(args.scan_dir)
            if not scan_dir.exists():
                print(f"错误: 扫描目录不存在: {scan_dir}", file=sys.stderr)
                return 2

            csv_path = Path(args.expected_csv)
            if not csv_path.exists():
                print(f"错误: CSV 文件不存在: {csv_path}", file=sys.stderr)
                return 2

            output_path = Path(args.output)

            # Configure detectors with thresholds
            self.blur_detector = BlurDetector(threshold=args.blur_threshold)
            self.tamper_detector = TamperDetector(min_tamper_score=args.tamper_threshold)

            # Load expected pages
            expected_pages = self.load_expected_pages(csv_path)

            # Run quality check
            results = self.run_quality_check(scan_dir, expected_pages)

            # Generate report
            self.generate_json_report(results, output_path)

            # Print summary
            charts_with_issues = sum(1 for c in results['charts'] if c['total_issues'] > 0)
            print("\n质检完成:")
            print(f"  总病案数: {results['total_charts']}")
            print(f"  有问题病案: {charts_with_issues}")
            print(f"  报告已生成: {output_path}")

            # Return code based on issues found
            if charts_with_issues > 0:
                return 1
            return 0

        except Exception as e:
            print(f"错误: {e}", file=sys.stderr)
            if args.verbose if args else False:
                import traceback
                traceback.print_exc()
            return 2


def main():
    """Entry point for console script."""
    cli = QCWorkerCLI()
    sys.exit(cli.main())


if __name__ == '__main__':
    main()