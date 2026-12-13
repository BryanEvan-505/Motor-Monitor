"""Standalone Ramanujan Periodicity Transform (RPT) engine for VYBRIX."""

from app.ramanujan.composite import (
    CompositeWindowCandidate,
    CompositeWindowResult,
    MultiWindowCompositeReport,
    composite_window_rpt,
    generate_smooth_composite_lengths,
    multi_window_composite_rpt,
    select_composite_windows,
)
from app.ramanujan.features import (
    EVIDENCE_ALPHA,
    MIN_PERIODIC_ENERGY_RATIO,
    extract_ramanujan_features,
    top_periodicities,
)
from app.ramanujan.mobius import divisors, mobius, prime_factors, validate_positive_integer
from app.ramanujan.subspaces import (
    gram_matrix,
    project_onto_subspace,
    projection_matrix,
    ramanujan_basis_matrix,
    ramanujan_circulant_matrix,
    validate_period_divisor,
)
from app.ramanujan.sums import (
    euler_totient,
    ramanujan_sum,
    ramanujan_sum_direct,
    ramanujan_sum_sequence,
)
from app.ramanujan.transform import (
    DivisorCoverageReport,
    RamanujanDecomposition,
    assess_divisor_coverage,
    finite_rpt,
    reconstruct_signal,
    reconstruction_residual,
    validate_signal,
)

__all__ = [
    "CompositeWindowCandidate",
    "CompositeWindowResult",
    "DivisorCoverageReport",
    "EVIDENCE_ALPHA",
    "MIN_PERIODIC_ENERGY_RATIO",
    "MultiWindowCompositeReport",
    "RamanujanDecomposition",
    "assess_divisor_coverage",
    "composite_window_rpt",
    "divisors",
    "euler_totient",
    "extract_ramanujan_features",
    "finite_rpt",
    "generate_smooth_composite_lengths",
    "gram_matrix",
    "mobius",
    "multi_window_composite_rpt",
    "prime_factors",
    "project_onto_subspace",
    "projection_matrix",
    "ramanujan_basis_matrix",
    "ramanujan_circulant_matrix",
    "ramanujan_sum",
    "ramanujan_sum_direct",
    "ramanujan_sum_sequence",
    "reconstruct_signal",
    "reconstruction_residual",
    "select_composite_windows",
    "top_periodicities",
    "validate_period_divisor",
    "validate_positive_integer",
    "validate_signal",
]
