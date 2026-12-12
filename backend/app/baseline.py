import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.analysis import analyze_signal


BASELINE_PATH = (
    Path(__file__).resolve().parents[1]
    / "datasets"
    / "healthy_baseline.json"
)

MIN_WINDOW_SAMPLES = 32
MIN_SINGLE_RECORDING_WINDOWS = 4
MAX_SINGLE_RECORDING_WINDOWS = 8


def extract_baseline_features(analysis_result):
    """
    Extract the standardized set of time-domain and frequency-domain
    features used for both baseline creation and anomaly comparison.
    """
    metrics = analysis_result["signal_metrics"]
    freq_features = analysis_result.get("frequency_features", {})

    features = {
        "rms": float(metrics["rms"]),
        "standard_deviation": float(metrics["standard_deviation"]),
        "peak_amplitude": float(metrics["peak_amplitude"]),
        "crest_factor": float(metrics["crest_factor"]),
    }

    if "dominant_peak_amplitude" in freq_features:
        features["dominant_peak_amplitude"] = float(
            freq_features["dominant_peak_amplitude"]
        )
    if "spectral_centroid" in freq_features:
        features["spectral_centroid"] = float(
            freq_features["spectral_centroid"]
        )

    return features


def calculate_median_and_mad(values):
    """
    Calculate median and median absolute deviation (MAD).
    """
    arr = np.asarray(values, dtype=float)
    median = float(np.median(arr))
    mad = float(np.median(np.abs(arr - median)))

    return {
        "median": median,
        "mad": mad
    }


def _split_non_overlapping_windows(signal, min_window_size=MIN_WINDOW_SAMPLES):
    """
    Split a single long recording into non-overlapping windows so
    intra-recording variability can be estimated without treating
    individual raw samples as independent recordings.
    """
    clean_signal = np.asarray(signal, dtype=float)
    clean_signal = clean_signal[np.isfinite(clean_signal)]

    if len(clean_signal) < min_window_size * MIN_SINGLE_RECORDING_WINDOWS:
        return [clean_signal]

    num_windows = min(
        MAX_SINGLE_RECORDING_WINDOWS,
        len(clean_signal) // min_window_size
    )
    window_size = len(clean_signal) // num_windows

    return [
        clean_signal[i * window_size:(i + 1) * window_size]
        for i in range(num_windows)
    ]


def create_baseline(recordings, signal_column, sampling_frequency):
    """
    Create a healthy baseline from one or more recordings.

    recordings format:
    [
        {
            "filename": "healthy_1.csv",
            "signal": [0.1, 0.2, 0.3, ...]
        }
    ]
    """
    if not recordings:
        raise ValueError("At least one healthy recording is required.")

    if not np.isfinite(sampling_frequency) or sampling_frequency <= 0:
        raise ValueError("Sampling frequency must be positive.")

    if len(recordings) == 1:
        segments = _split_non_overlapping_windows(recordings[0]["signal"])
        if len(segments) >= MIN_SINGLE_RECORDING_WINDOWS:
            reference_quality = "single_recording_windowed"
        else:
            reference_quality = "insufficient"
    else:
        segments = [recording["signal"] for recording in recordings]
        reference_quality = "multi_recording"

    feature_values = {}

    for segment in segments:
        result = analyze_signal(segment, sampling_frequency)
        extracted = extract_baseline_features(result)

        for feature_name, value in extracted.items():
            feature_values.setdefault(feature_name, []).append(value)

    baseline_features = {
        feature: calculate_median_and_mad(values)
        for feature, values in feature_values.items()
    }

    baseline = {
        "baseline_id": f"baseline_{uuid.uuid4().hex[:8]}",
        "recordings_used": len(recordings),
        "segments_used": len(segments),
        "reference_quality": reference_quality,
        "signal_column": signal_column,
        "sampling_frequency": float(sampling_frequency),
        "features": baseline_features,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    return baseline


def save_baseline(baseline):
    """
    Save baseline statistics atomically to a local JSON file.
    """
    BASELINE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = BASELINE_PATH.with_suffix(".tmp")

    try:
        with open(temporary_path, "w", encoding="utf-8") as file:
            json.dump(baseline, file, indent=4)

        temporary_path.replace(BASELINE_PATH)
    except Exception:
        if temporary_path.exists():
            temporary_path.unlink(missing_ok=True)
        raise


def load_baseline():
    """
    Load the saved healthy baseline.

    Returns None if no baseline exists.
    """
    if not BASELINE_PATH.exists():
        return None

    with open(BASELINE_PATH, "r", encoding="utf-8") as file:
        return json.load(file)
