"""Local CPU faster-whisper inference wrapper with lazy load and translation."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_BEAM_SIZE = 1
TRANSLATE_BEAM_SIZE = 2
VAD_MIN_SILENCE_MS = 300
TRANSLATE_INITIAL_PROMPT = "Clear, well-punctuated technical English prompt."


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
        task: str = "transcribe",
        beam_size: int = 5,
        multilingual: bool = False,
        initial_prompt: str | None = None,
        vad_filter: bool = False,
        vad_parameters: dict[str, int] | None = None,
        condition_on_previous_text: bool = True,
    ) -> tuple[Iterable[_TranscriptSegment], object]: ...


class WhisperTranscriber:
    """Thread-safe async wrapper around faster-whisper's WhisperModel."""

    def __init__(
        self,
        model_size: str = "small",
        language: str = "auto",
        task: str = "translate",
        cpu_threads: int = 4,
    ) -> None:
        self._model_size = model_size
        self._language = language
        self._task = task
        self._cpu_threads = cpu_threads
        self._model: _WhisperModelProtocol | None = None
        self._lock = asyncio.Lock()

    @property
    def model_size(self) -> str:
        """Return currently configured Whisper model identifier."""
        return self._model_size

    @property
    def language(self) -> str:
        """Return currently configured language ('en', 'ur', 'hi', or 'auto')."""
        return self._language

    @property
    def task(self) -> str:
        """Return currently configured task ('transcribe' or 'translate')."""
        return self._task

    async def configure(self, model_size: str, language: str, task: str) -> bool:
        """Update model size, language, and task; return True if model reload is required."""
        async with self._lock:
            reload_needed = model_size != self._model_size
            self._model_size = model_size
            self._language = language
            self._task = task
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
        """Transcribe or translate 16 kHz float32 mono audio into cleaned text."""
        if audio.size == 0:
            return ""

        async with self._lock:
            if self._model is None:
                await self._load_locked()
            model = self._model
            if model is None:
                raise TranscriptionError("WhisperModel failed to initialize")

            is_english_only = self._model_size.endswith(".en")
            lang_arg = (
                "en"
                if is_english_only
                else (None if self._language == "auto" else self._language)
            )
            effective_task = "transcribe" if is_english_only else self._task
            multilingual_seg = (not is_english_only) and (lang_arg is None)
            prompt = TRANSLATE_INITIAL_PROMPT if effective_task == "translate" else None

            started = time.monotonic()
            try:
                text = await asyncio.to_thread(
                    self._run_inference_sync,
                    model,
                    audio,
                    lang_arg,
                    effective_task,
                    multilingual_seg,
                    prompt,
                )
            except Exception as exc:
                raise TranscriptionError(f"Inference failed: {exc}") from exc

            elapsed = time.monotonic() - started
            logger.info(
                "Transcription complete (task=%s, elapsed=%.2fs, chars=%d)",
                effective_task,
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
        task: str,
        multilingual: bool,
        initial_prompt: str | None,
    ) -> str:
        beam = TRANSLATE_BEAM_SIZE if task == "translate" else DEFAULT_BEAM_SIZE
        segments, _info = model.transcribe(
            audio,
            language=language,
            task=task,
            beam_size=beam,
            multilingual=multilingual,
            initial_prompt=initial_prompt,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": VAD_MIN_SILENCE_MS},
            condition_on_previous_text=False,
        )
        parts = [seg.text.strip() for seg in segments if seg.text.strip()]
        return " ".join(parts).strip()
