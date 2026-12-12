# VYBRIX — Motor Vibration Anomaly Screening

VYBRIX is an experimental software application for screening rolling-element bearing vibration recordings against a healthy reference baseline using time-domain and frequency-domain statistical features.

> **Scientific Limitation:** VYBRIX is an experimental anomaly-screening tool. Its anomaly score is a statistical deviation score (maximum robust z-score), **not** a bearing failure probability or certified industrial fault diagnosis.

---

## Backend Setup (`backend/`)

From the `backend/` directory with the Python 3.12 virtual environment active:

```powershell
# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -r requirements.txt

# Start the FastAPI server
python -m uvicorn app.main:app --reload
```

API base URL: `http://127.0.0.1:8000`  
Swagger UI: `http://127.0.0.1:8000/docs`

---

## Running Tests

From `backend/`:

```powershell
python -m pytest -v
```

Tests use temporary baseline paths via `pytest` fixtures and do not overwrite `backend/datasets/healthy_baseline.json`.

---

## CSV Dataset Format

Uploaded files must be `.csv` (max 20 MB per file) and include a numeric vibration signal column (for example, `vibration`) containing at least 16 finite samples, along with a positive sampling frequency in Hz.

Compatible sampling frequencies and signal columns must be used between baseline recordings and test recordings.

---

## Anomaly Scoring Method

1. **Feature Extraction** (`app/analysis.py`): Mean-centers the signal, computes time-domain metrics (`mean`, `rms`, `standard_deviation`, `peak_amplitude`, `peak_to_peak`, `crest_factor`), applies a Hann window + real FFT, and computes frequency-domain features (`dominant_peak_amplitude`, `spectral_centroid`).
2. **Healthy Baseline** (`app/baseline.py`): Extracts features per healthy recording (or across 4–8 non-overlapping windows for a single recording with at least 128 samples) and stores median and MAD statistics in `backend/datasets/healthy_baseline.json`.
3. **Comparison** (`app/anomaly.py`): Computes robust z-scores (`0.6745 * |observed - median| / MAD`, with a 5% relative scale floor for zero-MAD features). Returns `normal`, `anomalous` (score > `3.5`), or `inconclusive` when reference data is insufficient.

See [API_CONTRACT.md](docs/API_CONTRACT.md) for the full API specification.
