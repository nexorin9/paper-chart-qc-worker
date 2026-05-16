"""
配置校验与默认值逻辑测试
"""

import pytest
from pathlib import Path
from paper_chart_qc_worker.config_validation import (
    ConfigValidator,
    ValidationResult,
    ValidationError,
    validate_config,
    apply_default_values,
    get_config_error_message,
)


class TestValidationResult:
    """测试 ValidationResult 数据类"""

    def test_default_values(self):
        """测试默认值为空列表"""
        result = ValidationResult(is_valid=True)
        assert result.errors == []
        assert result.warnings == []
        assert result.has_errors is False
        assert result.has_warnings is False

    def test_add_error(self):
        """测试添加错误"""
        result = ValidationResult(is_valid=True)
        result.add_error("field1", "错误消息", "建议")
        assert result.has_errors is True
        assert len(result.errors) == 1
        assert result.errors[0].field == "field1"
        assert result.errors[0].message == "错误消息"
        assert result.errors[0].suggestion == "建议"

    def test_add_warning(self):
        """测试添加警告"""
        result = ValidationResult(is_valid=True)
        result.add_warning("警告消息")
        assert result.has_warnings is True
        assert len(result.warnings) == 1


class TestConfigValidator:
    """测试 ConfigValidator 类"""

    def setup_method(self):
        """每个测试方法前创建验证器"""
        self.validator = ConfigValidator()

    def test_validate_blur_threshold_valid(self):
        """测试有效的模糊度阈值配置"""
        config = {
            "laplacian_variance": 100.0,
            "description": "测试"
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"blur": config}
        })
        assert result.is_valid is True

    def test_validate_blur_threshold_missing(self):
        """测试缺少模糊度阈值配置"""
        result = self.validator.validate_threshold_config({})
        assert result.has_warnings is True

    def test_validate_blur_threshold_out_of_range(self):
        """测试模糊度阈值超出范围"""
        config = {
            "laplacian_variance": 600.0  # 超出最大范围 500
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"blur": config}
        })
        assert result.has_errors is True

    def test_validate_blur_threshold_too_low(self):
        """测试模糊度阈值过低"""
        config = {
            "laplacian_variance": 20.0  # 低于 30 警告阈值
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"blur": config}
        })
        assert result.has_warnings is True

    def test_validate_edge_threshold_valid(self):
        """测试有效的边缘检测阈值配置"""
        config = {
            "canny_low": 50,
            "canny_high": 150,
            "edge_density_threshold": 0.1
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"edge": config}
        })
        assert result.is_valid is True

    def test_validate_edge_threshold_low_greater_than_high(self):
        """测试 canny_low >= canny_high 的错误"""
        config = {
            "canny_low": 200,
            "canny_high": 100
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"edge": config}
        })
        assert result.has_errors is True

    def test_validate_brightness_threshold_valid(self):
        """测试有效的亮度异常阈值配置"""
        config = {
            "std_threshold": 50.0,
            "mean_threshold": 30.0
        }
        result = self.validator.validate_threshold_config({
            "thresholds": {"brightness": config}
        })
        assert result.is_valid is True

    def test_validate_expected_pages_valid(self):
        """测试有效的期望页数配置"""
        config = {
            "A001": 10,
            "A002": 15,
            "A003": 8
        }
        result = self.validator.validate_expected_pages_config(config)
        assert result.is_valid is True

    def test_validate_expected_pages_empty(self):
        """测试空期望页数配置"""
        config = {}
        result = self.validator.validate_expected_pages_config(config)
        assert result.has_warnings is True

    def test_validate_expected_pages_invalid_count(self):
        """测试超出范围的页数"""
        config = {
            "A001": 0,  # 小于最小值 1
            "A002": 20000  # 大于最大值 10000
        }
        result = self.validator.validate_expected_pages_config(config)
        assert result.has_errors is True

    def test_validate_expected_pages_too_few_pages(self):
        """测试页数过少的警告"""
        config = {
            "A001": 3  # 少于 5 页
        }
        result = self.validator.validate_expected_pages_config(config)
        assert result.has_warnings is True

    def test_validate_scan_config_valid(self):
        """测试有效的扫描配置"""
        result = self.validator.validate_scan_config(
            scan_dir="/data/scans",
            expected_pages={"A001": 10}
        )
        assert result.is_valid is True

    def test_validate_scan_config_empty_dir(self):
        """测试空扫描目录"""
        result = self.validator.validate_scan_config(scan_dir="")
        assert result.has_errors is True

    def test_validate_scan_config_invalid_chars(self):
        """测试包含非法字符的路径"""
        result = self.validator.validate_scan_config(scan_dir="/data/test<scan")
        assert result.has_warnings is True


class TestValidateConfig:
    """测试 validate_config 函数"""

    def test_validate_threshold_config(self):
        """测试阈值配置验证"""
        config = {
            "thresholds": {
                "blur": {"laplacian_variance": 100.0},
                "edge": {"canny_low": 50, "canny_high": 150, "edge_density_threshold": 0.1},
                "brightness": {"std_threshold": 50.0, "mean_threshold": 30.0}
            },
            "version": "1.0",
            "scanner_profile": "default"
        }
        is_valid, errors = validate_config(config)
        assert is_valid is True
        assert errors == []

    def test_validate_expected_pages_config(self):
        """测试期望页数配置验证"""
        config = {"A001": 10, "A002": 15}
        is_valid, errors = validate_config(config)
        assert is_valid is True
        assert errors == []

    def test_validate_invalid_config(self):
        """测试无效配置"""
        config = {
            "thresholds": {
                "blur": {"laplacian_variance": 999.0}  # 超出范围
            }
        }
        is_valid, errors = validate_config(config)
        assert is_valid is False
        assert len(errors) > 0


class TestApplyDefaultValues:
    """测试 apply_default_values 函数"""

    def test_apply_defaults_to_threshold_config(self):
        """测试为阈值配置应用默认值"""
        config = {
            "thresholds": {
                "blur": {},
                "edge": {},
                "brightness": {}
            }
        }
        result = apply_default_values(config)
        assert result["thresholds"]["blur"]["laplacian_variance"] == 100.0
        assert result["thresholds"]["edge"]["canny_low"] == 50
        assert result["thresholds"]["edge"]["canny_high"] == 150
        assert result["thresholds"]["edge"]["edge_density_threshold"] == 0.1
        assert result["thresholds"]["brightness"]["std_threshold"] == 50.0
        assert result["thresholds"]["brightness"]["mean_threshold"] == 30.0
        assert result["version"] == "1.0"
        assert result["scanner_profile"] == "default"

    def test_apply_defaults_preserves_existing_values(self):
        """测试应用默认值时保留现有值"""
        config = {
            "thresholds": {
                "blur": {"laplacian_variance": 150.0},  # 保留现有值
                "edge": {"canny_low": 80},  # 保留现有值
                "brightness": {}
            }
        }
        result = apply_default_values(config)
        assert result["thresholds"]["blur"]["laplacian_variance"] == 150.0
        assert result["thresholds"]["edge"]["canny_low"] == 80
        assert result["thresholds"]["brightness"]["std_threshold"] == 50.0

    def test_apply_defaults_empty_config(self):
        """测试对空配置应用默认值"""
        config = {}
        result = apply_default_values(config)
        # 空配置不会添加任何默认值，保持原样
        assert result == {}


class TestGetConfigErrorMessage:
    """测试 get_config_error_message 函数"""

    def test_empty_errors(self):
        """测试空错误列表"""
        msg = get_config_error_message([])
        assert msg == ""

    def test_single_error(self):
        """测试单个错误"""
        errors = ["[thresholds.blur.laplacian_variance] 值 999.0 超出有效范围"]
        msg = get_config_error_message(errors)
        assert "配置验证失败" in msg
        assert "[thresholds.blur.laplacian_variance]" in msg

    def test_multiple_errors(self):
        """测试多个错误"""
        errors = [
            "[field1] 错误消息1",
            "[field2] 错误消息2"
        ]
        msg = get_config_error_message(errors)
        assert "错误 1:" in msg
        assert "错误 2:" in msg


if __name__ == "__main__":
    pytest.main([__file__, "-v"])