# VYBRIX — Motor Vibration Anomaly Screening

VYBRIX is an experimental web application for screening rolling-element bearing vibration recordings from electric motors against a healthy reference baseline using time-domain and frequency-domain statistical features.

> **Scientific Limitation:** VYBRIX is an experimental anomaly-screening tool. Its anomaly score is a **maximum robust z-score** (a statistical deviation score relative to your uploaded healthy baseline), **not** a bearing failure probability and **not** a certified industrial fault diagnosis.

---

## Technology Stack

### Backend (`backend/`)
- Python 3.12, FastAPI, Uvicorn
- NumPy, Pandas, SciPy, Scikit-learn
- Python-multipart, Pytest, HTTPX

### Frontend (`frontend/`)
- React 19, Vite, React Router
- Axios, PapaParse
- Plotly.js (`react-plotly.js`), Lucide React

---

## Installation & Setup

### 1. Backend Setup (`backend/`)

From the `backend/` directory with the Python 3.12 virtual environment active:

```powershell
# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -r requirements.txt
```

### 2. Frontend Setup (`frontend/`)

From the `frontend/` directory:

```powershell
npm install
```

*(Optional)* Configure a custom backend URL by setting `VITE_API_BASE_URL` (defaults to `http://localhost:8000`) or changing it in the **Settings** page inside the app.

---

## Running Both Servers

Start the FastAPI backend (port `8000`) and Vite frontend (port `5173`) in separate terminals:

**Terminal 1 — Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend:**
```powershell
cd frontend
npm run dev -- --host localhost --port 5173
```

- Web Application: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Swagger API Docs: `http://localhost:8000/docs`

---

## Main Application Workflow

1. **Check Connectivity (`/` Overview):** Confirm the topbar displays **Backend Online** and check the current **Healthy Baseline Status**.
2. **Create Healthy Baseline (`/upload?mode=baseline`):** Upload one or more known healthy CSV recordings, preview rows and waveform, select the numeric signal column, enter the sampling frequency (Hz), and submit (`POST /baseline/create`).
3. **Analyze a New Recording (`/upload?mode=analyze`):** Upload a test CSV recording matching the baseline's signal column and sampling frequency, verify the preview, and submit (`POST /analyze`).
4. **Inspect Signal & Spectrum (`/signal-analysis`):** Review backend time-domain metrics (`mean`, `rms`, `standard_deviation`, `peak_amplitude`, `peak_to_peak`, `crest_factor`), FFT spectrum plot, and dominant frequency peaks.
5. **Review Anomaly Screening (`/anomalies`):** Inspect the `NORMAL`, `ANOMALOUS`, or `INCONCLUSIVE` verdict, maximum robust z-score vs experimental threshold (`3.5`), top contributing features, and interpretive note.
6. **Export Report (`/reports`):** Download a JSON summary or print the current session screening report.

---

## CSV Dataset Format Requirements

- File format: `.csv` only, maximum **20 MB** per file.
- Signal data: Must contain a numeric vibration measurement column (e.g., `vibration`) with at least **16 valid finite samples**.
- Compatibility: Baseline and test recordings must use matching signal column names, compatible sampling frequencies (Hz), and compatible measurement units/acquisition conditions.
- Single-recording baselines: A single healthy CSV with `>= 128` valid samples is automatically split into 4–8 non-overlapping windows to estimate intra-recording MAD; shorter single recordings are marked `insufficient` and yield `INCONCLUSIVE` results on analysis.

---

## API Endpoints

See [API_CONTRACT.md](docs/API_CONTRACT.md) for full request/response schemas and structured error codes (`INVALID_INPUT`, `BASELINE_NOT_FOUND`, `FILE_TOO_LARGE`, `INVALID_SIGNAL_DATA`, `INTERNAL_ERROR`).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | API welcome and online status |
| `GET` | `/health` | Backend health check |
| `POST` | `/baseline/create` | Create and persist healthy baseline (`multipart/form-data`) |
| `GET` | `/baseline` | Retrieve active baseline metadata |
| `POST` | `/analyze` | Analyze a test recording and compute anomaly screening results (`multipart/form-data`) |

---

## Anomaly Scoring Summary

1. **Feature Extraction** (`backend/app/analysis.py`): Mean-centers the signal, computes time-domain metrics (`mean`, `rms`, `standard_deviation`, `peak_amplitude`, `peak_to_peak`, `crest_factor`), applies a Hann window + real FFT, and computes `dominant_peak_amplitude` and `spectral_centroid`.
2. **Baseline Statistics** (`backend/app/baseline.py`): Stores per-feature median and MAD across healthy recordings (persisted locally at `backend/datasets/healthy_baseline.json`).
3. **Deviation Scoring** (`backend/app/anomaly.py`): Computes `0.6745 * |observed - median| / MAD` (with a 5% relative scale floor when MAD is effectively zero). Classifies as `anomalous` when the maximum robust z-score exceeds `3.5`, `normal` when within limits, or `inconclusive` when reference data is insufficient.

---

## Known Limitations

- One active healthy baseline persisted locally (`backend/datasets/healthy_baseline.json`); no user authentication or database history.
- Software-only MVP for uploaded CSV files (no live hardware/sensor streaming).
- **Ramanujan Analysis** (`/ramanujan`) is a placeholder pending a future backend endpoint.
- Experimental threshold (`3.5`) is not clinically or industrially validated against real-world bearing fault benchmarks; real-world bearing CSV datasets have not yet been populated in `datasets/`.

---

## Running Tests & Checks

```powershell
# Backend tests (in backend/)
.\.venv\Scripts\python.exe -m pytest -v

# Frontend lint & production build (in frontend/)
npm run lint
npm run build
```
