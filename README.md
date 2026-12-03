# Whisper PTT

[![CI](https://github.com/Ibadat-Ali86/whisper-ptt/actions/workflows/ci.yml/badge.svg)](https://github.com/Ibadat-Ali86/whisper-ptt/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Ubuntu 24.04](https://img.shields.io/badge/Ubuntu-24.04%20Wayland%20%26%20X11-E95420.svg)](#requirements)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)](#requirements)

**Local, offline-first push-to-talk voice dictation & translation for Ubuntu GNOME (Wayland & X11)**, powered by [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper).

Designed as a lightweight, open-source Linux alternative to Wispr Flow / Superwhisper for developers and daily AI-agent users: **hold a key** (default: **Right Alt**), speak in **English, Urdu, Hindi, or mixed Hinglish**, and **release** to transcribe or translate into English and auto-paste directly into your focused chat box, IDE, terminal, or browser.

---

## Key Features

- **100% Local & Private**: Audio is captured in memory via `parecord` (zero audio files written to disk) and processed locally on CPU (`int8`) with `faster-whisper` + Silero VAD.
- **Multilingual → English Translation**: Built-in `task="translate"` mode listens to **Urdu (`ur`)**, **Hindi (`hi`)**, **Auto-detect (`auto`)**, or **English (`en`)** and outputs clean English text.
- **True Hold-to-Talk on Wayland & X11**: Uses Linux `evdev` (`input` group) to detect exact key press and key release globally—even where GNOME Wayland shortcuts lack key-release events.
- **Smart Auto-Paste Everywhere**: Uses GNOME Shell's `Clutter.VirtualInputDevice.notify_key` with evdev hardware keycodes to send `Ctrl+V` in IDEs/browsers (VS Code, Antigravity, Chrome) and `Ctrl+Shift+V` in terminals (GNOME Terminal, Alacritty, Kitty, WezTerm, Konsole).
- **Animated GNOME Shell 46 UI**:
  - Ubuntu top-bar indicator with quick toggles for **Translate to English**, **Spoken Language**, **Whisper Model**, **Auto-paste**, and **Auto-press Enter**.
  - Non-focus-stealing floating status pill with live animated equalizer bars (`Listening…`, `Translating to English…`, `✓ Pasted`).

---

## Architecture

```mermaid
flowchart LR
    K["Hotkey Press / Release (evdev)"] --> D["whisper-ptt-daemon (systemd --user)"]
    A["Microphone (parecord 16kHz RAM)"] --> D
    D --> W["faster-whisper (CPU int8 + Silero VAD)"]
    D <-- "Session D-Bus (com.github.ibadatali86.WhisperPtt)" --> E["GNOME Shell 46 Extension"]
    E --> P["Animated Pill OSD & Top-Bar Menu"]
    E --> C["St.Clipboard + Clutter Virtual Keyboard Paste"]
    C --> T["AI Agent / IDE / Terminal / Browser"]
```

---

## Requirements

- **OS**: Ubuntu 24.04 LTS (GNOME Shell 46 on Wayland or X11)
- **Permissions**: Your user must be in the `input` group for global `evdev` hotkey detection:
  ```bash
  sudo usermod -aG input "$USER"
  ```
  *(Log out and log back in if you just added yourself to `input`.)*
- **Tools**: `uv`, `parecord` (`pulseaudio-utils`), `glib-compile-schemas`, `gnome-extensions`, `systemd`

---

## Quick Install

```bash
git clone https://github.com/Ibadat-Ali86/whisper-ptt.git
cd whisper-ptt
./scripts/install.sh
```

> **First-time Wayland note:** GNOME Shell on Wayland only discovers newly installed user extension directories on session start. After running `./scripts/install.sh` for the first time, **log out and log back in once**, then verify:
>
> ```bash
> gnome-extensions enable whisper-ptt@ibadat-ali86.github.io
> gnome-extensions info whisper-ptt@ibadat-ali86.github.io
> ```

---

## Daily Usage

1. Click inside any input box (Antigravity, VS Code, terminal, ChatGPT, Claude, etc.).
2. **Press and hold `Right Alt`** — the floating pill animates **`Listening…`**.
3. Speak in English, Urdu, Hindi, or mixed Hinglish (up to 120 seconds per clip).
4. **Release `Right Alt`** — `faster-whisper` translates/transcribes locally and pastes directly into your active window.

### Customization (Top-Bar Menu or Preferences)

Click the **microphone icon** in your Ubuntu top bar to switch:
- **Push-to-Talk Hotkey**: `Right Alt`, `Right Ctrl`, `F8`, `F9`, `F10`, `F12`, `Pause`, `Scroll Lock`, `Caps Lock`
- **Whisper Model**: `small` (recommended multilingual CPU balance), `medium`, `base`, `tiny`, `base.en`, `tiny.en`
- **Spoken Language**: `Auto-detect`, `Urdu (ur)`, `Hindi (hi)`, `English (en)`
- **Output Mode**: `Translate to English` (default) or `Transcribe original language`
- **Transcript Delivery**: `Auto-paste on release` (on by default) and `Auto-press Enter after paste` (off by default for safety)

---

## Troubleshooting

- **Check background daemon status & logs**:
  ```bash
  systemctl --user status whisper-ptt.service
  journalctl --user -u whisper-ptt.service -f
  ```
- **Extension not listed after first install**: Log out and log back in once so GNOME Shell Wayland scans `~/.local/share/gnome-shell/extensions/`.

---

## Uninstall

```bash
./scripts/uninstall.sh
```

---

## Contributing & License

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and CI checks. Released under the [MIT License](LICENSE).
