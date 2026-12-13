"""Finite-duration Ramanujan Periodicity Transform (RPT) decomposition and validation.

Mathematical specification:
For a finite 1D signal x in R^N, the classic finite-duration RPT decomposes x
into mutually orthogonal components x_q = P_q^{(N)} x across exact divisors q | N:

    x = sum_{q | N} x_q,     ||x||_2^2 = sum_{q | N} ||x_q||_2^2,

where each subspace S_q has dimension phi(q) and sum_{q | N} phi(q) = N.

Limitation:
Classic finite-duration RPT resolves ONLY integer periods q that divide N.
Periods q !| N (and non-integer periods fs / f) cannot be represented orthogonally
by a single fixed-length N basis; their energy distributes across the divisor
subspaces of N (particularly high-dimensional divisors such as q = N).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Literal, Optional, Sequence

import numpy as np

from app.ramanujan.mobius import divisors, prime_factors, validate_positive_integer
from app.ramanujan.subspaces import (
    AUTO_BASIS_GRAM_MAX_LENGTH,
    project_onto_subspace,
)

TransformMethod = Literal["auto", "basis_gram", "folded", "fft"]

# Tolerance used when checking whether fs / f is effectively an integer period.
INTEGER_PERIOD_TOLERANCE = 1e-6


@dataclass(frozen=True)
class DivisorCoverageReport:
    """Diagnostic report describing divisor-of-N period coverage and limitations."""

    signal_length: int
    divisors: tuple[int, ...]
    is_prime_length: bool
    is_prime_power_length: bool
    supported_periods: tuple[int, ...]
    unsupported_periods: tuple[int, ...]
    supported_frequencies_hz: tuple[float, ...]
    unsupported_frequencies_hz: tuple[float, ...]
    limitation_note: str


@dataclass(frozen=True)
class RamanujanDecomposition:
    """Result of a finite-duration Ramanujan Periodicity Transform on a length-N signal."""

    signal_length: int
    divisors: tuple[int, ...]
    components: Dict[int, np.ndarray]
    subspace_energies: Dict[int, float]
    total_energy: float
    mean_removed: float
    reconstructed: np.ndarray
    residual: np.ndarray
    reconstruction_error: float
    energy_conservation_error: float
    method: str
    sampling_frequency: Optional[float]
    coverage: DivisorCoverageReport

    def to_dict(self, *, include_arrays: bool = False) -> dict:
        """Convert decomposition metrics (and optionally signal arrays) to plain Python types."""
        payload = {
            "signal_length": self.signal_length,
            "divisors": list(self.divisors),
            "subspace_energies": {int(k): float(v) for k, v in self.subspace_energies.items()},
            "total_energy": float(self.total_energy),
            "mean_removed": float(self.mean_removed),
            "reconstruction_error": float(self.reconstruction_error),
            "energy_conservation_error": float(self.energy_conservation_error),
            "method": self.method,
            "sampling_frequency": self.sampling_frequency,
            "coverage": {
                "signal_length": self.coverage.signal_length,
                "divisors": list(self.coverage.divisors),
                "is_prime_length": self.coverage.is_prime_length,
                "is_prime_power_length": self.coverage.is_prime_power_length,
                "supported_periods": list(self.coverage.supported_periods),
                "unsupported_periods": list(self.coverage.unsupported_periods),
                "supported_frequencies_hz": list(self.coverage.supported_frequencies_hz),
                "unsupported_frequencies_hz": list(self.coverage.unsupported_frequencies_hz),
                "limitation_note": self.coverage.limitation_note,
            },
        }
        if include_arrays:
            payload["components"] = {int(k): v.tolist() for k, v in self.components.items()}
            payload["reconstructed"] = self.reconstructed.tolist()
            payload["residual"] = self.residual.tolist()
        return payload


def validate_signal(signal: Sequence[float] | np.ndarray, *, min_length: int = 1) -> np.ndarray:
    """
    Validate and normalize a 1D real finite vibration signal into a float64 NumPy array.

    Rejects empty signals, non-1D inputs, complex/non-numeric data, and NaN or Inf values.
    """
    if signal is None:
        raise ValueError("Signal must not be None.")

    raw = np.asarray(signal)
    if np.iscomplexobj(raw):
        raise ValueError("Signal must contain real-valued samples, not complex values.")

    try:
        arr = np.asarray(raw, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("Signal must contain numeric values convertible to float64.") from exc

    if arr.ndim != 1:
        raise ValueError(f"Signal must be one-dimensional (1D), got shape {arr.shape}.")

    min_len = validate_positive_integer(min_length, "min_length")
    if arr.size == 0:
        raise ValueError("Signal must not be empty.")
    if arr.size < min_len:
        raise ValueError(f"Signal length must be at least {min_len}, got {arr.size}.")

    if not np.all(np.isfinite(arr)):
        raise ValueError("Signal contains NaN or infinite values.")

    return arr


def assess_divisor_coverage(
    signal_length: int,
    *,
    candidate_periods: Optional[Iterable[int]] = None,
    candidate_frequencies: Optional[Iterable[float]] = None,
    sampling_frequency: Optional[float] = None,
) -> DivisorCoverageReport:
    """
    Report which periods/frequencies are exactly representable under finite-duration RPT.

    Any candidate integer period q with q !| N, or frequency f whose sample period
    fs / f is non-integer or does not divide N, is flagged as unsupported.
    """
    n_val = validate_positive_integer(signal_length, "signal_length")
    divs = tuple(divisors(n_val))
    div_set = set(divs)
    factors = prime_factors(n_val)
    is_prime = len(divs) == 2
    is_prime_power = len(factors) == 1

    supported_periods: List[int] = []
    unsupported_periods: List[int] = []
    if candidate_periods is not None:
        for p in candidate_periods:
            p_val = validate_positive_integer(p, "candidate_period")
            if p_val in div_set:
                supported_periods.append(p_val)
            else:
                unsupported_periods.append(p_val)

    supported_freqs: List[float] = []
    unsupported_freqs: List[float] = []
    if candidate_frequencies is not None:
        if sampling_frequency is None or not np.isfinite(sampling_frequency) or sampling_frequency <= 0:
            raise ValueError(
                "A positive finite sampling_frequency is required to evaluate candidate_frequencies."
            )
        for freq in candidate_frequencies:
            freq_val = float(freq)
            if not np.isfinite(freq_val) or freq_val <= 0:
                raise ValueError(f"Candidate frequency must be positive and finite, got {freq}.")
            sample_period = float(sampling_frequency) / freq_val
            rounded_period = round(sample_period)
            if (
                rounded_period >= 1
                and abs(sample_period - rounded_period) <= INTEGER_PERIOD_TOLERANCE
                and rounded_period in div_set
            ):
                supported_freqs.append(freq_val)
            else:
                unsupported_freqs.append(freq_val)

    notes: List[str] = [
        f"Classic finite-duration RPT for N={n_val} orthogonally resolves only the "
        f"{len(divs)} integer divisors of N."
    ]
    if is_prime:
        notes.append(
            f"N={n_val} is prime; only q=1 (DC) and q={n_val} (full-record subspace) divide N, "
            "so no repeating sub-periods can be separated."
        )
    elif is_prime_power:
        only_prime = next(iter(factors))
        notes.append(
            f"N={n_val} is a prime power ({only_prime}^{factors[only_prime]}); non-power-of-{only_prime} "
            "periods do not divide N and cannot be isolated in this orthogonal basis."
        )
    if unsupported_periods:
        notes.append(
            f"Unsupported period(s) {unsupported_periods} do not divide N={n_val}; their energy "
            "leaks across divisor subspaces rather than appearing at an exact period peak."
        )
    if unsupported_freqs:
        notes.append(
            f"Unsupported frequency(ies) {unsupported_freqs} Hz do not map to integer divisors of N={n_val}."
        )

    return DivisorCoverageReport(
        signal_length=n_val,
        divisors=divs,
        is_prime_length=is_prime,
        is_prime_power_length=is_prime_power,
        supported_periods=tuple(supported_periods),
        unsupported_periods=tuple(unsupported_periods),
        supported_frequencies_hz=tuple(supported_freqs),
        unsupported_frequencies_hz=tuple(unsupported_freqs),
        limitation_note=" ".join(notes),
    )


def _decompose_via_fft(signal_arr: np.ndarray, divs: Sequence[int]) -> Dict[int, np.ndarray]:
    """
    Exact O(N log N + |divisors(N)| * N log N) finite-duration RPT via DFT divisor partition.

    Every length-N DFT bin k in {0, ..., N - 1} belongs to a unique Ramanujan subspace
    S_q^{(N)} with exact period q = N / gcd(k, N). Grouping bins by q and applying ifft
    is algebraically identical to orthogonal projection P_q^{(N)} x = T_q (T_q^T T_q)^{-1} T_q^T x.
    """
    n_val = signal_arr.shape[0]
    spectrum = np.fft.fft(signal_arr)
    bin_indices = np.arange(n_val, dtype=np.int64)
    bin_periods = n_val // np.gcd(bin_indices, n_val)

    components: Dict[int, np.ndarray] = {}
    for q in divs:
        masked = np.where(bin_periods == q, spectrum, 0.0 + 0.0j)
        components[q] = np.fft.ifft(masked).real
    return components


def finite_rpt(
    signal: Sequence[float] | np.ndarray,
    *,
    sampling_frequency: Optional[float] = None,
    center: bool = False,
    method: TransformMethod = "auto",
    candidate_periods: Optional[Iterable[int]] = None,
    candidate_frequencies: Optional[Iterable[float]] = None,
) -> RamanujanDecomposition:
    """
    Compute the exact finite-duration Ramanujan Periodicity Transform of a 1D signal.

    Args:
        signal: 1D real finite signal of length N >= 1.
        sampling_frequency: Optional sampling rate in Hz for coverage metadata.
        center: If True, subtract the sample mean prior to decomposition (q=1 energy becomes 0).
        method:
            * "auto": Uses exact "basis_gram" for N <= 256 and exact "fft" for N > 256.
            * "basis_gram": Solves P_q x = T_q (T_q^T T_q)^{-1} T_q^T x explicitly per divisor.
            * "folded": Uses period-q block folding + primitive DFT mask per divisor.
            * "fft": Uses full-length DFT divisor-bin partitioning (O(N log N) exact equivalence).
        candidate_periods: Optional integer periods to check against divisor-of-N support.
        candidate_frequencies: Optional frequencies (Hz) to check against divisor-of-N support.

    Returns:
        RamanujanDecomposition containing orthogonal components x_q, energies, residual,
        reconstruction error, and divisor-coverage diagnostics.
    """
    arr = validate_signal(signal, min_length=1)

    if sampling_frequency is not None:
        fs = float(sampling_frequency)
        if not math.isfinite(fs) or fs <= 0:
            raise ValueError("Sampling frequency must be a positive finite number.")
    else:
        fs = None

    mean_removed = float(np.mean(arr)) if center else 0.0
    working = arr - mean_removed if center else arr

    n_val = int(working.shape[0])
    divs = divisors(n_val)

    resolved_method = method
    if method == "auto":
        resolved_method = "basis_gram" if n_val <= AUTO_BASIS_GRAM_MAX_LENGTH else "fft"

    if resolved_method in ("basis_gram", "folded"):
        components = {
            q: project_onto_subspace(working, q, method=resolved_method)
            for q in divs
        }
    elif resolved_method == "fft":
        components = _decompose_via_fft(working, divs)
    else:
        raise ValueError(
            f"Unsupported transform method '{method}'. Expected 'auto', 'basis_gram', 'folded', or 'fft'."
        )

    subspace_energies = {q: float(np.dot(comp, comp)) for q, comp in components.items()}
    total_energy = float(np.dot(working, working))

    reconstructed = np.zeros(n_val, dtype=np.float64)
    for comp in components.values():
        reconstructed += comp

    residual = working - reconstructed
    reconstruction_error = float(np.linalg.norm(residual))
    energy_sum = float(sum(subspace_energies.values()))
    energy_conservation_error = abs(total_energy - energy_sum)

    coverage = assess_divisor_coverage(
        n_val,
        candidate_periods=candidate_periods,
        candidate_frequencies=candidate_frequencies,
        sampling_frequency=fs,
    )

    return RamanujanDecomposition(
        signal_length=n_val,
        divisors=tuple(divs),
        components=components,
        subspace_energies=subspace_energies,
        total_energy=total_energy,
        mean_removed=mean_removed,
        reconstructed=reconstructed,
        residual=residual,
        reconstruction_error=reconstruction_error,
        energy_conservation_error=energy_conservation_error,
        method=resolved_method,
        sampling_frequency=fs,
        coverage=coverage,
    )


def reconstruct_signal(decomposition: RamanujanDecomposition) -> np.ndarray:
    """Reconstruct the finite-length signal by summing all orthogonal subspace components."""
    reconstructed = np.zeros(decomposition.signal_length, dtype=np.float64)
    for comp in decomposition.components.values():
        reconstructed += comp
    return reconstructed


def reconstruction_residual(
    signal: Sequence[float] | np.ndarray,
    decomposition: RamanujanDecomposition,
) -> np.ndarray:
    """Compute the pointwise residual r = x_working - sum_{q | N} x_q."""
    arr = validate_signal(signal, min_length=1)
    if arr.shape[0] != decomposition.signal_length:
        raise ValueError(
            f"Signal length {arr.shape[0]} does not match decomposition length {decomposition.signal_length}."
        )
    working = arr - decomposition.mean_removed
    return working - reconstruct_signal(decomposition)
