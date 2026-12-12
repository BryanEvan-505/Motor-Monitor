
import numpy as np
import pytest

from app.analysis import analyze_signal


def test_analysis_returns_metrics():
    signal = [0, 1, 0, -1] * 32

    result = analyze_signal(signal, 12000)

    assert "signal_metrics" in result
    assert "frequency_spectrum" in result

    metrics = result["signal_metrics"]

    assert metrics["rms"] > 0
    assert metrics["standard_deviation"] > 0
    assert metrics["peak_amplitude"] == pytest.approx(1.0)


def test_analysis_rejects_insufficient_samples():
    with pytest.raises(ValueError):
        analyze_signal([1, 2, 3], 12000)


def test_analysis_rejects_invalid_frequency():
    with pytest.raises(ValueError):
        analyze_signal([0, 1] * 16, 0)


def test_analysis_handles_non_finite_samples():
    signal = [0, 1, np.nan, 0, -1] * 8

    result = analyze_signal(signal, 12000)

    assert result["total_samples"] == 32
