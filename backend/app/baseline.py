"""Healthy baseline creation, grouping, persistence, and legacy compatibility."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

from app.analysis import analyze_signal

BASELINE_PATH = (
    Path(__file__).resolve().parents[1]
    / "datasets"
    / "healthy_baseline.json"
)

BASELINE_SCHEMA_VERSION = "2.0"
LEGACY_BASELINE_SCHEMA_VERSION = "1.0"

MIN_WINDOW_SAMPLES = 32
MIN_SINGLE_RECORDING_WINDOWS = 4
MAX_SINGLE_RECORDING_WINDOWS = 8

TIME_DOMAIN_FEATURES = (
    "rms",
    "standard_deviation",
    "peak_amplitude",
    "crest_factor",
)
FREQUENCY_DOMAIN_FEATURES = (
    "dominant_peak_amplitude",
    "spectral_centroid",
)
RAMANUJAN_FEATURES = (
    "rpt_periodic_energy_ratio",
    "rpt_dimension_normalized_entropy",
    "rpt_dominant_energy_ratio",
    "rpt_dominant_frequency_hz",
)


def extract_grouped_features(analysis_result: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """
    Extract separated feature groups (time_domain, frequency_domain, ramanujan)
    from an `analyze_signal` output dictionary.

    Ramanujan features are included ONLY when periodicity_status == "detected" and
    extracted values are finite; unavailable or inconclusive RPT results are never
    coerced to zero.
    """
    metrics = analysis_result["signal_metrics"]
    freq_features = analysis_result.get("frequency_features", {})
    ramanujan = analysis_result.get("ramanujan_analysis") or {}

    time_domain = {
        "rms": float(metrics["rms"]),
        "standard_deviation": float(metrics["standard_deviation"]),
        "peak_amplitude": float(metrics["peak_amplitude"]),
        "crest_factor": float(metrics["crest_factor"]),
    }

    frequency_domain: Dict[str, float] = {}
    if "dominant_peak_amplitude" in freq_features:
        frequency_domain["dominant_peak_amplitude"] = float(
            freq_features["dominant_peak_amplitude"]
        )
    if "spectral_centroid" in freq_features:
        frequency_domain["spectral_centroid"] = float(
            freq_features["spectral_centroid"]
        )

    ramanujan_group: Dict[str, float] = {}
    if ramanujan.get("periodicity_status") == "detected":
        candidate_rpt = {
            "rpt_periodic_energy_ratio": ramanujan.get("periodic_energy_ratio"),
            "rpt_dimension_normalized_entropy": ramanujan.get("dimension_normalized_entropy"),
            "rpt_dominant_energy_ratio": ramanujan.get("dominant_energy_ratio"),
            "rpt_dominant_frequency_hz": ramanujan.get("dominant_period_frequency_hz"),
        }
        for key, raw_val in candidate_rpt.items():
            if raw_val is not None:
                val = float(raw_val)
                if np.isfinite(val):
                    ramanujan_group[key] = val

    return {
        "time_domain": time_domain,
        "frequency_domain": frequency_domain,
        "ramanujan": ramanujan_group,
    }


def extract_baseline_features(analysis_result: Dict[str, Any]) -> Dict[str, float]:
    """
    Extract the flattened dictionary of all currently available features across
    time_domain, frequency_domain, and ramanujan groups.
    """
    grouped = extract_grouped_features(analysis_result)
    flat: Dict[str, float] = {}
    for group_name in ("time_domain", "frequency_domain", "ramanujan"):
        flat.update(grouped[group_name])
    return flat


def calculate_median_and_mad(values: Sequence[float]) -> Dict[str, float]:
    """Calculate median and median absolute deviation (MAD)."""
    arr = np.asarray(values, dtype=float)
    median = float(np.median(arr))
    mad = float(np.median(np.abs(arr - median)))

    return {
        "median": median,
        "mad": mad,
    }


def _split_non_overlapping_windows(
    signal: Sequence[float] | np.ndarray,
    min_window_size: int = MIN_WINDOW_SAMPLES,
) -> List[np.ndarray]:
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
        len(clean_signal) // min_window_size,
    )
    window_size = len(clean_signal) // num_windows

    return [
        clean_signal[i * window_size:(i + 1) * window_size]
        for i in range(num_windows)
    ]


def get_baseline_capabilities(baseline: Dict[str, Any]) -> Dict[str, Any]:
    """
    Inspect a loaded baseline (v2.0 or legacy v1.0) and report explicit schema
    version and feature-group availability.
    """
    schema_version = str(baseline.get("schema_version") or LEGACY_BASELINE_SCHEMA_VERSION)
    explicit_caps = baseline.get("capabilities")
    feature_groups = baseline.get("feature_groups")
    flat_features = baseline.get("features") or {}

    if isinstance(explicit_caps, dict) and isinstance(feature_groups, dict):
        return {
            "schema_version": schema_version,
            "is_legacy": schema_version == LEGACY_BASELINE_SCHEMA_VERSION,
            "time_domain": bool(feature_groups.get("time_domain")),
            "frequency_domain": bool(feature_groups.get("frequency_domain")),
            "ramanujan": bool(explicit_caps.get("ramanujan") and feature_groups.get("ramanujan")),
            "ramanujan_status": explicit_caps.get(
                "ramanujan_status",
                "available" if feature_groups.get("ramanujan") else "unavailable",
            ),
            "ramanujan_segments_used": int(explicit_caps.get("ramanujan_segments_used", 0)),
            "ramanujan_note": explicit_caps.get("ramanujan_note", ""),
        }

    # Legacy v1.0 baseline reconstruction (time + frequency only, no Ramanujan features)
    has_time = any(key in flat_features for key in TIME_DOMAIN_FEATURES)
    has_freq = any(key in flat_features for key in FREQUENCY_DOMAIN_FEATURES)
    has_rpt = any(key in flat_features for key in RAMANUJAN_FEATURES)
    return {
        "schema_version": schema_version,
        "is_legacy": True,
        "time_domain": has_time,
        "frequency_domain": has_freq,
        "ramanujan": has_rpt,
        "ramanujan_status": "available" if has_rpt else "legacy_missing",
        "ramanujan_segments_used": 0,
        "ramanujan_note": (
            "Legacy v1.0 baseline does not contain Ramanujan periodicity statistics; "
            "comparison will run using available time-domain and frequency-domain groups only."
            if not has_rpt
            else ""
        ),
    }


def resolve_baseline_feature_groups(baseline: Dict[str, Any]) -> Dict[str, Dict[str, Dict[str, float]]]:
    """
    Return baseline statistics partitioned into time_domain, frequency_domain, and ramanujan.

    Works seamlessly for both schema v2.0 (`feature_groups`) and legacy v1.0 (`features`).
    """
    stored_groups = baseline.get("feature_groups")
    if isinstance(stored_groups, dict):
        return {
            "time_domain": dict(stored_groups.get("time_domain") or {}),
            "frequency_domain": dict(stored_groups.get("frequency_domain") or {}),
            "ramanujan": dict(stored_groups.get("ramanujan") or {}),
        }

    flat = baseline.get("features") or {}
    time_group = {k: flat[k] for k in TIME_DOMAIN_FEATURES if k in flat}
    freq_group = {k: flat[k] for k in FREQUENCY_DOMAIN_FEATURES if k in flat}
    rpt_group = {k: flat[k] for k in RAMANUJAN_FEATURES if k in flat}
    # Preserve any unrecognized legacy custom keys under time_domain fallback if not already placed
    known = set(TIME_DOMAIN_FEATURES) | set(FREQUENCY_DOMAIN_FEATURES) | set(RAMANUJAN_FEATURES)
    for key, val in flat.items():
        if key not in known:
            time_group[key] = val

    return {
        "time_domain": time_group,
        "frequency_domain": freq_group,
        "ramanujan": rpt_group,
    }


def create_baseline(
    recordings: Sequence[Dict[str, Any]],
    signal_column: str,
    sampling_frequency: float,
) -> Dict[str, Any]:
    """
    Create a healthy baseline from one or more recordings using separate
    time-domain, frequency-domain, and Ramanujan feature groups.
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

    grouped_values: Dict[str, Dict[str, List[float]]] = {
        "time_domain": {},
        "frequency_domain": {},
        "ramanujan": {},
    }
    ramanujan_statuses: List[str] = []
    ramanujan_sources: List[str] = []
    ramanujan_segments_detected = 0

    for segment in segments:
        result = analyze_signal(segment, sampling_frequency)
        extracted_groups = extract_grouped_features(result)
        rpt_meta = result.get("ramanujan_analysis") or {}
        rpt_status = str(rpt_meta.get("periodicity_status") or "unavailable")
        ramanujan_statuses.append(rpt_status)
        ramanujan_sources.append(str(rpt_meta.get("analysis_source") or "unavailable"))

        for group_name in ("time_domain", "frequency_domain"):
            for feature_name, value in extracted_groups[group_name].items():
                grouped_values[group_name].setdefault(feature_name, []).append(value)

        if rpt_status == "detected" and extracted_groups["ramanujan"]:
            ramanujan_segments_detected += 1
            for feature_name, value in extracted_groups["ramanujan"].items():
                grouped_values["ramanujan"].setdefault(feature_name, []).append(value)

    feature_groups: Dict[str, Dict[str, Dict[str, float]]] = {
        "time_domain": {
            feature: calculate_median_and_mad(values)
            for feature, values in grouped_values["time_domain"].items()
        },
        "frequency_domain": {
            feature: calculate_median_and_mad(values)
            for feature, values in grouped_values["frequency_domain"].items()
        },
        "ramanujan": {},
    }

    # Include Ramanujan baseline statistics ONLY when all evaluated segments
    # produced consistent detected periodicity across identical feature keys
    # (and at least 2 segments exist when reference quality is sufficient).
    num_segments = len(segments)
    rpt_complete_across_segments = (
        ramanujan_segments_detected == num_segments
        and num_segments >= 1
        and bool(grouped_values["ramanujan"])
        and all(
            len(vals) == num_segments
            for vals in grouped_values["ramanujan"].values()
        )
    )

    if rpt_complete_across_segments:
        feature_groups["ramanujan"] = {
            feature: calculate_median_and_mad(values)
            for feature, values in grouped_values["ramanujan"].items()
        }
        ramanujan_enabled = True
        ramanujan_status = "available"
        ramanujan_note = (
            f"Ramanujan periodicity baseline established across {num_segments} segment(s) "
            f"(sources: {sorted(set(ramanujan_sources))})."
        )
    else:
        ramanujan_enabled = False
        ramanujan_status = "unavailable"
        ramanujan_note = (
            f"Ramanujan baseline features unavailable ({ramanujan_segments_detected}/{num_segments} "
            f"segment(s) resolved repeating periodicity; statuses={ramanujan_statuses}); "
            "healthy variability relies on time-domain and frequency-domain features."
        )

    # Preserve flattened `features` dictionary for backward compatibility with UI and v1 clients.
    flat_features: Dict[str, Dict[str, float]] = {}
    for group_name in ("time_domain", "frequency_domain", "ramanujan"):
        flat_features.update(feature_groups[group_name])

    baseline = {
        "schema_version": BASELINE_SCHEMA_VERSION,
        "baseline_id": f"baseline_{uuid.uuid4().hex[:8]}",
        "recordings_used": len(recordings),
        "segments_used": num_segments,
        "reference_quality": reference_quality,
        "signal_column": signal_column,
        "sampling_frequency": float(sampling_frequency),
        "capabilities": {
            "time_domain": bool(feature_groups["time_domain"]),
            "frequency_domain": bool(feature_groups["frequency_domain"]),
            "ramanujan": ramanujan_enabled,
            "ramanujan_status": ramanujan_status,
            "ramanujan_segments_used": ramanujan_segments_detected if rpt_complete_across_segments else 0,
            "ramanujan_note": ramanujan_note,
        },
        "feature_groups": feature_groups,
        "features": flat_features,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    return baseline


def save_baseline(baseline: Dict[str, Any]) -> None:
    """Save baseline statistics atomically to a local JSON file."""
    BASELINE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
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


def load_baseline() -> Optional[Dict[str, Any]]:
    """Load the saved healthy baseline, returning None if none exists."""
    if not BASELINE_PATH.exists():
        return None

    with open(BASELINE_PATH, "r", encoding="utf-8") as file:
        return json.load(file)
