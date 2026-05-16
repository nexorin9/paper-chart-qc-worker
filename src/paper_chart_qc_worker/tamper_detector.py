"""Tamper detection module - detects signs of photo re-taking (tampering)."""

import logging
from pathlib import Path
from typing import Optional, List, Tuple
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class TamperDetector:
    """Detects signs of photo re-taking (tampering) using edge and brightness analysis."""

    def __init__(
        self,
        edge_threshold: float = 0.15,
        brightness_threshold: float = 0.30,
        min_tamper_score: float = 0.25
    ):
        """
        Initialize TamperDetector.

        Args:
            edge_threshold: Edge density threshold above which may indicate tampering.
                          Higher values mean more edges required to flag as suspicious.
            brightness_threshold: Brightness variance threshold for detection.
                                 Photos of screens often have distinctive brightness patterns.
            min_tamper_score: Minimum combined score to flag as tampered.
        """
        self.edge_threshold = edge_threshold
        self.brightness_threshold = brightness_threshold
        self.min_tamper_score = min_tamper_score

    def detect_edge_anomalies(self, image_path: Path) -> Tuple[float, bool]:
        """
        Detect edge anomalies that may indicate photo re-taking.

        Photos taken of screens often show periodic interference patterns
        or different edge distributions than original scanned documents.

        Args:
            image_path: Path to the image file

        Returns:
            Tuple of (edge_score, has_edge_anomaly)
        """
        try:
            img = cv2.imread(str(image_path))
            if img is None:
                logger.warning(f"Could not read image: {image_path}")
                return 0.0, False

            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # Detect edges using Canny
            edges = cv2.Canny(gray, 50, 150)

            # Calculate edge density (ratio of edge pixels to total pixels)
            edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])

            # High edge density may indicate photographed screen with moire patterns
            has_anomaly = edge_density > self.edge_threshold

            return float(edge_density), has_anomaly

        except Exception as e:
            logger.error(f"Error detecting edge anomalies for {image_path}: {e}")
            return 0.0, False

    def detect_brightness_anomalies(self, image_path: Path) -> Tuple[float, bool]:
        """
        Detect brightness anomalies that may indicate photo re-taking.

        Photos of screens often have distinctive brightness distributions
        due to screen pixel patterns or glare.

        Args:
            image_path: Path to the image file

        Returns:
            Tuple of (brightness_score, has_brightness_anomaly)
        """
        try:
            img = cv2.imread(str(image_path))
            if img is None:
                logger.warning(f"Could not read image: {image_path}")
                return 0.0, False

            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

            # Calculate brightness statistics
            mean_brightness = np.mean(gray)
            std_brightness = np.std(gray)

            # Calculate coefficient of variation
            cv = std_brightness / (mean_brightness + 1e-6)

            # Photos of screens may have unusual brightness distribution
            # Check for high local variance (screen pixel pattern) or very even distribution
            has_anomaly = cv < self.brightness_threshold or cv > (1.0 / self.brightness_threshold)

            return float(cv), has_anomaly

        except Exception as e:
            logger.error(f"Error detecting brightness anomalies for {image_path}: {e}")
            return 0.0, False

    def detect_tampering(self, image_path: Path) -> Tuple[float, bool]:
        """
        Combined tampering detection using both edge and brightness analysis.

        Args:
            image_path: Path to the image file

        Returns:
            Tuple of (tamper_score, is_tampered)
        """
        edge_score, _ = self.detect_edge_anomalies(image_path)
        brightness_score, _ = self.detect_brightness_anomalies(image_path)

        # Combine scores (weighted average)
        # Edge anomalies are more indicative of photo tampering
        combined_score = 0.6 * edge_score + 0.4 * brightness_score

        is_tampered = combined_score > self.min_tamper_score

        return combined_score, is_tampered

    def detect_tamper_batch(self, image_paths: List[Path]) -> List[Tuple[Path, float, bool]]:
        """
        Detect tampering for multiple images.

        Args:
            image_paths: List of image file paths

        Returns:
            List of tuples (image_path, tamper_score, is_tampered)
        """
        results = []
        for path in image_paths:
            score, is_tampered = self.detect_tampering(path)
            results.append((path, score, is_tampered))
        return results

    def get_tamper_pages(self, image_paths: List[Path]) -> List[int]:
        """
        Get page numbers of pages with tampering detected.

        Args:
            image_paths: List of image file paths

        Returns:
            List of page numbers that show tampering
        """
        tamper_pages = []
        for path in image_paths:
            _, is_tampered = self.detect_tampering(path)
            if is_tampered:
                page_num = self._extract_page_number(path)
                if page_num is not None:
                    tamper_pages.append(page_num)
        return tamper_pages

    def _extract_page_number(self, path: Path) -> Optional[int]:
        """Extract page number from filename if present."""
        import re
        filename = path.stem
        patterns = [
            r'[_\-\s]p(\d+)',
            r'[_\-\s]page(\d+)',
            r'[_\-\.](\d+)',
        ]
        for pattern in patterns:
            match = re.search(pattern, filename, re.IGNORECASE)
            if match:
                return int(match.group(1))
        return None


def detect_edge_anomalies(image_path: Path, threshold: float = 0.15) -> Tuple[float, bool]:
    """
    Convenience function to detect edge anomalies.

    Args:
        image_path: Path to the image file
        threshold: Edge density threshold

    Returns:
        Tuple of (edge_score, has_anomaly)
    """
    detector = TamperDetector(edge_threshold=threshold)
    return detector.detect_edge_anomalies(image_path)


def detect_brightness_anomalies(image_path: Path, threshold: float = 0.30) -> Tuple[float, bool]:
    """
    Convenience function to detect brightness anomalies.

    Args:
        image_path: Path to the image file
        threshold: Brightness variance threshold

    Returns:
        Tuple of (brightness_score, has_anomaly)
    """
    detector = TamperDetector(brightness_threshold=threshold)
    return detector.detect_brightness_anomalies(image_path)


def detect_tampering(image_path: Path) -> Tuple[float, bool]:
    """
    Convenience function to detect tampering.

    Args:
        image_path: Path to the image file

    Returns:
        Tuple of (tamper_score, is_tampered)
    """
    detector = TamperDetector()
    return detector.detect_tampering(image_path)