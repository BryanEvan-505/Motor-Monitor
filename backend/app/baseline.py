
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from app.analysis import analyze_signal


# Store the baseline inside backend/data/
BASELINE_PATH = (
    Path(__file__).resolve().parents[1]
    / "datasets"
    / "healthy_baseline.json"
)


def calculate_median_and_mad(values):
    """
    Calculate median and median absolute deviation.
    """
    median = float(np.median(values))
    mad = float(np.median(np.abs(np.asarray(values) - median)))

    return {
        "median": median,
        "mad": mad
    }


def create_baseline(recordings, signal_column, sampling_frequency):
    """
    Create a healthy baseline from multiple recordings.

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

    if sampling_frequency <= 0:
        raise ValueError("Sampling frequency must be positive.")

    feature_values = {
        "rms": [],
        "standard_deviation": [],
        "crest_factor": []
    }

    for recording in recordings:
        result = analyze_signal(
            recording["signal"],
            sampling_frequency
        )

        metrics = result["signal_metrics"]

        for feature in feature_values:
            feature_values[feature].append(metrics[feature])

    # Calculate baseline statistics for each feature
    baseline_features = {
        feature: calculate_median_and_mad(values)
        for feature, values in feature_values.items()
    }

    baseline = {
        "baseline_id": f"baseline_{uuid.uuid4().hex[:8]}",
        "recordings_used": len(recordings),
        "signal_column": signal_column,
        "sampling_frequency": float(sampling_frequency),
        "features": baseline_features,
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    return baseline


def save_baseline(baseline):
    """
    Save baseline statistics to a local JSON file.
    """

    BASELINE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary_path = BASELINE_PATH.with_suffix(".tmp")

    with open(temporary_path, "w", encoding="utf-8") as file:
        json.dump(baseline, file, indent=4)

    temporary_path.replace(BASELINE_PATH)


def load_baseline():
    """
    Load the saved healthy baseline.

    Returns None if no baseline exists.
    """

    if not BASELINE_PATH.exists():
        return None

    with open(BASELINE_PATH, "r", encoding="utf-8") as file:
        return json.load(file)
