# Whisper PTT

Lightweight, local push-to-talk voice dictation for **Ubuntu GNOME (Wayland & X11)** powered by [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper).

Hold your configured hotkey (default: **Right Alt**), speak your prompt, and release the key. Your speech is transcribed locally on CPU (`int8`) and pasted directly into whichever window is focused—AI coding agents, terminals, IDEs, or browser chats—without sending audio to any cloud API.

## Architecture

- **Background Daemon (`whisper-ptt.service`)**: Python 3.12 `systemd --user` service using `evdev` (global press/release detection on Wayland & X11), `parecord` (in-memory 16 kHz PCM capture, zero audio written to disk), `faster-whisper`, and a local session D-Bus interface (`com.github.ibadatali86.WhisperPtt`).
- **GNOME Shell 46 Extension (`whisper-ptt@ibadat-ali86.github.io`)**: Top-bar indicator, non-intrusive floating status pill (`Listening…` / `Transcribing…`), Adwaita preferences UI, clipboard delivery, and Wayland virtual keyboard smart paste (`Ctrl+V` in browsers/IDEs, `Ctrl+Shift+V` in terminals).

## Requirements

- Ubuntu 24.04 (GNOME Shell 46 on Wayland or X11)
- User membership in the `input` group (for global key-release detection via `/dev/input/event*`)
- `uv`, `parecord` (PulseAudio/PipeWire utils), `glib-compile-schemas`, `gnome-extensions`

## Installation

```bash
git clone https://github.com/Ibadat-Ali86/whisper-ptt.git
cd whisper-ptt
./scripts/install.sh
```

> **Note on GNOME Shell Wayland:** On first install, GNOME Shell only discovers newly added user extensions after logging out and logging back in. Once logged back in, enable it with:
>
> ```bash
> gnome-extensions enable whisper-ptt@ibadat-ali86.github.io
> ```

## Usage

1. Hold **Right Alt** (customizable in Extension Preferences: `Right Ctrl`, `F8`, `F9`, `F10`, `F12`, `Pause`, `Scroll Lock`, `Caps Lock`).
2. Speak while the **Listening…** pill is visible.
3. Release the key—your transcript is copied and pasted into the active window so you can review and hit Enter (optional **Auto-press Enter after paste** toggle is available in the top-bar menu and Preferences).

## Development & Tests

```bash
uv sync --group dev
uv run pytest
uv run ruff check daemon tests
uv run mypy daemon/src
```

## License

MIT — see [LICENSE](LICENSE).
