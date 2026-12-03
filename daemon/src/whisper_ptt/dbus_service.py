"""Session D-Bus interface bridging GNOME Shell extension and WhisperPttController."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dbus_fast import DBusError, ErrorType
from dbus_fast.service import ServiceInterface, dbus_method, dbus_signal

from whisper_ptt.config import ConfigError
from whisper_ptt.controller import WhisperPttController

if TYPE_CHECKING:
    # WHY: dbus-fast requires DBus signature strings ('s', 'b', 'ss', 'ssss')
    # as runtime annotations; defining them under TYPE_CHECKING keeps mypy strict clean.
    s = str
    b = bool
    ss = list[str]
    ssss = list[str]

DBUS_NAME = "com.github.ibadatali86.WhisperPtt"
DBUS_PATH = "/com/github/ibadatali86/WhisperPtt"
DBUS_IFACE = "com.github.ibadatali86.WhisperPtt"


class WhisperPttDBusInterface(ServiceInterface):
    """D-Bus service exposing push-to-talk control methods and status signals."""

    def __init__(self, controller: WhisperPttController) -> None:
        super().__init__(DBUS_IFACE)
        self._controller = controller

    @dbus_method()
    async def StartRecording(self) -> "b":
        """Start capturing microphone audio."""
        return await self._controller.start_recording()

    @dbus_method()
    async def StopRecording(self) -> "b":
        """Stop capture and transcribe the recorded audio."""
        return await self._controller.stop_recording()

    @dbus_method()
    async def CancelRecording(self) -> "b":
        """Cancel capture without transcribing."""
        return await self._controller.cancel_recording()

    @dbus_method()
    async def GetStatus(self) -> "ssss":
        """Return (state, model_size, hotkey, last_error)."""
        cfg = self._controller.config
        return [
            self._controller.state,
            cfg.model_size,
            cfg.hotkey,
            self._controller.last_error,
        ]

    @dbus_method()
    async def SetConfig(
        self,
        model_size: "s",
        hotkey: "s",
        language: "s",
        task: "s",
    ) -> "b":
        """Validate and apply model, hotkey, language, and task configuration."""
        try:
            return await self._controller.update_config(model_size, hotkey, language, task)
        except ConfigError as exc:
            raise DBusError(ErrorType.INVALID_ARGS, str(exc)) from exc

    @dbus_signal()
    def StateChanged(self, state: "s", detail: "s") -> "ss":
        """Emit state transitions (idle, loading, listening, transcribing)."""
        return [state, detail]

    @dbus_signal()
    def TranscriptReady(self, text: "s") -> "s":
        """Emit transcribed text when inference completes."""
        return text

    @dbus_signal()
    def ErrorOccurred(self, code: "s", message: "s") -> "ss":
        """Emit structured error notifications to the desktop extension."""
        return [code, message]
