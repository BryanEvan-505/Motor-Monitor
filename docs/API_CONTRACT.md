# VYBRIX — API Contract

**Version:** 2.0 (Backward-compatible with v1.0)  
**Status:** Integrated — Conventional + Ramanujan Backend  
**Backend:** FastAPI  
**Frontend:** React + Axios  
**Data format:** JSON responses  
**Request format:** Multipart form data for CSV uploads

---

## 1. Project Overview

VYBRIX is a vibration analysis application designed to identify abnormal vibration patterns in rolling-element bearings.

The application uses a healthy vibration baseline to compare against new recordings.

### Main workflow

1. Upload known healthy vibration recordings.
2. Extract features from the healthy recordings.
3. Generate and save a healthy baseline.
4. Upload a new vibration recording.
5. Compare its features against the baseline.
6. Return signal analysis and anomaly detection results.

---

## 2. Base URL

Development:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

---

## 3. API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/baseline/create` | Create a healthy baseline |
| GET | `/baseline` | Retrieve baseline information |
| POST | `/analyze` | Analyse a new recording |

---

## 4. Endpoint Specifications

### 4.1 Create Healthy Baseline

**Endpoint:** `POST /baseline/create`

**Content-Type:** `multipart/form-data`

#### Request fields

| Field | Type | Required | Description |
|---|---|---|---|
| `files` | CSV file(s) | Yes | Healthy reference recordings |
| `signal_column` | String | Yes | Column containing vibration values |
| `sampling_frequency` | Float | Yes | Sampling frequency in Hz |

Multiple healthy CSV recordings are supported.

#### Successful response — HTTP 200

```json
{
  "success": true,
  "message": "Healthy baseline created successfully",
  "baseline": {
    "schema_version": "2.0",
    "baseline_id": "baseline_001",
    "recordings_used": 5,
    "segments_used": 5,
    "reference_quality": "multi_recording",
    "signal_column": "vibration",
    "sampling_frequency": 12000.0,
    "capabilities": {
      "time_domain": true,
      "frequency_domain": true,
      "ramanujan": true,
      "ramanujan_status": "available",
      "ramanujan_segments_used": 5,
      "ramanujan_note": "Ramanujan periodicity baseline established across 5 segment(s)."
    },
    "feature_groups": {
      "time_domain": {
        "rms": { "median": 0.42, "mad": 0.03 },
        "standard_deviation": { "median": 0.41, "mad": 0.02 },
        "peak_amplitude": { "median": 1.15, "mad": 0.08 },
        "crest_factor": { "median": 2.8, "mad": 0.2 }
      },
      "frequency_domain": {
        "dominant_peak_amplitude": { "median": 0.35, "mad": 0.03 },
        "spectral_centroid": { "median": 420.0, "mad": 25.0 }
      },
      "ramanujan": {
        "rpt_periodic_energy_ratio": { "median": 0.997, "mad": 0.001 },
        "rpt_dimension_normalized_entropy": { "median": 0.015, "mad": 0.003 },
        "rpt_dominant_energy_ratio": { "median": 0.992, "mad": 0.002 },
        "rpt_dominant_frequency_hz": { "median": 120.0, "mad": 0.0 }
      }
    },
    "features": {
      "rms": { "median": 0.42, "mad": 0.03 },
      "standard_deviation": { "median": 0.41, "mad": 0.02 },
      "peak_amplitude": { "median": 1.15, "mad": 0.08 },
      "crest_factor": { "median": 2.8, "mad": 0.2 },
      "dominant_peak_amplitude": { "median": 0.35, "mad": 0.03 },
      "spectral_centroid": { "median": 420.0, "mad": 25.0 },
      "rpt_periodic_energy_ratio": { "median": 0.997, "mad": 0.001 },
      "rpt_dimension_normalized_entropy": { "median": 0.015, "mad": 0.003 },
      "rpt_dominant_energy_ratio": { "median": 0.992, "mad": 0.002 },
      "rpt_dominant_frequency_hz": { "median": 120.0, "mad": 0.0 }
    },
    "created_at": "2026-12-12T10:30:00Z"
  }
}
```

When healthy baseline segments have `periodicity_status != "detected"` (for example, short single-recording windows or broadband/non-periodic reference data), `capabilities.ramanujan` is `false`, `capabilities.ramanujan_status` is `"unavailable"`, and `feature_groups.ramanujan` is `{}` (unavailable periodicity values are never coerced to zero).

---

### 4.2 Retrieve Baseline

**Endpoint:** `GET /baseline`

No request body required.

#### Successful response — baseline exists

```json
{
  "success": true,
  "baseline_exists": true,
  "baseline": {
    "baseline_id": "baseline_001",
    "schema_version": "2.0",
    "recordings_used": 5,
    "segments_used": 5,
    "reference_quality": "multi_recording",
    "signal_column": "vibration",
    "sampling_frequency": 12000.0,
    "capabilities": {
      "time_domain": true,
      "frequency_domain": true,
      "ramanujan": true,
      "ramanujan_status": "available",
      "ramanujan_segments_used": 5,
      "ramanujan_note": "..."
    },
    "created_at": "2026-12-12T10:30:00Z"
  }
}
```

#### Successful response — no baseline exists

```json
{
  "success": true,
  "baseline_exists": false,
  "baseline": null
}
```

---

### 4.3 Analyse New Recording

**Endpoint:** `POST /analyze`

**Content-Type:** `multipart/form-data`

#### Request fields

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | CSV file | Yes | New vibration recording |
| `signal_column` | String | Yes | Column containing vibration values |
| `sampling_frequency` | Float | Yes | Sampling frequency in Hz |

A healthy baseline must exist before this endpoint is called.

#### Successful response — HTTP 200

```json
{
  "success": true,
  "message": "Analysis completed",
  "file_info": {
    "filename": "test_bearing.csv",
    "signal_column": "vibration",
    "sampling_frequency": 12000,
    "total_samples": 5000
  },
  "signal_metrics": {
    "mean": 0.002,
    "rms": 0.52,
    "standard_deviation": 0.51,
    "peak_amplitude": 1.25,
    "peak_to_peak": 2.1,
    "crest_factor": 2.45
  },
  "frequency_features": {
    "dominant_peak_amplitude": 0.12,
    "spectral_centroid": 420.0
  },
  "frequency_spectrum": {
    "frequencies": [0, 10, 20, 30, 40],
    "amplitudes": [0.01, 0.04, 0.12, 0.08, 0.02]
  },
  "dominant_frequencies": [
    {
      "frequency": 20.0,
      "amplitude": 0.12
    }
  ],
  "ramanujan_analysis": {
    "analysis_source": "composite_window",
    "periodicity_status": "detected",
    "evidence_note": "...",
    "dominant_period_samples": 100,
    "dominant_statistical_period_samples": 100,
    "dominant_period_frequency_hz": 120.0,
    "dominant_energy_ratio": 0.995,
    "periodic_energy_ratio": 0.997,
    "dimension_normalized_entropy": 0.018,
    "raw_energy_entropy": 0.025,
    "reference_normalized_entropy": 0.451,
    "peak_to_mean_strength": 89.3,
    "repeating_energy": 8.1,
    "full_length_residual_energy": 798.4,
    "full_length_residual_ratio": 0.003,
    "ac_energy": 806.5,
    "dc_energy": 0.0,
    "total_energy": 806.5,
    "subspace_energies": { "2": 0.01, "4096": 798.4 },
    "normalized_energy_distribution": { "2": 0.00001 },
    "per_dof_energy": { "2": 0.01 },
    "periodicities": [
      {
        "period": 100,
        "subspace_dimension": 40,
        "energy": 700.0,
        "normalized_energy": 0.995,
        "per_dof_energy": 17.5,
        "enrichment_ratio": 89.3,
        "f_statistic": 6500.0,
        "p_value_bonferroni": 0.0,
        "is_significant": true,
        "frequency_hz": 120.0
      }
    ],
    "divisor_coverage": {
      "signal_length": 4096,
      "divisors": [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096],
      "is_prime_length": false,
      "is_prime_power_length": true,
      "limitation_note": "..."
    },
    "full_length_analysis": {
      "periodicity_status": "inconclusive",
      "dominant_period_samples": null
    },
    "window_analysis": {
      "analysis_status": "detected",
      "selection_mode": "blind_discovery",
      "total_samples": 4096,
      "evaluated_window_lengths": [3780, 3600, 4032, 3360],
      "coverage_note": "...",
      "best_window": {
        "window_length": 3600,
        "hop_length": 1800,
        "window_count": 2,
        "effective_independent_windows": 1.1377777777777778,
        "overlap_redundancy_factor": 1.7578125,
        "analyzed_samples": 4096,
        "excluded_samples": 0,
        "sample_coverage_ratio": 1.0,
        "tail_window_aligned": true
      }
    }
  },
  "anomaly": {
    "status": "anomalous",
    "score": 4.2,
    "combined_score": 4.2,
    "score_type": "maximum_robust_z_score",
    "combination_method": "max_sidak_group_robust_z_score",
    "threshold": 3.5,
    "time_domain_score": 1.2,
    "frequency_domain_score": 2.1,
    "ramanujan_score": 4.2,
    "contributing_groups": ["ramanujan"],
    "group_assessments": {
      "time_domain": { "available": true, "status": "normal", "score": 1.2, "feature_count": 4 },
      "frequency_domain": { "available": true, "status": "normal", "score": 2.1, "feature_count": 2 },
      "ramanujan": { "available": true, "status": "anomalous", "score": 4.2, "feature_count": 4 }
    },
    "top_contributing_features": [
      {
        "feature": "rpt_dimension_normalized_entropy",
        "group": "ramanujan",
        "observed_value": 0.298,
        "baseline_median": 0.015,
        "robust_z_score": 4.5
      }
    ],
    "baseline_schema_version": "2.0",
    "baseline_capabilities": {
      "time_domain": true,
      "frequency_domain": true,
      "ramanujan": true,
      "ramanujan_status": "available"
    },
    "assessment_summary": "Abnormal statistical deviation observed in Ramanujan periodicity.",
    "note": "Deviation score exceeds the experimental threshold in Ramanujan periodicity; this is a statistical deviation score, not a failure probability or certified fault diagnosis."
  }
}
```

#### Ramanujan Status Values
- `"detected"` — Repeating divisor period ($2 \le q \le \lfloor W / 2 \rfloor$) achieved `periodic_energy_ratio >= 0.05` and Bonferroni $F$-test $p \le 0.001$.
- `"inconclusive"` — Oscillatory energy exists, but no repeating divisor passed evidence criteria (broadband noise or unsupported period leakage into $S_N$).
- `"unavailable"` — Signal has zero AC energy (zero/constant signal) or lacks repeating divisors (e.g., prime/too short).

---

## 5. Multi-Group Anomaly Detection Rules

The application evaluates three separated feature groups against the healthy baseline:
1. `time_domain` (`rms`, `standard_deviation`, `peak_amplitude`, `crest_factor`)
2. `frequency_domain` (`dominant_peak_amplitude`, `spectral_centroid`)
3. `ramanujan` (`rpt_periodic_energy_ratio`, `rpt_dimension_normalized_entropy`, `rpt_dominant_energy_ratio`, `rpt_dominant_frequency_hz`)

### Baseline & Group Normalization
- Per feature: Median and MAD (`0.6745 * |observed - median| / MAD`).
- Zero-MAD & small-sample scale floors: `max(0.05 * |median|, 1e-6)` when MAD is effectively zero (`max(0.05 * |median|, 0.05)` for `[0, 1]`-bounded Ramanujan ratios/entropy), plus a conservative `2%` minimum relative scale floor (`max(MAD / 0.6745, 0.02 * |median|)`) so small-sample (`n = 3`) MAD collapse on low-noise signals does not trigger false positives on healthy variance.
- **Sidak multiplicity adjustment per group:** Each group's maximum robust z-score is adjusted for its feature count $m_g$ into an equivalent single-feature z-score so a 4-feature group does not dominate a 2-feature group merely from having more features.
- **Combined score:** `combined_score = max(available group scores)`. Correlated FFT and RPT deviations are never arbitrarily summed.
- **Legacy v1.0 baseline compatibility:** Baselines created without `schema_version: "2.0"` / `feature_groups` are explicitly tagged `baseline_schema_version: "1.0"`, `capabilities.ramanujan: false`, and `ramanujan_score: null`; the `ramanujan` group does not contribute unless valid baseline statistics exist.
- **Inconclusive/unavailable test RPT:** If a test recording is `inconclusive` (`ac_energy > 0`) against a Ramanujan-enabled baseline, bounded structural metrics (`rpt_periodic_energy_ratio`, `rpt_dimension_normalized_entropy`, `rpt_dominant_energy_ratio`) are still evaluated while `rpt_dominant_frequency_hz` is skipped (never set to `0.0`). If test RPT is `unavailable`, the `ramanujan` group is excluded from scoring.

Initial experimental threshold:

```text
Robust Z-score threshold = 3.5
```

The threshold must be validated against available recordings.

### Possible anomaly statuses

| Status | Meaning |
|---|---|
| `normal` | Within the healthy reference limits |
| `anomalous` | One or more features exceed the selected threshold |
| `inconclusive` | Data is insufficient or unsuitable for comparison |

**Important:** The anomaly score is a deviation score, not a probability of bearing failure.

---

## 6. Error Response Format

All endpoints must use the same error structure.

```json
{
  "success": false,
  "error": {
    "code": "BASELINE_NOT_FOUND",
    "message": "Create a healthy baseline before analysing recordings."
  }
}
```

### HTTP status codes

| HTTP Status | Error Code | Meaning |
|---|---|---|
| 400 | `INVALID_INPUT` | Missing or invalid fields |
| 404 | `BASELINE_NOT_FOUND` | No healthy baseline exists |
| 413 | `FILE_TOO_LARGE` | File exceeds size limit |
| 422 | `INVALID_SIGNAL_DATA` | Invalid CSV or insufficient numeric samples |
| 500 | `INTERNAL_ERROR` | Unexpected backend error |

---

## 7. Data Validation Rules

1. Only CSV files are accepted.
2. Maximum upload size: 20 MB per file.
3. The selected signal column must contain valid numeric data.
4. At least 16 valid samples are required for initial signal analysis.
5. Sampling frequency must be positive.
6. Baseline and test recordings must use compatible sampling frequencies.
7. Baseline and test recordings should use compatible measurement units and acquisition conditions.
8. Invalid or non-finite samples must be handled before feature extraction.

---

## 8. Feature Definitions

| Feature | Description |
|---|---|
| Mean | Average signal amplitude |
| RMS | Root mean square amplitude |
| Standard deviation | Signal variation |
| Peak amplitude | Maximum absolute amplitude |
| Peak-to-peak | Difference between maximum and minimum |
| Crest factor | Peak amplitude divided by RMS |
| Frequency spectrum | Frequency components and their amplitudes |

The backend is responsible for calculating these values. The frontend only displays them.

---

## 9. Frontend Responsibilities

The frontend must:

1. Upload CSV files using multipart form data.
2. Send the correct signal column and sampling frequency.
3. Display baseline creation status.
4. Retrieve and display baseline information.
5. Display signal metrics.
6. Plot the frequency spectrum.
7. Display anomaly status and score.
8. Display contributing features.
9. Handle API errors and loading states.

The frontend must not independently calculate anomaly scores or modify backend analysis results.

Mock data may be used during frontend development, but it must follow the exact response structures defined in this document.

---

## 10. Backend Responsibilities

The backend must:

1. Validate uploaded CSV files.
2. Extract vibration signals.
3. Calculate signal features.
4. Generate baseline statistics.
5. Persist baseline information locally.
6. Compare new recordings against the saved baseline.
7. Calculate anomaly scores and statuses.
8. Return responses following this contract.
9. Return consistent error responses.

---

## 11. Integration Rules

1. This document is the agreed API contract for VYBRIX v1.
2. Both frontend and backend must follow the same field names and data types.
3. Do not independently rename response fields.
4. Any API format changes must be discussed before implementation.
5. Update this document whenever an agreed API change is made.
6. Test each endpoint using FastAPI Swagger documentation before frontend integration.

---

## 12. MVP Limitations

- One active healthy baseline.
- No user authentication.
- No cloud database.
- Local baseline persistence.
- No real-time hardware monitoring.
- Anomaly screening is experimental and is not certified bearing fault diagnosis.
- Baseline comparisons are meaningful only under compatible measurement conditions.

---

**End of API Contract — VYBRIX v1**