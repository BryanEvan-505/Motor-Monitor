"""Standalone demonstration and benchmark script for the VYBRIX Ramanujan engine.

Run from the `backend/` directory:
    .\\.venv\\Scripts\\python.exe examples\\ramanujan_demo.py
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ramanujan import (  # noqa: E402
    assess_divisor_coverage,
    extract_ramanujan_features,
    finite_rpt,
    projection_matrix,
)


def main() -> None:
    print("=== VYBRIX Ramanujan Periodicity Transform (RPT) Standalone Demo ===\n")

    # 1. Exact decomposition & reconstruction on N = 240 with multiple divisor periods
    n_samples = 240
    fs = 12000.0
    n_idx = np.arange(n_samples, dtype=np.float64)
    signal = (
        0.5  # DC offset (q = 1)
        + 1.0 * np.sin(2.0 * math.pi * n_idx / 12.0)  # q = 12 (1000 Hz)
        + 0.6 * np.cos(2.0 * math.pi * n_idx / 20.0)  # q = 20 (600 Hz)
    )

    decomp = finite_rpt(signal, sampling_frequency=fs, center=False)
    features = extract_ramanujan_features(signal, sampling_frequency=fs)

    print(f"Signal length N={n_samples}, sampling_frequency={fs} Hz")
    print(f"Divisors of N ({len(decomp.divisors)}): {list(decomp.divisors)}")
    print(f"Reconstruction L2 error:       {decomp.reconstruction_error:.3e}")
    print(f"Energy conservation error:     {decomp.energy_conservation_error:.3e}")
    print(f"Dominant period (per-DOF):     q={features['dominant_period']} ({features['dominant_frequency_hz']:.1f} Hz)")
    print(f"Periodic energy ratio (q<=N/2): {features['periodic_energy_ratio']:.6f}")
    print("Top Ramanujan subspaces (per-DOF energy):")
    for entry in features["top_periodicities"]:
        print(
            f"  q={entry['period']:4d} | phi={entry['subspace_dimension']:3d} | "
            f"freq={entry['frequency_hz']:7.2f} Hz | norm_E={entry['normalized_energy']:.4f} | "
            f"E/phi={entry['per_dof_energy']:.4f}"
        )

    # 2. Projection matrix verification on N = 12
    P_4 = projection_matrix(4, 12)
    print(f"\nProjector P_4 for N=12: shape={P_4.shape}, trace={np.trace(P_4):.1f}, idempotence_err={np.max(np.abs(P_4 @ P_4 - P_4)):.2e}")

    # 3. Divisor-of-N limitation check on N = 4096 (synthetic CSV length)
    coverage = assess_divisor_coverage(
        4096,
        candidate_periods=[64, 100],
        candidate_frequencies=[187.5, 120.0],
        sampling_frequency=12000.0,
    )
    print("\nDivisor-of-N limitation check for N=4096:")
    print(f"  Supported periods:   {coverage.supported_periods}")
    print(f"  Unsupported periods: {coverage.unsupported_periods}")
    print(f"  Note: {coverage.limitation_note}")

    # 4. Performance benchmark across representative signal lengths
    print("\nPerformance benchmark (median over 5 runs):")
    rng = np.random.default_rng(42)
    for length in (128, 512, 1024, 3600, 4096, 8192):
        test_sig = rng.normal(size=length)
        timings_ms = []
        for _ in range(5):
            t0 = time.perf_counter()
            res = finite_rpt(test_sig, sampling_frequency=12000.0, center=True)
            _ = extract_ramanujan_features(res)
            timings_ms.append((time.perf_counter() - t0) * 1000.0)
        median_ms = float(np.median(timings_ms))
        print(
            f"  N={length:5d} | divisors={len(res.divisors):2d} | method={res.method:10s} | "
            f"median={median_ms:7.3f} ms | recon_err={res.reconstruction_error:.2e}"
        )


if __name__ == "__main__":
    main()
