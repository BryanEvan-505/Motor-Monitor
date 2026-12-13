"""Dedicated Phase 3 tests for refined RPT feature extraction and composite-window analysis."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.ramanujan import (
    composite_window_rpt,
    extract_ramanujan_features,
    finite_rpt,
    multi_window_composite_rpt,
    select_composite_windows,
)

FS = 12000.0


# ---------------------------------------------------------------------------
# Edge cases: zero, constant, short, and insufficient-data signals
# ---------------------------------------------------------------------------


def test_zero_and_constant_signals_return_unavailable_cleanly():
    for sig in (np.zeros(240), np.full(240, -3.75)):
        feats = extract_ramanujan_features(sig, sampling_frequency=FS)
        assert feats["periodicity_status"] == "unavailable"
        assert feats["ac_energy"] == 0.0
        assert feats["repeating_energy"] == 0.0
        assert feats["dominant_period"] is None
        assert feats["dominant_frequency_hz"] is None
        assert feats["peak_to_mean_strength"] == 0.0
        assert feats["dimension_normalized_entropy"] == 0.0
        assert feats["raw_energy_entropy"] == 0.0

        comp = multi_window_composite_rpt(sig, sampling_frequency=FS)
        assert comp.analysis_status == "unavailable"
        assert comp.best_window_result is not None
        assert comp.best_window_result.dominant_period is None


def test_short_and_insufficient_signals_handled_honestly():
    # Length N = 3 has no repeating divisors (2 <= q <= N // 2)
    short_feats = extract_ramanujan_features([0.1, -0.2, 0.1], sampling_frequency=FS)
    assert short_feats["periodicity_status"] == "unavailable"
    assert short_feats["dominant_period"] is None
    assert short_feats["full_length_residual_period"] == 3
    assert math.isclose(short_feats["full_length_residual_ratio"], 1.0, rel_tol=1e-12)
    assert short_feats["top_periodicities"] == []

    # Below MIN_COMPOSITE_SIGNAL_LENGTH (24) returns explicit insufficient_data status
    short_comp = multi_window_composite_rpt(np.sin(np.arange(16)), sampling_frequency=FS)
    assert short_comp.analysis_status == "insufficient_data"
    assert short_comp.best_window_result is None
    assert "insufficient data" in short_comp.coverage_note.lower()

    with pytest.raises(ValueError, match="cannot exceed signal_length"):
        composite_window_rpt(np.arange(100, dtype=float), window_length=120)


# ---------------------------------------------------------------------------
# Feature refinement: entropy normalization, peak-to-mean, white noise & leakage
# ---------------------------------------------------------------------------


def test_entropy_and_strength_separation_across_noise_pure_and_mixed():
    rng = np.random.default_rng(101)
    n_val = 3600
    t = np.arange(n_val, dtype=np.float64) / FS

    noise = rng.normal(0.0, 1.0, size=n_val)
    pure = np.sin(2.0 * math.pi * 120.0 * t)
    mixed = 0.8 * pure + 0.5 * np.cos(2.0 * math.pi * 400.0 * t)
    noisy = pure + rng.normal(0.0, math.sqrt(0.5), size=n_val)  # ~0 dB

    f_noise = extract_ramanujan_features(noise, sampling_frequency=FS)
    f_pure = extract_ramanujan_features(pure, sampling_frequency=FS)
    f_mixed = extract_ramanujan_features(mixed, sampling_frequency=FS)
    f_noisy = extract_ramanujan_features(noisy, sampling_frequency=FS)

    # White noise must yield inconclusive status and dim-normalized entropy near 1.0
    assert f_noise["periodicity_status"] == "inconclusive"
    assert f_noise["dominant_period"] is None
    assert f_noise["dimension_normalized_entropy"] > 0.90
    assert f_noise["dimension_normalized_entropy"] > f_noise["raw_energy_entropy"]
    assert f_noise["reference_normalized_entropy"] > 0.95

    # Pure periodic signal must collapse entropy to 0 and pass statistical detection
    assert f_pure["periodicity_status"] == "detected"
    assert f_pure["dominant_period"] == 100
    assert f_pure["dimension_normalized_entropy"] < 1e-9
    assert f_pure["peak_to_mean_strength"] > 50.0

    # Mixed periodic signal ranks between pure (0) and noise (>0.9), preserving full complements
    assert 0.05 < f_mixed["dimension_normalized_entropy"] < 0.50
    assert f_mixed["dominant_energy_period"] == 100
    assert f_mixed["dominant_period"] == 30
    assert f_mixed["dominant_statistical_period"] == 100
    assert math.isclose(
        f_mixed["repeating_energy"] + f_mixed["full_length_residual_energy"],
        f_mixed["ac_energy"],
        rel_tol=1e-12,
    )

    # 0 dB noisy signal keeps substantially lower dim-normalized entropy than white noise
    assert f_noisy["periodicity_status"] == "detected"
    assert f_noisy["dominant_period"] == 100
    assert f_noisy["dimension_normalized_entropy"] < f_noise["dimension_normalized_entropy"] * 0.65
    assert f_noisy["dimension_normalized_entropy"] < f_noisy["raw_energy_entropy"]

    # Full-length component q=N must NEVER appear in repeating top_periodicities
    assert all(entry["period"] < n_val for entry in f_noise["top_periodicities"])
    assert all(entry["period"] <= n_val // 2 for entry in f_mixed["top_periodicities"])


def test_white_noise_false_positive_rate_is_controlled():
    # Verify across 30 seeded white-noise recordings at N=4096 that neither full RPT
    # nor blind composite-window RPT falsely flags noise as detected.
    fp_full = 0
    fp_comp = 0
    for seed in range(30):
        noise = np.random.default_rng(4200 + seed).normal(0.0, 1.0, size=4096)
        if extract_ramanujan_features(noise, sampling_frequency=FS)["periodicity_status"] == "detected":
            fp_full += 1
        if multi_window_composite_rpt(noise, sampling_frequency=FS).analysis_status == "detected":
            fp_comp += 1

    assert fp_full == 0
    assert fp_comp == 0


# ---------------------------------------------------------------------------
# Composite-window RPT: blind discovery, candidate guidance, coverage & lengths
# ---------------------------------------------------------------------------


def test_composite_blind_discovery_recovers_non_divisor_periods_without_hardcoding():
    t = np.arange(4096, dtype=np.float64) / FS
    sig_120 = np.sin(2.0 * math.pi * 120.0 * t)
    sig_1875 = np.sin(2.0 * math.pi * 187.5 * t)

    # Full-length RPT on N=4096 fails honestly on 120 Hz (q=100 !| 4096)
    full_120 = extract_ramanujan_features(sig_120, sampling_frequency=FS)
    assert full_120["periodicity_status"] == "inconclusive"
    assert full_120["dominant_period"] is None
    assert full_120["peak_to_mean_strength"] < 0.2

    # Blind composite-window RPT isolates BOTH 120 Hz (q=100) and 187.5 Hz (q=64)
    comp_120 = multi_window_composite_rpt(sig_120, sampling_frequency=FS)
    assert comp_120.selection_mode == "blind_discovery"
    assert comp_120.analysis_status == "detected"
    assert comp_120.best_window_result is not None
    assert comp_120.best_window_result.dominant_period == 100
    assert math.isclose(comp_120.best_window_result.dominant_frequency_hz, 120.0, rel_tol=1e-9)
    assert comp_120.best_window_result.analyzed_samples == 4096
    assert comp_120.best_window_result.excluded_samples == 0

    comp_1875 = multi_window_composite_rpt(sig_1875, sampling_frequency=FS)
    assert comp_1875.analysis_status == "detected"
    assert comp_1875.best_window_result is not None
    assert comp_1875.best_window_result.dominant_period == 64
    assert math.isclose(comp_1875.best_window_result.dominant_frequency_hz, 187.5, rel_tol=1e-9)


def test_composite_candidate_guided_mode_and_unsupported_candidates():
    t = np.arange(4096, dtype=np.float64) / FS
    sig = 0.7 * np.sin(2.0 * math.pi * 120.0 * t) + 0.5 * np.cos(2.0 * math.pi * 240.0 * t)

    # Valid guided frequency (120 Hz -> q=100) plus non-integer frequency (137 Hz -> 87.59 samples)
    report = multi_window_composite_rpt(
        sig,
        sampling_frequency=FS,
        candidate_frequencies=[120.0, 137.0],
    )
    assert report.selection_mode == "candidate_guided"
    assert report.supported_candidate_frequencies_hz == (120.0,)
    assert report.unsupported_candidate_frequencies_hz == (137.0,)
    assert report.analysis_status == "detected"
    assert report.best_window_result is not None
    assert report.best_window_result.dominant_statistical_period == 100
    top_guided_periods = {item["period"] for item in report.best_window_result.top_periodicities[:2]}
    assert top_guided_periods == {50, 100}


def test_overlapping_windows_sample_accounting_and_no_evidence_inflation():
    rng = np.random.default_rng(777)
    noise = rng.normal(0.0, 1.0, size=1000)

    # High overlap (hop=100 on W=600) produces many overlapping windows without inflating detection
    res_covered = composite_window_rpt(
        noise, window_length=600, hop_length=100, cover_tail=True, sampling_frequency=FS
    )
    assert res_covered.window_length == 600
    assert res_covered.hop_length == 100
    assert res_covered.window_count == 5  # starts: 0, 100, 200, 300, 400
    assert res_covered.analyzed_samples == 1000
    assert res_covered.excluded_samples == 0
    assert math.isclose(res_covered.sample_coverage_ratio, 1.0)
    assert math.isclose(res_covered.effective_independent_windows, 1000.0 / 600.0)
    assert res_covered.overlap_redundancy_factor == pytest.approx(3.0)
    assert res_covered.periodicity_status == "inconclusive"

    # With cover_tail=False and non-dividing hop, excluded tail samples are explicitly accounted for
    res_partial = composite_window_rpt(
        noise, window_length=600, hop_length=250, cover_tail=False, sampling_frequency=FS
    )
    # starts: 0, 250 -> covers 0..849 (850 samples), excludes 150 tail samples
    assert res_partial.analyzed_samples == 850
    assert res_partial.excluded_samples == 150
    assert res_partial.tail_window_aligned is False

    # Same noise with dense overlap vs single non-overlapping hop must both remain inconclusive
    assert res_partial.periodicity_status == "inconclusive"


@pytest.mark.parametrize("n_len", [128, 240, 512, 1000, 2048, 4096, 5000])
def test_composite_window_selection_works_across_diverse_signal_lengths(n_len):
    mode, candidates, _ = select_composite_windows(n_len, sampling_frequency=FS)
    assert mode == "blind_discovery"
    assert len(candidates) >= 1
    assert all(24 <= c.window_length <= n_len for c in candidates)

    t = np.arange(n_len, dtype=np.float64) / FS
    # 200 Hz -> period 60 samples (repeating when n_len >= 120)
    sig = np.sin(2.0 * math.pi * 200.0 * t)
    report = multi_window_composite_rpt(sig, sampling_frequency=FS)
    assert report.best_window_result is not None
    assert report.best_window_result.analyzed_samples == n_len
    assert report.best_window_result.excluded_samples == 0
    if n_len >= 240:
        assert report.analysis_status == "detected"


def test_phase3_determinism_and_reproducibility():
    t = np.arange(2048, dtype=np.float64) / FS
    rng1 = np.random.default_rng(1234)
    rng2 = np.random.default_rng(1234)
    s1 = np.sin(2.0 * math.pi * 120.0 * t) + rng1.normal(0.0, 0.25, size=2048)
    s2 = np.sin(2.0 * math.pi * 120.0 * t) + rng2.normal(0.0, 0.25, size=2048)

    r1 = multi_window_composite_rpt(s1, sampling_frequency=FS)
    r2 = multi_window_composite_rpt(s2, sampling_frequency=FS)
    assert r1.evaluated_window_lengths == r2.evaluated_window_lengths
    assert r1.best_window_result == r2.best_window_result

    f1 = extract_ramanujan_features(finite_rpt(s1, sampling_frequency=FS, center=True))
    f2 = extract_ramanujan_features(finite_rpt(s2, sampling_frequency=FS, center=True))
    assert f1 == f2
