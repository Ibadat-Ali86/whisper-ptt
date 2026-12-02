"""Integration and state-machine tests for WhisperPttController."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

from whisper_ptt.audio import AudioCaptureError
from whisper_ptt.config import ConfigError, DaemonConfig
from whisper_ptt.controller import WhisperPttController
from whisper_ptt.transcriber import TranscriptionError


def _make_controller(
    tmp_path: Path,
    *,
    audio_return: np.ndarray | None = None,
    transcript: str = "hello agent",
) -> tuple[WhisperPttController, list[tuple[str, str]], list[str], list[tuple[str, str]]]:
    states: list[tuple[str, str]] = []
    transcripts: list[str] = []
    errors: list[tuple[str, str]] = []

    recorder = MagicMock()
    recorder.start = AsyncMock()
    recorder.stop = AsyncMock(return_value=audio_return)
    recorder.cancel = AsyncMock()

    transcriber = MagicMock()
    transcriber.transcribe = AsyncMock(return_value=transcript)
    transcriber.configure = AsyncMock(return_value=False)
    transcriber.ensure_loaded = AsyncMock()

    async def on_state(s: str, d: str) -> None:
        states.append((s, d))

    async def on_tx(t: str) -> None:
        transcripts.append(t)

    async def on_err(c: str, m: str) -> None:
        errors.append((c, m))

    ctrl = WhisperPttController(
        config=DaemonConfig(),
        recorder=recorder,
        transcriber=transcriber,
        config_path=tmp_path / "config.json",
        on_state_changed=on_state,
        on_transcript_ready=on_tx,
        on_error=on_err,
    )
    return ctrl, states, transcripts, errors


async def test_controller_happy_path(tmp_path: Path) -> None:
    audio = np.ones(4000, dtype=np.float32)
    ctrl, states, transcripts, errors = _make_controller(
        tmp_path, audio_return=audio, transcript="deploy the fix"
    )

    assert await ctrl.start_recording() is True
    assert ctrl.state == "listening"
    # Second start while listening is ignored
    assert await ctrl.start_recording() is False

    assert await ctrl.stop_recording() is True
    assert ctrl.state == "idle"
    assert transcripts == ["deploy the fix"]
    assert errors == []
    assert [s[0] for s in states] == ["listening", "transcribing", "idle"]


async def test_controller_short_clip_skips_transcription(tmp_path: Path) -> None:
    ctrl, states, transcripts, errors = _make_controller(tmp_path, audio_return=None)
    assert await ctrl.start_recording() is True
    assert await ctrl.stop_recording() is False
    assert transcripts == []
    assert errors == []
    assert [s[0] for s in states] == ["listening", "idle"]


async def test_controller_handles_audio_and_transcription_errors(tmp_path: Path) -> None:
    audio = np.ones(4000, dtype=np.float32)
    ctrl, _states, transcripts, errors = _make_controller(tmp_path, audio_return=audio)

    ctrl._recorder.start = AsyncMock(side_effect=AudioCaptureError("no mic"))
    assert await ctrl.start_recording() is False
    assert ctrl.state == "idle"
    assert errors[-1][0] == "audio_error"

    ctrl._recorder.start = AsyncMock()
    ctrl._transcriber.transcribe = AsyncMock(side_effect=TranscriptionError("oom"))
    assert await ctrl.start_recording() is True
    assert await ctrl.stop_recording() is False
    assert ctrl.state == "idle"
    assert transcripts == []
    assert errors[-1][0] == "transcription_error"


async def test_controller_rejects_invalid_config_update(tmp_path: Path) -> None:
    ctrl, _states, _tx, _err = _make_controller(tmp_path)
    with pytest.raises(ConfigError):
        await ctrl.update_config("invalid-model", "KEY_RIGHTALT", "en")
