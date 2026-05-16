"""
配置校验与默认值逻辑模块
确保配置值合理，异常时给出明确错误提示
"""

from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass


@dataclass
class ValidationError:
    """配置验证错误"""
    field: str
    message: str
    suggestion: str = ""


@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool
    errors: List[ValidationError] = None
    warnings: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0

    def add_error(self, field: str, message: str, suggestion: str = "") -> None:
        self.errors.append(ValidationError(field=field, message=message, suggestion=suggestion))
        self.is_valid = False

    def add_warning(self, warning: str) -> None:
        self.warnings.append(warning)


class ConfigValidator:
    """配置验证器"""

    # 阈值范围定义
    BLUR_VARIANCE_MIN = 1.0
    BLUR_VARIANCE_MAX = 500.0
    BLUR_VARIANCE_DEFAULT = 100.0

    EDGE_CANNY_LOW_MIN = 1
    EDGE_CANNY_LOW_MAX = 255
    EDGE_CANNY_HIGH_MIN = 1
    EDGE_CANNY_HIGH_MAX = 255
    EDGE_DENSITY_MIN = 0.001
    EDGE_DENSITY_MAX = 1.0

    BRIGHTNESS_STD_MIN = 1.0
    BRIGHTNESS_STD_MAX = 200.0
    BRIGHTNESS_MEAN_MIN = 1.0
    BRIGHTNESS_MEAN_MAX = 200.0

    # 页数范围定义
    MIN_PAGE_COUNT = 1
    MAX_PAGE_COUNT = 10000

    def __init__(self):
        self.errors: List[ValidationError] = []
        self.warnings: List[str] = []

    def validate_threshold_config(self, config: Dict[str, Any]) -> ValidationResult:
        """
        验证阈值配置

        Args:
            config: 阈值配置字典

        Returns:
            ValidationResult: 验证结果
        """
        result = ValidationResult(is_valid=True)

        if not isinstance(config, dict):
            result.add_error("config", "配置必须是字典类型", "检查配置格式是否正确")
            return result

        # 提取各阈值配置
        thresholds = config.get("thresholds", {})

        # 验证模糊度阈值
        blur_config = thresholds.get("blur", {})
        self._validate_blur_threshold(blur_config, result)

        # 验证边缘检测阈值
        edge_config = thresholds.get("edge", {})
        self._validate_edge_threshold(edge_config, result)

        # 验证亮度异常阈值
        brightness_config = thresholds.get("brightness", {})
        self._validate_brightness_threshold(brightness_config, result)

        # 验证 scanner_profile
        scanner_profile = config.get("scanner_profile", "default")
        if not isinstance(scanner_profile, str):
            result.add_error("scanner_profile", f"scanner_profile 必须是字符串类型，实际为 {type(scanner_profile).__name__}", "使用字符串作为 profile 名称")
        elif len(scanner_profile) == 0:
            result.add_warning("scanner_profile 为空字符串，使用 'default' 作为默认值")

        # 验证 version
        version = config.get("version", "1.0")
        if not isinstance(version, str):
            result.add_warning(f"version 应为字符串类型，实际为 {type(version).__name__}")

        return result

    def _validate_blur_threshold(self, blur_config: Dict[str, Any], result: ValidationResult) -> None:
        """验证模糊度阈值"""
        if not blur_config:
            result.add_warning("缺少 blur 阈值配置，使用默认值")
            return

        if not isinstance(blur_config, dict):
            result.add_error("thresholds.blur", f"blur 配置必须是字典类型，实际为 {type(blur_config).__name__}", "检查 blur 配置格式")
            return

        # 验证 laplacian_variance
        variance = blur_config.get("laplacian_variance")
        if variance is None:
            result.add_warning("缺少 laplacian_variance，使用默认值 100.0")
        elif not isinstance(variance, (int, float)):
            result.add_error("thresholds.blur.laplacian_variance", f"必须是数字类型，实际为 {type(variance).__name__}", "使用整数或浮点数")
        elif variance < self.BLUR_VARIANCE_MIN or variance > self.BLUR_VARIANCE_MAX:
            result.add_error(
                "thresholds.blur.laplacian_variance",
                f"值 {variance} 超出有效范围 [{self.BLUR_VARIANCE_MIN}, {self.BLUR_VARIANCE_MAX}]",
                f"建议值：{self.BLUR_VARIANCE_DEFAULT}（正常图片的典型拉普拉斯方差）"
            )
        elif variance < 30:
            result.add_warning(f"laplacian_variance={variance} 较低，可能导致过多图片被判定为模糊")
        elif variance > 300:
            result.add_warning(f"laplacian_variance={variance} 较高，可能导致模糊图片漏检")

    def _validate_edge_threshold(self, edge_config: Dict[str, Any], result: ValidationResult) -> None:
        """验证边缘检测阈值"""
        if not edge_config:
            result.add_warning("缺少 edge 阈值配置，使用默认值")
            return

        if not isinstance(edge_config, dict):
            result.add_error("thresholds.edge", f"edge 配置必须是字典类型，实际为 {type(edge_config).__name__}", "检查 edge 配置格式")
            return

        # 验证 canny_low
        canny_low = edge_config.get("canny_low")
        if canny_low is None:
            result.add_warning("缺少 canny_low，使用默认值 50")
        elif not isinstance(canny_low, int):
            result.add_error("thresholds.edge.canny_low", f"必须是整数类型，实际为 {type(canny_low).__name__}", "使用整数作为阈值")
        elif canny_low < self.EDGE_CANNY_LOW_MIN or canny_low > self.EDGE_CANNY_LOW_MAX:
            result.add_error(
                "thresholds.edge.canny_low",
                f"值 {canny_low} 超出有效范围 [{self.EDGE_CANNY_LOW_MIN}, {self.EDGE_CANNY_LOW_MAX}]",
                "调整 canny_low 到有效范围内"
            )

        # 验证 canny_high
        canny_high = edge_config.get("canny_high")
        if canny_high is None:
            result.add_warning("缺少 canny_high，使用默认值 150")
        elif not isinstance(canny_high, int):
            result.add_error("thresholds.edge.canny_high", f"必须是整数类型，实际为 {type(canny_high).__name__}", "使用整数作为阈值")
        elif canny_high < self.EDGE_CANNY_HIGH_MIN or canny_high > self.EDGE_CANNY_HIGH_MAX:
            result.add_error(
                "thresholds.edge.canny_high",
                f"值 {canny_high} 超出有效范围 [{self.EDGE_CANNY_HIGH_MIN}, {self.EDGE_CANNY_HIGH_MAX}]",
                "调整 canny_high 到有效范围内"
            )

        # 验证 canny_low <= canny_high
        if canny_low is not None and canny_high is not None:
            if isinstance(canny_low, int) and isinstance(canny_high, int):
                if canny_low >= canny_high:
                    result.add_error(
                        "thresholds.edge",
                        f"canny_low ({canny_low}) 必须小于 canny_high ({canny_high})",
                        "降低 canny_low 或提高 canny_high"
                    )

        # 验证 edge_density_threshold
        density = edge_config.get("edge_density_threshold")
        if density is None:
            result.add_warning("缺少 edge_density_threshold，使用默认值 0.1")
        elif not isinstance(density, (int, float)):
            result.add_error("thresholds.edge.edge_density_threshold", f"必须是数字类型，实际为 {type(density).__name__}", "使用整数或浮点数")
        elif density < self.EDGE_DENSITY_MIN or density > self.EDGE_DENSITY_MAX:
            result.add_error(
                "thresholds.edge.edge_density_threshold",
                f"值 {density} 超出有效范围 [{self.EDGE_DENSITY_MIN}, {self.EDGE_DENSITY_MAX}]",
                "调整边缘密度阈值到有效范围内"
            )

    def _validate_brightness_threshold(self, brightness_config: Dict[str, Any], result: ValidationResult) -> None:
        """验证亮度异常阈值"""
        if not brightness_config:
            result.add_warning("缺少 brightness 阈值配置，使用默认值")
            return

        if not isinstance(brightness_config, dict):
            result.add_error("thresholds.brightness", f"brightness 配置必须是字典类型，实际为 {type(brightness_config).__name__}", "检查 brightness 配置格式")
            return

        # 验证 std_threshold
        std_threshold = brightness_config.get("std_threshold")
        if std_threshold is None:
            result.add_warning("缺少 std_threshold，使用默认值 50.0")
        elif not isinstance(std_threshold, (int, float)):
            result.add_error("thresholds.brightness.std_threshold", f"必须是数字类型，实际为 {type(std_threshold).__name__}", "使用整数或浮点数")
        elif std_threshold < self.BRIGHTNESS_STD_MIN or std_threshold > self.BRIGHTNESS_STD_MAX:
            result.add_error(
                "thresholds.brightness.std_threshold",
                f"值 {std_threshold} 超出有效范围 [{self.BRIGHTNESS_STD_MIN}, {self.BRIGHTNESS_STD_MAX}]",
                "调整标准差阈值到有效范围内"
            )

        # 验证 mean_threshold
        mean_threshold = brightness_config.get("mean_threshold")
        if mean_threshold is None:
            result.add_warning("缺少 mean_threshold，使用默认值 30.0")
        elif not isinstance(mean_threshold, (int, float)):
            result.add_error("thresholds.brightness.mean_threshold", f"必须是数字类型，实际为 {type(mean_threshold).__name__}", "使用整数或浮点数")
        elif mean_threshold < self.BRIGHTNESS_MEAN_MIN or mean_threshold > self.BRIGHTNESS_MEAN_MAX:
            result.add_error(
                "thresholds.brightness.mean_threshold",
                f"值 {mean_threshold} 超出有效范围 [{self.BRIGHTNESS_MEAN_MIN}, {self.BRIGHTNESS_MEAN_MAX}]",
                "调整均值阈值到有效范围内"
            )

    def validate_expected_pages_config(self, config: Dict[str, int]) -> ValidationResult:
        """
        验证期望页数配置

        Args:
            config: 病案号 -> 期望页数字典

        Returns:
            ValidationResult: 验证结果
        """
        result = ValidationResult(is_valid=True)

        if not isinstance(config, dict):
            result.add_error("config", "配置必须是字典类型", "检查配置格式是否正确")
            return result

        if len(config) == 0:
            result.add_warning("期望页数配置为空，将无法检测缺页情况")

        for chart_id, page_count in config.items():
            # 验证病案号类型
            if not isinstance(chart_id, str):
                result.add_error(
                    f"config[{chart_id}]",
                    f"病案号必须是字符串类型，实际为 {type(chart_id).__name__}",
                    "使用字符串作为病案号"
                )

            # 验证页数类型
            if not isinstance(page_count, int):
                result.add_error(
                    f"config[{chart_id}]",
                    f"页数必须是整数类型，实际为 {type(page_count).__name__}",
                    f"将 {page_count} 转换为整数"
                )
                continue

            # 验证页数范围
            if page_count < self.MIN_PAGE_COUNT or page_count > self.MAX_PAGE_COUNT:
                result.add_error(
                    f"config[{chart_id}]",
                    f"页数 {page_count} 超出有效范围 [{self.MIN_PAGE_COUNT}, {self.MAX_PAGE_COUNT}]",
                    "将页数调整为有效范围内的值"
                )

            # 警告：页数过少
            if page_count < 5:
                result.add_warning(f"病案 {chart_id} 的期望页数 ({page_count}) 较少，可能需要检查配置是否正确")

            # 警告：页数过多
            if page_count > 500:
                result.add_warning(f"病案 {chart_id} 的期望页数 ({page_count}) 较多，确认扫描配置无误")

        return result

    def validate_scan_config(self, scan_dir: str, expected_pages: Optional[Dict[str, int]] = None) -> ValidationResult:
        """
        验证扫描配置

        Args:
            scan_dir: 扫描目录路径
            expected_pages: 期望页数配置

        Returns:
            ValidationResult: 验证结果
        """
        result = ValidationResult(is_valid=True)

        if not scan_dir:
            result.add_error("scan_dir", "扫描目录不能为空", "提供有效的目录路径")
        elif not isinstance(scan_dir, str):
            result.add_error("scan_dir", f"必须是字符串类型，实际为 {type(scan_dir).__name__}", "使用字符串作为目录路径")
        elif not self._is_valid_path(scan_dir):
            result.add_warning(f"扫描目录路径格式异常：{scan_dir}，请确认路径正确")

        if expected_pages is not None:
            page_result = self.validate_expected_pages_config(expected_pages)
            if not page_result.is_valid:
                result.errors.extend(page_result.errors)
                result.is_valid = False
            result.warnings.extend(page_result.warnings)

        return result

    def _is_valid_path(self, path: str) -> bool:
        """检查路径格式是否有效"""
        try:
            # 检查路径中是否有非法字符
            if any(c in path for c in ['<', '>', '|', '\0']):
                return False
            return True
        except Exception:
            return False


def validate_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    验证配置是否合法

    Args:
        config: 配置字典（阈值配置或期望页数配置）

    Returns:
        Tuple[bool, List[str]]: (是否有效, 错误消息列表)
    """
    validator = ConfigValidator()

    # 判断配置类型
    if "thresholds" in config or "blur" in config or "edge" in config or "brightness" in config:
        result = validator.validate_threshold_config(config)
    elif all(isinstance(v, int) for v in config.values()) if config else False:
        # 期望页数配置
        result = validator.validate_expected_pages_config(config)
    else:
        # 尝试阈值配置验证
        result = validator.validate_threshold_config(config)

    errors = [f"[{e.field}] {e.message}" for e in result.errors]
    if result.errors and result.errors[0].suggestion:
        errors.append(f"建议: {result.errors[0].suggestion}")

    return result.is_valid, errors


def apply_default_values(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    为配置应用默认值

    Args:
        config: 原始配置字典

    Returns:
        Dict[str, Any]: 应用默认值后的配置
    """
    if "thresholds" in config:
        # 阈值配置默认值
        thresholds = config.get("thresholds", {})

        # blur 默认值
        blur = thresholds.get("blur", {})
        if "laplacian_variance" not in blur:
            blur["laplacian_variance"] = 100.0

        # edge 默认值
        edge = thresholds.get("edge", {})
        if "canny_low" not in edge:
            edge["canny_low"] = 50
        if "canny_high" not in edge:
            edge["canny_high"] = 150
        if "edge_density_threshold" not in edge:
            edge["edge_density_threshold"] = 0.1

        # brightness 默认值
        brightness = thresholds.get("brightness", {})
        if "std_threshold" not in brightness:
            brightness["std_threshold"] = 50.0
        if "mean_threshold" not in brightness:
            brightness["mean_threshold"] = 30.0

        thresholds["blur"] = blur
        thresholds["edge"] = edge
        thresholds["brightness"] = brightness
        config["thresholds"] = thresholds

        # 其他字段默认值
        if "version" not in config:
            config["version"] = "1.0"
        if "scanner_profile" not in config:
            config["scanner_profile"] = "default"

    return config


def get_config_error_message(errors: List[str]) -> str:
    """
    生成友好的配置错误消息

    Args:
        errors: 错误列表

    Returns:
        str: 格式化的错误消息
    """
    if not errors:
        return ""

    lines = ["=" * 50, "配置验证失败", "=" * 50]

    for i, error in enumerate(errors, 1):
        lines.append(f"\n错误 {i}: {error}")

    lines.append("\n" + "=" * 50)
    lines.append("请检查配置文件或使用默认配置")
    lines.append("=" * 50)

    return "\n".join(lines)