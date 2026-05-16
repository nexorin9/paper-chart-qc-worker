"""Blur detection module - detects blurry images using Laplacian variance."""

import logging
from pathlib import Path
from typing import Optional, List, Tuple
import cv2

logger = logging.getLogger(__name__)


class BlurDetector:
    """Detects blurry images using Laplacian variance method."""

    def __init__(self, threshold: float = 100.0):
        """
        Initialize BlurDetector.

        Args:
            threshold: Laplacian variance threshold below which image is considered blurry.
                      Lower values indicate more blur. Typical range: 50-200.
        """
        self.threshold = threshold

    def compute_laplacian_variance(self, image_path: Path) -> Tuple[float, bool]:
        """
        Compute Laplacian variance of an image.

        Args:
            image_path: Path to the image file

        Returns:
            Tuple of (variance_value, is_blurry)
        """
        try:
            # Read image as grayscale
            img = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if img is None:
                logger.warning(f"Could not read image: {image_path}")
                return 0.0, True

            # Apply Laplacian operator
            laplacian = cv2.Laplacian(img, cv2.CV_64F)
            variance = laplacian.var()

            is_blurry = variance < self.threshold

            return variance, is_blurry

        except Exception as e:
            logger.error(f"Error computing Laplacian variance for {image_path}: {e}")
            return 0.0, True

    def detect_blurry_pages(self, image_paths: List[Path]) -> List[Tuple[Path, float, bool]]:
        """
        Detect blurry pages from a list of image paths.

        Args:
            image_paths: List of image file paths

        Returns:
            List of tuples (image_path, variance, is_blurry)
        """
        results = []
        for path in image_paths:
            variance, is_blurry = self.compute_laplacian_variance(path)
            results.append((path, variance, is_blurry))
        return results

    def get_blurry_pages(self, image_paths: List[Path]) -> List[int]:
        """
        Get page numbers of blurry pages (when filename contains page numbers).

        Args:
            image_paths: List of image file paths

        Returns:
            List of page numbers that are blurry
        """
        blurry_pages = []
        for path in image_paths:
            variance, is_blurry = self.compute_laplacian_variance(path)
            if is_blurry:
                # Try to extract page number from filename
                page_num = self._extract_page_number(path)
                if page_num is not None:
                    blurry_pages.append(page_num)
        return blurry_pages

    def _extract_page_number(self, path: Path) -> Optional[int]:
        """Extract page number from filename if present."""
        import re
        filename = path.stem
        # Look for page number patterns like _p5, _page5, _5, -5, etc.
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


def compute_laplacian_variance(image_path: Path, threshold: float = 100.0) -> Tuple[float, bool]:
    """
    Convenience function to compute Laplacian variance.

    Args:
        image_path: Path to the image file
        threshold: Blur threshold (default 100.0)

    Returns:
        Tuple of (variance_value, is_blurry)
    """
    detector = BlurDetector(threshold=threshold)
    return detector.compute_laplacian_variance(image_path)