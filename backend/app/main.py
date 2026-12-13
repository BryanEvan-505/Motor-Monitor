import logging
from io import BytesIO

import numpy as np
import pandas as pd

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analysis import analyze_signal
from app.anomaly import compare_with_baseline
from app.baseline import (
    create_baseline,
    get_baseline_capabilities,
    load_baseline,
    save_baseline,
)


logger = logging.getLogger("vybrix.api")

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
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 20 * 1024 * 1024
READ_CHUNK_SIZE = 1024 * 1024
MIN_SAMPLES = 16


# --------------------------------------------------
# ERROR RESPONSE HELPERS & EXCEPTION HANDLERS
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


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if errors:
        first = errors[0]
        field = ".".join(str(loc) for loc in first.get("loc", []) if loc != "body")
        detail = first.get("msg", "Invalid request input.")
        message = f"Invalid input for '{field}': {detail}" if field else detail
    else:
        message = "Missing or invalid request fields."

    return error_response("INVALID_INPUT", message, 400)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    code_map = {
        400: "INVALID_INPUT",
        404: "BASELINE_NOT_FOUND",
        413: "FILE_TOO_LARGE",
        422: "INVALID_SIGNAL_DATA",
    }
    code = code_map.get(exc.status_code, "INTERNAL_ERROR")
    return error_response(code, str(exc.detail), exc.status_code)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return error_response(
        "INTERNAL_ERROR",
        "An unexpected internal error occurred.",
        500
    )


# --------------------------------------------------
# CSV VALIDATION HELPER
# --------------------------------------------------

async def read_signal_csv(file: UploadFile, signal_column: str):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ValueError("Only CSV files are accepted.")

    chunks = []
    total_bytes = 0

    while True:
        chunk = await file.read(READ_CHUNK_SIZE)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > MAX_FILE_SIZE:
            raise OverflowError("File exceeds the 20 MB upload limit.")
        chunks.append(chunk)

    contents = b"".join(chunks)

    if not contents or not contents.strip():
        raise ValueError("Uploaded file is empty.")

    try:
        dataframe = pd.read_csv(BytesIO(contents))
    except Exception:
        raise ValueError("Unable to read the uploaded CSV file.")

    if dataframe.empty:
        raise ValueError("Uploaded CSV file contains no data rows.")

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
    signal_column = signal_column.strip()

    try:
        if not signal_column:
            return error_response(
                "INVALID_INPUT",
                "Signal column name must not be empty.",
                400
            )

        if not np.isfinite(sampling_frequency) or sampling_frequency <= 0:
            return error_response(
                "INVALID_INPUT",
                "Sampling frequency must be a positive finite number.",
                400
            )

        if not files:
            return error_response(
                "INVALID_INPUT",
                "At least one healthy CSV file is required.",
                400
            )

        recordings = []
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
        logger.exception("Unexpected error while creating baseline")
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

    capabilities = get_baseline_capabilities(baseline)

    return {
        "success": True,
        "baseline_exists": True,
        "baseline": {
            "baseline_id": baseline["baseline_id"],
            "schema_version": capabilities["schema_version"],
            "recordings_used": baseline["recordings_used"],
            "segments_used": baseline.get("segments_used", baseline["recordings_used"]),
            "reference_quality": baseline.get("reference_quality", "legacy"),
            "signal_column": baseline["signal_column"],
            "sampling_frequency": baseline["sampling_frequency"],
            "capabilities": capabilities,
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
    signal_column = signal_column.strip()

    try:
        baseline = load_baseline()

        if baseline is None:
            return error_response(
                "BASELINE_NOT_FOUND",
                "Create a healthy baseline before analysing recordings.",
                404
            )

        if not signal_column:
            return error_response(
                "INVALID_INPUT",
                "Signal column name must not be empty.",
                400
            )

        if not np.isfinite(sampling_frequency) or sampling_frequency <= 0:
            return error_response(
                "INVALID_INPUT",
                "Sampling frequency must be a positive finite number.",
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

        signal = await read_signal_csv(file, signal_column)

        analysis = analyze_signal(
            signal,
            sampling_frequency
        )

        anomaly = compare_with_baseline(
            analysis,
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
            "frequency_features": analysis["frequency_features"],
            "frequency_spectrum": analysis["frequency_spectrum"],
            "dominant_frequencies": analysis["dominant_frequencies"],
            "ramanujan_analysis": analysis["ramanujan_analysis"],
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
        logger.exception("Unexpected error during recording analysis")
        return error_response(
            "INTERNAL_ERROR",
            "An unexpected error occurred during analysis.",
            500
        )

    finally:
        await file.close()
