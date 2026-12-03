"""Unit tests for WhisperTranscriber lazy loading, translation, and reconfiguration."""

from __future__ import annotations

from dataclasses import dataclass
from unittest.mock import patch

import numpy as np

from whisper_ptt.transcriber import WhisperTranscriber


@dataclass
class _FakeSegment:
    text: str


class _FakeModel:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def transcribe(self, audio: np.ndarray, **kwargs: object) -> tuple[list[_FakeSegment], object]:
        self.calls.append({"len": len(audio), **kwargs})
        return ([_FakeSegment(" Hello "), _FakeSegment("world! ")], object())


async def test_transcriber_translates_multilingual_and_falls_back_for_en_models() -> None:
    fake_model = _FakeModel()
    transcriber = WhisperTranscriber(
        model_size="small",
        language="auto",
        task="translate",
        cpu_threads=4,
    )

    with patch.object(WhisperTranscriber, "_create_model_sync", return_value=fake_model) as loader:
        audio = np.ones(1600, dtype=np.float32) * 0.1
        text = await transcriber.transcribe(audio)
        assert text == "Hello world!"
        loader.assert_called_once_with("small", 4)
        assert fake_model.calls[0]["language"] is None
        assert fake_model.calls[0]["task"] == "translate"
        assert fake_model.calls[0]["multilingual"] is True
        assert fake_model.calls[0]["vad_filter"] is True

        # Empty audio short-circuits without calling model
        assert await transcriber.transcribe(np.empty(0, dtype=np.float32)) == ""

        # Explicit Urdu translation disables per-segment auto-detection
        reload_needed = await transcriber.configure("small", "ur", "translate")
        assert reload_needed is False
        await transcriber.transcribe(audio)
        assert fake_model.calls[1]["language"] == "ur"
        assert fake_model.calls[1]["task"] == "translate"
        assert fake_model.calls[1]["multilingual"] is False

        # Reconfiguring to .en model reloads and forces transcribe/en
        reload_needed = await transcriber.configure("tiny.en", "ur", "translate")
        assert reload_needed is True
        await transcriber.transcribe(audio)
        assert loader.call_count == 2
        assert fake_model.calls[2]["language"] == "en"
        assert fake_model.calls[2]["task"] == "transcribe"
        assert fake_model.calls[2]["multilingual"] is False
