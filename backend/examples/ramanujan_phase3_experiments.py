"""Reproducible Phase 3 validation experiments comparing Full RPT, Composite-Window RPT, and FFT.

Run from `backend/`:
    .\\.venv\\Scripts\\python.exe examples\\ramanujan_phase3_experiments.py
"""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path
from typing import Dict, List

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.analysis import analyze_signal  # noqa: E402
from app.ramanujan import (  # noqa: E402
    extract_ramanujan_features,
    finite_rpt,
    multi_window_composite_rpt,
    select_composite_windows,
)

FS = 12000.0
N_STD = 4096


def _add_awgn_snr(signal: np.ndarray, snr_db: float, rng: np.random.Generator) -> np.ndarray:
    power = float(np.mean(signal ** 2))
    noise_std = math.sqrt(power / (10.0 ** (snr_db / 10.0)))
    return signal + rng.normal(0.0, noise_std, size=signal.shape[0])


def _freq_close(observed_hz: float | None, target_hz: float, tol_hz: float = 5.0) -> bool:
    return observed_hz is not None and abs(observed_hz - target_hz) <= tol_hz


def main() -> None:
    print("=== VYBRIX Phase 3 Controlled Experiments (N=4096, fs=12000 Hz) ===\n")

    mode, cands, _ = select_composite_windows(N_STD, sampling_frequency=FS)
    print(f"Blind composite windows selected for N={N_STD} (mode={mode}):")
    for c in cands:
        print(
            f"  W={c.window_length:4d} | divisors={len(c.divisors):2d} | "
            f"probe_cov={c.covered_probe_periods}/{c.total_probe_periods} | score={c.coverage_score:.4f}"
        )

    t = np.arange(N_STD, dtype=np.float64) / FS
    rng = np.random.default_rng(20261213)

    sig_120 = np.sin(2.0 * math.pi * 120.0 * t)
    sig_1875 = np.sin(2.0 * math.pi * 187.5 * t)
    sig_multi = 0.8 * np.sin(2.0 * math.pi * 120.0 * t) + 0.5 * np.cos(2.0 * math.pi * 187.5 * t)
    sig_noise = rng.normal(0.0, 1.0, size=N_STD)
    sig_am = (1.0 + 0.7 * np.sin(2.0 * math.pi * 120.0 * t)) * np.sin(2.0 * math.pi * 3000.0 * t)
    sig_fm = np.sin(2.0 * math.pi * 120.0 * t + 1.5 * np.sin(2.0 * math.pi * 40.0 * t))
    sig_unsup = np.sin(2.0 * math.pi * 137.0 * t)  # Period 12000/137 = 87.59 samples (non-integer!)

    # Impulsive fault-like repeating every 100 samples (120 Hz shaft + 200 Hz q=60 fault bursts)
    sig_impulse = 0.6 * np.sin(2.0 * math.pi * 120.0 * t)
    for idx in range(0, N_STD, 60):
        decay = np.arange(min(15, N_STD - idx), dtype=np.float64)
        sig_impulse[idx : idx + len(decay)] += 1.5 * np.exp(-0.35 * decay) * np.sin(
            2.0 * math.pi * 2400.0 * decay / FS
        )

    healthy_like = (
        0.8 * np.sin(2.0 * math.pi * 120.0 * t)
        + 0.22 * np.sin(2.0 * math.pi * 360.0 * t)
        + rng.normal(0.0, 0.05, size=N_STD)
    )
    fault_like = healthy_like + 0.35 * np.sin(2.0 * math.pi * 720.0 * t)
    for idx in range(0, N_STD, 60):
        decay = np.arange(min(12, N_STD - idx), dtype=np.float64)
        fault_like[idx : idx + len(decay)] += 0.9 * np.exp(-0.4 * decay) * np.sin(
            2.0 * math.pi * 2400.0 * decay / FS
        )

    signals: List[tuple[str, np.ndarray]] = [
        ("120Hz_pure", sig_120),
        ("187.5Hz_pure", sig_1875),
        ("multi_120+187.5", sig_multi),
        ("white_noise", sig_noise),
        ("am_3000c_120m", sig_am),
        ("fm_120c_40m", sig_fm),
        ("impulsive_fault", sig_impulse),
        ("unsup_137Hz_nonint", sig_unsup),
        ("healthy_synth", healthy_like),
        ("fault_synth", fault_like),
    ]

    print("\n--- Signal Class Comparison: Full RPT vs Composite RPT vs FFT ---")
    for name, sig in signals:
        t0 = time.perf_counter()
        full_feats = extract_ramanujan_features(sig, sampling_frequency=FS)
        t_full = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        comp_rep = multi_window_composite_rpt(sig, sampling_frequency=FS)
        t_comp = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        fft_res = analyze_signal(sig, FS)
        t_fft = (time.perf_counter() - t2) * 1000.0

        best = comp_rep.best_window_result
        fft_top_f = fft_res["dominant_frequencies"][0]["frequency"] if fft_res["dominant_frequencies"] else None
        print(
            f"{name:19s} | "
            f"Full[st={full_feats['periodicity_status']:12s} q={str(full_feats['dominant_period']):>4s} f={str(round(full_feats['dominant_frequency_hz'],1) if full_feats['dominant_frequency_hz'] else None):>6s} Hdim={full_feats['dimension_normalized_entropy']:.3f} P2M={full_feats['peak_to_mean_strength']:5.2f} {t_full:5.1f}ms] | "
            f"Comp[W={best.window_length:4d} st={comp_rep.analysis_status:12s} q={str(best.dominant_period):>4s} f={str(round(best.dominant_frequency_hz,1) if best.dominant_frequency_hz else None):>6s} Hdim={best.dimension_normalized_entropy:.3f} P2M={best.peak_to_mean_strength:5.2f} {t_comp:5.1f}ms] | "
            f"FFT[f={fft_top_f:6.1f} {t_fft:4.1f}ms]"
        )

    # SNR detection accuracy & false positive rate experiments
    print("\n--- SNR Sweep (20 trials per condition, N=4096, fs=12000 Hz) ---")
    n_trials = 20
    # 1. White-noise false-positive rate (does engine falsely claim status=='detected'?)
    fp_full = 0
    fp_comp = 0
    for trial in range(n_trials):
        wn = np.random.default_rng(7100 + trial).normal(0.0, 1.0, size=N_STD)
        if extract_ramanujan_features(wn, sampling_frequency=FS)["periodicity_status"] == "detected":
            fp_full += 1
        if multi_window_composite_rpt(wn, sampling_frequency=FS).analysis_status == "detected":
            fp_comp += 1
    print(f"White-noise false positive rate (status=='detected'): Full={fp_full/n_trials:.2f} | Composite={fp_comp/n_trials:.2f}")

    # 2. 120 Hz (q=100, non-divisor of 4096) and 187.5 Hz (q=64, divisor of 4096)
    for label, clean_sig, target_f in (
        ("120.0 Hz (q=100 !| 4096)", sig_120, 120.0),
        ("187.5 Hz (q=64   | 4096)", sig_1875, 187.5),
    ):
        print(f"\n  Target: {label}")
        for snr_db in (20, 10, 5, 0, -5):
            hits_full = 0
            hits_comp = 0
            hits_fft = 0
            for trial in range(n_trials):
                trng = np.random.default_rng(9500 + int(target_f * 10) + snr_db * 50 + trial)
                noisy = _add_awgn_snr(clean_sig, snr_db, trng)

                ff = extract_ramanujan_features(noisy, sampling_frequency=FS)
                if ff["periodicity_status"] == "detected" and _freq_close(ff["dominant_frequency_hz"], target_f):
                    hits_full += 1

                cr = multi_window_composite_rpt(noisy, sampling_frequency=FS)
                if cr.analysis_status == "detected" and _freq_close(cr.best_window_result.dominant_frequency_hz, target_f):
                    hits_comp += 1

                ar = analyze_signal(noisy, FS)
                fft_f = ar["dominant_frequencies"][0]["frequency"] if ar["dominant_frequencies"] else None
                if _freq_close(fft_f, target_f):
                    hits_fft += 1

            print(
                f"    SNR={snr_db:3d} dB | Full RPT={hits_full/n_trials:.2f} | "
                f"Composite RPT={hits_comp/n_trials:.2f} | FFT={hits_fft/n_trials:.2f}"
            )


if __name__ == "__main__":
    main()
