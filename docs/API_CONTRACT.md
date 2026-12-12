# VYBRIX — API Contract

**Version:** 1.0  
**Status:** Agreed — MVP  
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
    "baseline_id": "baseline_001",
    "recordings_used": 5,
    "segments_used": 5,
    "reference_quality": "multi_recording",
    "signal_column": "vibration",
    "sampling_frequency": 12000,
    "features": {
      "rms": {
        "median": 0.42,
        "mad": 0.03
      },
      "standard_deviation": {
        "median": 0.41,
        "mad": 0.02
      },
      "peak_amplitude": {
        "median": 1.15,
        "mad": 0.08
      },
      "crest_factor": {
        "median": 2.8,
        "mad": 0.2
      },
      "dominant_peak_amplitude": {
        "median": 0.35,
        "mad": 0.03
      },
      "spectral_centroid": {
        "median": 420.0,
        "mad": 25.0
      }
    },
    "created_at": "2026-12-12T10:30:00Z"
  }
}
```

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
    "recordings_used": 5,
    "signal_column": "vibration",
    "sampling_frequency": 12000,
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
  "anomaly": {
    "status": "anomalous",
    "score": 4.2,
    "score_type": "maximum_robust_z_score",
    "threshold": 3.5,
    "top_contributing_features": [
      {
        "feature": "rms",
        "observed_value": 0.52,
        "baseline_median": 0.42,
        "robust_z_score": 4.2
      }
    ],
    "note": "Deviation score exceeds the experimental threshold; this is a statistical deviation score, not a failure probability."
  }
}
```

---

## 5. Anomaly Detection Rules

The application uses healthy baseline comparison.

### Baseline calculation

For each extracted feature, calculate:

- Median: typical healthy value.
- MAD: median absolute deviation.

### Comparison

Compare the new recording's extracted features against the stored healthy baseline.

Use robust z-scores (`0.6745 * |observed - median| / MAD`) to measure deviations. If a feature's MAD is effectively zero (for example across very consistent synthetic waves), a conservative relative scale floor (`5%` of the baseline median) is applied so tiny floating-point jitter does not trigger false anomalies.

If a single healthy recording of at least 128 samples is uploaded, it is split into 4 to 8 non-overlapping windows to estimate intra-recording variability (`reference_quality: "single_recording_windowed"`). Shorter single recordings or zero-variance single-recording baselines are marked insufficient and yield `status: "inconclusive"`.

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