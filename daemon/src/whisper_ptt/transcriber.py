"""Local CPU faster-whisper inference wrapper with lazy load and serialization."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_BEAM_SIZE = 1
VAD_MIN_SILENCE_MS = 300


class TranscriptionError(RuntimeError):
    """Raised when model loading or speech-to-text inference fails."""


class _TranscriptSegment(Protocol):
    @property
    def text(self) -> str: ...


class _WhisperModelProtocol(Protocol):
    def transcribe(
        self,
        audio: np.ndarray,
        *,
        language: str | None = None,
        beam_size: int = 5,
        vad_filter: bool = False,
        vad_parameters: dict[str, int] | None = None,
        condition_on_previous_text: bool = True,
    ) -> tuple[Iterable[_TranscriptSegment], object]: ...


class WhisperTranscriber:
    """Thread-safe async wrapper around faster-whisper's WhisperModel."""

    def __init__(
        self,
        model_size: str = "base.en",
        language: str = "en",
        cpu_threads: int = 4,
    ) -> None:
        self._model_size = model_size
        self._language = language
        self._cpu_threads = cpu_threads
        self._model: _WhisperModelProtocol | None = None
        self._lock = asyncio.Lock()

    @property
    def model_size(self) -> str:
        """Return currently configured Whisper model identifier."""
        return self._model_size

    @property
    def language(self) -> str:
        """Return currently configured language ('en' or 'auto')."""
        return self._language

    async def configure(self, model_size: str, language: str) -> bool:
        """Update model size and language; return True if model reload is required."""
        async with self._lock:
            reload_needed = model_size != self._model_size
            self._model_size = model_size
            self._language = language
            if reload_needed:
                self._model = None
                logger.info(
                    "Model configuration updated to %s (will reload)",
                    model_size,
                    extra={"operation": "model_reconfigure"},
                )
            return reload_needed

    async def ensure_loaded(self) -> None:
        """Load the configured WhisperModel if not already warm in memory."""
        async with self._lock:
            if self._model is not None:
                return
            await self._load_locked()

    async def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe 16 kHz float32 mono audio into cleaned text."""
        if audio.size == 0:
            return ""

        async with self._lock:
            if self._model is None:
                await self._load_locked()
            model = self._model
            if model is None:
                raise TranscriptionError("WhisperModel failed to initialize")
            lang_arg = None if self._language == "auto" else self._language
            started = time.monotonic()
            try:
                text = await asyncio.to_thread(self._run_inference_sync, model, audio, lang_arg)
            except Exception as exc:
                raise TranscriptionError(f"Inference failed: {exc}") from exc

            elapsed = time.monotonic() - started
            logger.info(
                "Transcription complete (elapsed=%.2fs, chars=%d)",
                elapsed,
                len(text),
                extra={"operation": "transcribe"},
            )
            return text

    async def _load_locked(self) -> None:
        started = time.monotonic()
        try:
            self._model = await asyncio.to_thread(
                self._create_model_sync,
                self._model_size,
                self._cpu_threads,
            )
        except Exception as exc:
            raise TranscriptionError(f"Failed to load model {self._model_size!r}: {exc}") from exc

        elapsed = time.monotonic() - started
        logger.info(
            "Loaded faster-whisper model %s in %.2fs",
            self._model_size,
            elapsed,
            extra={"operation": "model_load"},
        )

    @staticmethod
    def _create_model_sync(model_size: str, cpu_threads: int) -> _WhisperModelProtocol:
        from faster_whisper import WhisperModel

        model: _WhisperModelProtocol = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8",
            cpu_threads=cpu_threads,
        )
        return model

    @staticmethod
    def _run_inference_sync(
        model: _WhisperModelProtocol,
        audio: np.ndarray,
        language: str | None,
    ) -> str:
        segments, _info = model.transcribe(
            audio,
            language=language,
            beam_size=DEFAULT_BEAM_SIZE,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": VAD_MIN_SILENCE_MS},
            condition_on_previous_text=False,
        )
        parts = [seg.text.strip() for seg in segments if seg.text.strip()]
        return " ".join(parts).strip()
