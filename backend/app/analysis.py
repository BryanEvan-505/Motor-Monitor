"""Signal analysis engine combining conventional time/FFT metrics and Ramanujan Periodicity Transform."""

from __future__ import annotations

from typing import Any, Dict, Sequence

import numpy as np
from scipy.signal import find_peaks

from app.ramanujan import (
    extract_ramanujan_features,
    finite_rpt,
    multi_window_composite_rpt,
)


def _serialize_window_result(window_result) -> Dict[str, Any]:
    """Convert a CompositeWindowResult dataclass into a JSON-serializable dictionary."""
    return {
        "analysis_status": window_result.analysis_status,
        "selection_mode": window_result.selection_mode,
        "window_length": int(window_result.window_length),
        "hop_length": int(window_result.hop_length),
        "window_count": int(window_result.window_count),
        "effective_independent_windows": float(window_result.effective_independent_windows),
        "overlap_redundancy_factor": float(window_result.overlap_redundancy_factor),
        "total_samples": int(window_result.total_samples),
        "analyzed_samples": int(window_result.analyzed_samples),
        "excluded_samples": int(window_result.excluded_samples),
        "sample_coverage_ratio": float(window_result.sample_coverage_ratio),
        "tail_window_aligned": bool(window_result.tail_window_aligned),
        "periodicity_status": window_result.periodicity_status,
        "dominant_period_samples": window_result.dominant_period,
        "dominant_statistical_period_samples": window_result.dominant_statistical_period,
        "dominant_period_frequency_hz": window_result.dominant_frequency_hz,
        "periodic_energy_ratio": float(window_result.periodic_energy_ratio),
        "full_length_residual_ratio": float(window_result.full_length_residual_ratio),
        "dimension_normalized_entropy": float(window_result.dimension_normalized_entropy),
        "raw_energy_entropy": float(window_result.raw_energy_entropy),
        "reference_normalized_entropy": float(window_result.reference_normalized_entropy),
        "peak_to_mean_strength": float(window_result.peak_to_mean_strength),
        "best_p_value_bonferroni": float(window_result.best_p_value_bonferroni),
        "evidence_note": window_result.evidence_note,
        "divisors": list(window_result.divisors),
        "periodicities": list(window_result.top_periodicities),
    }


def _build_ramanujan_analysis(
    signal: np.ndarray,
    sampling_frequency: float,
) -> Dict[str, Any]:
    """
    Run full-length finite RPT and composite-window RPT on the vibration signal.

    Selects composite-window results as the active periodicity view whenever composite
    windowing yields stronger verified periodic evidence than full-length RPT (e.g., when
    a signal's length such as N=4096 has prime-power divisor gaps), while preserving
    both full-length and composite summaries transparently.
    """
    full_decomp = finite_rpt(
        signal,
        sampling_frequency=sampling_frequency,
        center=True,
    )
    full_features = extract_ramanujan_features(
        full_decomp,
        sampling_frequency=sampling_frequency,
    )

    composite_report = multi_window_composite_rpt(
        signal,
        sampling_frequency=sampling_frequency,
    )
    best_win = composite_report.best_window_result

    use_composite = (
        best_win is not None
        and composite_report.analysis_status == "detected"
        and (
            full_features["periodicity_status"] != "detected"
            or best_win.peak_to_mean_strength > float(full_features["peak_to_mean_strength"])
            or best_win.periodic_energy_ratio > float(full_features["periodic_energy_ratio"]) + 0.05
        )
    )

    if use_composite and best_win is not None:
        analysis_source = "composite_window"
        active_status = best_win.periodicity_status
        active_dom_period = best_win.dominant_period
        active_dom_stat_period = best_win.dominant_statistical_period
        active_dom_freq = best_win.dominant_frequency_hz
        active_periodic_ratio = float(best_win.periodic_energy_ratio)
        active_dim_entropy = float(best_win.dimension_normalized_entropy)
        active_raw_entropy = float(best_win.raw_energy_entropy)
        active_ref_entropy = float(best_win.reference_normalized_entropy)
        active_p2m = float(best_win.peak_to_mean_strength)
        active_residual_ratio = float(best_win.full_length_residual_ratio)
        active_periodicities = list(best_win.top_periodicities)
        active_evidence_note = best_win.evidence_note
    else:
        analysis_source = (
            "unavailable"
            if full_features["periodicity_status"] == "unavailable"
            else "full_length"
        )
        active_status = str(full_features["periodicity_status"])
        active_dom_period = full_features["dominant_period"]
        active_dom_stat_period = full_features["dominant_statistical_period"]
        active_dom_freq = full_features["dominant_frequency_hz"]
        active_periodic_ratio = float(full_features["periodic_energy_ratio"])
        active_dim_entropy = float(full_features["dimension_normalized_entropy"])
        active_raw_entropy = float(full_features["raw_energy_entropy"])
        active_ref_entropy = float(full_features["reference_normalized_entropy"])
        active_p2m = float(full_features["peak_to_mean_strength"])
        active_residual_ratio = float(full_features["full_length_residual_ratio"])
        active_periodicities = list(full_features["top_periodicities"])
        active_evidence_note = str(full_features["evidence_note"])

    active_dom_energy_ratio = (
        float(active_periodicities[0]["normalized_energy"])
        if active_status == "detected" and active_periodicities
        else 0.0
    )

    window_analysis: Dict[str, Any] = {
        "analysis_status": composite_report.analysis_status,
        "selection_mode": composite_report.selection_mode,
        "total_samples": int(composite_report.total_samples),
        "evaluated_window_lengths": list(composite_report.evaluated_window_lengths),
        "coverage_note": composite_report.coverage_note,
        "best_window": _serialize_window_result(best_win) if best_win is not None else None,
        "windows_evaluated": [
            {
                "window_length": int(item.window_length),
                "hop_length": int(item.hop_length),
                "window_count": int(item.window_count),
                "analyzed_samples": int(item.analyzed_samples),
                "excluded_samples": int(item.excluded_samples),
                "periodicity_status": item.periodicity_status,
                "dominant_period_samples": item.dominant_period,
                "periodic_energy_ratio": float(item.periodic_energy_ratio),
                "peak_to_mean_strength": float(item.peak_to_mean_strength),
            }
            for item in composite_report.window_results
        ],
    }

    return {
        "analysis_source": analysis_source,
        "periodicity_status": active_status,
        "evidence_note": active_evidence_note,
        "dominant_period_samples": active_dom_period,
        "dominant_statistical_period_samples": active_dom_stat_period,
        "dominant_period_frequency_hz": active_dom_freq,
        "dominant_energy_ratio": active_dom_energy_ratio,
        "periodic_energy_ratio": active_periodic_ratio,
        "dimension_normalized_entropy": active_dim_entropy,
        "raw_energy_entropy": active_raw_entropy,
        "reference_normalized_entropy": active_ref_entropy,
        "peak_to_mean_strength": active_p2m,
        "repeating_energy": float(full_features["repeating_energy"]),
        "full_length_residual_energy": float(full_features["full_length_residual_energy"]),
        "full_length_residual_ratio": active_residual_ratio,
        "ac_energy": float(full_features["ac_energy"]),
        "dc_energy": float(full_features["dc_energy"]),
        "total_energy": float(full_features["total_energy"]),
        "subspace_energies": full_features["subspace_energies"],
        "normalized_energy_distribution": full_features["normalized_energy_distribution"],
        "per_dof_energy": full_features["per_dof_energy"],
        "periodicities": active_periodicities,
        "divisor_coverage": {
            "signal_length": int(full_decomp.coverage.signal_length),
            "divisors": list(full_decomp.coverage.divisors),
            "is_prime_length": bool(full_decomp.coverage.is_prime_length),
            "is_prime_power_length": bool(full_decomp.coverage.is_prime_power_length),
            "limitation_note": full_decomp.coverage.limitation_note,
        },
        "full_length_analysis": {
            "periodicity_status": str(full_features["periodicity_status"]),
            "dominant_period_samples": full_features["dominant_period"],
            "dominant_energy_period_samples": full_features["dominant_energy_period"],
            "dominant_period_frequency_hz": full_features["dominant_frequency_hz"],
            "periodic_energy_ratio": float(full_features["periodic_energy_ratio"]),
            "full_length_residual_ratio": float(full_features["full_length_residual_ratio"]),
            "dimension_normalized_entropy": float(full_features["dimension_normalized_entropy"]),
            "peak_to_mean_strength": float(full_features["peak_to_mean_strength"]),
        },
        "window_analysis": window_analysis,
    }


def analyze_signal(
    signal: Sequence[float] | np.ndarray,
    sampling_frequency: float,
) -> Dict[str, Any]:
    """
    Extract time-domain, FFT frequency-domain, and Ramanujan periodicity features
    from a vibration signal.

    Args:
        signal: Array-like vibration samples.
        sampling_frequency: Sampling frequency in Hz.

    Returns:
        Dictionary containing conventional signal metrics, FFT spectrum,
        dominant frequencies, and complementary `ramanujan_analysis` outputs.
    """
    if sampling_frequency <= 0 or not np.isfinite(sampling_frequency):
        raise ValueError("Sampling frequency must be positive.")

    signal_arr = np.asarray(signal, dtype=float)
    signal_arr = signal_arr[np.isfinite(signal_arr)]

    if len(signal_arr) < 16:
        raise ValueError("At least 16 valid samples are required.")

    # Branch A: Time-domain and Hann-windowed FFT analysis
    mean_value = float(np.mean(signal_arr))
    centered_signal = signal_arr - mean_value

    rms = float(np.sqrt(np.mean(centered_signal ** 2)))
    standard_deviation = float(np.std(centered_signal))
    peak_amplitude = float(np.max(np.abs(centered_signal)))
    peak_to_peak = float(np.ptp(centered_signal))
    crest_factor = float(peak_amplitude / rms) if rms > 0 else 0.0

    window = np.hanning(len(centered_signal))
    windowed_signal = centered_signal * window
    fft_values = np.fft.rfft(windowed_signal)
    frequencies = np.fft.rfftfreq(
        len(centered_signal),
        d=1.0 / sampling_frequency,
    )
    amplitudes = 2.0 * np.abs(fft_values) / np.sum(window)

    peaks, _ = find_peaks(amplitudes)
    if len(peaks) > 0:
        sorted_peaks = peaks[np.argsort(amplitudes[peaks])[::-1]][:5]
        dominant_frequencies = [
            {
                "frequency": float(frequencies[index]),
                "amplitude": float(amplitudes[index]),
            }
            for index in sorted_peaks
        ]
    else:
        dominant_frequencies = []

    power_spectrum = amplitudes ** 2
    total_power = float(np.sum(power_spectrum))

    spectral_centroid = (
        float(np.sum(frequencies * power_spectrum) / total_power)
        if total_power > 0
        else 0.0
    )
    dominant_peak_amplitude = (
        float(np.max(amplitudes)) if len(amplitudes) > 0 else 0.0
    )

    max_points = 2000
    if len(frequencies) > max_points:
        indices = np.linspace(0, len(frequencies) - 1, max_points, dtype=int)
        plot_frequencies = frequencies[indices]
        plot_amplitudes = amplitudes[indices]
    else:
        plot_frequencies = frequencies
        plot_amplitudes = amplitudes

    # Branch B: Ramanujan Periodicity Transform analysis
    ramanujan_analysis = _build_ramanujan_analysis(
        signal_arr,
        float(sampling_frequency),
    )

    return {
        "signal_metrics": {
            "mean": mean_value,
            "rms": rms,
            "standard_deviation": standard_deviation,
            "peak_amplitude": peak_amplitude,
            "peak_to_peak": peak_to_peak,
            "crest_factor": crest_factor,
        },
        "frequency_features": {
            "dominant_peak_amplitude": dominant_peak_amplitude,
            "spectral_centroid": spectral_centroid,
        },
        "frequency_spectrum": {
            "frequencies": plot_frequencies.tolist(),
            "amplitudes": plot_amplitudes.tolist(),
        },
        "dominant_frequencies": dominant_frequencies,
        "ramanujan_analysis": ramanujan_analysis,
        "total_samples": int(len(signal_arr)),
    }
