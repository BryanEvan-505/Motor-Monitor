"""Composite-window Ramanujan Periodicity Transform analysis for arbitrary signal lengths.

Classic finite-duration RPT over length N resolves only periods q dividing N. When N
has sparse divisor coverage (e.g., prime lengths or prime-power lengths such as N = 4096 = 2^12),
evaluating overlapping composite-length windows allows RPT subspaces to isolate repeating
periodicities whose periods do not divide N, while carefully tracking sample coverage so
overlapping samples are never silently dropped or treated as independent observations.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Literal, Optional, Sequence, Tuple

import numpy as np

from app.ramanujan.features import (
    EVIDENCE_ALPHA,
    MIN_PERIODIC_ENERGY_RATIO,
    _compute_subspace_f_stat,
    extract_ramanujan_features,
)
from app.ramanujan.mobius import divisors, validate_positive_integer
from app.ramanujan.sums import euler_totient
from app.ramanujan.transform import finite_rpt, validate_signal

MIN_COMPOSITE_SIGNAL_LENGTH = 24
DEFAULT_HOP_RATIO = 0.5
SMOOTH_PRIMES = (2, 3, 5, 7)
FREQUENCY_INTEGER_PERIOD_TOLERANCE = 1e-4

SelectionMode = Literal["blind_discovery", "candidate_guided"]


@dataclass(frozen=True)
class CompositeWindowCandidate:
    """Candidate composite window specification and its theoretical period coverage."""

    window_length: int
    divisors: tuple[int, ...]
    coverage_score: float
    covered_probe_periods: int
    total_probe_periods: int
    matched_target_periods: tuple[int, ...]


@dataclass(frozen=True)
class CompositeWindowResult:
    """Windowed RPT evaluation result for a single composite window length W."""

    analysis_status: str
    selection_mode: SelectionMode
    window_length: int
    hop_length: int
    window_count: int
    effective_independent_windows: float
    overlap_redundancy_factor: float
    total_samples: int
    analyzed_samples: int
    excluded_samples: int
    sample_coverage_ratio: float
    tail_window_aligned: bool
    sampling_frequency: Optional[float]
    periodicity_status: str
    dominant_period: Optional[int]
    dominant_statistical_period: Optional[int]
    dominant_frequency_hz: Optional[float]
    periodic_energy_ratio: float
    full_length_residual_ratio: float
    dimension_normalized_entropy: float
    raw_energy_entropy: float
    reference_normalized_entropy: float
    peak_to_mean_strength: float
    best_p_value_bonferroni: float
    evidence_note: str
    top_periodicities: List[Dict[str, object]]
    divisors: tuple[int, ...]


@dataclass(frozen=True)
class MultiWindowCompositeReport:
    """Consolidated multi-window composite RPT analysis report."""

    analysis_status: str
    selection_mode: SelectionMode
    total_samples: int
    sampling_frequency: Optional[float]
    evaluated_window_lengths: tuple[int, ...]
    best_window_result: Optional[CompositeWindowResult]
    window_results: tuple[CompositeWindowResult, ...]
    requested_periods: tuple[int, ...]
    supported_candidate_periods: tuple[int, ...]
    unsupported_candidate_periods: tuple[int, ...]
    requested_frequencies_hz: tuple[float, ...]
    supported_candidate_frequencies_hz: tuple[float, ...]
    unsupported_candidate_frequencies_hz: tuple[float, ...]
    coverage_note: str


def generate_smooth_composite_lengths(
    max_length: int,
    min_length: int = MIN_COMPOSITE_SIGNAL_LENGTH,
    *,
    primes: Sequence[int] = SMOOTH_PRIMES,
) -> List[int]:
    """
    Generate sorted B-smooth composite lengths in [min_length, max_length].

    Smooth numbers (products of small primes {2, 3, 5, 7}) possess dense divisor sets
    without hardcoding any fixed frame size such as 3600.
    """
    n_max = validate_positive_integer(max_length, "max_length")
    n_min = validate_positive_integer(min_length, "min_length")
    if n_min > n_max:
        return []

    candidates = {1}
    for prime in primes:
        expanded = set()
        for value in candidates:
            current = value
            while current <= n_max:
                expanded.add(current)
                current *= prime
        candidates = expanded

    return sorted(value for value in candidates if n_min <= value <= n_max)


def select_composite_windows(
    signal_length: int,
    *,
    max_window_lengths: int = 4,
    min_window_ratio: float = 0.45,
    candidate_periods: Optional[Iterable[int]] = None,
    candidate_frequencies: Optional[Iterable[float]] = None,
    sampling_frequency: Optional[float] = None,
    include_full_length_if_composite: bool = True,
) -> Tuple[SelectionMode, List[CompositeWindowCandidate], Dict[str, tuple]]:
    """
    Select composite window lengths via greedy divisor-coverage set cover (blind)
    or exact divisor targeting (candidate-guided).
    """
    n_val = validate_positive_integer(signal_length, "signal_length")
    if n_val < MIN_COMPOSITE_SIGNAL_LENGTH:
        return (
            "blind_discovery",
            [],
            {
                "requested_periods": (),
                "supported_periods": (),
                "unsupported_periods": (),
                "requested_frequencies_hz": (),
                "supported_frequencies_hz": (),
                "unsupported_frequencies_hz": (),
            },
        )

    min_window = max(MIN_COMPOSITE_SIGNAL_LENGTH, min(n_val, int(math.floor(n_val * min_window_ratio))))
    smooth_pool = generate_smooth_composite_lengths(n_val, min_window)
    pool_set = set(smooth_pool)
    if include_full_length_if_composite and len(divisors(n_val)) > 2:
        pool_set.add(n_val)
    candidate_lengths = sorted(pool_set)

    # Parse candidate guidance inputs cleanly.
    req_periods: List[int] = []
    if candidate_periods is not None:
        for p in candidate_periods:
            req_periods.append(validate_positive_integer(p, "candidate_period"))

    req_freqs: List[float] = []
    freq_periods: Dict[float, Optional[int]] = {}
    if candidate_frequencies is not None:
        if sampling_frequency is None or not math.isfinite(sampling_frequency) or sampling_frequency <= 0:
            raise ValueError(
                "sampling_frequency must be positive and finite when candidate_frequencies are provided."
            )
        for freq in candidate_frequencies:
            f_val = float(freq)
            if not math.isfinite(f_val) or f_val <= 0:
                raise ValueError(f"Candidate frequency must be positive and finite, got {freq}.")
            req_freqs.append(f_val)
            period_float = float(sampling_frequency) / f_val
            rounded = round(period_float)
            if rounded >= 2 and abs(period_float - rounded) <= FREQUENCY_INTEGER_PERIOD_TOLERANCE:
                freq_periods[f_val] = int(rounded)
            else:
                freq_periods[f_val] = None

    has_guidance = bool(req_periods or req_freqs)
    selection_mode: SelectionMode = "candidate_guided" if has_guidance else "blind_discovery"

    if has_guidance:
        target_periods = set(req_periods)
        for p_opt in freq_periods.values():
            if p_opt is not None:
                target_periods.add(p_opt)

        # Include valid multiples of feasible target periods inside [min_window, n_val]
        # when smooth numbers do not happen to contain an exotic prime factor (e.g. q=11, 13).
        guided_pool = set(candidate_lengths)
        for target_q in target_periods:
            if 2 <= target_q <= n_val // 2:
                largest_mult = (n_val // target_q) * target_q
                if largest_mult >= max(2 * target_q, MIN_COMPOSITE_SIGNAL_LENGTH):
                    guided_pool.add(largest_mult)
                # Also consider composite multiples scaled by smooth multipliers when feasible.
                for mult in (2, 3, 4, 5, 6, 8, 10, 12):
                    w_cand = target_q * mult
                    if MIN_COMPOSITE_SIGNAL_LENGTH <= w_cand <= n_val:
                        guided_pool.add(w_cand)

        all_guided_lengths = sorted(guided_pool)
        feasible_targets = {q for q in target_periods if 2 <= q <= n_val // 2}

        chosen: List[CompositeWindowCandidate] = []
        uncovered = set(feasible_targets)
        used_lengths = set()

        while len(chosen) < max_window_lengths and uncovered:
            best_score = -1.0
            best_entry: Optional[CompositeWindowCandidate] = None
            for w in all_guided_lengths:
                if w in used_lengths:
                    continue
                matched = tuple(sorted(q for q in feasible_targets if w % q == 0 and q <= w // 2))
                newly_covered = len([q for q in matched if q in uncovered])
                if newly_covered == 0:
                    continue
                # Prefer covering the most target periods while preserving sample retention W / N.
                score = newly_covered + 0.1 * (len(matched)) + 0.05 * (w / n_val)
                if score > best_score:
                    best_score = score
                    best_entry = CompositeWindowCandidate(
                        window_length=w,
                        divisors=tuple(divisors(w)),
                        coverage_score=float(score),
                        covered_probe_periods=len(matched),
                        total_probe_periods=max(1, len(feasible_targets)),
                        matched_target_periods=matched,
                    )
            if best_entry is None:
                break
            chosen.append(best_entry)
            used_lengths.add(best_entry.window_length)
            uncovered.difference_update(best_entry.matched_target_periods)

        # Evaluate coverage classification against selected windows.
        covered_anywhere = set()
        for entry in chosen:
            covered_anywhere.update(entry.matched_target_periods)

        sup_periods = tuple(sorted(p for p in req_periods if p in covered_anywhere))
        unsup_periods = tuple(sorted(p for p in req_periods if p not in covered_anywhere))
        sup_freqs = tuple(
            f for f in req_freqs if freq_periods[f] is not None and freq_periods[f] in covered_anywhere
        )
        unsup_freqs = tuple(
            f for f in req_freqs if freq_periods[f] is None or freq_periods[f] not in covered_anywhere
        )

        return (
            selection_mode,
            chosen,
            {
                "requested_periods": tuple(req_periods),
                "supported_periods": sup_periods,
                "unsupported_periods": unsup_periods,
                "requested_frequencies_hz": tuple(req_freqs),
                "supported_frequencies_hz": sup_freqs,
                "unsupported_frequencies_hz": unsup_freqs,
            },
        )

    # Blind discovery: greedy set cover over repeating integer periods in [2, Q_probe].
    max_probe_period = min(max(30, min_window // 4), 200)
    probe_periods = list(range(2, max_probe_period + 1))
    divisor_sets = {w: tuple(divisors(w)) for w in candidate_lengths}
    repeating_probe_sets = {
        w: {q for q in probe_periods if w % q == 0 and q <= w // 2}
        for w in candidate_lengths
    }

    chosen_blind: List[CompositeWindowCandidate] = []
    uncovered_probes = set(probe_periods)
    used_blind = set()

    while len(chosen_blind) < max_window_lengths and candidate_lengths:
        best_score = -1.0
        best_w: Optional[int] = None
        for w in candidate_lengths:
            if w in used_blind:
                continue
            rep_set = repeating_probe_sets[w]
            # First window prioritizes total coverage + retention; subsequent windows prioritize
            # newly covered integer periods so prime-power gaps (e.g. 2^k vs 5^2 vs 7) are filled.
            gain = len(rep_set & uncovered_probes) if chosen_blind else len(rep_set)
            total_cov = len(rep_set) / float(len(probe_periods))
            gain_ratio = gain / float(len(probe_periods))
            retention = float(w) / float(n_val)
            score = (0.70 * gain_ratio + 0.30 * total_cov) * (0.65 + 0.35 * retention)
            if score > best_score:
                best_score = score
                best_w = w
        if best_w is None or best_score <= 0.0:
            break
        used_blind.add(best_w)
        uncovered_probes.difference_update(repeating_probe_sets[best_w])
        chosen_blind.append(
            CompositeWindowCandidate(
                window_length=best_w,
                divisors=divisor_sets[best_w],
                coverage_score=float(best_score),
                covered_probe_periods=len(repeating_probe_sets[best_w]),
                total_probe_periods=len(probe_periods),
                matched_target_periods=(),
            )
        )

    return (
        selection_mode,
        chosen_blind,
        {
            "requested_periods": (),
            "supported_periods": (),
            "unsupported_periods": (),
            "requested_frequencies_hz": (),
            "supported_frequencies_hz": (),
            "unsupported_frequencies_hz": (),
        },
    )


def _compute_window_starts(
    signal_length: int,
    window_length: int,
    hop_length: int,
    *,
    cover_tail: bool = True,
) -> Tuple[List[int], bool, int, int]:
    """
    Compute sliding window start indices and exact sample coverage accounting.

    Returns (starts, tail_window_aligned, analyzed_samples, excluded_samples).
    """
    if window_length > signal_length:
        raise ValueError(
            f"window_length ({window_length}) must not exceed signal_length ({signal_length})."
        )

    starts = list(range(0, signal_length - window_length + 1, hop_length))
    tail_aligned = False
    last_end = starts[-1] + window_length if starts else 0
    if cover_tail and last_end < signal_length:
        starts.append(signal_length - window_length)
        tail_aligned = True

    covered_mask = np.zeros(signal_length, dtype=bool)
    for start in starts:
        covered_mask[start : start + window_length] = True

    analyzed = int(np.sum(covered_mask))
    excluded = int(signal_length - analyzed)
    return starts, tail_aligned, analyzed, excluded


def composite_window_rpt(
    signal: Sequence[float] | np.ndarray,
    *,
    window_length: int,
    hop_length: Optional[int] = None,
    hop_ratio: float = DEFAULT_HOP_RATIO,
    cover_tail: bool = True,
    sampling_frequency: Optional[float] = None,
    selection_mode: SelectionMode = "blind_discovery",
    min_periodic_energy_ratio: float = MIN_PERIODIC_ENERGY_RATIO,
    evidence_alpha: float = EVIDENCE_ALPHA,
) -> CompositeWindowResult:
    """
    Analyze a 1D signal using overlapping composite-length RPT windows of length W.

    Window-level subspace fractions are averaged across K windows so transient bursts are
    stabilized, while F-test statistical significance is evaluated conservatively against
    single-window degrees of freedom (W - 1) so overlapping samples are never treated as
    independent evidence.
    """
    arr = validate_signal(signal, min_length=1)
    n_val = int(arr.shape[0])
    w_val = validate_positive_integer(window_length, "window_length")
    if w_val > n_val:
        raise ValueError(f"window_length ({w_val}) cannot exceed signal_length ({n_val}).")

    if sampling_frequency is not None:
        fs_val: Optional[float] = float(sampling_frequency)
        if not math.isfinite(fs_val) or fs_val <= 0:
            raise ValueError("Sampling frequency must be positive and finite.")
    else:
        fs_val = None

    if hop_length is not None:
        h_val = validate_positive_integer(hop_length, "hop_length")
    else:
        if not (0.0 < hop_ratio <= 1.0):
            raise ValueError("hop_ratio must be in (0.0, 1.0].")
        h_val = max(1, int(round(w_val * hop_ratio)))

    starts, tail_aligned, analyzed_samples, excluded_samples = _compute_window_starts(
        n_val, w_val, h_val, cover_tail=cover_tail
    )
    window_count = len(starts)
    effective_independent = float(analyzed_samples) / float(w_val)
    redundancy = (
        float(window_count * w_val) / float(analyzed_samples)
        if analyzed_samples > 0
        else 1.0
    )
    coverage_ratio = float(analyzed_samples) / float(n_val)

    divs = tuple(divisors(w_val))
    ac_divs = [q for q in divs if q >= 2]
    rep_divs = [q for q in ac_divs if q <= w_val // 2]
    phis = {q: euler_totient(q) for q in ac_divs}
    ac_total_dof = max(1, w_val - 1)

    norm_dist_acc = {q: 0.0 for q in ac_divs}
    ac_energy_total = 0.0
    raw_h_acc = 0.0
    dim_h_acc = 0.0
    ref_h_acc = 0.0
    rep_ratio_acc = 0.0
    res_ratio_acc = 0.0
    valid_ac_windows = 0

    for start in starts:
        win = arr[start : start + w_val]
        decomp = finite_rpt(win, sampling_frequency=fs_val, center=True)
        feats = extract_ramanujan_features(
            decomp,
            sampling_frequency=fs_val,
            min_periodic_energy_ratio=min_periodic_energy_ratio,
            evidence_alpha=evidence_alpha,
        )
        win_ac = float(feats["ac_energy"])
        if win_ac > 0.0:
            valid_ac_windows += 1
            ac_energy_total += win_ac
            win_norm = feats["normalized_energy_distribution"]
            for q in ac_divs:
                norm_dist_acc[q] += float(win_norm[q])
            raw_h_acc += float(feats["raw_energy_entropy"])
            dim_h_acc += float(feats["dimension_normalized_entropy"])
            ref_h_acc += float(feats["reference_normalized_entropy"])
            rep_ratio_acc += float(feats["periodic_energy_ratio"])
            res_ratio_acc += float(feats["full_length_residual_ratio"])

    if valid_ac_windows == 0 or not ac_divs:
        return CompositeWindowResult(
            analysis_status="unavailable",
            selection_mode=selection_mode,
            window_length=w_val,
            hop_length=h_val,
            window_count=window_count,
            effective_independent_windows=effective_independent,
            overlap_redundancy_factor=redundancy,
            total_samples=n_val,
            analyzed_samples=analyzed_samples,
            excluded_samples=excluded_samples,
            sample_coverage_ratio=coverage_ratio,
            tail_window_aligned=tail_aligned,
            sampling_frequency=fs_val,
            periodicity_status="unavailable",
            dominant_period=None,
            dominant_statistical_period=None,
            dominant_frequency_hz=None,
            periodic_energy_ratio=0.0,
            full_length_residual_ratio=0.0,
            dimension_normalized_entropy=0.0,
            raw_energy_entropy=0.0,
            reference_normalized_entropy=0.0,
            peak_to_mean_strength=0.0,
            best_p_value_bonferroni=1.0,
            evidence_note="Windows contain zero oscillatory (AC) energy.",
            top_periodicities=[],
            divisors=divs,
        )

    avg_norm_dist = {q: norm_dist_acc[q] / float(valid_ac_windows) for q in ac_divs}
    mean_ac_energy = ac_energy_total / float(valid_ac_windows)
    avg_energies = {q: avg_norm_dist[q] * mean_ac_energy for q in ac_divs}
    avg_per_dof = {q: avg_energies[q] / float(phis[q]) for q in ac_divs}
    iso_floor = mean_ac_energy / float(ac_total_dof)
    avg_enrichment = {
        q: float(avg_per_dof[q] / iso_floor) if iso_floor > 0.0 else 0.0
        for q in ac_divs
    }

    mean_rep_ratio = rep_ratio_acc / float(valid_ac_windows)
    mean_res_ratio = res_ratio_acc / float(valid_ac_windows)
    mean_raw_h = raw_h_acc / float(valid_ac_windows)
    mean_dim_h = dim_h_acc / float(valid_ac_windows)
    mean_ref_h = ref_h_acc / float(valid_ac_windows)

    # Conservative significance evaluation using single-window degrees of freedom (never K).
    rep_f_stats: Dict[int, float] = {}
    rep_p_values: Dict[int, float] = {}
    significant_rep: List[int] = []
    for q in rep_divs:
        f_stat, bonf_p = _compute_subspace_f_stat(
            energy_q=avg_energies[q],
            phi_q=phis[q],
            ac_energy=mean_ac_energy,
            ac_total_dof=ac_total_dof,
            num_repeating=len(rep_divs),
        )
        rep_f_stats[q] = f_stat
        rep_p_values[q] = bonf_p
        if bonf_p <= evidence_alpha:
            significant_rep.append(q)

    best_p_bonf = min(rep_p_values.values()) if rep_p_values else 1.0
    if rep_divs:
        peak_to_mean_strength = float(max(avg_per_dof[q] for q in rep_divs) / iso_floor)
    else:
        peak_to_mean_strength = 0.0

    if not rep_divs:
        periodicity_status = "unavailable"
        dom_period = None
        dom_stat_period = None
        dom_freq = None
        evidence_note = f"Window length W={w_val} has no repeating divisors (2 <= q <= {w_val // 2})."
    elif mean_rep_ratio < min_periodic_energy_ratio or not significant_rep:
        periodicity_status = "inconclusive"
        dom_period = None
        dom_stat_period = None
        dom_freq = None
        evidence_note = (
            f"Window length W={w_val} yielded insufficient repeating-period evidence "
            f"(repeating_energy_ratio={mean_rep_ratio:.4f}, min_bonferroni_p={best_p_bonf:.3e})."
        )
    else:
        periodicity_status = "detected"
        dom_period = max(significant_rep, key=lambda q: (avg_per_dof[q], avg_energies[q], -q))
        dom_stat_period = min(significant_rep, key=lambda q: (rep_p_values[q], -rep_f_stats[q], q))
        dom_freq = float(fs_val / dom_period) if fs_val is not None else None
        evidence_note = (
            f"Composite window W={w_val} (K={window_count}, K_eff={effective_independent:.2f}) "
            f"detected period q={dom_period} (enrichment={avg_enrichment[dom_period]:.2f}x, "
            f"Bonferroni p={rep_p_values[dom_period]:.3e})."
        )

    ranked = sorted(
        rep_divs,
        key=lambda q: (avg_per_dof[q], avg_energies[q], -q),
        reverse=True,
    )[: min(5, len(rep_divs))]
    top_entries = [
        {
            "period": int(q),
            "subspace_dimension": int(phis[q]),
            "energy": float(avg_energies[q]),
            "normalized_energy": float(avg_norm_dist[q]),
            "per_dof_energy": float(avg_per_dof[q]),
            "enrichment_ratio": float(avg_enrichment[q]),
            "f_statistic": float(rep_f_stats[q]),
            "p_value_bonferroni": float(rep_p_values[q]),
            "is_significant": bool(rep_p_values[q] <= evidence_alpha),
            "frequency_hz": float(fs_val / q) if fs_val is not None else None,
        }
        for q in ranked
    ]

    return CompositeWindowResult(
        analysis_status="completed",
        selection_mode=selection_mode,
        window_length=w_val,
        hop_length=h_val,
        window_count=window_count,
        effective_independent_windows=effective_independent,
        overlap_redundancy_factor=redundancy,
        total_samples=n_val,
        analyzed_samples=analyzed_samples,
        excluded_samples=excluded_samples,
        sample_coverage_ratio=coverage_ratio,
        tail_window_aligned=tail_aligned,
        sampling_frequency=fs_val,
        periodicity_status=periodicity_status,
        dominant_period=dom_period,
        dominant_statistical_period=dom_stat_period,
        dominant_frequency_hz=dom_freq,
        periodic_energy_ratio=mean_rep_ratio,
        full_length_residual_ratio=mean_res_ratio,
        dimension_normalized_entropy=mean_dim_h,
        raw_energy_entropy=mean_raw_h,
        reference_normalized_entropy=mean_ref_h,
        peak_to_mean_strength=peak_to_mean_strength,
        best_p_value_bonferroni=best_p_bonf,
        evidence_note=evidence_note,
        top_periodicities=top_entries,
        divisors=divs,
    )


def multi_window_composite_rpt(
    signal: Sequence[float] | np.ndarray,
    *,
    sampling_frequency: Optional[float] = None,
    window_lengths: Optional[Sequence[int]] = None,
    max_window_lengths: int = 4,
    hop_ratio: float = DEFAULT_HOP_RATIO,
    cover_tail: bool = True,
    candidate_periods: Optional[Iterable[int]] = None,
    candidate_frequencies: Optional[Iterable[float]] = None,
    min_periodic_energy_ratio: float = MIN_PERIODIC_ENERGY_RATIO,
    evidence_alpha: float = EVIDENCE_ALPHA,
) -> MultiWindowCompositeReport:
    """
    Evaluate finite-duration RPT across multiple justified composite window lengths.

    Supports blind discovery (greedy set cover over smooth composite lengths) as well as
    candidate-guided analysis, without assuming a fixed universal window such as 3600.
    """
    arr = validate_signal(signal, min_length=1)
    n_val = int(arr.shape[0])

    if sampling_frequency is not None:
        fs_val: Optional[float] = float(sampling_frequency)
        if not math.isfinite(fs_val) or fs_val <= 0:
            raise ValueError("Sampling frequency must be positive and finite.")
    else:
        fs_val = None

    if n_val < MIN_COMPOSITE_SIGNAL_LENGTH:
        return MultiWindowCompositeReport(
            analysis_status="insufficient_data",
            selection_mode="candidate_guided"
            if (candidate_periods is not None or candidate_frequencies is not None)
            else "blind_discovery",
            total_samples=n_val,
            sampling_frequency=fs_val,
            evaluated_window_lengths=(),
            best_window_result=None,
            window_results=(),
            requested_periods=(),
            supported_candidate_periods=(),
            unsupported_candidate_periods=(),
            requested_frequencies_hz=(),
            supported_candidate_frequencies_hz=(),
            unsupported_candidate_frequencies_hz=(),
            coverage_note=(
                f"Signal length N={n_val} is below the minimum composite-window length "
                f"({MIN_COMPOSITE_SIGNAL_LENGTH}); insufficient data for composite RPT."
            ),
        )

    if window_lengths is not None:
        resolved_lengths = [validate_positive_integer(w, "window_length") for w in window_lengths]
        if not resolved_lengths:
            raise ValueError("window_lengths must not be empty when explicitly provided.")
        mode: SelectionMode = (
            "candidate_guided"
            if (candidate_periods is not None or candidate_frequencies is not None)
            else "blind_discovery"
        )
        cov_meta = {
            "requested_periods": tuple(candidate_periods or ()),
            "supported_periods": (),
            "unsupported_periods": (),
            "requested_frequencies_hz": tuple(candidate_frequencies or ()),
            "supported_frequencies_hz": (),
            "unsupported_frequencies_hz": (),
        }
    else:
        mode, selected_candidates, cov_meta = select_composite_windows(
            n_val,
            max_window_lengths=max_window_lengths,
            candidate_periods=candidate_periods,
            candidate_frequencies=candidate_frequencies,
            sampling_frequency=fs_val,
        )
        resolved_lengths = [item.window_length for item in selected_candidates]

    if not resolved_lengths:
        return MultiWindowCompositeReport(
            analysis_status="insufficient_data",
            selection_mode=mode,
            total_samples=n_val,
            sampling_frequency=fs_val,
            evaluated_window_lengths=(),
            best_window_result=None,
            window_results=(),
            requested_periods=cov_meta["requested_periods"],
            supported_candidate_periods=cov_meta["supported_periods"],
            unsupported_candidate_periods=cov_meta["unsupported_periods"],
            requested_frequencies_hz=cov_meta["requested_frequencies_hz"],
            supported_candidate_frequencies_hz=cov_meta["supported_frequencies_hz"],
            unsupported_candidate_frequencies_hz=cov_meta["unsupported_frequencies_hz"],
            coverage_note=(
                f"No valid composite windows could be constructed for N={n_val} "
                "satisfying the target period constraints."
            ),
        )

    results = tuple(
        composite_window_rpt(
            arr,
            window_length=w_len,
            hop_ratio=hop_ratio,
            cover_tail=cover_tail,
            sampling_frequency=fs_val,
            selection_mode=mode,
            min_periodic_energy_ratio=min_periodic_energy_ratio,
            evidence_alpha=evidence_alpha,
        )
        for w_len in resolved_lengths
    )

    # Select the window yielding the clearest repeating-period separation above the
    # isotropic white-noise floor (ranking by peak_to_mean_strength and statistical
    # significance avoids bias toward windows with higher baseline noise DOF ratio).
    detected_results = [r for r in results if r.periodicity_status == "detected"]
    if detected_results:
        best_result = max(
            detected_results,
            key=lambda r: (r.peak_to_mean_strength, -r.best_p_value_bonferroni, r.periodic_energy_ratio),
        )
    else:
        best_result = max(
            results,
            key=lambda r: (r.peak_to_mean_strength, r.periodic_energy_ratio),
        )

    note_parts = [
        f"Evaluated {len(results)} composite window length(s) {tuple(resolved_lengths)} "
        f"in {mode} mode over N={n_val} samples."
    ]
    if best_result.periodicity_status == "detected":
        note_parts.append(
            f"Best periodic alignment at W={best_result.window_length}: q={best_result.dominant_period} "
            f"(repeating_energy_ratio={best_result.periodic_energy_ratio:.4f})."
        )
    else:
        note_parts.append(
            f"No window achieved sufficient repeating periodicity ({best_result.periodicity_status}); "
            "signal may be broadband noise, non-oscillatory, or have non-integer/incommensurate periods."
        )
    if cov_meta["unsupported_periods"]:
        note_parts.append(
            f"Unsupported candidate periods {list(cov_meta['unsupported_periods'])} could not be "
            f"covered by composite windows within N={n_val}."
        )
    if cov_meta["unsupported_frequencies_hz"]:
        note_parts.append(
            f"Unsupported candidate frequencies {list(cov_meta['unsupported_frequencies_hz'])} Hz "
            "do not map to representable integer divisor periods within N."
        )

    overall_status = (
        best_result.periodicity_status
        if best_result.periodicity_status != "unavailable"
        else "unavailable"
    )

    return MultiWindowCompositeReport(
        analysis_status=overall_status,
        selection_mode=mode,
        total_samples=n_val,
        sampling_frequency=fs_val,
        evaluated_window_lengths=tuple(resolved_lengths),
        best_window_result=best_result,
        window_results=results,
        requested_periods=cov_meta["requested_periods"],
        supported_candidate_periods=cov_meta["supported_periods"],
        unsupported_candidate_periods=cov_meta["unsupported_periods"],
        requested_frequencies_hz=cov_meta["requested_frequencies_hz"],
        supported_candidate_frequencies_hz=cov_meta["supported_frequencies_hz"],
        unsupported_candidate_frequencies_hz=cov_meta["unsupported_frequencies_hz"],
        coverage_note=" ".join(note_parts),
    )
