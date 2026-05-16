"""Tests for parallel processing functionality."""

import pytest
from pathlib import Path
import sys
import os

sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'src'))

from paper_chart_qc_worker.integration import (
    scan_and_analyze, AnalysisConfig, _analyze_chart_worker
)


class TestParallelProcessing:
    """Test parallel processing functionality."""

    def test_config_max_workers_default(self):
        """Test that max_workers defaults to 1 (sequential)."""
        config = AnalysisConfig()
        assert config.max_workers == 1

    def test_config_max_workers_zero_means_auto(self):
        """Test that max_workers=0 means auto-detect CPU cores."""
        config = AnalysisConfig(max_workers=0)
        assert config.max_workers == 0  # Will use os.cpu_count()

    def test_config_max_workers_positive(self):
        """Test that positive max_workers means actual worker count."""
        config = AnalysisConfig(max_workers=4)
        assert config.max_workers == 4

    def test_config_dict_serialization(self):
        """Test that config can be serialized to dict for workers."""
        config = AnalysisConfig(
            blur_threshold=80.0,
            edge_threshold=0.20,
            brightness_threshold=0.25,
            min_tamper_score=0.30,
            skip_corrupted=True
        )
        config_dict = {
            'blur_threshold': config.blur_threshold,
            'edge_threshold': config.edge_threshold,
            'brightness_threshold': config.brightness_threshold,
            'min_tamper_score': config.min_tamper_score,
            'skip_corrupted': config.skip_corrupted,
        }
        assert config_dict['blur_threshold'] == 80.0
        assert config_dict['edge_threshold'] == 0.20
        assert config_dict['min_tamper_score'] == 0.30

    def test_worker_function_signature(self):
        """Test that worker function has correct signature."""
        # The worker takes (chart_id, file_paths, config_dict)
        import inspect
        sig = inspect.signature(_analyze_chart_worker)
        params = list(sig.parameters.keys())
        assert params == ['args']

    def test_scan_and_analyze_with_single_worker(self):
        """Test scan_and_analyze works with single worker (default)."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        config = AnalysisConfig(max_workers=1)
        result = scan_and_analyze(str(samples_dir), config)

        assert result.scan_result.total_charts >= 0
        assert isinstance(result.chart_results, dict)

    def test_scan_and_analyze_with_multiple_workers(self):
        """Test scan_and_analyze works with multiple workers."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        config = AnalysisConfig(max_workers=2)
        result = scan_and_analyze(str(samples_dir), config)

        assert result.scan_result.total_charts >= 0
        assert isinstance(result.chart_results, dict)

    def test_scan_and_analyze_auto_workers(self):
        """Test scan_and_analyze with max_workers=0 (auto)."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        config = AnalysisConfig(max_workers=0)  # Auto
        result = scan_and_analyze(str(samples_dir), config)

        assert result.scan_result.total_charts >= 0

    def test_progress_callback_with_workers(self):
        """Test that progress callback is called correctly with workers."""
        samples_dir = Path(__file__).parent.parent.parent / 'data' / 'samples'
        if not samples_dir.exists():
            pytest.skip("Samples directory not found")

        progress_calls = []

        def progress_callback(chart_id, current, total):
            progress_calls.append((chart_id, current, total))

        config = AnalysisConfig(max_workers=2)
        result = scan_and_analyze(str(samples_dir), config, progress_callback)

        # Progress callback should be called at least for each chart
        assert len(progress_calls) >= result.scan_result.total_charts


class TestWorkerFunction:
    """Test the worker function directly."""

    def test_worker_with_empty_file_list(self):
        """Test worker handles empty file list."""
        config_dict = {
            'blur_threshold': 100.0,
            'edge_threshold': 0.15,
            'brightness_threshold': 0.30,
            'min_tamper_score': 0.25,
            'skip_corrupted': True,
        }

        result = _analyze_chart_worker(('TEST_001', [], config_dict))

        assert result.chart_id == 'TEST_001'
        assert result.files_analyzed == 0
        assert len(result.errors) == 0

    def test_worker_returns_chart_analysis_result(self):
        """Test worker returns correct type."""
        from paper_chart_qc_worker.integration import ChartAnalysisResult

        config_dict = {
            'blur_threshold': 100.0,
            'edge_threshold': 0.15,
            'brightness_threshold': 0.30,
            'min_tamper_score': 0.25,
            'skip_corrupted': True,
        }

        result = _analyze_chart_worker(('TEST_002', [], config_dict))

        assert isinstance(result, ChartAnalysisResult)
        assert result.chart_id == 'TEST_002'