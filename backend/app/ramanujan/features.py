"""Feature extraction and statistical evidence evaluation for Ramanujan Periodicity Transforms."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence

import numpy as np
from scipy.stats import f as f_distribution

from app.ramanujan.sums import euler_totient
from app.ramanujan.transform import RamanujanDecomposition, finite_rpt

# Minimum repeating-period fraction of AC energy required to consider a period supported.
MIN_PERIODIC_ENERGY_RATIO = 0.05

# Bonferroni-adjusted F-test alpha against an isotropic Gaussian white-noise prior.
EVIDENCE_ALPHA = 0.001


def _resolve_decomposition(
    signal_or_decomp: RamanujanDecomposition | Sequence[float] | np.ndarray,
    sampling_frequency: Optional[float] = None,
) -> RamanujanDecomposition:
    if isinstance(signal_or_decomp, RamanujanDecomposition):
        return signal_or_decomp
    return finite_rpt(signal_or_decomp, sampling_frequency=sampling_frequency, center=True)


def _compute_subspace_f_stat(
    energy_q: float,
    phi_q: int,
    ac_energy: float,
    ac_total_dof: int,
    num_repeating: int,
) -> tuple[float, float]:
    """
    Compute leave-one-out variance ratio F_q and Bonferroni-adjusted p-value under white noise.

    Under x ~ N(0, sigma^2 I), E_q / sigma^2 ~ chi2(phi_q) is independent of
    (E_AC - E_q) / sigma^2 ~ chi2(N - 1 - phi_q), so:
        F_q = (E_q / phi_q) / ((E_AC - E_q) / (N - 1 - phi_q)) ~ F(phi_q, N - 1 - phi_q).
    """
    bg_dof = ac_total_dof - phi_q
    if ac_energy <= 0.0 or bg_dof <= 0:
        return 0.0, 1.0

    bg_energy = max(0.0, ac_energy - energy_q)
    if bg_energy <= 1e-15 * ac_energy:
        return 1e12, 0.0

    f_stat = (energy_q / float(phi_q)) / (bg_energy / float(bg_dof))
    raw_p = float(f_distribution.sf(f_stat, phi_q, bg_dof))
    bonf_p = min(1.0, raw_p * max(1, num_repeating))
    return float(f_stat), float(bonf_p)


def extract_ramanujan_features(
    signal_or_decomp: RamanujanDecomposition | Sequence[float] | np.ndarray,
    sampling_frequency: Optional[float] = None,
    *,
    min_periodic_energy_ratio: float = MIN_PERIODIC_ENERGY_RATIO,
    evidence_alpha: float = EVIDENCE_ALPHA,
) -> Dict[str, object]:
    """
    Extract mathematically normalized periodicity and subspace energy features from an RPT decomposition.

    Separates repeating integer-period subspaces (2 <= q <= N // 2) from the full-length
    aperiodic/residual subspace (q = N) so unsupported-period leakage into S_N does not
    masquerade as a strong repeating periodicity. Evaluates subspace peaks against an
    exact F-test white-noise prior before reporting a detected dominant period.
    """
    decomp = _resolve_decomposition(signal_or_decomp, sampling_frequency=sampling_frequency)
    fs = sampling_frequency if sampling_frequency is not None else decomp.sampling_frequency

    if fs is not None:
        fs_val = float(fs)
        if not math.isfinite(fs_val) or fs_val <= 0:
            raise ValueError("Sampling frequency must be positive and finite.")
    else:
        fs_val = None

    if not (0.0 <= min_periodic_energy_ratio <= 1.0):
        raise ValueError("min_periodic_energy_ratio must be in [0.0, 1.0].")
    if not (0.0 < evidence_alpha <= 1.0):
        raise ValueError("evidence_alpha must be in (0.0, 1.0].")

    n_val = decomp.signal_length
    dc_energy = float(decomp.subspace_energies.get(1, 0.0))
    ac_divisors = [q for q in decomp.divisors if q >= 2]
    ac_energies = {q: float(decomp.subspace_energies[q]) for q in ac_divisors}
    ac_energy = float(sum(ac_energies.values()))
    ac_total_dof = max(1, n_val - 1)

    phis = {q: euler_totient(q) for q in ac_divisors}
    per_dof_energy = {
        q: ac_energies[q] / float(phis[q])
        for q in ac_divisors
    }

    if ac_energy > 0.0:
        normalized_distribution = {q: energy / ac_energy for q, energy in ac_energies.items()}
    else:
        normalized_distribution = {q: 0.0 for q in ac_divisors}

    # Strictly repeating divisors have >= 2 complete cycles inside N (exclude q = N).
    repeating_divisors = [q for q in ac_divisors if q <= n_val // 2]
    full_length_period = n_val if n_val >= 2 else None
    full_length_residual_energy = (
        float(ac_energies[n_val]) if full_length_period is not None and n_val in ac_energies else 0.0
    )
    repeating_energy = float(sum(ac_energies[q] for q in repeating_divisors))

    if ac_energy > 0.0:
        periodic_energy_ratio = float(repeating_energy / ac_energy)
        full_length_residual_ratio = float(full_length_residual_energy / ac_energy)
    else:
        periodic_energy_ratio = 0.0
        full_length_residual_ratio = 0.0

    # White-noise reference prior w_q = phi(q) / (N - 1) across AC subspaces.
    white_noise_prior = {
        q: float(phis[q] / float(ac_total_dof))
        for q in ac_divisors
    }
    white_noise_repeating_ratio = float(
        sum(white_noise_prior[q] for q in repeating_divisors)
    )

    isotropic_ac_floor = float(ac_energy / float(ac_total_dof)) if ac_energy > 0.0 else 0.0
    enrichment_ratios = {
        q: float(per_dof_energy[q] / isotropic_ac_floor) if isotropic_ac_floor > 0.0 else 0.0
        for q in ac_divisors
    }

    # Evaluate statistical significance strictly across repeating subspaces (q <= N // 2).
    repeating_f_stats: Dict[int, float] = {}
    repeating_p_values: Dict[int, float] = {}
    significant_repeating: List[int] = []
    for q in repeating_divisors:
        f_stat, bonf_p = _compute_subspace_f_stat(
            energy_q=ac_energies[q],
            phi_q=phis[q],
            ac_energy=ac_energy,
            ac_total_dof=ac_total_dof,
            num_repeating=len(repeating_divisors),
        )
        repeating_f_stats[q] = f_stat
        repeating_p_values[q] = bonf_p
        if ac_energy > 0.0 and bonf_p <= evidence_alpha:
            significant_repeating.append(q)

    # Compute the three entropy metrics for comparative scientific transparency:
    #   1. raw_energy_entropy: Shannon entropy of E_q / E_AC across all D_AC (dimension-biased).
    #   2. dimension_normalized_entropy: Shannon entropy of E_q / phi(q) across D_rep.
    #   3. reference_normalized_entropy: 1 - D_KL(p || w) / max_KL relative to w_q = phi(q)/(N-1).
    if ac_energy > 0.0 and ac_divisors:
        if len(ac_divisors) > 1:
            raw_sum = -sum(
                prob * math.log(prob)
                for prob in normalized_distribution.values()
                if prob > 0.0
            )
            raw_energy_entropy = float(raw_sum / math.log(len(ac_divisors)))
        else:
            raw_energy_entropy = 0.0

        rep_per_dof_sum = sum(per_dof_energy[q] for q in repeating_divisors)
        if not repeating_divisors:
            # Prime or ultra-short signal: no repeating divisors can be resolved.
            dimension_normalized_entropy = 1.0
        elif len(repeating_divisors) == 1:
            dimension_normalized_entropy = 0.0 if rep_per_dof_sum > 0.0 else 1.0
        elif rep_per_dof_sum > 0.0:
            dim_probs = [per_dof_energy[q] / rep_per_dof_sum for q in repeating_divisors]
            dim_sum = -sum(p * math.log(p) for p in dim_probs if p > 0.0)
            dimension_normalized_entropy = float(dim_sum / math.log(len(repeating_divisors)))
        else:
            dimension_normalized_entropy = 1.0

        kl_div = float(
            sum(
                normalized_distribution[q] * math.log(normalized_distribution[q] / white_noise_prior[q])
                for q in ac_divisors
                if normalized_distribution[q] > 0.0 and white_noise_prior[q] > 0.0
            )
        )
        min_phi = min(phis.values())
        max_kl = math.log(float(ac_total_dof) / float(min_phi)) if ac_total_dof > min_phi else 0.0
        reference_normalized_entropy = (
            float(max(0.0, min(1.0, 1.0 - (kl_div / max_kl))))
            if max_kl > 0.0
            else 0.0
        )

        # Complementary strength metrics:
        #   * peak_to_mean_strength: max_{D_rep}(E_q / phi(q)) / (E_AC / (N - 1))
        #     (measures repeating subspace strength against full isotropic AC energy floor;
        #      prevents S_N leakage from inflating peakiness).
        #   * repeating_peak_to_mean_strength: intra-D_rep peak / mean of E_q / phi(q).
        #   * raw_peak_to_mean_strength: legacy all-D_AC peak / mean of E_q / phi(q).
        if repeating_divisors:
            rep_strengths = [per_dof_energy[q] for q in repeating_divisors]
            max_rep_strength = max(rep_strengths)
            mean_rep_strength = sum(rep_strengths) / len(rep_strengths)
            peak_to_mean_strength = float(max_rep_strength / isotropic_ac_floor)
            repeating_peak_to_mean_strength = (
                float(max_rep_strength / mean_rep_strength) if mean_rep_strength > 0.0 else 0.0
            )
        else:
            peak_to_mean_strength = 0.0
            repeating_peak_to_mean_strength = 0.0

        all_strengths = list(per_dof_energy.values())
        mean_all_strength = sum(all_strengths) / len(all_strengths)
        raw_peak_to_mean_strength = (
            float(max(all_strengths) / mean_all_strength) if mean_all_strength > 0.0 else 0.0
        )

        # Candidate summaries regardless of evidence status (for transparent comparison).
        dominant_energy_period = max(ac_divisors, key=lambda q: (ac_energies[q], -q))
        dominant_repeating_energy_period = (
            max(repeating_divisors, key=lambda q: (ac_energies[q], -q))
            if repeating_divisors
            else None
        )
        max_subspace_energy_ratio = float(normalized_distribution[dominant_energy_period])

        if not repeating_divisors:
            periodicity_status = "unavailable"
            dominant_period = None
            dominant_statistical_period = None
            dominant_energy_ratio = 0.0
            dominant_frequency_hz = None
            evidence_note = (
                f"No repeating integer divisors exist for N={n_val} (2 <= q <= {n_val // 2}); "
                "all AC energy resides in the full-length subspace."
            )
        elif periodic_energy_ratio < min_periodic_energy_ratio or not significant_repeating:
            periodicity_status = "inconclusive"
            dominant_period = None
            dominant_statistical_period = None
            dominant_energy_ratio = 0.0
            dominant_frequency_hz = None
            best_candidate = max(repeating_divisors, key=lambda q: (per_dof_energy[q], -q))
            evidence_note = (
                f"Insufficient repeating-period evidence (repeating_energy_ratio={periodic_energy_ratio:.4f}, "
                f"best candidate q={best_candidate} Bonferroni p={repeating_p_values[best_candidate]:.3e}); "
                "signal resembles broadband noise or unsupported-period leakage into S_N."
            )
        else:
            periodicity_status = "detected"
            dominant_period = max(
                significant_repeating,
                key=lambda q: (per_dof_energy[q], ac_energies[q], -q),
            )
            dominant_statistical_period = min(
                significant_repeating,
                key=lambda q: (repeating_p_values[q], -repeating_f_stats[q], q),
            )
            dominant_energy_ratio = float(normalized_distribution[dominant_period])
            dominant_frequency_hz = float(fs_val / dominant_period) if fs_val is not None else None
            evidence_note = (
                f"Significant repeating periodicity detected at q={dominant_period} "
                f"(enrichment={enrichment_ratios[dominant_period]:.2f}x noise floor, "
                f"Bonferroni p={repeating_p_values[dominant_period]:.3e})."
            )
    else:
        periodicity_status = "unavailable"
        raw_energy_entropy = 0.0
        dimension_normalized_entropy = 0.0
        kl_div = 0.0
        reference_normalized_entropy = 0.0
        peak_to_mean_strength = 0.0
        repeating_peak_to_mean_strength = 0.0
        raw_peak_to_mean_strength = 0.0
        dominant_energy_period = None
        dominant_repeating_energy_period = None
        dominant_period = None
        dominant_statistical_period = None
        dominant_energy_ratio = 0.0
        max_subspace_energy_ratio = 0.0
        dominant_frequency_hz = None
        evidence_note = (
            "Signal has zero oscillatory (AC) energy; periodicity features are unavailable."
        )

    ranked_periodicities = top_periodicities(
        ac_energies=ac_energies,
        normalized_distribution=normalized_distribution,
        per_dof_energy=per_dof_energy,
        enrichment_ratios=enrichment_ratios,
        f_stats=repeating_f_stats,
        p_values=repeating_p_values,
        allowed_periods=repeating_divisors,
        sampling_frequency=fs_val,
        top_k=min(5, len(repeating_divisors)),
    )

    return {
        "signal_length": n_val,
        "periodicity_status": periodicity_status,
        "evidence_note": evidence_note,
        "total_energy": float(decomp.total_energy),
        "dc_energy": dc_energy,
        "ac_energy": ac_energy,
        "repeating_energy": repeating_energy,
        "full_length_residual_period": full_length_period,
        "full_length_residual_energy": full_length_residual_energy,
        "full_length_residual_ratio": full_length_residual_ratio,
        "subspace_energies": {int(q): float(e) for q, e in decomp.subspace_energies.items()},
        "normalized_energy_distribution": normalized_distribution,
        "per_dof_energy": per_dof_energy,
        "enrichment_ratios": enrichment_ratios,
        "white_noise_prior": white_noise_prior,
        "white_noise_repeating_ratio": white_noise_repeating_ratio,
        "dominant_period": dominant_period,
        "dominant_statistical_period": dominant_statistical_period,
        "dominant_repeating_energy_period": dominant_repeating_energy_period,
        "dominant_energy_period": dominant_energy_period,
        "dominant_frequency_hz": dominant_frequency_hz,
        "dominant_energy_ratio": dominant_energy_ratio,
        "max_subspace_energy_ratio": max_subspace_energy_ratio,
        "periodic_energy_ratio": periodic_energy_ratio,
        "periodicity_entropy": dimension_normalized_entropy,
        "dimension_normalized_entropy": dimension_normalized_entropy,
        "raw_energy_entropy": raw_energy_entropy,
        "reference_normalized_entropy": reference_normalized_entropy,
        "white_noise_kl_divergence": kl_div,
        "peak_to_mean_strength": peak_to_mean_strength,
        "repeating_peak_to_mean_strength": repeating_peak_to_mean_strength,
        "raw_peak_to_mean_strength": raw_peak_to_mean_strength,
        "top_periodicities": ranked_periodicities,
        "limitation_note": decomp.coverage.limitation_note,
    }


def top_periodicities(
    *,
    ac_energies: Dict[int, float],
    normalized_distribution: Dict[int, float],
    per_dof_energy: Dict[int, float],
    enrichment_ratios: Optional[Dict[int, float]] = None,
    f_stats: Optional[Dict[int, float]] = None,
    p_values: Optional[Dict[int, float]] = None,
    allowed_periods: Optional[Sequence[int]] = None,
    sampling_frequency: Optional[float] = None,
    top_k: int = 5,
) -> List[Dict[str, object]]:
    """
    Return the top-k repeating AC Ramanujan subspaces ranked by per-degree-of-freedom energy.

    When `allowed_periods` is omitted, defaults to excluding the full-length subspace if
    max(ac_energies) equals the sum of dimensions, or callers pass repeating divisors explicitly.
    """
    if top_k < 1 or not ac_energies:
        return []

    candidate_keys = list(allowed_periods) if allowed_periods is not None else list(ac_energies.keys())
    if not candidate_keys:
        return []

    ranked = sorted(
        candidate_keys,
        key=lambda q: (per_dof_energy[q], ac_energies[q], -q),
        reverse=True,
    )[:top_k]

    results: List[Dict[str, object]] = []
    for q in ranked:
        p_val = p_values.get(q) if p_values is not None else None
        results.append(
            {
                "period": int(q),
                "subspace_dimension": int(euler_totient(q)),
                "energy": float(ac_energies[q]),
                "normalized_energy": float(normalized_distribution[q]),
                "per_dof_energy": float(per_dof_energy[q]),
                "enrichment_ratio": float(enrichment_ratios[q]) if enrichment_ratios is not None else None,
                "f_statistic": float(f_stats[q]) if f_stats is not None and q in f_stats else None,
                "p_value_bonferroni": float(p_val) if p_val is not None else None,
                "is_significant": bool(p_val is not None and p_val <= EVIDENCE_ALPHA),
                "frequency_hz": float(sampling_frequency / q) if sampling_frequency is not None else None,
            }
        )
    return results
