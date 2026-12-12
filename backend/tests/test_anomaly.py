import numpy as np

from app.analysis import analyze_signal
from app.anomaly import compare_with_baseline
from app.baseline import create_baseline


def test_zero_mad_feature_does_not_inflate_tiny_jitter():
    # Two clean synthetic sine waves have nearly identical crest_factor (MAD ~ 1e-16)
    # while RMS differs slightly so the baseline is not degenerate everywhere.
    recordings = [
        {"filename": "h1.csv", "signal": [0, 1, 0, -1] * 32},
        {"filename": "h2.csv", "signal": [0, 0.9, 0, -0.9] * 32},
    ]
    baseline = create_baseline(recordings, "vibration", 12000)

    # Small normal perturbation in crest factor (~1.44 vs 1.414) should stay normal
    t = np.arange(128) / 12000.0
    slightly_noisy = 0.95 * np.sin(2 * np.pi * 3000.0 * t) + 0.01 * np.cos(
        2 * np.pi * 1000.0 * t
    )
    analysis = analyze_signal(slightly_noisy, 12000)
    result = compare_with_baseline(analysis, baseline)

    assert result["status"] == "normal"
    assert result["score"] <= 3.5


def test_all_zero_mad_on_single_noiseless_recording_is_inconclusive():
    pure_sine = [0, 1, 0, -1] * 64
    baseline = create_baseline(
        [{"filename": "pure.csv", "signal": pure_sine}],
        "vibration",
        12000
    )

    analysis = analyze_signal(pure_sine, 12000)
    result = compare_with_baseline(analysis, baseline)

    assert result["status"] == "inconclusive"
