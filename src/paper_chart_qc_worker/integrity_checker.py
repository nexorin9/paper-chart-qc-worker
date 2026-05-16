"""Integrity checker module - verifies image files are not corrupted."""

import logging
from pathlib import Path
from typing import Optional
from PIL import Image

logger = logging.getLogger(__name__)


class IntegrityCheckResult:
    """Result of an integrity check."""

    def __init__(
        self,
        file_path: Path,
        is_valid: bool,
        error: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        format: Optional[str] = None
    ):
        self.file_path = file_path
        self.is_valid = is_valid
        self.error = error
        self.width = width
        self.height = height
        self.format = format

    def __repr__(self) -> str:
        if self.is_valid:
            return f"IntegrityCheckResult(valid, {self.width}x{self.height}, {self.format})"
        return f"IntegrityCheckResult(invalid, error={self.error})"


def verify_image_integrity(image_path: Path) -> IntegrityCheckResult:
    """
    Verify that an image file is not corrupted and can be read.

    Args:
        image_path: Path to the image file

    Returns:
        IntegrityCheckResult with validation status and metadata
    """
    try:
        with Image.open(image_path) as img:
            # Force reading image header and verify it's a valid image
            img.verify()

        # Re-open to get dimensions (verify() invalidates the image object)
        with Image.open(image_path) as img:
            width, height = img.size
            format_str = img.format

        return IntegrityCheckResult(
            file_path=image_path,
            is_valid=True,
            width=width,
            height=height,
            format=format_str
        )

    except FileNotFoundError as e:
        logger.warning(f"File not found: {image_path} - {e}")
        return IntegrityCheckResult(
            file_path=image_path,
            is_valid=False,
            error=f"FileNotFoundError: {e}"
        )
    except Exception as e:
        # Catch all other exceptions (corruption, decode errors, etc.)
        error_name = type(e).__name__
        error_msg = str(e)
        # Check if it's a known "bad image" situation
        if any(keyword in error_msg.lower() for keyword in ['corrupt', 'bad', 'decode', 'truncated', 'invalid', 'identified', 'unidentified', 'could not find']):
            logger.warning(f"Invalid image file: {image_path} - {e}")
            return IntegrityCheckResult(
                file_path=image_path,
                is_valid=False,
                error=f"{error_name}: {error_msg}"
            )
        # For other exceptions, still mark as invalid but log as error
        logger.error(f"Error verifying image integrity: {image_path} - {e}")
        return IntegrityCheckResult(
            file_path=image_path,
            is_valid=False,
            error=f"{error_name}: {error_msg}"
        )


def verify_images_batch(image_paths: list[Path]) -> list[IntegrityCheckResult]:
    """
    Verify integrity of multiple images.

    Args:
        image_paths: List of image file paths

    Returns:
        List of IntegrityCheckResult objects
    """
    results = []
    for path in image_paths:
        results.append(verify_image_integrity(path))
    return results


def get_corrupted_files(results: list[IntegrityCheckResult]) -> list[Path]:
    """Filter results to get only corrupted file paths."""
    return [r.file_path for r in results if not r.is_valid]


def get_valid_files(results: list[IntegrityCheckResult]) -> list[Path]:
    """Filter results to get only valid file paths."""
    return [r.file_path for r in results if r.is_valid]