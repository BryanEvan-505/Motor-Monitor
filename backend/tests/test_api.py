import io

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.baseline as baseline_module
import app.main as main_module
from app.main import app


client = TestClient(app)


def _make_csv_bytes(signal, column="vibration"):
    lines = [column] + [f"{value:.6f}" for value in signal]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _synthetic_healthy_signal(
    num_samples=512,
    fs=12000.0,
    freq=120.0,
    amplitude=0.6,
    noise_std=0.05,
    seed=42
):
    rng = np.random.default_rng(seed)
    t = np.arange(num_samples) / fs
    return amplitude * np.sin(2 * np.pi * freq * t) + rng.normal(
        0.0, noise_std, size=num_samples
    )


@pytest.fixture(autouse=True)
def isolated_baseline_path(tmp_path, monkeypatch):
    """
    Ensure every API test uses an isolated temporary baseline file and
    never touches backend/datasets/healthy_baseline.json.
    """
    temp_baseline = tmp_path / "healthy_baseline.json"
    monkeypatch.setattr(baseline_module, "BASELINE_PATH", temp_baseline)
    return temp_baseline


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "VYBRIX" in data["message"]


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["application"] == "VYBRIX"


def test_get_baseline_when_none_exists():
    response = client.get("/baseline")
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "baseline_exists": False,
        "baseline": None
    }


def test_create_and_retrieve_baseline():
    s1 = _synthetic_healthy_signal(amplitude=0.58, seed=1)
    s2 = _synthetic_healthy_signal(amplitude=0.62, seed=2)
    s3 = _synthetic_healthy_signal(amplitude=0.60, seed=3)

    files = [
        ("files", ("healthy_1.csv", _make_csv_bytes(s1), "text/csv")),
        ("files", ("healthy_2.csv", _make_csv_bytes(s2), "text/csv")),
        ("files", ("healthy_3.csv", _make_csv_bytes(s3), "text/csv")),
    ]

    create_resp = client.post(
        "/baseline/create",
        files=files,
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert create_resp.status_code == 200
    create_data = create_resp.json()
    assert create_data["success"] is True
    assert create_data["baseline"]["recordings_used"] == 3
    assert create_data["baseline"]["signal_column"] == "vibration"
    assert create_data["baseline"]["sampling_frequency"] == 12000.0
    for feature in (
        "rms",
        "standard_deviation",
        "peak_amplitude",
        "crest_factor",
        "dominant_peak_amplitude",
        "spectral_centroid",
    ):
        assert feature in create_data["baseline"]["features"]

    get_resp = client.get("/baseline")
    assert get_resp.status_code == 200
    get_data = get_resp.json()
    assert get_data["success"] is True
    assert get_data["baseline_exists"] is True
    assert (
        get_data["baseline"]["baseline_id"]
        == create_data["baseline"]["baseline_id"]
    )
    assert get_data["baseline"]["recordings_used"] == 3


def test_analyze_without_baseline_returns_404():
    s = _synthetic_healthy_signal(seed=10)
    response = client.post(
        "/analyze",
        files={"file": ("test.csv", _make_csv_bytes(s), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert response.status_code == 404
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "BASELINE_NOT_FOUND"


def test_analyze_synthetic_healthy_and_anomalous_signals():
    # Synthetic test recordings (clearly synthetic, not validated real-world data)
    healthy_files = [
        (
            "files",
            (
                f"healthy_{i}.csv",
                _make_csv_bytes(
                    _synthetic_healthy_signal(
                        amplitude=0.58 + 0.02 * i,
                        seed=i
                    )
                ),
                "text/csv",
            ),
        )
        for i in range(4)
    ]
    create_resp = client.post(
        "/baseline/create",
        files=healthy_files,
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert create_resp.status_code == 200

    # 1. Healthy-like test recording -> normal
    healthy_test = _synthetic_healthy_signal(amplitude=0.60, seed=99)
    normal_resp = client.post(
        "/analyze",
        files={"file": ("normal.csv", _make_csv_bytes(healthy_test), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert normal_resp.status_code == 200
    normal_data = normal_resp.json()
    assert normal_data["success"] is True
    assert normal_data["file_info"]["filename"] == "normal.csv"
    assert normal_data["file_info"]["total_samples"] == 512
    assert "frequencies" in normal_data["frequency_spectrum"]
    assert "amplitudes" in normal_data["frequency_spectrum"]
    assert normal_data["anomaly"]["status"] == "normal"
    assert normal_data["anomaly"]["score_type"] == "maximum_robust_z_score"
    assert normal_data["anomaly"]["threshold"] == 3.5

    # 2. Strong amplitude + impulsive deviation -> anomalous
    faulty_signal = _synthetic_healthy_signal(amplitude=1.8, seed=101)
    faulty_signal[::32] += 4.5
    faulty_resp = client.post(
        "/analyze",
        files={"file": ("faulty.csv", _make_csv_bytes(faulty_signal), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert faulty_resp.status_code == 200
    faulty_data = faulty_resp.json()
    assert faulty_data["anomaly"]["status"] == "anomalous"
    assert faulty_data["anomaly"]["score"] > 3.5
    assert len(faulty_data["anomaly"]["top_contributing_features"]) > 0

    # 3. Frequency-shifted fault at similar RMS -> caught by spectral centroid
    freq_shifted = _synthetic_healthy_signal(
        freq=2400.0,
        amplitude=0.60,
        seed=102
    )
    freq_resp = client.post(
        "/analyze",
        files={"file": ("freq_shift.csv", _make_csv_bytes(freq_shifted), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert freq_resp.status_code == 200
    freq_data = freq_resp.json()
    assert freq_data["anomaly"]["status"] == "anomalous"
    top_names = [
        item["feature"]
        for item in freq_data["anomaly"]["top_contributing_features"]
    ]
    assert "spectral_centroid" in top_names


def test_single_short_recording_baseline_returns_inconclusive():
    short_signal = _synthetic_healthy_signal(num_samples=32, seed=5)
    create_resp = client.post(
        "/baseline/create",
        files=[("files", ("short.csv", _make_csv_bytes(short_signal), "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert create_resp.status_code == 200
    assert create_resp.json()["baseline"]["reference_quality"] == "insufficient"

    test_sig = _synthetic_healthy_signal(num_samples=128, seed=6)
    analyze_resp = client.post(
        "/analyze",
        files={"file": ("test.csv", _make_csv_bytes(test_sig), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert analyze_resp.status_code == 200
    assert analyze_resp.json()["anomaly"]["status"] == "inconclusive"


def test_single_long_recording_baseline_uses_non_overlapping_windows():
    long_healthy = _synthetic_healthy_signal(num_samples=512, seed=11)
    create_resp = client.post(
        "/baseline/create",
        files=[("files", ("long.csv", _make_csv_bytes(long_healthy), "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert create_resp.status_code == 200
    baseline = create_resp.json()["baseline"]
    assert baseline["recordings_used"] == 1
    assert baseline["segments_used"] >= 4
    assert baseline["reference_quality"] == "single_recording_windowed"

    healthy_test = _synthetic_healthy_signal(num_samples=256, seed=12)
    analyze_resp = client.post(
        "/analyze",
        files={"file": ("test.csv", _make_csv_bytes(healthy_test), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert analyze_resp.status_code == 200
    assert analyze_resp.json()["anomaly"]["status"] == "normal"


def test_invalid_csv_uploads_return_422_structured_error():
    # Non-CSV filename
    resp_ext = client.post(
        "/baseline/create",
        files=[("files", ("data.txt", b"vibration\n1\n2\n", "text/plain"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp_ext.status_code == 422
    assert resp_ext.json()["success"] is False
    assert resp_ext.json()["error"]["code"] == "INVALID_SIGNAL_DATA"

    # Empty CSV
    resp_empty = client.post(
        "/baseline/create",
        files=[("files", ("empty.csv", b"", "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp_empty.status_code == 422
    assert resp_empty.json()["error"]["code"] == "INVALID_SIGNAL_DATA"

    # Non-numeric values in column
    bad_csv = b"vibration\n" + b"abc\n" * 20
    resp_non_num = client.post(
        "/baseline/create",
        files=[("files", ("bad.csv", bad_csv, "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp_non_num.status_code == 422
    assert resp_non_num.json()["error"]["code"] == "INVALID_SIGNAL_DATA"

    # Insufficient samples (< 16)
    short_csv = _make_csv_bytes([0.1, 0.2, 0.3, 0.4])
    resp_short = client.post(
        "/baseline/create",
        files=[("files", ("short.csv", short_csv, "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp_short.status_code == 422
    assert resp_short.json()["error"]["code"] == "INVALID_SIGNAL_DATA"


def test_missing_signal_column_and_mismatched_metadata():
    s1 = _synthetic_healthy_signal(seed=20)
    s2 = _synthetic_healthy_signal(seed=21)

    # Missing column on baseline creation -> 422 INVALID_SIGNAL_DATA
    resp_missing_col = client.post(
        "/baseline/create",
        files=[("files", ("h.csv", _make_csv_bytes(s1, "acc_x"), "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp_missing_col.status_code == 422
    assert resp_missing_col.json()["error"]["code"] == "INVALID_SIGNAL_DATA"

    # Create valid baseline with column 'vibration'
    client.post(
        "/baseline/create",
        files=[
            ("files", ("h1.csv", _make_csv_bytes(s1), "text/csv")),
            ("files", ("h2.csv", _make_csv_bytes(s2), "text/csv")),
        ],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )

    # Mismatched signal column on /analyze -> 400 INVALID_INPUT
    resp_col_mismatch = client.post(
        "/analyze",
        files={"file": ("t.csv", _make_csv_bytes(s1, "acc_x"), "text/csv")},
        data={"signal_column": "acc_x", "sampling_frequency": "12000"}
    )
    assert resp_col_mismatch.status_code == 400
    assert resp_col_mismatch.json()["error"]["code"] == "INVALID_INPUT"

    # Mismatched sampling frequency on /analyze -> 400 INVALID_INPUT
    resp_fs_mismatch = client.post(
        "/analyze",
        files={"file": ("t.csv", _make_csv_bytes(s1), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "6000"}
    )
    assert resp_fs_mismatch.status_code == 400
    assert resp_fs_mismatch.json()["error"]["code"] == "INVALID_INPUT"


def test_invalid_sampling_frequency_returns_400_structured_error():
    csv_bytes = _make_csv_bytes(_synthetic_healthy_signal(seed=30))

    for bad_fs in ("0", "-1200", "nan", "not_a_number"):
        resp = client.post(
            "/baseline/create",
            files=[("files", ("h.csv", csv_bytes, "text/csv"))],
            data={"signal_column": "vibration", "sampling_frequency": bad_fs}
        )
        assert resp.status_code == 400
        body = resp.json()
        assert body["success"] is False
        assert body["error"]["code"] == "INVALID_INPUT"


def test_oversized_upload_returns_413(monkeypatch):
    monkeypatch.setattr(main_module, "MAX_FILE_SIZE", 512)
    csv_bytes = _make_csv_bytes(_synthetic_healthy_signal(num_samples=200, seed=40))
    assert len(csv_bytes) > 512

    resp = client.post(
        "/baseline/create",
        files=[("files", ("big.csv", csv_bytes, "text/csv"))],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert resp.status_code == 413
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "FILE_TOO_LARGE"


def test_failed_baseline_creation_preserves_existing_baseline():
    s1 = _synthetic_healthy_signal(seed=50)
    s2 = _synthetic_healthy_signal(seed=51)

    first = client.post(
        "/baseline/create",
        files=[
            ("files", ("h1.csv", _make_csv_bytes(s1), "text/csv")),
            ("files", ("h2.csv", _make_csv_bytes(s2), "text/csv")),
        ],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert first.status_code == 200
    original_id = first.json()["baseline"]["baseline_id"]

    # Second upload has one valid file and one invalid file -> must fail cleanly
    failed = client.post(
        "/baseline/create",
        files=[
            ("files", ("h1.csv", _make_csv_bytes(s1), "text/csv")),
            ("files", ("bad.csv", b"wrong_col\n1\n2\n", "text/csv")),
        ],
        data={"signal_column": "vibration", "sampling_frequency": "12000"}
    )
    assert failed.status_code == 422

    current = client.get("/baseline")
    assert current.status_code == 200
    assert current.json()["baseline"]["baseline_id"] == original_id
