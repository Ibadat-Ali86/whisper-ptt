"""Contract and live session-bus RPC tests for WhisperPttDBusInterface."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from dbus_fast import DBusError
from dbus_fast.aio import MessageBus

from whisper_ptt.config import DaemonConfig
from whisper_ptt.controller import WhisperPttController
from whisper_ptt.dbus_service import DBUS_IFACE, DBUS_PATH, WhisperPttDBusInterface


def _make_iface(tmp_path: Path) -> WhisperPttDBusInterface:
    recorder = MagicMock()
    recorder.start = AsyncMock()
    recorder.stop = AsyncMock(return_value=None)
    recorder.cancel = AsyncMock()

    transcriber = MagicMock()
    transcriber.configure = AsyncMock(return_value=False)

    ctrl = WhisperPttController(
        config=DaemonConfig(),
        recorder=recorder,
        transcriber=transcriber,
        config_path=tmp_path / "config.json",
    )
    return WhisperPttDBusInterface(ctrl)


async def test_dbus_interface_rpc_roundtrip(tmp_path: Path) -> None:
    iface = _make_iface(tmp_path)
    xml = iface.introspect().to_xml()
    assert xml.attrib["name"] == DBUS_IFACE

    bus_name = f"com.github.ibadatali86.WhisperPttTest_{os.getpid()}"
    server_bus = await MessageBus().connect()
    client_bus = await MessageBus().connect()
    try:
        server_bus.export(DBUS_PATH, iface)
        await server_bus.request_name(bus_name)

        introspection = await client_bus.introspect(bus_name, DBUS_PATH)
        proxy = client_bus.get_proxy_object(bus_name, DBUS_PATH, introspection)
        remote = proxy.get_interface(DBUS_IFACE)

        assert await remote.call_get_status() == ["idle", "small", "KEY_RIGHTALT", ""]  # type: ignore[attr-defined]
        assert await remote.call_set_config("tiny.en", "KEY_F9", "ur", "translate") is True  # type: ignore[attr-defined]
        assert await remote.call_get_status() == ["idle", "tiny.en", "KEY_F9", ""]  # type: ignore[attr-defined]

        with pytest.raises(DBusError):
            await remote.call_set_config("bad-model", "KEY_F9", "en", "translate")  # type: ignore[attr-defined]
    finally:
        client_bus.disconnect()
        server_bus.disconnect()
