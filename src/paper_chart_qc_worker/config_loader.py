"""
配置加载模块 - 支持 JSON/YAML/CSV 格式的期望页数配置
"""

import csv
import json
import os
from pathlib import Path
from typing import Dict
import yaml


class ExpectedPagesLoader:
    """期望页数配置加载器"""

    def __init__(self, default_env_var: str = "EXPECTED_PAGES_DEFAULT"):
        self.default_env_var = default_env_var
        self._cache: Dict[str, Dict[str, int]] = {}

    def load(self, config_path: str) -> Dict[str, int]:
        """
        加载期望页数配置，根据文件扩展名自动选择格式

        Args:
            config_path: 配置文件路径

        Returns:
            Dict[str, int]: 病案号 -> 期望页数
        """
        path = Path(config_path)
        suffix = path.suffix.lower()

        if suffix in [".csv"]:
            return self.load_from_csv(str(path))
        elif suffix in [".json"]:
            return self.load_from_json(str(path))
        elif suffix in [".yaml", ".yml"]:
            return self.load_from_yaml(str(path))
        else:
            # 尝试自动检测
            return self._load_auto(str(path))

    def _load_auto(self, path: str) -> Dict[str, int]:
        """根据内容自动检测格式"""
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()

        if content.startswith("{"):
            return self.load_from_json(path)
        elif content.startswith("chart_id") or "," in content.split("\n")[0]:
            return self.load_from_csv(path)
        else:
            return self.load_from_yaml(path)

    def load_from_csv(self, csv_path: str) -> Dict[str, int]:
        """
        从 CSV 文件加载期望页数

        CSV 格式：chart_id,expected_count
        示例：
            chart_id,expected_count
            A001,10
            A002,15

        Args:
            csv_path: CSV 文件路径

        Returns:
            Dict[str, int]: 病案号 -> 期望页数
        """
        result = {}
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                chart_id = row.get("chart_id", row.get("ChartID", row.get("CHART_ID", ""))).strip()
                count_str = row.get("expected_count", row.get("ExpectedCount", row.get("EXPECTED_COUNT", ""))).strip()

                if not chart_id:
                    continue

                try:
                    result[chart_id] = int(count_str)
                except ValueError:
                    # 跳过无效行
                    continue

        return result

    def load_from_json(self, json_path: str) -> Dict[str, int]:
        """
        从 JSON 文件加载期望页数

        JSON 格式：
        {
            "A001": 10,
            "A002": 15
        }
        或
        {
            "charts": [
                {"chart_id": "A001", "expected_count": 10}
            ]
        }

        Args:
            json_path: JSON 文件路径

        Returns:
            Dict[str, int]: 病案号 -> 期望页数
        """
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        result = {}

        # 简单格式：{"A001": 10, "A002": 15}
        if isinstance(data, dict):
            if all(isinstance(v, int) for v in data.values()):
                return data
            # 复杂格式：{"charts": [{"chart_id": "A001", "expected_count": 10}]}
            if "charts" in data:
                for item in data["charts"]:
                    chart_id = item.get("chart_id", "")
                    count = item.get("expected_count", item.get("expected", 0))
                    if chart_id:
                        result[chart_id] = int(count)

        return result

    def load_from_yaml(self, yaml_path: str) -> Dict[str, int]:
        """
        从 YAML 文件加载期望页数

        YAML 格式：
        expected_pages:
            A001: 10
            A002: 15

        或

        charts:
            - chart_id: A001
              expected_count: 10

        Args:
            yaml_path: YAML 文件路径

        Returns:
            Dict[str, int]: 病案号 -> 期望页数
        """
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        result = {}

        if isinstance(data, dict):
            # 格式1：expected_pages: {A001: 10, A002: 15}
            if "expected_pages" in data:
                ep = data["expected_pages"]
                if isinstance(ep, dict):
                    for chart_id, count in ep.items():
                        result[str(chart_id)] = int(count)

            # 格式2：charts: [{chart_id: A001, expected_count: 10}]
            elif "charts" in data:
                for item in data["charts"]:
                    chart_id = item.get("chart_id", "")
                    count = item.get("expected_count", item.get("expected", 0))
                    if chart_id:
                        result[str(chart_id)] = int(count)

            # 格式3：扁平格式直接是 dict
            elif all(isinstance(v, int) for v in data.values()):
                for chart_id, count in data.items():
                    result[str(chart_id)] = int(count)

        return result

    def load_from_env_or_default(self) -> Dict[str, int]:
        """
        从环境变量加载默认配置

        环境变量格式（逗号分隔）：CHART_ID:COUNT,CHART_ID:COUNT

        Returns:
            Dict[str, int]: 病案号 -> 期望页数（无有效配置时返回空字典）
        """
        env_value = os.environ.get(self.default_env_var)
        if not env_value:
            return {}

        result = {}
        pairs = env_value.split(",")
        for pair in pairs:
            if ":" not in pair:
                continue
            chart_id, count_str = pair.split(":", 1)
            chart_id = chart_id.strip()
            try:
                result[chart_id] = int(count_str.strip())
            except ValueError:
                continue

        return result if result else {}


def load_expected_pages_from_csv(csv_path: str) -> Dict[str, int]:
    """快捷函数：从 CSV 加载期望页数"""
    loader = ExpectedPagesLoader()
    return loader.load_from_csv(csv_path)


def load_expected_pages_from_json(json_path: str) -> Dict[str, int]:
    """快捷函数：从 JSON 加载期望页数"""
    loader = ExpectedPagesLoader()
    return loader.load_from_json(json_path)


def load_expected_pages_from_yaml(yaml_path: str) -> Dict[str, int]:
    """快捷函数：从 YAML 加载期望页数"""
    loader = ExpectedPagesLoader()
    return loader.load_from_yaml(yaml_path)