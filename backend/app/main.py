
from io import BytesIO

import numpy as np
import pandas as pd

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analysis import analyze_signal
from app.baseline import create_baseline, save_baseline, load_baseline


# --------------------------------------------------
# APPLICATION SETUP
# --------------------------------------------------

app = FastAPI(
    title="VYBRIX API",
    description="Motor Vibration Analysis and Monitoring System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 20 * 1024 * 1024
MIN_SAMPLES = 16
ANOMALY_THRESHOLD = 3.5


# --------------------------------------------------
# ERROR RESPONSE HELPER
# --------------------------------------------------

def error_response(code, message, status_code):
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message
            }
        }
    )


# --------------------------------------------------
# CSV VALIDATION HELPER
# --------------------------------------------------

async def read_signal_csv(file, signal_column):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ValueError("Only CSV files are accepted.")

    contents = await file.read()

    if len(contents) > MAX_FILE_SIZE:
        raise OverflowError("File exceeds the 20 MB upload limit.")

    if not contents:
        raise ValueError("Uploaded file is empty.")

    try:
        dataframe = pd.read_csv(BytesIO(contents))
    except Exception:
        raise ValueError("Unable to read the uploaded CSV file.")

    if signal_column not in dataframe.columns:
        raise ValueError(
            f"Column '{signal_column}' was not found in the CSV."
        )

    signal = pd.to_numeric(
        dataframe[signal_column],
        errors="coerce"
    ).to_numpy(dtype=float)

    signal = signal[np.isfinite(signal)]

    if len(signal) < MIN_SAMPLES:
        raise ValueError(
            f"At least {MIN_SAMPLES} valid numeric samples are required."
        )

    return signal


# --------------------------------------------------
# ANOMALY SCORING HELPER
# --------------------------------------------------

def compare_with_baseline(metrics, baseline):
    feature_results = []

    for feature, statistics in baseline["features"].items():

        observed = float(metrics[feature])
        median = float(statistics["median"])
        mad = float(statistics["mad"])

        # MAD can be zero for small or very consistent
        # healthy datasets. Use a small fallback scale.
        scale = max(abs(median) * 1e-6, 1e-9)

        if mad > 1e-12:
            robust_z = 0.6745 * abs(observed - median) / mad
        else:
            robust_z = abs(observed - median) / scale

        feature_results.append({
            "feature": feature,
            "observed_value": observed,
            "baseline_median": median,
            "robust_z_score": float(robust_z)
        })

    feature_results.sort(
        key=lambda item: item["robust_z_score"],
        reverse=True
    )

    score = (
        feature_results[0]["robust_z_score"]
        if feature_results else 0.0
    )

    status = (
        "anomalous"
        if score > ANOMALY_THRESHOLD
        else "normal"
    )

    return {
        "status": status,
        "score": float(score),
        "score_type": "maximum_robust_z_score",
        "threshold": ANOMALY_THRESHOLD,
        "top_contributing_features": feature_results[:3]
    }


# --------------------------------------------------
# HOME AND HEALTH ENDPOINTS
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to VYBRIX API",
        "status": "online"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "VYBRIX",
        "version": "1.0.0"
    }


# --------------------------------------------------
# CREATE HEALTHY BASELINE
# --------------------------------------------------

@app.post("/baseline/create")
async def create_healthy_baseline(
    files: list[UploadFile] = File(...),
    signal_column: str = Form(...),
    sampling_frequency: float = Form(...)
):

    if sampling_frequency <= 0:
        return error_response(
            "INVALID_INPUT",
            "Sampling frequency must be positive.",
            400
        )

    if not files:
        return error_response(
            "INVALID_INPUT",
            "At least one healthy CSV file is required.",
            400
        )

    recordings = []

    try:
        for file in files:
            signal = await read_signal_csv(file, signal_column)

            recordings.append({
                "filename": file.filename,
                "signal": signal
            })

        baseline = create_baseline(
            recordings,
            signal_column,
            sampling_frequency
        )

        save_baseline(baseline)

        return {
            "success": True,
            "message": "Healthy baseline created successfully",
            "baseline": baseline
        }

    except OverflowError as error:
        return error_response(
            "FILE_TOO_LARGE",
            str(error),
            413
        )

    except ValueError as error:
        return error_response(
            "INVALID_SIGNAL_DATA",
            str(error),
            422
        )

    except Exception:
        return error_response(
            "INTERNAL_ERROR",
            "An unexpected error occurred while creating the baseline.",
            500
        )

    finally:
        for file in files:
            await file.close()


# --------------------------------------------------
# RETRIEVE HEALTHY BASELINE
# --------------------------------------------------

@app.get("/baseline")
def get_baseline():

    baseline = load_baseline()

    if baseline is None:
        return {
            "success": True,
            "baseline_exists": False,
            "baseline": None
        }

    return {
        "success": True,
        "baseline_exists": True,
        "baseline": {
            "baseline_id": baseline["baseline_id"],
            "recordings_used": baseline["recordings_used"],
            "signal_column": baseline["signal_column"],
            "sampling_frequency": baseline["sampling_frequency"],
            "created_at": baseline["created_at"]
        }
    }


# --------------------------------------------------
# ANALYSE NEW RECORDING
# --------------------------------------------------

@app.post("/analyze")
async def analyze_recording(
    file: UploadFile = File(...),
    signal_column: str = Form(...),
    sampling_frequency: float = Form(...)
):

    baseline = load_baseline()

    if baseline is None:
        return error_response(
            "BASELINE_NOT_FOUND",
            "Create a healthy baseline before analysing recordings.",
            404
        )

    if sampling_frequency <= 0:
        return error_response(
            "INVALID_INPUT",
            "Sampling frequency must be positive.",
            400
        )

    if not np.isclose(
        sampling_frequency,
        baseline["sampling_frequency"]
    ):
        return error_response(
            "INVALID_INPUT",
            "Sampling frequency must match the healthy baseline.",
            400
        )

    if signal_column != baseline["signal_column"]:
        return error_response(
            "INVALID_INPUT",
            "Signal column must match the healthy baseline.",
            400
        )

    try:
        signal = await read_signal_csv(file, signal_column)

        analysis = analyze_signal(
            signal,
            sampling_frequency
        )

        anomaly = compare_with_baseline(
            analysis["signal_metrics"],
            baseline
        )

        return {
            "success": True,
            "message": "Analysis completed",
            "file_info": {
                "filename": file.filename,
                "signal_column": signal_column,
                "sampling_frequency": sampling_frequency,
                "total_samples": analysis["total_samples"]
            },
            "signal_metrics": analysis["signal_metrics"],
            "frequency_spectrum": analysis["frequency_spectrum"],
            "dominant_frequencies": analysis["dominant_frequencies"],
            "anomaly": anomaly
        }

    except OverflowError as error:
        return error_response(
            "FILE_TOO_LARGE",
            str(error),
            413
        )

    except ValueError as error:
        return error_response(
            "INVALID_SIGNAL_DATA",
            str(error),
            422
        )

    except Exception:
        return error_response(
            "INTERNAL_ERROR",
            "An unexpected error occurred during analysis.",
            500
        )

    finally:
        await file.close()
