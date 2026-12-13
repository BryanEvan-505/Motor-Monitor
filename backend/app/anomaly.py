"""Multi-group vibration anomaly screening comparing time, FFT, and Ramanujan features."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.stats import norm

from app.baseline import (
    extract_grouped_features,
    get_baseline_capabilities,
    resolve_baseline_feature_groups,
)

ANOMALY_THRESHOLD = 3.5
# Standard scaling constant linking MAD to Gaussian standard deviation (~1 / 1.4826)
MAD_CONSISTENCY_CONSTANT = 0.6745
# Minimum relative scale (5% when MAD is effectively zero; 2% floor against tiny-N MAD collapse)
ZERO_MAD_RELATIVE_FLOOR = 0.05
MIN_RELATIVE_SCALE_FLOOR = 0.02

# Bounded [0, 1] Ramanujan ratio/entropy features can legitimately have median = 0.0
# on clean single-period synthetic baselines; floor at 5% of unit range [0, 1].
BOUNDED_UNIT_FEATURES = {
    "rpt_periodic_energy_ratio",
    "rpt_dimension_normalized_entropy",
    "rpt_dominant_energy_ratio",
}

GROUP_ORDER = ("time_domain", "frequency_domain", "ramanujan")
GROUP_LABELS = {
    "time_domain": "time-domain vibration",
    "frequency_domain": "FFT frequency content",
    "ramanujan": "Ramanujan periodicity",
}


def _is_effectively_zero_mad(mad: float, median: float) -> bool:
    threshold = max(abs(median) * 1e-9, 1e-12)
    return mad <= threshold


def _compute_robust_z(feature: str, observed: float, median: float, mad: float) -> float:
    """
    Calculate robust MAD-normalized z-score with conservative minimum scale floors.

    Applies a 5% fallback when MAD is effectively zero and a 2% minimum relative
    scale floor when MAD is nonzero so small-sample (e.g., n=3) MAD collapse on
    consistent synthetic signals does not flag normal acquisition noise as anomalous.
    """
    if _is_effectively_zero_mad(mad, median):
        min_floor = ZERO_MAD_RELATIVE_FLOOR if feature in BOUNDED_UNIT_FEATURES else 1e-6
        scale = max(abs(median) * ZERO_MAD_RELATIVE_FLOOR, min_floor)
        return float(abs(observed - median) / scale)

    mad_sigma = float(mad / MAD_CONSISTENCY_CONSTANT)
    min_floor = MIN_RELATIVE_SCALE_FLOOR if feature in BOUNDED_UNIT_FEATURES else 1e-6
    scale = max(mad_sigma, abs(median) * MIN_RELATIVE_SCALE_FLOOR, min_floor)
    return float(abs(observed - median) / scale)


def _multiplicity_normalized_group_score(max_z: float, feature_count: int) -> float:
    """
    Convert the maximum robust z-score across m_g features into an equivalent
    single-feature z-score via Sidak multiplicity adjustment.

    Prevents a feature group with more features (e.g., 4 correlated time-domain or
    Ramanujan metrics) from outscoring a smaller group (e.g., 2 FFT metrics) solely
    due to extreme-value inflation under healthy noise.
    """
    if feature_count <= 1 or max_z <= 0.0 or not math.isfinite(max_z):
        return float(max_z)

    # Single-feature two-sided tail probability: p = 2 * (1 - Phi(max_z))
    log_p_single = math.log(2.0) + float(norm.logsf(max_z))
    p_single = math.exp(log_p_single) if log_p_single > -700.0 else 0.0

    if p_single >= 1e-7:
        p_adj = min(1.0, max(0.0, 1.0 - (1.0 - p_single) ** feature_count))
        if p_adj >= 1.0:
            return 0.0
        return float(max(0.0, norm.isf(0.5 * p_adj)))

    # Asymptotic underflow-safe path for large max_z
    log_p_adj = math.log(float(feature_count)) + log_p_single
    if log_p_adj > -700.0:
        half_p = min(0.5, 0.5 * math.exp(log_p_adj))
        return float(max(0.0, norm.isf(half_p)))

    # For extreme z >> 37 where exp(-z^2/2) underflows float64, approximate
    # Phi^{-1}(1 - m*Phi(-z)) via sqrt(z^2 - 2*ln(m)).
    adjusted_sq = max(0.0, max_z * max_z - 2.0 * math.log(float(feature_count)))
    return float(math.sqrt(adjusted_sq))


def _extract_observed_groups_for_comparison(analysis_result: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, float]], Dict[str, str]]:
    """
    Extract observed features per group and track group-specific observation notes.

    When test RPT returns `inconclusive` (with ac_energy > 0), bounded structural
    periodicity metrics (`rpt_periodic_energy_ratio`, `rpt_dimension_normalized_entropy`,
    `rpt_dominant_energy_ratio`) are still genuine measurements and remain comparable
    against a healthy periodic baseline, while `rpt_dominant_frequency_hz` is omitted
    (never coerced to 0.0 Hz). When `unavailable` (zero AC or prime/short), the whole
    Ramanujan group is marked unavailable.
    """
    grouped = extract_grouped_features(analysis_result)
    notes: Dict[str, str] = {}
    ramanujan = analysis_result.get("ramanujan_analysis") or {}
    rpt_status = str(ramanujan.get("periodicity_status") or "unavailable")

    if rpt_status == "detected":
        notes["ramanujan"] = "detected"
    elif rpt_status == "inconclusive" and float(ramanujan.get("ac_energy", 0.0)) > 0.0:
        structural: Dict[str, float] = {}
        for dst_key, src_key in (
            ("rpt_periodic_energy_ratio", "periodic_energy_ratio"),
            ("rpt_dimension_normalized_entropy", "dimension_normalized_entropy"),
            ("rpt_dominant_energy_ratio", "dominant_energy_ratio"),
        ):
            raw_val = ramanujan.get(src_key)
            if raw_val is not None:
                val = float(raw_val)
                if np.isfinite(val):
                    structural[dst_key] = val
        grouped["ramanujan"] = structural
        notes["ramanujan"] = "inconclusive_structural_only"
    else:
        grouped["ramanujan"] = {}
        notes["ramanujan"] = "unavailable"

    return grouped, notes


def _assess_reference_sufficiency(baseline: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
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
            "recordings or a longer recording (>= 128 samples) for windowing.",
        )

    all_zero_mad = all(
        _is_effectively_zero_mad(
            float(stats["mad"]),
            float(stats["median"]),
        )
        for stats in features.values()
    )

    if all_zero_mad and (recordings_used < 2 or segments_used < 3):
        return (
            False,
            "Reference baseline has zero statistical spread across all "
            "features; healthy variability cannot be estimated.",
        )

    return True, None


def compare_with_baseline(
    analysis_result: Dict[str, Any],
    baseline: Dict[str, Any],
    threshold: float = ANOMALY_THRESHOLD,
) -> Dict[str, Any]:
    """
    Compare time-domain, FFT frequency-domain, and Ramanujan periodicity features
    against a healthy baseline using group-normalized robust z-scores.

    Note: Resulting scores are statistical deviation scores, not probabilities of
    bearing failure or certified fault diagnoses.
    """
    baseline_caps = get_baseline_capabilities(baseline)
    baseline_groups = resolve_baseline_feature_groups(baseline)
    observed_groups, obs_notes = _extract_observed_groups_for_comparison(analysis_result)

    all_feature_results: List[Dict[str, Any]] = []
    group_assessments: Dict[str, Dict[str, Any]] = {}
    available_group_scores: Dict[str, float] = {}

    for group_name in GROUP_ORDER:
        base_stats_map = baseline_groups.get(group_name) or {}
        obs_val_map = observed_groups.get(group_name) or {}

        group_feature_results: List[Dict[str, Any]] = []
        for feature, statistics in base_stats_map.items():
            if feature not in obs_val_map:
                continue
            observed = float(obs_val_map[feature])
            median = float(statistics["median"])
            mad = float(statistics["mad"])
            if not (math.isfinite(observed) and math.isfinite(median) and math.isfinite(mad)):
                continue

            robust_z = _compute_robust_z(feature, observed, median, mad)
            entry = {
                "feature": feature,
                "group": group_name,
                "observed_value": observed,
                "baseline_median": median,
                "robust_z_score": float(robust_z),
            }
            group_feature_results.append(entry)
            all_feature_results.append(entry)

        group_feature_results.sort(key=lambda item: item["robust_z_score"], reverse=True)

        if group_feature_results:
            raw_max = float(group_feature_results[0]["robust_z_score"])
            rms_z = float(
                math.sqrt(
                    sum(item["robust_z_score"] ** 2 for item in group_feature_results)
                    / len(group_feature_results)
                )
            )
            norm_score = _multiplicity_normalized_group_score(
                raw_max, len(group_feature_results)
            )
            available_group_scores[group_name] = norm_score
            reason = None
            if group_name == "ramanujan" and obs_notes.get("ramanujan") == "inconclusive_structural_only":
                reason = (
                    "Test recording periodicity was inconclusive; structural Ramanujan "
                    "ratios/entropy were compared while dominant_frequency_hz was omitted."
                )
            group_assessments[group_name] = {
                "available": True,
                "status": "anomalous" if norm_score > threshold else "normal",
                "score": float(norm_score),
                "raw_max_z_score": raw_max,
                "rms_z_score": rms_z,
                "feature_count": len(group_feature_results),
                "features": group_feature_results,
                "reason": reason,
            }
        else:
            if group_name == "ramanujan":
                if not baseline_caps["ramanujan"]:
                    reason = baseline_caps.get("ramanujan_note") or (
                        "Active baseline does not include Ramanujan periodicity statistics."
                    )
                else:
                    reason = "Ramanujan analysis unavailable for the test recording."
            else:
                reason = f"No comparable {group_name.replace('_', '-')} features available."
            group_assessments[group_name] = {
                "available": False,
                "status": "unavailable",
                "score": None,
                "raw_max_z_score": None,
                "rms_z_score": None,
                "feature_count": 0,
                "features": [],
                "reason": reason,
            }

    all_feature_results.sort(key=lambda item: item["robust_z_score"], reverse=True)

    # Combine available feature groups conservatively via max across group scores
    # (never summing correlated time/FFT/RPT deviations).
    combined_score = (
        float(max(available_group_scores.values()))
        if available_group_scores
        else 0.0
    )

    sufficient, sufficiency_reason = _assess_reference_sufficiency(baseline)

    if not sufficient or not available_group_scores or not math.isfinite(combined_score):
        status = "inconclusive"
        contributing_groups: List[str] = []
        note = sufficiency_reason or "Unable to compute a reliable deviation score."
        assessment_summary = "Comparison inconclusive; insufficient baseline or test evidence."
    elif combined_score > threshold:
        status = "anomalous"
        contributing_groups = [
            group_name
            for group_name, grp_score in sorted(
                available_group_scores.items(),
                key=lambda pair: pair[1],
                reverse=True,
            )
            if grp_score > threshold
        ]
        # Guard against edge rounding where combined_score > threshold cleanly picks top group
        if not contributing_groups:
            contributing_groups = [
                max(available_group_scores, key=lambda name: available_group_scores[name])
            ]
        domain_list = ", ".join(GROUP_LABELS[g] for g in contributing_groups)
        note = (
            f"Deviation score exceeds the experimental threshold in {domain_list}; "
            "this is a statistical deviation score, not a failure probability or certified fault diagnosis."
        )
        assessment_summary = f"Abnormal statistical deviation observed in {domain_list}."
    else:
        status = "normal"
        contributing_groups = []
        note = (
            "Observed features fall within experimental baseline limits; "
            "this is not a guarantee against bearing faults."
        )
        assessment_summary = "All evaluated feature groups fall within baseline limits."

    return {
        "status": status,
        "score": combined_score if math.isfinite(combined_score) else 0.0,
        "combined_score": combined_score if math.isfinite(combined_score) else 0.0,
        "score_type": "maximum_robust_z_score",
        "combination_method": "max_sidak_group_robust_z_score",
        "threshold": float(threshold),
        "time_domain_score": group_assessments["time_domain"]["score"],
        "frequency_domain_score": group_assessments["frequency_domain"]["score"],
        "ramanujan_score": group_assessments["ramanujan"]["score"],
        "contributing_groups": contributing_groups,
        "group_assessments": group_assessments,
        "top_contributing_features": all_feature_results[:3],
        "baseline_schema_version": baseline_caps["schema_version"],
        "baseline_capabilities": {
            "time_domain": baseline_caps["time_domain"],
            "frequency_domain": baseline_caps["frequency_domain"],
            "ramanujan": baseline_caps["ramanujan"],
            "ramanujan_status": baseline_caps["ramanujan_status"],
        },
        "assessment_summary": assessment_summary,
        "note": note,
    }
