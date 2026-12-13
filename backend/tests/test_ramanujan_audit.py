"""Independent mathematical and signal-processing audit tests for app.ramanujan.

Note: This file uses independent reference implementations (without calling
app.ramanujan.sums / subspaces internals as its ground truth) to audit the
engine's correctness, DFT equivalence, complete decomposition, feature semantics,
and synthetic vibration behavior.
"""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from app.ramanujan import (
    assess_divisor_coverage,
    divisors,
    euler_totient,
    extract_ramanujan_features,
    finite_rpt,
    mobius,
    project_onto_subspace,
    projection_matrix,
    ramanujan_basis_matrix,
    ramanujan_sum,
    reconstruct_signal,
)


# ---------------------------------------------------------------------------
# Independent Mathematical Reference Helpers (deliberately separate from engine)
# ---------------------------------------------------------------------------


def _ref_divisors(n: int) -> list[int]:
    return [d for d in range(1, n + 1) if n % d == 0]


def _ref_totient(n: int) -> int:
    return sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1)


def _ref_mobius(n: int) -> int:
    if n == 1:
        return 1
    rem = n
    distinct = 0
    p = 2
    while p * p <= rem:
        if rem % p == 0:
            rem //= p
            if rem % p == 0:
                return 0
            distinct += 1
        p += 1
    if rem > 1:
        distinct += 1
    return -1 if (distinct % 2 == 1) else 1


def _ref_ramanujan_sum_dft(q: int, n: int) -> complex:
    return sum(
        np.exp(2j * math.pi * k * n / q)
        for k in range(1, q + 1)
        if math.gcd(k, q) == 1
    )


def _ref_ramanujan_sum_divisor_formula(q: int, n: int) -> int:
    # Alternative divisor-sum identity: c_q(n) = sum_{d | gcd(q, n)} d * mu(q / d)
    g = math.gcd(q, abs(n))
    return sum(d * _ref_mobius(q // d) for d in _ref_divisors(g))


def _ref_basis_matrix(q: int, n_len: int) -> np.ndarray:
    phi_q = _ref_totient(q)
    mat = np.empty((n_len, phi_q), dtype=np.float64)
    for row in range(n_len):
        for col in range(phi_q):
            mat[row, col] = float(_ref_ramanujan_sum_divisor_formula(q, row - col))
    return mat


def _ref_gram_projector(q: int, n_len: int) -> np.ndarray:
    basis = _ref_basis_matrix(q, n_len)
    gram = basis.T @ basis
    return basis @ np.linalg.inv(gram) @ basis.T


# ---------------------------------------------------------------------------
# A. Independent Ramanujan Sums Audit
# ---------------------------------------------------------------------------


def test_audit_ramanujan_sums_against_independent_identities():
    # Spot check literature table values up to q = 10
    literature_rows = {
        1: [1],
        2: [1, -1],
        3: [2, -1, -1],
        4: [2, 0, -2, 0],
        5: [4, -1, -1, -1, -1],
        6: [2, 1, -1, -2, -1, 1],
        8: [4, 0, 0, 0, -4, 0, 0, 0],
        10: [4, 1, -1, 1, -1, -4, -1, 1, -1, 1],
    }

    for q in range(1, 21):
        assert mobius(q) == _ref_mobius(q)
        assert euler_totient(q) == _ref_totient(q)
        assert divisors(q) == _ref_divisors(q)

        for n in range(-15, 2 * q + 5):
            engine_val = ramanujan_sum(q, n)
            alt_integer = _ref_ramanujan_sum_divisor_formula(q, n)
            dft_val = _ref_ramanujan_sum_dft(q, n)

            assert isinstance(engine_val, int)
            assert engine_val == alt_integer
            assert abs(dft_val.imag) < 1e-11
            assert abs(dft_val.real - engine_val) < 1e-11
            # Exact q-periodicity
            assert engine_val == ramanujan_sum(q, n + q)

        if q in literature_rows:
            assert [ramanujan_sum(q, n) for n in range(q)] == literature_rows[q]


# ---------------------------------------------------------------------------
# B & C. Independent Basis Construction & Projection Matrix Audit
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n_len", [6, 12, 18, 24, 30])
def test_audit_basis_and_projection_matrices_match_independent_reference(n_len):
    rng = np.random.default_rng(700 + n_len)
    x = rng.normal(size=n_len)

    for q in _ref_divisors(n_len):
        phi_q = _ref_totient(q)
        T_engine = ramanujan_basis_matrix(q, n_len)
        T_ref = _ref_basis_matrix(q, n_len)

        assert T_engine.shape == (n_len, phi_q)
        assert np.array_equal(T_engine.astype(np.float64), T_ref)
        # First phi(q) columns must be linearly independent
        assert np.linalg.matrix_rank(T_engine) == phi_q
        # q-periodicity along rows
        if q < n_len:
            assert np.array_equal(T_engine[:q], T_engine[q : 2 * q])

        P_engine = projection_matrix(q, n_len)
        P_ref = _ref_gram_projector(q, n_len)
        assert P_engine.shape == (n_len, n_len)
        assert np.allclose(P_engine, P_ref, atol=1e-11)
        assert np.allclose(P_engine, P_engine.T, atol=1e-12)
        assert np.allclose(P_engine @ P_engine, P_engine, atol=1e-11)
        assert math.isclose(float(np.trace(P_engine)), float(phi_q), abs_tol=1e-10)
        assert np.linalg.matrix_rank(P_engine) == phi_q

        # Verify projected vector lies in column space of T_ref and residual is orthogonal to T_ref
        proj = P_engine @ x
        residual = x - proj
        assert np.allclose(T_ref.T @ residual, 0.0, atol=1e-10)


# ---------------------------------------------------------------------------
# D. Critical DFT Optimization Equivalence Audit (N = 128 .. 8192)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("n_len", [128, 240, 256, 512, 1024, 2048, 3600, 4096, 8192])
def test_audit_dft_partition_matches_basis_gram_across_all_sizes(n_len):
    rng = np.random.default_rng(9000 + n_len)
    x = rng.normal(loc=0.75, scale=1.5, size=n_len)

    divs = _ref_divisors(n_len)
    # Always include q=1, a mid divisor, and q=N
    tested_divisors = sorted({divs[0], divs[1], divs[len(divs) // 2], divs[-1]})

    fft_decomp = finite_rpt(x, method="fft", center=False)

    for q in tested_divisors:
        ref_comp = project_onto_subspace(x, q, method="basis_gram")
        folded_comp = project_onto_subspace(x, q, method="folded")
        fft_comp = fft_decomp.components[q]

        diff = fft_comp - ref_comp
        abs_err = float(np.linalg.norm(diff))
        ref_norm = float(np.linalg.norm(ref_comp))
        rel_err = abs_err / ref_norm if ref_norm > 0 else abs_err
        max_elem_err = float(np.max(np.abs(diff)))
        energy_diff = abs(float(np.dot(fft_comp, fft_comp) - np.dot(ref_comp, ref_comp)))

        assert abs_err < 1e-10
        assert rel_err < 1e-11
        assert max_elem_err < 1e-11
        assert energy_diff < 1e-9
        assert float(np.max(np.abs(folded_comp - ref_comp))) < 1e-10


# ---------------------------------------------------------------------------
# E. Complete Decomposition Across Diverse Signal Types
# ---------------------------------------------------------------------------


def test_audit_complete_decomposition_signal_zoo():
    rng = np.random.default_rng(31415)
    n_len = 240
    idx = np.arange(n_len, dtype=np.float64)

    impulse = np.zeros(n_len, dtype=np.float64)
    impulse[0] = 5.0
    impulse[73] = -2.5

    signals = {
        "random": rng.normal(loc=-0.4, scale=2.0, size=n_len),
        "constant": np.full(n_len, 3.25, dtype=np.float64),
        "zero": np.zeros(n_len, dtype=np.float64),
        "impulse": impulse,
        "periodic": np.sin(2.0 * math.pi * idx / 12.0),
        "mixed_periodic": 1.5 + 0.9 * np.sin(2.0 * math.pi * idx / 8.0) - 0.6 * np.cos(2.0 * math.pi * idx / 15.0),
        "noisy_periodic": 0.8 * np.sin(2.0 * math.pi * idx / 10.0) + rng.normal(0.0, 0.7, size=n_len),
    }

    for name, sig in signals.items():
        decomp = finite_rpt(sig, center=False)
        reconstructed = reconstruct_signal(decomp)
        assert np.allclose(reconstructed, sig, atol=1e-10), f"Reconstruction failed for {name}"
        assert decomp.energy_conservation_error < 1e-9, f"Energy mismatch for {name}"

        for q1, q2 in itertools.combinations(decomp.divisors, 2):
            dot_val = float(np.dot(decomp.components[q1], decomp.components[q2]))
            assert abs(dot_val) < 1e-10, f"Non-orthogonal ({q1}, {q2}) for {name}"

        if name == "constant":
            assert math.isclose(decomp.subspace_energies[1], n_len * (3.25 ** 2), rel_tol=1e-11)
            for q in decomp.divisors:
                if q > 1:
                    assert decomp.subspace_energies[q] < 1e-20
        elif name == "zero":
            assert decomp.total_energy == 0.0
            feats = extract_ramanujan_features(decomp)
            assert feats["dominant_period"] is None
            assert feats["ac_energy"] == 0.0


# ---------------------------------------------------------------------------
# Feature Extraction Semantics & Synthetic Vibration Audit (fs = 12000 Hz)
# ---------------------------------------------------------------------------


def test_audit_feature_semantics_mathematical_vs_physical_fault():
    fs = 12000.0
    n_len = 3600
    t = np.arange(n_len, dtype=np.float64) / fs

    # 1. Higher physical energy tone (0.8 at q=100, phi=40) vs smaller tone (0.5 at q=30, phi=8)
    # Demonstrates per-DOF energy E_q / phi(q) is NOT always the highest physical energy component.
    two_tone = 0.8 * np.sin(2.0 * math.pi * 120.0 * t) + 0.5 * np.cos(2.0 * math.pi * 400.0 * t)
    feats_two = extract_ramanujan_features(two_tone, sampling_frequency=fs)
    assert feats_two["dominant_energy_period"] == 100
    assert feats_two["dominant_period"] == 30
    assert feats_two["subspace_energies"][100] > feats_two["subspace_energies"][30]

    # 2. Amplitude-modulated fault signal: carrier at 3000 Hz (q=4), fault envelope at 200 Hz (q=60)
    am_sig = (1.0 + 0.7 * np.sin(2.0 * math.pi * 200.0 * t)) * np.sin(2.0 * math.pi * 3000.0 * t)
    feats_am = extract_ramanujan_features(am_sig, sampling_frequency=fs)
    assert feats_am["dominant_period"] == 4  # Carrier dominates raw/per-DOF periodicity, not 200 Hz envelope

    # 3. Periodic fault impulse train every q_fault=60 samples spreads across harmonic divisors of 60
    impulse_fault = np.zeros(n_len, dtype=np.float64)
    for idx in range(0, n_len, 60):
        decay = np.arange(min(15, n_len - idx), dtype=np.float64)
        impulse_fault[idx : idx + len(decay)] += 2.0 * np.exp(-0.35 * decay) * np.sin(
            2.0 * math.pi * 2400.0 * decay / fs
        )
    feats_imp = extract_ramanujan_features(impulse_fault, sampling_frequency=fs)
    assert feats_imp["periodic_energy_ratio"] > 0.99
    # Energy spreads across divisors of 60 rather than remaining 100% in S_60
    assert feats_imp["normalized_energy_distribution"][60] < 0.5

    # 4. Frequency-modulated signal stays inside repeating divisors only when modulation period divides N
    fm_sig = np.sin(2.0 * math.pi * 120.0 * t + 1.5 * np.sin(2.0 * math.pi * 100.0 * t))
    feats_fm = extract_ramanujan_features(fm_sig, sampling_frequency=fs)
    assert feats_fm["periodic_energy_ratio"] > 0.99


def test_audit_4096_sample_unsupported_period_caveats():
    # N = 4096 = 2^12 cannot isolate q = 100 (120 Hz at 12000 Hz)
    fs = 12000.0
    n_len = 4096
    t = np.arange(n_len, dtype=np.float64) / fs
    sig_120hz = 0.8 * np.sin(2.0 * math.pi * 120.0 * t) + 0.22 * np.sin(2.0 * math.pi * 360.0 * t)

    cov = assess_divisor_coverage(
        n_len,
        candidate_periods=[100, 64],
        candidate_frequencies=[120.0, 187.5],
        sampling_frequency=fs,
    )
    assert cov.unsupported_periods == (100,)
    assert cov.supported_periods == (64,)

    feats_4096 = extract_ramanujan_features(sig_120hz, sampling_frequency=fs)
    # Almost all energy leaks into q = 4096 rather than repeating divisors (q <= 2048)
    assert feats_4096["periodic_energy_ratio"] < 0.05
    assert feats_4096["dominant_energy_period"] == 4096
    # Phase 3 refinement: unsupported leakage yields inconclusive status, dominant_period=None,
    # and isotropic strength < 1.0 (while preserving legacy raw_peak_to_mean_strength > 8.0).
    assert feats_4096["periodicity_status"] == "inconclusive"
    assert feats_4096["dominant_period"] is None
    assert feats_4096["peak_to_mean_strength"] < 1.0
    assert feats_4096["raw_peak_to_mean_strength"] > 8.0

    # Framing to composite N = 3600 (where q = 100 divides N) recovers 120 Hz cleanly
    feats_3600 = extract_ramanujan_features(sig_120hz[:3600], sampling_frequency=fs)
    assert feats_3600["dominant_period"] == 100
    assert math.isclose(feats_3600["dominant_frequency_hz"], 120.0, rel_tol=1e-9)
    assert feats_3600["periodic_energy_ratio"] > 0.99


def test_audit_synthetic_snr_sweep_reproducibility():
    fs = 12000.0
    n_len = 4096
    q_target = 64  # 187.5 Hz divides 4096
    t = np.arange(n_len, dtype=np.float64) / fs
    clean = np.sin(2.0 * math.pi * (fs / q_target) * t)
    sig_power = float(np.mean(clean ** 2))

    # Broadband white noise reference
    noise_rng = np.random.default_rng(12345)
    noise_feats = extract_ramanujan_features(noise_rng.normal(0.0, 1.0, size=n_len), sampling_frequency=fs)

    for snr_db in (20.0, 10.0, 5.0, 0.0, -5.0):
        hits = 0
        ratios = []
        strengths = []
        noise_std = math.sqrt(sig_power / (10.0 ** (snr_db / 10.0)))
        for trial in range(10):
            rng = np.random.default_rng(5000 + int(snr_db) * 100 + trial)
            noisy = clean + rng.normal(0.0, noise_std, size=n_len)
            feats = extract_ramanujan_features(noisy, sampling_frequency=fs)
            if feats["dominant_period"] == q_target:
                hits += 1
            ratios.append(feats["periodic_energy_ratio"])
            strengths.append(feats["peak_to_mean_strength"])

        # Per-DOF energy detects supported q=64 down to -5 dB SNR and separates from white noise
        assert hits == 10
        assert float(np.mean(strengths)) > noise_feats["peak_to_mean_strength"] * 2.5
        assert float(np.mean(ratios)) > noise_feats["periodic_energy_ratio"]
