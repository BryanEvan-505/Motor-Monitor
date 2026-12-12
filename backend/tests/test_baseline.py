
import pytest

from app.baseline import (
    create_baseline,
    save_baseline,
    load_baseline
)


def test_baseline_creation():
    recordings = [
        {
            "filename": "healthy1.csv",
            "signal": [0, 1, 0, -1] * 32
        },
        {
            "filename": "healthy2.csv",
            "signal": [0, 0.9, 0, -0.9] * 32
        }
    ]

    baseline = create_baseline(
        recordings,
        "vibration",
        12000
    )

    assert baseline["recordings_used"] == 2
    assert baseline["signal_column"] == "vibration"
    assert "rms" in baseline["features"]


def test_baseline_rejects_empty_recordings():
    with pytest.raises(ValueError):
        create_baseline([], "vibration", 12000)


def test_baseline_save_and_load(tmp_path, monkeypatch):
    import app.baseline as baseline_module

    monkeypatch.setattr(
        baseline_module,
        "BASELINE_PATH",
        tmp_path / "healthy_baseline.json"
    )

    recordings = [
        {"filename": "healthy1.csv", "signal": [0, 1, 0, -1] * 32},
        {"filename": "healthy2.csv", "signal": [0, 0.9, 0, -0.9] * 32}
    ]

    baseline = create_baseline(recordings, "vibration", 12000)

    save_baseline(baseline)
    loaded = load_baseline()

    assert loaded["baseline_id"] == baseline["baseline_id"]
    