"""
配置加载器测试
"""

import csv
import json
import os
import tempfile
from pathlib import Path
import pytest

from paper_chart_qc_worker.config_loader import (
    ExpectedPagesLoader,
    load_expected_pages_from_csv,
    load_expected_pages_from_json,
    load_expected_pages_from_yaml,
)


class TestExpectedPagesLoader:
    """测试 ExpectedPagesLoader 类"""

    def test_load_from_csv_basic(self):
        """测试从 CSV 加载基本功能"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            f.write("A001,10\n")
            f.write("A002,15\n")
            f.write("B001,20\n")
            csv_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_csv(csv_path)
            assert result == {"A001": 10, "A002": 15, "B001": 20}
        finally:
            os.unlink(csv_path)

    def test_load_from_csv_alternate_headers(self):
        """测试 CSV 替代列名"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("ChartID,ExpectedCount\n")
            f.write("C001,25\n")
            csv_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_csv(csv_path)
            assert result == {"C001": 25}
        finally:
            os.unlink(csv_path)

    def test_load_from_csv_empty_file(self):
        """测试空 CSV 文件"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            csv_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_csv(csv_path)
            assert result == {}
        finally:
            os.unlink(csv_path)

    def test_load_from_csv_invalid_row(self):
        """测试 CSV 中无效行跳过"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            f.write("A001,10\n")
            f.write("INVALID,,NOT_A_NUMBER\n")
            f.write("B001,20\n")
            csv_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_csv(csv_path)
            assert result == {"A001": 10, "B001": 20}
        finally:
            os.unlink(csv_path)

    def test_load_from_json_simple_format(self):
        """测试从 JSON 加载简单格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump({"A001": 10, "A002": 15, "B001": 20}, f)
            json_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_json(json_path)
            assert result == {"A001": 10, "A002": 15, "B001": 20}
        finally:
            os.unlink(json_path)

    def test_load_from_json_charts_format(self):
        """测试从 JSON 加载 charts 格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump(
                {
                    "charts": [
                        {"chart_id": "C001", "expected_count": 25},
                        {"chart_id": "C002", "expected": 30},
                    ]
                },
                f,
            )
            json_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_json(json_path)
            assert result == {"C001": 25, "C002": 30}
        finally:
            os.unlink(json_path)

    def test_load_from_json_empty(self):
        """测试空 JSON 对象"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump({}, f)
            json_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_json(json_path)
            assert result == {}
        finally:
            os.unlink(json_path)

    def test_load_from_yaml_dict_format(self):
        """测试从 YAML 加载 dict 格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("expected_pages:\n")
            f.write("  D001: 35\n")
            f.write("  D002: 40\n")
            yaml_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_yaml(yaml_path)
            assert result == {"D001": 35, "D002": 40}
        finally:
            os.unlink(yaml_path)

    def test_load_from_yaml_charts_format(self):
        """测试从 YAML 加载 charts 格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("charts:\n")
            f.write("  - chart_id: E001\n")
            f.write("    expected_count: 45\n")
            f.write("  - chart_id: E002\n")
            f.write("    expected_count: 50\n")
            yaml_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load_from_yaml(yaml_path)
            assert result == {"E001": 45, "E002": 50}
        finally:
            os.unlink(yaml_path)

    def test_load_auto_csv(self):
        """测试自动检测 CSV 格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            f.write("F001,55\n")
            txt_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader._load_auto(txt_path)
            assert result == {"F001": 55}
        finally:
            os.unlink(txt_path)

    def test_load_auto_json(self):
        """测试自动检测 JSON 格式"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        ) as f:
            json.dump({"G001": 65}, f)
            txt_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader._load_auto(txt_path)
            assert result == {"G001": 65}
        finally:
            os.unlink(txt_path)

    def test_load_by_extension_csv(self):
        """测试按扩展名加载 CSV"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            f.write("H001,75\n")
            csv_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load(csv_path)
            assert result == {"H001": 75}
        finally:
            os.unlink(csv_path)

    def test_load_by_extension_json(self):
        """测试按扩展名加载 JSON"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump({"I001": 85}, f)
            json_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load(json_path)
            assert result == {"I001": 85}
        finally:
            os.unlink(json_path)

    def test_load_by_extension_yaml(self):
        """测试按扩展名加载 YAML"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("expected_pages:\n")
            f.write("  J001: 95\n")
            yaml_path = f.name

        try:
            loader = ExpectedPagesLoader()
            result = loader.load(yaml_path)
            assert result == {"J001": 95}
        finally:
            os.unlink(yaml_path)

    def test_load_from_env_or_default_empty(self):
        """测试环境变量为空"""
        loader = ExpectedPagesLoader()
        # 确保环境变量不存在
        if "EXPECTED_PAGES_DEFAULT" in os.environ:
            del os.environ["EXPECTED_PAGES_DEFAULT"]

        result = loader.load_from_env_or_default()
        assert result == {}

    def test_load_from_env_or_default_valid(self):
        """测试环境变量有效格式"""
        loader = ExpectedPagesLoader()
        os.environ["EXPECTED_PAGES_DEFAULT"] = "K001:100,K002:200,K003:300"

        try:
            result = loader.load_from_env_or_default()
            assert result == {"K001": 100, "K002": 200, "K003": 300}
        finally:
            del os.environ["EXPECTED_PAGES_DEFAULT"]

    def test_load_from_env_or_default_invalid(self):
        """测试环境变量无效格式"""
        loader = ExpectedPagesLoader()
        os.environ["EXPECTED_PAGES_DEFAULT"] = "INVALID,NOVALID:abc"

        try:
            result = loader.load_from_env_or_default()
            assert result == {}
        finally:
            del os.environ["EXPECTED_PAGES_DEFAULT"]


class TestShortcutFunctions:
    """测试快捷函数"""

    def test_load_expected_pages_from_csv(self):
        """测试 CSV 快捷函数"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            f.write("chart_id,expected_count\n")
            f.write("L001,110\n")
            csv_path = f.name

        try:
            result = load_expected_pages_from_csv(csv_path)
            assert result == {"L001": 110}
        finally:
            os.unlink(csv_path)

    def test_load_expected_pages_from_json(self):
        """测试 JSON 快捷函数"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as f:
            json.dump({"M001": 120}, f)
            json_path = f.name

        try:
            result = load_expected_pages_from_json(json_path)
            assert result == {"M001": 120}
        finally:
            os.unlink(json_path)

    def test_load_expected_pages_from_yaml(self):
        """测试 YAML 快捷函数"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write("expected_pages:\n")
            f.write("  N001: 130\n")
            yaml_path = f.name

        try:
            result = load_expected_pages_from_yaml(yaml_path)
            assert result == {"N001": 130}
        finally:
            os.unlink(yaml_path)