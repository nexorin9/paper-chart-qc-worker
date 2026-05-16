"""
测试阈值配置与校准模块
"""

import pytest
import tempfile
import shutil
from pathlib import Path
import yaml

from paper_chart_qc_worker.threshold_config import (
    BlurThreshold,
    EdgeThreshold,
    BrightnessThreshold,
    ThresholdConfig,
    ThresholdConfigManager,
    create_config_template,
    calibrate_blur_threshold,
    calibrate_edge_threshold,
    calibrate_brightness_threshold,
    run_calibration
)


class TestBlurThreshold:
    def test_default_values(self):
        th = BlurThreshold()
        assert th.laplacian_variance == 100.0
        assert "拉普拉斯" in th.description

    def test_to_dict(self):
        th = BlurThreshold(laplacian_variance=150.0)
        d = th.to_dict()
        assert d["type"] == "blur"
        assert d["laplacian_variance"] == 150.0

    def test_from_dict(self):
        d = {"laplacian_variance": 120.0, "description": "test"}
        th = BlurThreshold.from_dict(d)
        assert th.laplacian_variance == 120.0
        assert th.description == "test"


class TestEdgeThreshold:
    def test_default_values(self):
        th = EdgeThreshold()
        assert th.canny_low == 50
        assert th.canny_high == 150
        assert th.edge_density_threshold == 0.1

    def test_to_dict(self):
        th = EdgeThreshold(canny_low=30, canny_high=100, edge_density_threshold=0.15)
        d = th.to_dict()
        assert d["type"] == "edge"
        assert d["canny_low"] == 30
        assert d["edge_density_threshold"] == 0.15

    def test_from_dict(self):
        d = {"canny_low": 40, "canny_high": 120, "edge_density_threshold": 0.2}
        th = EdgeThreshold.from_dict(d)
        assert th.canny_low == 40
        assert th.canny_high == 120


class TestBrightnessThreshold:
    def test_default_values(self):
        th = BrightnessThreshold()
        assert th.std_threshold == 50.0
        assert th.mean_threshold == 30.0

    def test_to_dict(self):
        th = BrightnessThreshold(std_threshold=60.0, mean_threshold=25.0)
        d = th.to_dict()
        assert d["type"] == "brightness"
        assert d["std_threshold"] == 60.0

    def test_from_dict(self):
        d = {"std_threshold": 70.0, "mean_threshold": 20.0}
        th = BrightnessThreshold.from_dict(d)
        assert th.std_threshold == 70.0


class TestThresholdConfig:
    def test_default_config(self):
        config = ThresholdConfig(
            blur=BlurThreshold(),
            edge=EdgeThreshold(),
            brightness=BrightnessThreshold()
        )
        assert config.version == "1.0"
        assert config.scanner_profile == "default"

    def test_to_dict(self):
        config = ThresholdConfig(
            blur=BlurThreshold(laplacian_variance=120.0),
            edge=EdgeThreshold(),
            brightness=BrightnessThreshold()
        )
        d = config.to_dict()
        assert d["version"] == "1.0"
        assert d["thresholds"]["blur"]["laplacian_variance"] == 120.0

    def test_save_and_load(self, tmp_path):
        config = ThresholdConfig(
            blur=BlurThreshold(laplacian_variance=80.0),
            edge=EdgeThreshold(canny_low=30),
            brightness=BrightnessThreshold(std_threshold=40.0),
            scanner_profile="test_profile"
        )
        config_path = tmp_path / "test.yaml"
        config.save(str(config_path))

        # 验证保存的内容
        with open(config_path, "r", encoding="utf-8") as f:
            saved = yaml.safe_load(f)
        assert saved["scanner_profile"] == "test_profile"
        assert saved["thresholds"]["blur"]["laplacian_variance"] == 80.0

        # 验证加载
        loaded = ThresholdConfig.load(str(config_path))
        assert loaded.blur.laplacian_variance == 80.0
        assert loaded.scanner_profile == "test_profile"

    def test_from_dict(self):
        data = {
            "version": "2.0",
            "scanner_profile": "high_res",
            "thresholds": {
                "blur": {"laplacian_variance": 200.0},
                "edge": {"canny_low": 80, "canny_high": 200, "edge_density_threshold": 0.15},
                "brightness": {"std_threshold": 60.0, "mean_threshold": 40.0}
            }
        }
        config = ThresholdConfig.from_dict(data)
        assert config.version == "2.0"
        assert config.blur.laplacian_variance == 200.0
        assert config.edge.canny_low == 80


class TestThresholdConfigManager:
    def test_get_config_default(self, tmp_path):
        mgr = ThresholdConfigManager(str(tmp_path))
        config = mgr.get_config("default")
        assert config.scanner_profile == "default"
        assert config.blur.laplacian_variance == 100.0

    def test_save_and_retrieve(self, tmp_path):
        mgr = ThresholdConfigManager(str(tmp_path))
        config = ThresholdConfig(
            blur=BlurThreshold(laplacian_variance=150.0),
            edge=EdgeThreshold(),
            brightness=BrightnessThreshold(),
            scanner_profile="custom"
        )
        mgr.save_config(config, "custom")

        # 重新获取
        loaded = mgr.get_config("custom")
        assert loaded.blur.laplacian_variance == 150.0

    def test_list_profiles(self, tmp_path):
        mgr = ThresholdConfigManager(str(tmp_path))
        config1 = ThresholdConfig(blur=BlurThreshold(), edge=EdgeThreshold(), brightness=BrightnessThreshold())
        config2 = ThresholdConfig(blur=BlurThreshold(laplacian_variance=200.0), edge=EdgeThreshold(), brightness=BrightnessThreshold())
        mgr.save_config(config1, "profile_a")
        mgr.save_config(config2, "profile_b")

        profiles = mgr.list_profiles()
        assert "profile_a" in profiles
        assert "profile_b" in profiles

    def test_config_caching(self, tmp_path):
        mgr = ThresholdConfigManager(str(tmp_path))
        config1 = mgr.get_config("cached")
        config2 = mgr.get_config("cached")
        # 同一个 profile 应该返回同一个对象（缓存）
        assert config1 is config2


class TestCreateConfigTemplate:
    def test_create_template(self, tmp_path):
        template_path = tmp_path / "config.yaml.example"
        create_config_template(str(template_path))

        assert template_path.exists()
        with open(template_path, "r", encoding="utf-8") as f:
            content = yaml.safe_load(f)
        assert "thresholds" in content
        assert "blur" in content["thresholds"]


class TestCalibration:
    def test_calibrate_blur_no_images(self, tmp_path):
        result = calibrate_blur_threshold(list(tmp_path.glob("*.png")))
        assert result == 100.0

    def test_calibrate_edge_no_images(self, tmp_path):
        result = calibrate_edge_threshold(list(tmp_path.glob("*.png")))
        assert result["canny_low"] == 50

    def test_calibrate_brightness_no_images(self, tmp_path):
        result = calibrate_brightness_threshold(list(tmp_path.glob("*.png")))
        assert result["std_threshold"] == 50.0

    def test_run_calibration_no_images(self, tmp_path):
        with pytest.raises(ValueError, match="No sample images"):
            run_calibration(str(tmp_path), "calibrated")