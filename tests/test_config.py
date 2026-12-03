"""Unit tests for configuration validation and persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from whisper_ptt.config import (
    ConfigError,
    DaemonConfig,
    load_config,
    save_config,
    validate_config,
)


def test_validate_config_defaults() -> None:
    cfg = validate_config({})
    assert cfg.model_size == "small"
    assert cfg.hotkey == "KEY_RIGHTALT"
    assert cfg.language == "auto"
    assert cfg.task == "translate"


@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("model_size", "large-v3-malicious"),
        ("hotkey", "KEY_A; rm -rf /"),
        ("language", "xx"),
        ("task", "summarize"),
        ("cpu_threads", 0),
        ("cpu_threads", 99),
        ("cpu_threads", True),
        ("max_recording_seconds", 1.0),
        ("max_recording_seconds", 9999.0),
        ("min_recording_seconds", 0.0),
    ],
)
def test_validate_config_rejects_invalid_values(field: str, bad_value: object) -> None:
    with pytest.raises(ConfigError):
        validate_config({field: bad_value})


def test_save_and_load_config_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    cfg = DaemonConfig(
        model_size="tiny.en",
        hotkey="KEY_F9",
        language="ur",
        task="translate",
        cpu_threads=2,
    )
    save_config(cfg, path)
    loaded = load_config(path)
    assert loaded == cfg
    assert (path.stat().st_mode & 0o777) == 0o600


def test_load_config_missing_returns_defaults(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "does-not-exist.json")
    assert cfg == DaemonConfig()


def test_load_config_corrupt_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)
