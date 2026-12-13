"""Reproducible Phase 4 integration benchmarks and synthetic anomaly comparison experiments.

Run from `backend/`:
    .\\.venv\\Scripts\\python.exe examples\\phase4_integration_experiments.py
"""

from __future__ import annotations

import math
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Callable, Dict, List

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.analysis import analyze_signal  # noqa: E402
from app.anomaly import compare_with_baseline  # noqa: E402
from app.baseline import create_baseline  # noqa: E402

FS = 12000.0
N_SAMPLES = 4096


def _healthy_signal(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(N_SAMPLES, dtype=np.float64) / FS
    return (
        0.8 * np.sin(2.0 * math.pi * 120.0 * t)
        + 0.22 * np.sin(2.0 * math.pi * 360.0 * t)
        + rng.normal(0.0, 0.05, size=N_SAMPLES)
    )


def _evaluate_condition(
    name: str,
    generator: Callable[[int], np.ndarray],
    baseline: Dict,
    n_trials: int = 10,
) -> None:
    td_hits = 0
    fft_hits = 0
    rpt_hits = 0
    comb_hits = 0
    runtimes_ms: List[float] = []

    for trial in range(n_trials):
        sig = generator(trial)
        t0 = time.perf_counter()
        analysis = analyze_signal(sig, FS)
        anomaly = compare_with_baseline(analysis, baseline)
        runtimes_ms.append((time.perf_counter() - t0) * 1000.0)

        if anomaly["time_domain_score"] is not None and anomaly["time_domain_score"] > anomaly["threshold"]:
            td_hits += 1
        if anomaly["frequency_domain_score"] is not None and anomaly["frequency_domain_score"] > anomaly["threshold"]:
            fft_hits += 1
        if anomaly["ramanujan_score"] is not None and anomaly["ramanujan_score"] > anomaly["threshold"]:
            rpt_hits += 1
        if anomaly["status"] == "anomalous":
            comb_hits += 1

    print(
        f"{name:28s} | TD={td_hits/n_trials:.2f} | FFT={fft_hits/n_trials:.2f} | "
        f"RPT={rpt_hits/n_trials:.2f} | Combined={comb_hits/n_trials:.2f} | "
        f"med={np.median(runtimes_ms):6.1f} ms"
    )


def main() -> None:
    print("=== VYBRIX Phase 4 Integrated Anomaly & Performance Benchmark (N=4096, fs=12000 Hz) ===\n")

    # Measure baseline creation runtime and peak traced memory
    healthy_recs = [
        {"filename": f"healthy_{i}.csv", "signal": _healthy_signal(seed=10 + i)}
        for i in range(3)
    ]
    tracemalloc.start()
    t_base0 = time.perf_counter()
    baseline = create_baseline(healthy_recs, "vibration", FS)
    base_ms = (time.perf_counter() - t_base0) * 1000.0
    _, base_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    tracemalloc.start()
    t_an0 = time.perf_counter()
    sample_analysis = analyze_signal(_healthy_signal(seed=999), FS)
    _ = compare_with_baseline(sample_analysis, baseline)
    an_ms = (time.perf_counter() - t_an0) * 1000.0
    _, an_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(
        f"Baseline creation (3x4096): {base_ms:.1f} ms | peak traced mem={base_peak_bytes / (1024*1024):.2f} MiB\n"
        f"Single analyze+compare (4096): {an_ms:.1f} ms | peak traced mem={an_peak_bytes / (1024*1024):.2f} MiB\n"
    )

    t = np.arange(N_SAMPLES, dtype=np.float64) / FS

    def _periodic_harmonic_anomaly(trial: int) -> np.ndarray:
        # Add 240 Hz sub-harmonic while keeping RMS matched (~0.59) to isolate periodicity change
        rng = np.random.default_rng(1000 + trial)
        raw = 0.65 * np.sin(2 * math.pi * 120.0 * t) + 0.50 * np.sin(2 * math.pi * 240.0 * t)
        raw = raw * (0.585 / float(np.std(raw))) + rng.normal(0, 0.05, N_SAMPLES)
        return raw

    def _multi_periodic(trial: int) -> np.ndarray:
        rng = np.random.default_rng(2000 + trial)
        return 0.6 * np.sin(2 * math.pi * 120.0 * t) + 0.5 * np.cos(2 * math.pi * 187.5 * t) + rng.normal(0, 0.05, N_SAMPLES)

    def _impulsive_bursts(trial: int) -> np.ndarray:
        sig = _healthy_signal(3000 + trial)
        for idx in range(0, N_SAMPLES, 60):
            decay = np.arange(min(12, N_SAMPLES - idx), dtype=np.float64)
            sig[idx : idx + len(decay)] += 0.9 * np.exp(-0.4 * decay) * np.sin(2 * math.pi * 2400.0 * decay / FS)
        return sig

    def _matched_rms_noise(trial: int) -> np.ndarray:
        return np.random.default_rng(4000 + trial).normal(0.0, 0.59, size=N_SAMPLES)

    def _am_modulated(trial: int) -> np.ndarray:
        rng = np.random.default_rng(5000 + trial)
        return (0.6 + 0.4 * np.sin(2 * math.pi * 120.0 * t)) * np.sin(2 * math.pi * 3000.0 * t) + rng.normal(0, 0.05, N_SAMPLES)

    def _fm_modulated(trial: int) -> np.ndarray:
        rng = np.random.default_rng(6000 + trial)
        return 0.8 * np.sin(2 * math.pi * 120.0 * t + 1.5 * np.sin(2 * math.pi * 40.0 * t)) + rng.normal(0, 0.05, N_SAMPLES)

    def _unsupported_period(trial: int) -> np.ndarray:
        rng = np.random.default_rng(7000 + trial)
        return 0.8 * np.sin(2 * math.pi * 137.0 * t) + rng.normal(0, 0.05, N_SAMPLES)

    print("Detection rates across 10 seeded trials per condition (status == 'anomalous'):")
    _evaluate_condition("healthy_baseline_fp_check", lambda i: _healthy_signal(900 + i), baseline)
    _evaluate_condition("rms_increase_anomaly", lambda i: 1.8 * _healthy_signal(1100 + i), baseline)
    _evaluate_condition("matched_rms_periodic_shift", _periodic_harmonic_anomaly, baseline)
    _evaluate_condition("multi_periodic_120+187.5", _multi_periodic, baseline)
    _evaluate_condition("impulsive_periodic_bursts", _impulsive_bursts, baseline)
    _evaluate_condition("matched_rms_gaussian_noise", _matched_rms_noise, baseline)
    _evaluate_condition("am_modulated_3000c_120m", _am_modulated, baseline)
    _evaluate_condition("fm_modulated_120c_40m", _fm_modulated, baseline)
    _evaluate_condition("unsupported_137hz_period", _unsupported_period, baseline)


if __name__ == "__main__":
    main()
