"""Euler's totient function and Ramanujan sums."""

from __future__ import annotations

import math
from typing import Optional

import numpy as np

from app.ramanujan.mobius import mobius, prime_factors, validate_positive_integer


def _validate_integer(value: int, name: str = "n") -> int:
    """Validate that an input is any integer (positive, zero, or negative)."""
    if isinstance(value, bool):
        raise TypeError(f"'{name}' must be an integer, got bool.")
    if isinstance(value, int):
        return int(value)
    if hasattr(value, "__index__") and not isinstance(value, float):
        return int(value.__index__())
    raise TypeError(f"'{name}' must be an integer, got {type(value).__name__}.")


def euler_totient(n: int) -> int:
    """
    Compute Euler's totient function φ(n) for positive integer n.

    φ(n) counts integers k in {1, ..., n} with gcd(k, n) = 1, computed exactly
    using the product formula:
        φ(n) = n * prod_{p | n} (1 - 1 / p).
    """
    value = validate_positive_integer(n, "n")
    if value == 1:
        return 1

    result = value
    for prime in prime_factors(value):
        result -= result // prime
    return result


def ramanujan_sum_direct(q: int, n: int) -> complex:
    """
    Evaluate the Ramanujan sum c_q(n) using the direct complex-exponential definition:

        c_q(n) = sum_{1 <= k <= q, gcd(k, q) = 1} exp(2πi k n / q).

    This implementation is primarily intended as an independent mathematical
    reference against the exact integer-valued Hölder formula in `ramanujan_sum`.
    """
    q_val = validate_positive_integer(q, "q")
    n_val = _validate_integer(n, "n")

    phase_step = 2.0 * math.pi * (n_val % q_val) / q_val
    total = 0.0 + 0.0j
    for k in range(1, q_val + 1):
        if math.gcd(k, q_val) == 1:
            angle = phase_step * k
            total += complex(math.cos(angle), math.sin(angle))
    return total


def ramanujan_sum(q: int, n: int) -> int:
    """
    Evaluate the exact integer-valued Ramanujan sum c_q(n) via Hölder's formula:

        c_q(n) = μ(q / g) * φ(q) / φ(q / g),   where g = gcd(q, |n|).

    Because φ(q / g) always divides φ(q) when g | q, the result is an exact
    integer without trigonometric floating-point rounding error.
    """
    q_val = validate_positive_integer(q, "q")
    n_val = _validate_integer(n, "n")

    g = math.gcd(q_val, abs(n_val))
    quotient = q_val // g
    mu_term = mobius(quotient)
    if mu_term == 0:
        return 0

    phi_q = euler_totient(q_val)
    phi_quotient = euler_totient(quotient)
    return mu_term * (phi_q // phi_quotient)


def ramanujan_sum_sequence(q: int, length: Optional[int] = None) -> np.ndarray:
    """
    Generate the q-periodic sequence [c_q(0), c_q(1), ..., c_q(length - 1)].

    Exploits q-periodicity (c_q(n + q) = c_q(n)) and even symmetry
    (c_q(r) = c_q(q - r)) so only floor(q / 2) + 1 distinct values are evaluated
    before vector tiling to the requested length.
    """
    q_val = validate_positive_integer(q, "q")
    out_len = q_val if length is None else validate_positive_integer(length, "length")

    period = np.empty(q_val, dtype=np.int64)
    phi_q = euler_totient(q_val)
    period[0] = phi_q

    half = q_val // 2
    for r in range(1, half + 1):
        g = math.gcd(q_val, r)
        quotient = q_val // g
        mu_term = mobius(quotient)
        val = 0 if mu_term == 0 else mu_term * (phi_q // euler_totient(quotient))
        period[r] = val
        period[q_val - r] = val

    if out_len == q_val:
        return period
    if out_len < q_val:
        return period[:out_len].copy()

    repeats = (out_len + q_val - 1) // q_val
    return np.tile(period, repeats)[:out_len]
