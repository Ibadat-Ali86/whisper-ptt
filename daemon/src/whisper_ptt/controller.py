"""Core push-to-talk orchestration state machine decoupled from D-Bus."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

from whisper_ptt.audio import AudioCaptureError, AudioRecorder
from whisper_ptt.config import DaemonConfig, save_config, validate_config
from whisper_ptt.hotkey import HotkeyError, HotkeyMonitor
from whisper_ptt.transcriber import TranscriptionError, WhisperTranscriber

logger = logging.getLogger(__name__)

StateCallback = Callable[[str, str], Awaitable[None]]
TranscriptCallback = Callable[[str], Awaitable[None]]
ErrorCallback = Callable[[str, str], Awaitable[None]]


async def _noop_two(_a: str, _b: str) -> None:
    return None


async def _noop_one(_a: str) -> None:
    return None


class WhisperPttController:
    """Coordinates push-to-talk capture, faster-whisper inference, and config updates."""

    def __init__(
        self,
        config: DaemonConfig,
        recorder: AudioRecorder,
        transcriber: WhisperTranscriber,
        config_path: Path | None = None,
        on_state_changed: StateCallback | None = None,
        on_transcript_ready: TranscriptCallback | None = None,
        on_error: ErrorCallback | None = None,
    ) -> None:
        self._config = config
        self._recorder = recorder
        self._transcriber = transcriber
        self._config_path = config_path
        self._hotkey_monitor: HotkeyMonitor | None = None
        self._on_state_changed = on_state_changed or _noop_two
        self._on_transcript_ready = on_transcript_ready or _noop_one
        self._on_error = on_error or _noop_two
        self._state = "idle"
        self._last_error = ""
        self._op_lock = asyncio.Lock()

    def attach_hotkey_monitor(self, monitor: HotkeyMonitor) -> None:
        """Attach hotkey monitor so runtime config updates can rebind keys."""
        self._hotkey_monitor = monitor

    @property
    def state(self) -> str:
        """Return current daemon state string."""
        return self._state

    @property
    def config(self) -> DaemonConfig:
        """Return current validated configuration."""
        return self._config

    @property
    def last_error(self) -> str:
        """Return the most recent error message, or empty string."""
        return self._last_error

    async def prewarm(self) -> None:
        """Preload the configured Whisper model in the background."""
        async with self._op_lock:
            if self._state != "idle":
                return
            await self._set_state("loading", self._config.model_size)
            try:
                await self._transcriber.ensure_loaded()
                self._last_error = ""
            except TranscriptionError as exc:
                self._last_error = str(exc)
                logger.error("Model prewarm failed: %s", exc, extra={"operation": "prewarm"})
                await self._on_error("model_load_error", str(exc))
            finally:
                await self._set_state("idle", self._last_error)

    async def start_recording(self) -> bool:
        """Transition idle -> listening and begin in-memory audio capture."""
        async with self._op_lock:
            if self._state != "idle":
                return False
            try:
                await self._recorder.start()
            except AudioCaptureError as exc:
                self._last_error = str(exc)
                logger.error("Failed to start capture: %s", exc, extra={"operation": "start"})
                await self._on_error("audio_error", str(exc))
                await self._set_state("idle", "")
                return False

            self._last_error = ""
            await self._set_state("listening", "")
            return True

    async def stop_recording(self) -> bool:
        """Stop capture, run inference, emit transcript, and return to idle."""
        async with self._op_lock:
            if self._state != "listening":
                return False

            audio = await self._recorder.stop()
            if audio is None:
                await self._set_state("idle", "")
                return False

            await self._set_state("transcribing", "")
            try:
                text = await self._transcriber.transcribe(audio)
            except TranscriptionError as exc:
                self._last_error = str(exc)
                logger.error("Transcription failed: %s", exc, extra={"operation": "transcribe"})
                await self._on_error("transcription_error", str(exc))
                await self._set_state("idle", "")
                return False

            self._last_error = ""
            await self._on_transcript_ready(text)
            await self._set_state("idle", "")
            return True

    async def cancel_recording(self) -> bool:
        """Discard active recording and return immediately to idle."""
        async with self._op_lock:
            if self._state != "listening":
                return False
            await self._recorder.cancel()
            await self._set_state("idle", "")
            return True

    async def update_config(
        self,
        model_size: str,
        hotkey: str,
        language: str,
        task: str = "translate",
    ) -> bool:
        """Validate, persist, and apply updated model, hotkey, language, and task."""
        new_cfg = validate_config(
            {
                "model_size": model_size,
                "hotkey": hotkey,
                "language": language,
                "task": task,
                "cpu_threads": self._config.cpu_threads,
                "max_recording_seconds": self._config.max_recording_seconds,
                "min_recording_seconds": self._config.min_recording_seconds,
            }
        )

        async with self._op_lock:
            if self._hotkey_monitor is not None and new_cfg.hotkey != self._config.hotkey:
                try:
                    await self._hotkey_monitor.set_hotkey(new_cfg.hotkey)
                except HotkeyError as exc:
                    self._last_error = str(exc)
                    await self._on_error("hotkey_error", str(exc))
                    return False

            reload_needed = await self._transcriber.configure(
                new_cfg.model_size,
                new_cfg.language,
                new_cfg.task,
            )
            self._config = new_cfg
            save_config(new_cfg, self._config_path)

        if reload_needed:
            asyncio.create_task(self.prewarm())
        return True

    async def _set_state(self, state: str, detail: str) -> None:
        self._state = state
        await self._on_state_changed(state, detail)
