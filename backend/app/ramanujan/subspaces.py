"""Ramanujan subspaces, integer basis matrices, Gram matrices, and orthogonal projectors.

Mathematical background (Vaidyanathan & Tenneti, IEEE TSP 2014, Part I & Part II):
For a positive integer period q, the Ramanujan subspace S_q of length-N signals
(defined under the finite-duration constraint q | N) has dimension phi(q) and is
spanned by the integer-valued basis matrix T_q in Z^{N x phi(q)}:

    (T_q)_{n, l} = c_q((n - l) mod q),   n in {0, ..., N-1},  l in {0, ..., phi(q)-1}.

Note:
    * For q >= 3, the full q circular shifts are linearly dependent because
      rank(S_q) = phi(q) < q; the first phi(q) shifts form a true full-column-rank basis.
    * The Gram matrix G_q = T_q^T T_q in Z^{phi(q) x phi(q)} is symmetric and
      positive definite.
    * The orthogonal projection matrix onto S_q in R^N is:
          P_q = T_q (T_q^T T_q)^{-1} T_q^T = (1 / N) * B_q^{(N)},
      where (B_q^{(N)})_{m, n} = c_q((m - n) mod q) is the N x N periodic extension.
    * The simplified formula B_q / q is ONLY valid when N = q (single period) or when
      applied to a period-q folded block average, never to arbitrary un-folded signals of
      length N != q or non-divisors q !| N.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Literal, Optional, Tuple

import numpy as np

from app.ramanujan.mobius import validate_positive_integer
from app.ramanujan.sums import euler_totient, ramanujan_sum_sequence

ProjectionMethod = Literal["auto", "basis_gram", "folded"]

MAX_CACHED_MATRIX_SIGNAL_LENGTH = 512
AUTO_BASIS_GRAM_MAX_LENGTH = 256


def validate_period_divisor(q: int, signal_length: int) -> Tuple[int, int]:
    """
    Validate that period q divides signal_length under finite-duration RPT rules.

    Returns (q_int, length_int). Raises ValueError if q does not divide signal_length.
    """
    q_val = validate_positive_integer(q, "q")
    n_val = validate_positive_integer(signal_length, "signal_length")

    if n_val % q_val != 0:
        raise ValueError(
            f"Period q={q_val} does not divide signal length N={n_val}. "
            "Classic finite-duration RPT orthogonal subspaces are defined only for divisors q | N."
        )
    return q_val, n_val


def ramanujan_basis_matrix(q: int, signal_length: Optional[int] = None) -> np.ndarray:
    """
    Construct the integer basis matrix T_q of shape (N, phi(q)) spanning S_q.

    Args:
        q: Period divisor (>= 1).
        signal_length: Signal length N (defaults to q). Must satisfy q | N.

    Returns:
        2D int64 array of shape (N, phi(q)) where column l (0 <= l < phi(q)) is
        c_q((n - l) mod q) for sample index n in {0, ..., N - 1}.
    """
    q_val = validate_positive_integer(q, "q")
    n_val = q_val if signal_length is None else validate_period_divisor(q_val, signal_length)[1]

    phi_q = euler_totient(q_val)
    c_period = ramanujan_sum_sequence(q_val, q_val)

    row_idx = np.arange(q_val, dtype=np.int64)[:, None]
    col_idx = np.arange(phi_q, dtype=np.int64)[None, :]
    single_period_basis = c_period[(row_idx - col_idx) % q_val]

    repeats = n_val // q_val
    if repeats == 1:
        return single_period_basis
    return np.tile(single_period_basis, (repeats, 1))


def ramanujan_circulant_matrix(q: int, signal_length: Optional[int] = None) -> np.ndarray:
    """
    Construct the N x N symmetric circulant matrix B_q^{(N)} with entries c_q((m - n) mod q).

    Requires q | N. Note that P_q = B_q^{(N)} / N (not / q when N != q).
    """
    q_val = validate_positive_integer(q, "q")
    n_val = q_val if signal_length is None else validate_period_divisor(q_val, signal_length)[1]

    c_period = ramanujan_sum_sequence(q_val, q_val)
    row_idx = np.arange(n_val, dtype=np.int64)[:, None]
    col_idx = np.arange(n_val, dtype=np.int64)[None, :]
    return c_period[(row_idx - col_idx) % q_val]


def gram_matrix(basis_matrix: np.ndarray) -> np.ndarray:
    """
    Compute the Gram matrix G = T^T T of a basis matrix T of shape (N, k).

    Returns a square symmetric matrix of shape (k, k).
    """
    arr = np.asarray(basis_matrix)
    if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ValueError("Basis matrix must be a non-empty 2D array.")
    return arr.T @ arr


def _derive_projector_from_basis(q_val: int, n_val: int) -> np.ndarray:
    """Derive P_q = T_q (T_q^T T_q)^{-1} T_q^T directly from the basis and Gram matrix."""
    basis = ramanujan_basis_matrix(q_val, n_val).astype(np.float64, copy=False)
    gram = gram_matrix(basis)

    try:
        solved = np.linalg.solve(gram, basis.T)
    except np.linalg.LinAlgError:
        solved, _, _, _ = np.linalg.lstsq(gram, basis.T, rcond=None)

    projector = basis @ solved
    # Enforce exact floating-point symmetry to eliminate ~1e-16 transpose asymmetry.
    return 0.5 * (projector + projector.T)


@lru_cache(maxsize=32)
def _cached_projection_matrix(q_val: int, n_val: int) -> np.ndarray:
    projector = _derive_projector_from_basis(q_val, n_val)
    projector.setflags(write=False)
    return projector


def projection_matrix(q: int, signal_length: int, *, use_cache: bool = True) -> np.ndarray:
    """
    Build the orthogonal projection matrix P_q^{(N)} in R^{N x N} onto subspace S_q.

    Derived explicitly via P_q = T_q (T_q^T T_q)^{-1} T_q^T from the integer Ramanujan
    basis matrix T_q and its Gram matrix G_q = T_q^T T_q. Strictly requires q | N.

    Returns a writable float64 copy of shape (N, N). For large N, prefer
    `project_onto_subspace` to avoid O(N^2) dense matrix allocation.
    """
    q_val, n_val = validate_period_divisor(q, signal_length)

    if use_cache and n_val <= MAX_CACHED_MATRIX_SIGNAL_LENGTH:
        return _cached_projection_matrix(q_val, n_val).copy()
    return _derive_projector_from_basis(q_val, n_val)


@lru_cache(maxsize=128)
def _primitive_frequency_mask(q_val: int) -> np.ndarray:
    """Boolean mask of length q selecting DFT bins k with gcd(k, q) = 1."""
    mask = np.fromiter(
        (math.gcd(k, q_val) == 1 for k in range(q_val)),
        dtype=bool,
        count=q_val,
    )
    mask.setflags(write=False)
    return mask


def _project_via_basis_gram(signal_arr: np.ndarray, q_val: int) -> np.ndarray:
    """Compute x_q = T_q (T_q^T T_q)^{-1} (T_q^T x) without materializing P_q."""
    basis = ramanujan_basis_matrix(q_val, signal_arr.shape[0]).astype(np.float64, copy=False)
    gram = gram_matrix(basis)
    rhs = basis.T @ signal_arr

    try:
        coords = np.linalg.solve(gram, rhs)
    except np.linalg.LinAlgError:
        coords, _, _, _ = np.linalg.lstsq(gram, rhs, rcond=None)

    return basis @ coords


def _project_via_folding(signal_arr: np.ndarray, q_val: int) -> np.ndarray:
    """
    Exact O(N + q log q) projection onto S_q when q | N via period-q folding.

    Because every row of T_q^{(N)} is q-periodic:
        1. Fold x by averaging across its N / q period-q blocks:
               x_bar[r] = (q / N) * sum_{k=0}^{N/q - 1} x[r + k*q].
        2. Project x_bar in R^q onto S_q^{(q)} by retaining only primitive q-th
           DFT bins (gcd(k, q) = 1), which spans S_q identically to C_q / q.
        3. Tile the length-q projection N / q times back to length N.
    """
    n_val = signal_arr.shape[0]
    if q_val == 1:
        return np.full(n_val, float(np.mean(signal_arr)), dtype=np.float64)

    repeats = n_val // q_val
    folded = signal_arr.reshape(repeats, q_val).mean(axis=0)

    spectrum = np.fft.fft(folded)
    mask = _primitive_frequency_mask(q_val)
    filtered = np.where(mask, spectrum, 0.0 + 0.0j)
    projected_period = np.fft.ifft(filtered).real

    if repeats == 1:
        return projected_period
    return np.tile(projected_period, repeats)


def project_onto_subspace(
    signal: np.ndarray,
    q: int,
    *,
    method: ProjectionMethod = "auto",
) -> np.ndarray:
    """
    Project a finite 1D signal x of length N onto the Ramanujan subspace S_q (q | N).

    Args:
        signal: 1D finite real numeric array of length N.
        q: Candidate period divisor satisfying q | N.
        method:
            * "basis_gram": Solve using T_q and its Gram matrix G_q = T_q^T T_q.
            * "folded": Exact O(N + q log q) period-q folding + primitive DFT mask.
            * "auto": Uses "basis_gram" for N <= 256 and "folded" for larger N.

    Returns:
        1D float64 projection vector x_q of length N.
    """
    arr = np.asarray(signal, dtype=np.float64)
    if arr.ndim != 1 or arr.size < 1:
        raise ValueError("Signal must be a non-empty 1D array.")
    if not np.all(np.isfinite(arr)):
        raise ValueError("Signal contains NaN or infinite values.")

    q_val, n_val = validate_period_divisor(q, int(arr.size))

    if method == "basis_gram":
        return _project_via_basis_gram(arr, q_val)
    if method == "folded":
        return _project_via_folding(arr, q_val)
    if method == "auto":
        if n_val <= AUTO_BASIS_GRAM_MAX_LENGTH:
            return _project_via_basis_gram(arr, q_val)
        return _project_via_folding(arr, q_val)

    raise ValueError(
        f"Unsupported projection method '{method}'. Expected 'auto', 'basis_gram', or 'folded'."
    )
