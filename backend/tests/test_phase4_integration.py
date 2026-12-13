"""Phase 4 integration tests for combined conventional + Ramanujan backend."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.baseline as baseline_module
from app.analysis import analyze_signal
from app.anomaly import compare_with_baseline
from app.baseline import create_baseline, get_baseline_capabilities
from app.main import app

client = TestClient(app)
FS = 12000.0


def _make_csv_bytes(signal: np.ndarray, column: str = "vibration") -> bytes:
    lines = [column] + [f"{float(v):.6f}" for v in signal]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _healthy_4096(seed: int = 1, n_samples: int = 4096, noise_std: float = 0.05) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(n_samples, dtype=np.float64) / FS
    return (
        0.8 * np.sin(2.0 * math.pi * 120.0 * t)
        + 0.22 * np.sin(2.0 * math.pi * 360.0 * t)
        + rng.normal(0.0, noise_std, size=n_samples)
    )


@pytest.fixture(autouse=True)
def isolated_baseline_path(tmp_path, monkeypatch):
    """Isolate baseline persistence away from backend/datasets/healthy_baseline.json."""
    temp_baseline = tmp_path / "healthy_baseline.json"
    monkeypatch.setattr(baseline_module, "BASELINE_PATH", temp_baseline)
    return temp_baseline


# ---------------------------------------------------------------------------
# Phase 4B: Baseline Schema, Grouping, Missing RPT, and Legacy Compatibility
# ---------------------------------------------------------------------------


def test_baseline_stores_grouped_features_and_schema_v2():
    recordings = [
        {"filename": f"h{i}.csv", "signal": _healthy_4096(seed=10 + i)}
        for i in range(3)
    ]
    baseline = create_baseline(recordings, "vibration", FS)

    assert baseline["schema_version"] == "2.0"
    assert baseline["capabilities"]["time_domain"] is True
    assert baseline["capabilities"]["frequency_domain"] is True
    assert baseline["capabilities"]["ramanujan"] is True
    assert baseline["capabilities"]["ramanujan_status"] == "available"
    assert baseline["capabilities"]["ramanujan_segments_used"] == 3

    groups = baseline["feature_groups"]
    assert set(groups.keys()) == {"time_domain", "frequency_domain", "ramanujan"}
    assert "rms" in groups["time_domain"]
    assert "spectral_centroid" in groups["frequency_domain"]
    assert "rpt_periodic_energy_ratio" in groups["ramanujan"]
    assert "rpt_dimension_normalized_entropy" in groups["ramanujan"]
    assert math.isclose(groups["ramanujan"]["rpt_dominant_frequency_hz"]["median"], 120.0, rel_tol=1e-6)

    # Flattened features remain compatible with existing UI table rendering
    for grp in groups.values():
        for key in grp:
            assert key in baseline["features"]


def test_baseline_handles_different_recording_lengths_and_profiles():
    # Two recordings of different lengths (4096 and 2400) sharing 120 Hz profile
    rec_a = {"filename": "a.csv", "signal": _healthy_4096(seed=1, n_samples=4096)}
    rec_b = {"filename": "b.csv", "signal": _healthy_4096(seed=2, n_samples=2400)}
    baseline = create_baseline([rec_a, rec_b], "vibration", FS)

    assert baseline["capabilities"]["ramanujan"] is True
    assert math.isclose(
        baseline["feature_groups"]["ramanujan"]["rpt_dominant_frequency_hz"]["median"],
        120.0,
        rel_tol=1e-6,
    )

    # Different periodicity profile (187.5 Hz, q=64 | 4096)
    t = np.arange(4096, dtype=np.float64) / FS
    rng1 = np.random.default_rng(21)
    rng2 = np.random.default_rng(22)
    b_1875 = create_baseline(
        [
            {"filename": "p1.csv", "signal": 0.6 * np.sin(2 * math.pi * 187.5 * t) + rng1.normal(0, 0.03, 4096)},
            {"filename": "p2.csv", "signal": 0.62 * np.sin(2 * math.pi * 187.5 * t) + rng2.normal(0, 0.03, 4096)},
        ],
        "vibration",
        FS,
    )
    assert math.isclose(
        b_1875["feature_groups"]["ramanujan"]["rpt_dominant_frequency_hz"]["median"],
        187.5,
        rel_tol=1e-6,
    )


def test_baseline_does_not_coerce_unavailable_or_inconclusive_rpt_to_zero():
    # Constant/zero-AC recordings have unavailable periodicity; must not emit 0.0 RPT stats
    const_recordings = [
        {"filename": "c1.csv", "signal": np.full(256, 1.5)},
        {"filename": "c2.csv", "signal": np.full(256, 1.5)},
    ]
    const_base = create_baseline(const_recordings, "vibration", FS)
    assert const_base["capabilities"]["ramanujan"] is False
    assert const_base["capabilities"]["ramanujan_status"] == "unavailable"
    assert const_base["feature_groups"]["ramanujan"] == {}
    assert not any(k.startswith("rpt_") for k in const_base["features"])

    # Broadband white noise has inconclusive periodicity; excluded from Ramanujan baseline group
    noise_recordings = [
        {"filename": "n1.csv", "signal": np.random.default_rng(31).normal(0, 1, 512)},
        {"filename": "n2.csv", "signal": np.random.default_rng(32).normal(0, 1, 512)},
    ]
    noise_base = create_baseline(noise_recordings, "vibration", FS)
    assert noise_base["capabilities"]["ramanujan"] is False
    assert noise_base["feature_groups"]["ramanujan"] == {}


def test_legacy_v1_baseline_compatibility_and_api_scoring(isolated_baseline_path):
    # Write a genuine legacy v1.0 baseline JSON without schema_version/feature_groups/ramanujan
    legacy_payload = {
        "baseline_id": "legacy_0001",
        "recordings_used": 3,
        "segments_used": 3,
        "reference_quality": "multi_recording",
        "signal_column": "vibration",
        "sampling_frequency": FS,
        "features": {
            "rms": {"median": 0.59, "mad": 0.01},
            "standard_deviation": {"median": 0.59, "mad": 0.01},
            "peak_amplitude": {"median": 1.11, "mad": 0.08},
            "crest_factor": {"median": 1.88, "mad": 0.13},
            "dominant_peak_amplitude": {"median": 0.80, "mad": 0.02},
            "spectral_centroid": {"median": 162.0, "mad": 2.0},
        },
        "created_at": "2026-12-12T10:00:00+00:00",
    }
    isolated_baseline_path.write_text(json.dumps(legacy_payload), encoding="utf-8")

    caps = get_baseline_capabilities(legacy_payload)
    assert caps["schema_version"] == "1.0"
    assert caps["is_legacy"] is True
    assert caps["ramanujan"] is False
    assert caps["ramanujan_status"] == "legacy_missing"

    get_resp = client.get("/baseline")
    assert get_resp.status_code == 200
    assert get_resp.json()["baseline"]["schema_version"] == "1.0"
    assert get_resp.json()["baseline"]["capabilities"]["ramanujan"] is False

    # Healthy recording against legacy v1.0 baseline must evaluate time + frequency only
    healthy_csv = _make_csv_bytes(_healthy_4096(seed=99))
    resp = client.post(
        "/analyze",
        files={"file": ("healthy.csv", healthy_csv, "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": str(FS)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "ramanujan_analysis" in body
    assert body["ramanujan_analysis"]["periodicity_status"] == "detected"

    anomaly = body["anomaly"]
    assert anomaly["status"] == "normal"
    assert anomaly["baseline_schema_version"] == "1.0"
    assert anomaly["ramanujan_score"] is None
    assert anomaly["group_assessments"]["ramanujan"]["available"] is False
    assert anomaly["time_domain_score"] is not None
    assert anomaly["frequency_domain_score"] is not None


# ---------------------------------------------------------------------------
# Phase 4C: Multi-Group Anomaly Scoring Across Vibration Scenarios
# ---------------------------------------------------------------------------


def test_anomaly_detection_across_groups_and_inconclusive_test_cases():
    healthy_recs = [
        {"filename": f"h{i}.csv", "signal": _healthy_4096(seed=100 + i)}
        for i in range(4)
    ]
    baseline = create_baseline(healthy_recs, "vibration", FS)
    t = np.arange(4096, dtype=np.float64) / FS

    # 1. Healthy signal -> normal across all groups
    res_healthy = compare_with_baseline(analyze_signal(_healthy_4096(seed=150), FS), baseline)
    assert res_healthy["status"] == "normal"
    assert res_healthy["contributing_groups"] == []
    assert res_healthy["ramanujan_score"] is not None
    assert res_healthy["combined_score"] <= 3.5

    # 2. Increased RMS -> anomalous in time_domain
    high_rms = 2.0 * _healthy_4096(seed=151)
    res_rms = compare_with_baseline(analyze_signal(high_rms, FS), baseline)
    assert res_rms["status"] == "anomalous"
    assert "time_domain" in res_rms["contributing_groups"]

    # 3. Frequency shift -> anomalous in frequency_domain and ramanujan
    freq_shifted = 0.8 * np.sin(2 * math.pi * 600.0 * t) + 0.22 * np.sin(2 * math.pi * 1200.0 * t)
    res_freq = compare_with_baseline(analyze_signal(freq_shifted, FS), baseline)
    assert res_freq["status"] == "anomalous"
    assert "frequency_domain" in res_freq["contributing_groups"]
    assert "ramanujan" in res_freq["contributing_groups"]

    # 4. New periodic vibration component / harmonic fault bursts -> caught by ramanujan
    fault_sig = _healthy_4096(seed=152) + 0.35 * np.sin(2 * math.pi * 720.0 * t)
    for idx in range(0, 4096, 60):
        decay = np.arange(min(12, 4096 - idx), dtype=np.float64)
        fault_sig[idx : idx + len(decay)] += 0.9 * np.exp(-0.4 * decay) * np.sin(2 * math.pi * 2400.0 * decay / FS)
    res_fault = compare_with_baseline(analyze_signal(fault_sig, FS), baseline)
    assert res_fault["status"] == "anomalous"
    assert "ramanujan" in res_fault["contributing_groups"]
    assert res_fault["ramanujan_score"] > 3.5

    # 5. Broadband noise (inconclusive periodicity) against periodic healthy baseline ->
    #    structural Ramanujan ratios catch loss of periodicity without fabricating 0 Hz frequency
    rng = np.random.default_rng(153)
    noise_sig = rng.normal(0.0, 0.59, size=4096)  # Matched RMS to healthy (~0.59)
    noise_analysis = analyze_signal(noise_sig, FS)
    assert noise_analysis["ramanujan_analysis"]["periodicity_status"] == "inconclusive"
    res_noise = compare_with_baseline(noise_analysis, baseline)
    assert res_noise["status"] == "anomalous"
    assert "ramanujan" in res_noise["contributing_groups"]
    assert all(
        f["feature"] != "rpt_dominant_frequency_hz"
        for f in res_noise["group_assessments"]["ramanujan"]["features"]
    )

    # 6. Unavailable RPT test (constant signal, ac_energy == 0) -> Ramanujan excluded, not 0.0
    zero_ac = np.full(4096, 0.5)
    zero_analysis = analyze_signal(zero_ac, FS)
    res_zero = compare_with_baseline(zero_analysis, baseline)
    assert res_zero["group_assessments"]["ramanujan"]["available"] is False
    assert res_zero["ramanujan_score"] is None
    assert res_zero["status"] == "anomalous"  # Still flagged by zero RMS / frequency collapse


# ---------------------------------------------------------------------------
# Phase 4E: FastAPI End-to-End Integration Tests
# ---------------------------------------------------------------------------


def test_api_end_to_end_with_ramanujan_integration():
    files = [
        ("files", (f"h{i}.csv", _make_csv_bytes(_healthy_4096(seed=200 + i)), "text/csv"))
        for i in range(3)
    ]
    create_resp = client.post(
        "/baseline/create",
        files=files,
        data={"signal_column": "vibration", "sampling_frequency": "12000"},
    )
    assert create_resp.status_code == 200
    created_base = create_resp.json()["baseline"]
    assert created_base["schema_version"] == "2.0"
    assert created_base["capabilities"]["ramanujan"] is True

    get_resp = client.get("/baseline")
    assert get_resp.status_code == 200
    assert get_resp.json()["baseline"]["schema_version"] == "2.0"
    assert get_resp.json()["baseline"]["capabilities"]["ramanujan"] is True

    # Analyze healthy 4096 recording -> composite window recovers 120 Hz, normal status
    healthy_resp = client.post(
        "/analyze",
        files={"file": ("healthy_test.csv", _make_csv_bytes(_healthy_4096(seed=299)), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"},
    )
    assert healthy_resp.status_code == 200
    h_data = healthy_resp.json()
    rpt = h_data["ramanujan_analysis"]
    assert rpt["analysis_source"] == "composite_window"
    assert rpt["periodicity_status"] == "detected"
    assert rpt["dominant_period_samples"] == 100
    assert math.isclose(rpt["dominant_period_frequency_hz"], 120.0, rel_tol=1e-6)
    assert rpt["window_analysis"]["best_window"]["analyzed_samples"] == 4096
    assert rpt["window_analysis"]["best_window"]["excluded_samples"] == 0
    assert h_data["anomaly"]["status"] == "normal"
    assert h_data["anomaly"]["ramanujan_score"] <= 3.5

    # Analyze unsupported period (137 Hz) at N=4096 -> honest handling
    t = np.arange(4096, dtype=np.float64) / FS
    unsup_sig = 0.8 * np.sin(2 * math.pi * 137.0 * t)
    unsup_resp = client.post(
        "/analyze",
        files={"file": ("unsup.csv", _make_csv_bytes(unsup_sig), "text/csv")},
        data={"signal_column": "vibration", "sampling_frequency": "12000"},
    )
    assert unsup_resp.status_code == 200
    u_data = unsup_resp.json()
    assert u_data["ramanujan_analysis"]["full_length_analysis"]["periodicity_status"] == "inconclusive"
    assert u_data["anomaly"]["status"] == "anomalous"
