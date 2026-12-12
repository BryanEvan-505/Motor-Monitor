import numpy as np

from app.baseline import extract_baseline_features


ANOMALY_THRESHOLD = 3.5
# Standard scaling constant linking MAD to Gaussian standard deviation (~1 / 1.4826)
MAD_CONSISTENCY_CONSTANT = 0.6745
# Minimum relative scale (5% of median) used only when MAD is effectively zero
ZERO_MAD_RELATIVE_FLOOR = 0.05


def _is_effectively_zero_mad(mad, median):
    threshold = max(abs(median) * 1e-9, 1e-12)
    return mad <= threshold


def _assess_reference_sufficiency(baseline):
    """
    Check whether the stored baseline contains enough reference segments
    and non-degenerate variability to support a normal/anomalous decision.
    """
    features = baseline.get("features") or {}
    if not features:
        return False, "Baseline contains no reference features."

    recordings_used = int(baseline.get("recordings_used", 0))
    segments_used = int(baseline.get("segments_used", recordings_used))
    reference_quality = baseline.get("reference_quality")

    if reference_quality == "insufficient" or segments_used < 2:
        return (
            False,
            "Insufficient healthy reference data: upload at least 2 healthy "
            "recordings or a longer recording (>= 128 samples) for windowing."
        )

    all_zero_mad = all(
        _is_effectively_zero_mad(
            float(stats["mad"]),
            float(stats["median"])
        )
        for stats in features.values()
    )

    if all_zero_mad and (recordings_used < 2 or segments_used < 3):
        return (
            False,
            "Reference baseline has zero statistical spread across all "
            "features; healthy variability cannot be estimated."
        )

    return True, None


def compare_with_baseline(
    analysis_result,
    baseline,
    threshold=ANOMALY_THRESHOLD
):
    """
    Compare extracted signal features against a healthy baseline using
    robust z-scores.

    Note: The resulting score is a statistical deviation score, not a
    probability of bearing failure.
    """
    observed_features = extract_baseline_features(analysis_result)
    baseline_features = baseline.get("features") or {}

    feature_results = []

    for feature, statistics in baseline_features.items():
        if feature not in observed_features:
            continue

        observed = float(observed_features[feature])
        median = float(statistics["median"])
        mad = float(statistics["mad"])

        if _is_effectively_zero_mad(mad, median):
            # Fallback scale avoids division by zero or floating-point epsilon
            # inflating tiny normal fluctuations into huge z-scores.
            scale = max(abs(median) * ZERO_MAD_RELATIVE_FLOOR, 1e-6)
            robust_z = abs(observed - median) / scale
        else:
            robust_z = MAD_CONSISTENCY_CONSTANT * abs(observed - median) / mad

        feature_results.append({
            "feature": feature,
            "observed_value": observed,
            "baseline_median": median,
            "robust_z_score": float(robust_z)
        })

    feature_results.sort(
        key=lambda item: item["robust_z_score"],
        reverse=True
    )

    score = (
        float(feature_results[0]["robust_z_score"])
        if feature_results else 0.0
    )

    sufficient, reason = _assess_reference_sufficiency(baseline)

    if not sufficient or not feature_results or not np.isfinite(score):
        status = "inconclusive"
        note = reason or "Unable to compute a reliable deviation score."
    elif score > threshold:
        status = "anomalous"
        note = (
            "Deviation score exceeds the experimental threshold; "
            "this is a statistical deviation score, not a failure probability."
        )
    else:
        status = "normal"
        note = (
            "Observed features fall within experimental baseline limits; "
            "this is not a guarantee against bearing faults."
        )

    return {
        "status": status,
        "score": score if np.isfinite(score) else 0.0,
        "score_type": "maximum_robust_z_score",
        "threshold": float(threshold),
        "top_contributing_features": feature_results[:3],
        "note": note
    }
