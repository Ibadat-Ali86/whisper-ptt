"""Validated configuration loading and persistence for whisper-ptt."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

DEFAULT_MODEL_SIZE = "small"
DEFAULT_HOTKEY = "KEY_RIGHTALT"
DEFAULT_LANGUAGE = "auto"
DEFAULT_TASK = "translate"
DEFAULT_CPU_THREADS = 4
DEFAULT_MAX_RECORDING_SECONDS = 120.0
DEFAULT_MIN_RECORDING_SECONDS = 0.25

MIN_CPU_THREADS = 1
MAX_CPU_THREADS = 16
MIN_RECORDING_CAP_SECONDS = 5.0
MAX_RECORDING_CAP_SECONDS = 300.0

ALLOWED_MODELS: frozenset[str] = frozenset(
    {
        "tiny.en",
        "tiny",
        "base.en",
        "base",
        "small.en",
        "small",
        "medium.en",
        "medium",
    }
)

ALLOWED_HOTKEYS: frozenset[str] = frozenset(
    {
        "KEY_RIGHTALT",
        "KEY_RIGHTCTRL",
        "KEY_F8",
        "KEY_F9",
        "KEY_F10",
        "KEY_F12",
        "KEY_PAUSE",
        "KEY_SCROLLLOCK",
        "KEY_CAPSLOCK",
    }
)

ALLOWED_LANGUAGES: frozenset[str] = frozenset({"en", "ur", "hi", "auto"})
ALLOWED_TASKS: frozenset[str] = frozenset({"transcribe", "translate"})


class ConfigError(ValueError):
    """Raised when configuration values fail allowlist or range validation."""


@dataclass(frozen=True, slots=True)
class DaemonConfig:
    """Immutable validated daemon configuration."""

    model_size: str = DEFAULT_MODEL_SIZE
    hotkey: str = DEFAULT_HOTKEY
    language: str = DEFAULT_LANGUAGE
    task: str = DEFAULT_TASK
    cpu_threads: int = DEFAULT_CPU_THREADS
    max_recording_seconds: float = DEFAULT_MAX_RECORDING_SECONDS
    min_recording_seconds: float = DEFAULT_MIN_RECORDING_SECONDS


def default_config_path() -> Path:
    """Return the XDG-compliant user config file path."""
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config) if xdg_config else Path.home() / ".config"
    return base / "whisper-ptt" / "config.json"


def validate_config(raw: dict[str, Any]) -> DaemonConfig:
    """Validate untrusted dictionary fields against explicit allowlists and bounds."""
    model_size = raw.get("model_size", DEFAULT_MODEL_SIZE)
    if not isinstance(model_size, str) or model_size not in ALLOWED_MODELS:
        raise ConfigError(f"Unsupported model_size: {model_size!r}")

    hotkey = raw.get("hotkey", DEFAULT_HOTKEY)
    if not isinstance(hotkey, str) or hotkey not in ALLOWED_HOTKEYS:
        raise ConfigError(f"Unsupported hotkey: {hotkey!r}")

    language = raw.get("language", DEFAULT_LANGUAGE)
    if not isinstance(language, str) or language not in ALLOWED_LANGUAGES:
        raise ConfigError(f"Unsupported language: {language!r}")

    task = raw.get("task", DEFAULT_TASK)
    if not isinstance(task, str) or task not in ALLOWED_TASKS:
        raise ConfigError(f"Unsupported task: {task!r}")

    cpu_threads = raw.get("cpu_threads", DEFAULT_CPU_THREADS)
    if (
        isinstance(cpu_threads, bool)
        or not isinstance(cpu_threads, int)
        or not (MIN_CPU_THREADS <= cpu_threads <= MAX_CPU_THREADS)
    ):
        raise ConfigError(f"Invalid cpu_threads: {cpu_threads!r}")

    max_sec = raw.get("max_recording_seconds", DEFAULT_MAX_RECORDING_SECONDS)
    if (
        isinstance(max_sec, bool)
        or not isinstance(max_sec, (int, float))
        or not (MIN_RECORDING_CAP_SECONDS <= float(max_sec) <= MAX_RECORDING_CAP_SECONDS)
    ):
        raise ConfigError(f"Invalid max_recording_seconds: {max_sec!r}")

    min_sec = raw.get("min_recording_seconds", DEFAULT_MIN_RECORDING_SECONDS)
    if (
        isinstance(min_sec, bool)
        or not isinstance(min_sec, (int, float))
        or not (0.05 <= float(min_sec) < float(max_sec))
    ):
        raise ConfigError(f"Invalid min_recording_seconds: {min_sec!r}")

    return DaemonConfig(
        model_size=model_size,
        hotkey=hotkey,
        language=language,
        task=task,
        cpu_threads=cpu_threads,
        max_recording_seconds=float(max_sec),
        min_recording_seconds=float(min_sec),
    )


def load_config(path: Path | None = None) -> DaemonConfig:
    """Load and validate configuration from disk, returning defaults if absent."""
    target = path or default_config_path()
    if not target.exists():
        return DaemonConfig()

    try:
        raw_text = target.read_text(encoding="utf-8")
        parsed = json.loads(raw_text)
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Failed to read config at {target}: {exc}") from exc

    if not isinstance(parsed, dict):
        raise ConfigError(f"Config at {target} must be a JSON object")

    return validate_config(parsed)


def save_config(config: DaemonConfig, path: Path | None = None) -> None:
    """Atomically persist validated configuration with restrictive 0600 permissions."""
    target = path or default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(asdict(config), indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".config-", suffix=".tmp")
    try:
        os.chmod(tmp_name, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise
