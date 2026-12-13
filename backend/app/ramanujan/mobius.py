"""Number-theoretic utilities supporting Ramanujan Periodicity Transforms."""

from __future__ import annotations

import math
from typing import Dict, List


def validate_positive_integer(value: int, name: str = "n") -> int:
    """Validate that an input is a strict integer greater than or equal to 1."""
    if isinstance(value, bool) or not isinstance(value, (int,)):
        # Accept NumPy integer scalars cleanly while rejecting booleans/floats.
        if hasattr(value, "__index__") and not isinstance(value, (bool, float)):
            try:
                int_val = value.__index__()
            except Exception as exc:
                raise TypeError(f"'{name}' must be an integer, got {type(value).__name__}.") from exc
        else:
            raise TypeError(f"'{name}' must be an integer, got {type(value).__name__}.")
    else:
        int_val = int(value)

    if int_val < 1:
        raise ValueError(f"'{name}' must be a positive integer (>= 1), got {int_val}.")
    return int_val


def prime_factors(n: int) -> Dict[int, int]:
    """
    Compute the prime factorization of a positive integer n via trial division.

    Returns a dictionary mapping each prime factor p to its positive exponent e
    such that n = prod(p ** e). For n = 1, returns an empty dictionary.
    """
    value = validate_positive_integer(n, "n")
    factors: Dict[int, int] = {}

    # Factor out 2 first so remaining trial divisors can step by 2.
    while value % 2 == 0:
        factors[2] = factors.get(2, 0) + 1
        value //= 2

    divisor = 3
    while divisor * divisor <= value:
        while value % divisor == 0:
            factors[divisor] = factors.get(divisor, 0) + 1
            value //= divisor
        divisor += 2

    if value > 1:
        factors[value] = factors.get(value, 0) + 1

    return factors


def mobius(n: int) -> int:
    """
    Evaluate the Möbius function μ(n) for a positive integer n.

    Definition:
        μ(1) = 1
        μ(n) = 0      if n is divisible by the square of a prime (p^2 | n)
        μ(n) = (-1)^r if n is the product of r distinct primes
    """
    value = validate_positive_integer(n, "n")
    if value == 1:
        return 1

    factors = prime_factors(value)
    for exponent in factors.values():
        if exponent > 1:
            return 0

    return -1 if (len(factors) % 2 == 1) else 1


def divisors(n: int) -> List[int]:
    """Return the sorted list of all positive divisors of n."""
    value = validate_positive_integer(n, "n")
    low: List[int] = []
    high: List[int] = []

    limit = math.isqrt(value)
    for candidate in range(1, limit + 1):
        if value % candidate == 0:
            low.append(candidate)
            complement = value // candidate
            if complement != candidate:
                high.append(complement)

    return low + high[::-1]
