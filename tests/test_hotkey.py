"""Unit tests for evdev push-to-talk hotkey state machine."""

from __future__ import annotations

import pytest
from evdev import ecodes

from whisper_ptt.hotkey import (
    KEY_PRESS,
    KEY_RELEASE,
    KEY_REPEAT,
    HotkeyError,
    HotkeyMonitor,
    resolve_keycode,
)


def test_resolve_keycode_valid_and_invalid() -> None:
    assert resolve_keycode("KEY_RIGHTALT") == ecodes.KEY_RIGHTALT
    with pytest.raises(HotkeyError):
        resolve_keycode("KEY_NONEXISTENT_999")


async def test_hotkey_monitor_deduplicates_repeat_and_other_keys() -> None:
    events: list[str] = []

    async def on_press() -> None:
        events.append("press")

    async def on_release() -> None:
        events.append("release")

    monitor = HotkeyMonitor("KEY_RIGHTALT", on_press=on_press, on_release=on_release)
    target = ecodes.KEY_RIGHTALT

    # Unrelated key ignored
    await monitor.handle_key_event(ecodes.KEY_A, KEY_PRESS)
    await monitor.handle_key_event(ecodes.KEY_A, KEY_RELEASE)
    # Release before press ignored
    await monitor.handle_key_event(target, KEY_RELEASE)
    # Press -> repeat -> duplicate press -> release
    await monitor.handle_key_event(target, KEY_PRESS)
    await monitor.handle_key_event(target, KEY_REPEAT)
    await monitor.handle_key_event(target, KEY_PRESS)
    await monitor.handle_key_event(target, KEY_RELEASE)
    await monitor.handle_key_event(target, KEY_RELEASE)

    assert events == ["press", "release"]
