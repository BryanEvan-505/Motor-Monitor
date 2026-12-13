"""Mathematical validation suite for the standalone VYBRIX Ramanujan engine."""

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
    gram_matrix,
    mobius,
    prime_factors,
    project_onto_subspace,
    projection_matrix,
    ramanujan_basis_matrix,
    ramanujan_circulant_matrix,
    ramanujan_sum,
    ramanujan_sum_direct,
    ramanujan_sum_sequence,
    reconstruct_signal,
    reconstruction_residual,
)


# ---------------------------------------------------------------------------
# Test 1: Number-theoretic functions (Mobius, Euler's totient, divisors)
# ---------------------------------------------------------------------------


def test_mobius_known_values_and_identity():
    expected = {
        1: 1,
        2: -1,
        3: -1,
        4: 0,
        5: -1,
        6: 1,
        7: -1,
        8: 0,
        9: 0,
        10: 1,
        12: 0,
        15: 1,
        30: -1,
    }
    for n, val in expected.items():
        assert mobius(n) == val

    # Fundamental Mobius inversion identity: sum_{d | n} mu(d) == 1 iff n == 1 else 0
    for n in range(1, 61):
        divisor_sum = sum(mobius(d) for d in divisors(n))
        assert divisor_sum == (1 if n == 1 else 0)


def test_euler_totient_known_values_and_gauss_identity():
    expected = {1: 1, 2: 1, 3: 2, 4: 2, 5: 4, 6: 2, 7: 6, 8: 4, 9: 6, 10: 4, 12: 4, 15: 8}
    for n, val in expected.items():
        assert euler_totient(n) == val

    # Gauss identity: sum_{d | n} phi(d) == n
    for n in range(1, 61):
        assert sum(euler_totient(d) for d in divisors(n)) == n


def test_number_theoretic_input_validation():
    assert prime_factors(1) == {}
    assert prime_factors(360) == {2: 3, 3: 2, 5: 1}

    for bad_input in (0, -3):
        with pytest.raises(ValueError):
            mobius(bad_input)
        with pytest.raises(ValueError):
            euler_totient(bad_input)

    for bad_type in (True, 2.5, "6"):
        with pytest.raises(TypeError):
            mobius(bad_type)
        with pytest.raises(TypeError):
            euler_totient(bad_type)


# ---------------------------------------------------------------------------
# Test 2: Ramanujan sums (integer Holder formula vs complex exponential sum)
# ---------------------------------------------------------------------------


def test_ramanujan_sum_known_sequences_and_properties():
    assert ramanujan_sum_sequence(1).tolist() == [1]
    assert ramanujan_sum_sequence(2).tolist() == [1, -1]
    assert ramanujan_sum_sequence(3).tolist() == [2, -1, -1]
    assert ramanujan_sum_sequence(4).tolist() == [2, 0, -2, 0]
    assert ramanujan_sum_sequence(6).tolist() == [2, 1, -1, -2, -1, 1]

    for q in range(1, 25):
        seq = ramanujan_sum_sequence(q)
        assert seq.dtype == np.int64
        assert seq[0] == euler_totient(q)
        if q > 1:
            assert int(np.sum(seq)) == 0
        # Even symmetry c_q(-n) == c_q(n)
        for n in range(1, q):
            assert ramanujan_sum(q, -n) == int(seq[n])
            assert int(seq[q - n]) == int(seq[n])

    # Tiled sequence beyond a single period
    tiled = ramanujan_sum_sequence(6, length=15)
    assert tiled.tolist() == [2, 1, -1, -2, -1, 1, 2, 1, -1, -2, -1, 1, 2, 1, -1]


def test_ramanujan_sum_matches_complex_exponential_definition():
    for q in range(1, 25):
        for n in range(-10, 31):
            direct = ramanujan_sum_direct(q, n)
            exact = ramanujan_sum(q, n)
            assert abs(direct.imag) < 1e-11
            assert abs(direct.real - exact) < 1e-11


# ---------------------------------------------------------------------------
# Test 3: Subspace matrices and orthogonal projection properties
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("signal_length", [6, 12, 24, 30, 36])
def test_projection_matrix_symmetry_idempotence_rank_and_norm(signal_length):
    identity = np.eye(signal_length)
    projector_sum = np.zeros((signal_length, signal_length), dtype=np.float64)

    for q in divisors(signal_length):
        phi_q = euler_totient(q)
        basis = ramanujan_basis_matrix(q, signal_length)
        assert basis.shape == (signal_length, phi_q)
        assert np.linalg.matrix_rank(basis) == phi_q

        gram = gram_matrix(basis)
        assert gram.shape == (phi_q, phi_q)
        assert np.allclose(gram, gram.T)

        P = projection_matrix(q, signal_length)
        assert P.shape == (signal_length, signal_length)
        # Symmetry: P == P^T
        assert np.allclose(P, P.T, atol=1e-12)
        # Idempotence: P^2 == P
        assert np.allclose(P @ P, P, atol=1e-11)
        # Trace and rank equal phi(q)
        assert np.isclose(np.trace(P), phi_q, atol=1e-10)
        assert np.linalg.matrix_rank(P) == phi_q

        # Verify P_q^{(N)} equals B_q^{(N)} / N (NOT B_q^{(N)} / q when q < N)
        B_q = ramanujan_circulant_matrix(q, signal_length).astype(np.float64)
        assert np.allclose(P, B_q / signal_length, atol=1e-11)
        if q < signal_length:
            wrong_scaled = B_q / q
            assert not np.allclose(wrong_scaled @ wrong_scaled, wrong_scaled, atol=1e-6)

        projector_sum += P

    # Resolution of identity: sum_{q | N} P_q == I_N
    assert np.allclose(projector_sum, identity, atol=1e-11)


def test_projection_methods_agree_with_basis_gram_reference():
    rng = np.random.default_rng(123)
    for n_val in (24, 60, 128, 300):
        signal = rng.normal(size=n_val)
        for q in divisors(n_val):
            proj_basis = project_onto_subspace(signal, q, method="basis_gram")
            proj_folded = project_onto_subspace(signal, q, method="folded")
            assert np.allclose(proj_basis, proj_folded, atol=1e-10)
            if n_val <= 128:
                P = projection_matrix(q, n_val)
                assert np.allclose(proj_basis, P @ signal, atol=1e-10)


# ---------------------------------------------------------------------------
# Test 4: Mutual orthogonality across distinct divisor subspaces
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("signal_length", [12, 24, 30, 120])
def test_distinct_divisor_subspaces_are_mutually_orthogonal(signal_length):
    divs = divisors(signal_length)
    if signal_length <= 36:
        projectors = {q: projection_matrix(q, signal_length) for q in divs}
        for q1, q2 in itertools.combinations(divs, 2):
            assert np.allclose(projectors[q1] @ projectors[q2], 0.0, atol=1e-11)

    rng = np.random.default_rng(signal_length)
    signal = rng.normal(loc=2.5, scale=1.7, size=signal_length)
    decomp = finite_rpt(signal)
    for q1, q2 in itertools.combinations(divs, 2):
        inner = float(np.dot(decomp.components[q1], decomp.components[q2]))
        assert abs(inner) < 1e-10


# ---------------------------------------------------------------------------
# Test 5 & Test 6: Signal reconstruction & energy conservation (Parseval)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("signal_length", "method"),
    [
        (31, "basis_gram"),
        (60, "basis_gram"),
        (60, "folded"),
        (60, "fft"),
        (256, "auto"),
        (360, "fft"),
        (4096, "auto"),
    ],
)
def test_finite_rpt_reconstruction_and_energy_conservation(signal_length, method):
    rng = np.random.default_rng(2026 + signal_length)
    # Include non-zero DC, periodic harmonic, and broadband noise
    n_idx = np.arange(signal_length, dtype=np.float64)
    signal = (
        1.75
        + 0.9 * np.sin(2.0 * math.pi * n_idx / max(2, divisors(signal_length)[1]))
        + rng.normal(0.0, 0.4, size=signal_length)
    )

    decomp = finite_rpt(signal, method=method)
    reconstructed = reconstruct_signal(decomp)
    residual = reconstruction_residual(signal, decomp)

    assert np.allclose(reconstructed, signal, atol=1e-10)
    assert np.linalg.norm(residual) < 1e-10
    assert decomp.reconstruction_error < 1e-10
    assert decomp.energy_conservation_error < 1e-9

    # Total energy must match sum of subspace energies
    expected_energy = float(np.dot(signal, signal))
    assert math.isclose(decomp.total_energy, expected_energy, rel_tol=1e-12, abs_tol=1e-12)
    assert math.isclose(
        sum(decomp.subspace_energies.values()),
        expected_energy,
        rel_tol=1e-10,
        abs_tol=1e-10,
    )


def test_all_transform_methods_produce_identical_components():
    rng = np.random.default_rng(77)
    signal = rng.normal(loc=-0.5, scale=1.2, size=120)

    decomp_gram = finite_rpt(signal, method="basis_gram")
    decomp_folded = finite_rpt(signal, method="folded")
    decomp_fft = finite_rpt(signal, method="fft")

    assert decomp_gram.divisors == decomp_folded.divisors == decomp_fft.divisors
    for q in decomp_gram.divisors:
        assert np.allclose(decomp_gram.components[q], decomp_folded.components[q], atol=1e-10)
        assert np.allclose(decomp_gram.components[q], decomp_fft.components[q], atol=1e-10)


# ---------------------------------------------------------------------------
# Test 7: Synthetic periodic signals with periods dividing N
# ---------------------------------------------------------------------------


def test_detects_single_and_multi_period_divisor_signals():
    # Single period q = 12 dividing N = 120 (frequency = 1000 Hz at fs = 12000 Hz)
    n_val = 120
    fs = 12000.0
    n_idx = np.arange(n_val, dtype=np.float64)
    pure_q12 = 1.5 * np.sin(2.0 * math.pi * n_idx / 12.0 + 0.3)

    decomp = finite_rpt(pure_q12, sampling_frequency=fs, center=True)
    features = extract_ramanujan_features(decomp)

    assert features["dominant_period"] == 12
    assert features["dominant_energy_period"] == 12
    assert math.isclose(features["dominant_frequency_hz"], 1000.0, rel_tol=1e-9)
    assert math.isclose(features["dominant_energy_ratio"], 1.0, rel_tol=1e-9)
    assert math.isclose(features["periodic_energy_ratio"], 1.0, rel_tol=1e-9)
    assert features["periodicity_entropy"] < 1e-9

    # Multi-period signal with q1 = 6 and q2 = 15 dividing N = 120
    multi = 1.2 * np.cos(2.0 * math.pi * n_idx / 6.0) + 0.8 * np.sin(2.0 * math.pi * n_idx / 15.0)
    multi_feats = extract_ramanujan_features(multi, sampling_frequency=fs)
    top_periods = {item["period"] for item in multi_feats["top_periodicities"][:2]}
    assert top_periods == {6, 15}
    assert math.isclose(
        multi_feats["normalized_energy_distribution"][6]
        + multi_feats["normalized_energy_distribution"][15],
        1.0,
        rel_tol=1e-9,
    )


def test_detects_supported_period_in_4096_sample_signal():
    # N = 4096 = 2^12 supports power-of-2 periods such as q = 64 (187.5 Hz at 12000 Hz)
    n_val = 4096
    fs = 12000.0
    n_idx = np.arange(n_val, dtype=np.float64)
    signal = 0.6 * np.sin(2.0 * math.pi * n_idx / 64.0)

    feats = extract_ramanujan_features(signal, sampling_frequency=fs)
    assert feats["dominant_period"] == 64
    assert math.isclose(feats["dominant_frequency_hz"], 12000.0 / 64.0, rel_tol=1e-9)
    assert feats["dominant_energy_ratio"] > 0.999


# ---------------------------------------------------------------------------
# Test 8: Noise robustness
# ---------------------------------------------------------------------------


def test_per_dof_strength_identifies_period_under_gaussian_noise():
    rng = np.random.default_rng(999)
    n_val = 4096
    fs = 12000.0
    n_idx = np.arange(n_val, dtype=np.float64)

    clean = 0.8 * np.sin(2.0 * math.pi * n_idx / 64.0)
    noisy = clean + rng.normal(0.0, 0.5, size=n_val)
    pure_noise = rng.normal(0.0, 0.5, size=n_val)

    noisy_feats = extract_ramanujan_features(noisy, sampling_frequency=fs)
    noise_feats = extract_ramanujan_features(pure_noise, sampling_frequency=fs)

    # Even though q=4096 has dimension phi(4096)=2048 and absorbs half the noise energy,
    # per-degree-of-freedom energy (E_q / phi(q)) still peaks sharply at q = 64.
    assert noisy_feats["dominant_period"] == 64
    assert noisy_feats["peak_to_mean_strength"] > noise_feats["peak_to_mean_strength"] * 3.0
    assert noisy_feats["periodicity_entropy"] < noise_feats["periodicity_entropy"]


# ---------------------------------------------------------------------------
# Test 9: Unsupported periods and strict divisor-of-N limitations
# ---------------------------------------------------------------------------


def test_unsupported_non_divisor_periods_are_rejected_and_reported():
    # q = 5 and q = 100 do not divide N = 4096 = 2^12 (120 Hz at 12000 Hz has period 100)
    with pytest.raises(ValueError, match="does not divide"):
        projection_matrix(5, 4096)

    with pytest.raises(ValueError, match="does not divide"):
        project_onto_subspace(np.ones(128), 5)

    coverage_4096 = assess_divisor_coverage(
        4096,
        candidate_periods=[64, 100, 5],
        candidate_frequencies=[187.5, 120.0],
        sampling_frequency=12000.0,
    )
    assert coverage_4096.is_prime_power_length is True
    assert coverage_4096.supported_periods == (64,)
    assert coverage_4096.unsupported_periods == (100, 5)
    assert coverage_4096.supported_frequencies_hz == (187.5,)
    assert coverage_4096.unsupported_frequencies_hz == (120.0,)
    assert "do not divide N=4096" in coverage_4096.limitation_note

    # Prime signal length N = 127 has zero repeating proper divisors
    prime_sig = np.sin(2.0 * math.pi * np.arange(127) / 7.0)
    prime_decomp = finite_rpt(prime_sig, candidate_periods=[7])
    assert prime_decomp.divisors == (1, 127)
    assert prime_decomp.coverage.is_prime_length is True
    assert prime_decomp.coverage.unsupported_periods == (7,)
    assert "is prime" in prime_decomp.coverage.limitation_note

    prime_feats = extract_ramanujan_features(prime_decomp)
    assert prime_feats["periodic_energy_ratio"] == 0.0
    # Prime lengths lack repeating divisors: dominant_period must be unavailable (None),
    # while residual full-length energy remains tracked under q = 127.
    assert prime_feats["periodicity_status"] == "unavailable"
    assert prime_feats["dominant_period"] is None
    assert prime_feats["full_length_residual_period"] == 127
    assert prime_feats["dominant_energy_period"] == 127


def test_signal_validation_rejects_invalid_inputs():
    for bad in ([], [[1.0, 2.0]], [1.0, np.nan, 2.0], [1.0, np.inf, 2.0], [1 + 2j, 3 + 0j], None):
        with pytest.raises(ValueError):
            finite_rpt(bad)

    with pytest.raises(ValueError):
        finite_rpt([1.0, 2.0, 3.0, 4.0], sampling_frequency=-100.0)
