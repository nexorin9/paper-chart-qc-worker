"""
阈值配置与校准模块 - 支持按扫描仪型号/科室习惯调整检测阈值
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Dict, Any
import yaml


@dataclass
class BlurThreshold:
    """模糊度检测阈值配置"""
    laplacian_variance: float = 100.0
    description: str = "拉普拉斯方差阈值，低于此值判定为模糊"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "blur",
            "laplacian_variance": self.laplacian_variance,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BlurThreshold":
        return cls(
            laplacian_variance=data.get("laplacian_variance", 100.0),
            description=data.get("description", cls.description)
        )


@dataclass
class EdgeThreshold:
    """边缘检测阈值配置"""
    canny_low: int = 50
    canny_high: int = 150
    edge_density_threshold: float = 0.1
    description: str = "Canny 边缘检测阈值与边缘密度阈值"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "edge",
            "canny_low": self.canny_low,
            "canny_high": self.canny_high,
            "edge_density_threshold": self.edge_density_threshold,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EdgeThreshold":
        return cls(
            canny_low=data.get("canny_low", 50),
            canny_high=data.get("canny_high", 150),
            edge_density_threshold=data.get("edge_density_threshold", 0.1),
            description=data.get("description", cls.description)
        )


@dataclass
class BrightnessThreshold:
    """亮度异常检测阈值配置"""
    std_threshold: float = 50.0
    mean_threshold: float = 30.0
    description: str = "亮度标准差和均值阈值"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "brightness",
            "std_threshold": self.std_threshold,
            "mean_threshold": self.mean_threshold,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BrightnessThreshold":
        return cls(
            std_threshold=data.get("std_threshold", 50.0),
            mean_threshold=data.get("mean_threshold", 30.0),
            description=data.get("description", cls.description)
        )


@dataclass
class ThresholdConfig:
    """完整阈值配置"""
    blur: BlurThreshold
    edge: EdgeThreshold
    brightness: BrightnessThreshold
    version: str = "1.0"
    scanner_profile: str = "default"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "scanner_profile": self.scanner_profile,
            "thresholds": {
                "blur": self.blur.to_dict(),
                "edge": self.edge.to_dict(),
                "brightness": self.brightness.to_dict()
            }
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ThresholdConfig":
        thresholds_data = data.get("thresholds", {})
        blur_data = thresholds_data.get("blur", {})
        edge_data = thresholds_data.get("edge", {})
        brightness_data = thresholds_data.get("brightness", {})

        return cls(
            blur=BlurThreshold.from_dict(blur_data),
            edge=EdgeThreshold.from_dict(edge_data),
            brightness=BrightnessThreshold.from_dict(brightness_data),
            version=data.get("version", "1.0"),
            scanner_profile=data.get("scanner_profile", "default")
        )

    def save(self, path: str) -> None:
        """保存配置到 YAML 文件"""
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(self.to_dict(), f, allow_unicode=True, default_flow_style=False)

    @classmethod
    def load(cls, path: str) -> "ThresholdConfig":
        """从 YAML 文件加载配置"""
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        return cls.from_dict(data)


class ThresholdConfigManager:
    """阈值配置管理器"""

    def __init__(self, config_dir: Optional[str] = None):
        """
        初始化配置管理器

        Args:
            config_dir: 配置目录路径，默认为当前目录的 config/ 子目录
        """
        if config_dir:
            self.config_dir = Path(config_dir)
        else:
            self.config_dir = Path.cwd() / "config"
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self._configs: Dict[str, ThresholdConfig] = {}

    def get_config(self, profile: str = "default") -> ThresholdConfig:
        """
        获取指定配置文件

        Args:
            profile: 配置文件名（不含扩展名）

        Returns:
            ThresholdConfig: 阈值配置对象
        """
        if profile in self._configs:
            return self._configs[profile]

        config_path = self.config_dir / f"{profile}.yaml"
        if config_path.exists():
            config = ThresholdConfig.load(str(config_path))
        else:
            config = ThresholdConfig(
                blur=BlurThreshold(),
                edge=EdgeThreshold(),
                brightness=BrightnessThreshold(),
                scanner_profile=profile
            )
        self._configs[profile] = config
        return config

    def save_config(self, config: ThresholdConfig, profile: str = "default") -> None:
        """保存配置到文件"""
        config.scanner_profile = profile
        config_path = self.config_dir / f"{profile}.yaml"
        config.save(str(config_path))
        self._configs[profile] = config

    def list_profiles(self) -> List[str]:
        """列出所有可用配置文件"""
        return [p.stem for p in self.config_dir.glob("*.yaml")]


def create_config_template(path: str) -> None:
    """
    创建配置文件模板

    Args:
        path: 模板文件路径
    """
    config = ThresholdConfig(
        blur=BlurThreshold(laplacian_variance=100.0),
        edge=EdgeThreshold(canny_low=50, canny_high=150, edge_density_threshold=0.1),
        brightness=BrightnessThreshold(std_threshold=50.0, mean_threshold=30.0),
        version="1.0",
        scanner_profile="default"
    )
    config.save(path)


# ============ 阈值校准工具 ============

def calibrate_blur_threshold(image_paths: List[Path]) -> float:
    """
    基于样本图像校准模糊度阈值

    Args:
        image_paths: 样本图像路径列表

    Returns:
        float: 推荐的拉普拉斯方差阈值
    """
    import cv2

    variances = []
    for path in image_paths:
        try:
            img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                laplacian = cv2.Laplacian(img, cv2.CV_64F)
                variance = laplacian.var()
                variances.append(variance)
        except Exception:
            continue

    if not variances:
        return 100.0

    # 使用中位数作为阈值（比平均值更抗异常值干扰）
    import statistics
    median_variance = statistics.median(variances)
    # 阈值设为中位数的 80%，保留一定缓冲空间
    return max(30.0, median_variance * 0.8)


def calibrate_edge_threshold(image_paths: List[Path]) -> Dict[str, Any]:
    """
    基于样本图像校准边缘检测阈值

    Args:
        image_paths: 样本图像路径列表

    Returns:
        Dict: 推荐的边缘阈值配置
    """
    import cv2

    densities = []
    for path in image_paths:
        try:
            img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                edges = cv2.Canny(img, 50, 150)
                density = edges.sum() / (255 * edges.size)
                densities.append(density)
        except Exception:
            continue

    if not densities:
        return {"canny_low": 50, "canny_high": 150, "edge_density_threshold": 0.1}

    import statistics
    median_density = statistics.median(densities)
    # 阈值设为中位数的 1.2 倍
    recommended = max(0.01, median_density * 1.2)

    return {
        "canny_low": 50,
        "canny_high": 150,
        "edge_density_threshold": recommended
    }


def calibrate_brightness_threshold(image_paths: List[Path]) -> Dict[str, float]:
    """
    基于样本图像校准亮度异常检测阈值

    Args:
        image_paths: 样本图像路径列表

    Returns:
        Dict: 推荐的亮度阈值配置
    """
    import cv2

    stds = []
    means = []
    for path in image_paths:
        try:
            img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if img is not None:
                stds.append(float(img.std()))
                means.append(float(img.mean()))
        except Exception:
            continue

    if not stds:
        return {"std_threshold": 50.0, "mean_threshold": 30.0}

    import statistics
    median_std = statistics.median(stds)
    median_mean = statistics.median(means)

    return {
        "std_threshold": max(10.0, median_std * 1.5),
        "mean_threshold": max(5.0, median_mean * 0.5)
    }


def run_calibration(sample_dir: str, output_profile: str = "calibrated") -> ThresholdConfig:
    """
    运行完整校准流程

    Args:
        sample_dir: 样本图像目录
        output_profile: 输出配置文件名

    Returns:
        ThresholdConfig: 校准后的配置
    """
    sample_paths = []
    for ext in ["*.png", "*.jpg", "*.jpeg", "*.tiff", "*.tif"]:
        sample_paths.extend(Path(sample_dir).glob(ext))

    if not sample_paths:
        raise ValueError(f"No sample images found in {sample_dir}")

    blur_th = BlurThreshold(laplacian_variance=calibrate_blur_threshold(sample_paths))
    edge_config = calibrate_edge_threshold(sample_paths)
    edge_th = EdgeThreshold(
        canny_low=edge_config["canny_low"],
        canny_high=edge_config["canny_high"],
        edge_density_threshold=edge_config["edge_density_threshold"]
    )
    bright_config = calibrate_brightness_threshold(sample_paths)
    bright_th = BrightnessThreshold(
        std_threshold=bright_config["std_threshold"],
        mean_threshold=bright_config["mean_threshold"]
    )

    config = ThresholdConfig(
        blur=blur_th,
        edge=edge_th,
        brightness=bright_th,
        version="1.0",
        scanner_profile=output_profile
    )

    return config