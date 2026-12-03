"""CLI entrypoint and daemon lifecycle management for whisper-ptt."""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
from pathlib import Path

from dbus_fast.aio import MessageBus

from whisper_ptt.audio import AudioRecorder
from whisper_ptt.config import load_config
from whisper_ptt.controller import WhisperPttController
from whisper_ptt.dbus_service import DBUS_NAME, DBUS_PATH, WhisperPttDBusInterface
from whisper_ptt.hotkey import HotkeyError, HotkeyMonitor
from whisper_ptt.logging_setup import configure_logging
from whisper_ptt.transcriber import WhisperTranscriber

logger = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse daemon CLI flags."""
    parser = argparse.ArgumentParser(description="Local faster-whisper push-to-talk daemon")
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional path to JSON configuration file",
    )
    parser.add_argument(
        "--prewarm",
        action="store_true",
        help="Load the Whisper model into memory on startup",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser.parse_args(argv)


async def run_daemon(config_path: Path | None, prewarm: bool) -> None:
    """Run D-Bus service and evdev hotkey loop until SIGINT or SIGTERM."""
    config = load_config(config_path)
    bus = await MessageBus().connect()

    controller_holder: list[WhisperPttController] = []
    iface_holder: list[WhisperPttDBusInterface] = []

    async def on_state(state: str, detail: str) -> None:
        if iface_holder:
            iface_holder[0].StateChanged(state, detail)

    async def on_transcript(text: str) -> None:
        if iface_holder:
            iface_holder[0].TranscriptReady(text)

    async def on_error(code: str, msg: str) -> None:
        if iface_holder:
            iface_holder[0].ErrorOccurred(code, msg)

    async def on_audio_cap() -> None:
        if controller_holder:
            await controller_holder[0].stop_recording()

    recorder = AudioRecorder(
        max_duration_seconds=config.max_recording_seconds,
        min_duration_seconds=config.min_recording_seconds,
        on_limit_reached=on_audio_cap,
    )
    transcriber = WhisperTranscriber(
        model_size=config.model_size,
        language=config.language,
        task=config.task,
        cpu_threads=config.cpu_threads,
    )
    controller = WhisperPttController(
        config=config,
        recorder=recorder,
        transcriber=transcriber,
        config_path=config_path,
        on_state_changed=on_state,
        on_transcript_ready=on_transcript,
        on_error=on_error,
    )
    controller_holder.append(controller)

    iface = WhisperPttDBusInterface(controller)
    iface_holder.append(iface)

    bus.export(DBUS_PATH, iface)
    await bus.request_name(DBUS_NAME)
    logger.info("Registered D-Bus service %s", DBUS_NAME, extra={"operation": "dbus_ready"})

    monitor = HotkeyMonitor(
        key_name=config.hotkey,
        on_press=controller.start_recording,
        on_release=controller.stop_recording,
    )
    controller.attach_hotkey_monitor(monitor)

    try:
        await monitor.start()
    except HotkeyError as exc:
        logger.error("Hotkey monitor inactive: %s", exc, extra={"operation": "hotkey_init"})
        iface.ErrorOccurred("hotkey_error", str(exc))

    if prewarm:
        asyncio.create_task(controller.prewarm())

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop_event.set)

    try:
        await stop_event.wait()
    finally:
        logger.info("Shutting down whisper-ptt daemon", extra={"operation": "shutdown"})
        await controller.cancel_recording()
        await monitor.stop()
        bus.disconnect()


def cli_entrypoint(argv: list[str] | None = None) -> None:
    """Synchronous console script entrypoint."""
    args = parse_args(argv)
    configure_logging(logging.DEBUG if args.verbose else logging.INFO)
    asyncio.run(run_daemon(config_path=args.config, prewarm=args.prewarm))
