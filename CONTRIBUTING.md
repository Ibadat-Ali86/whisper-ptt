# Contributing to Whisper PTT

Contributions, bug reports, and pull requests are welcome.

## Development Setup

```bash
git clone https://github.com/Ibadat-Ali86/whisper-ptt.git
cd whisper-ptt
uv sync --group dev
```

## Quality Checks

Run all checks locally before opening a pull request:

```bash
uv run pytest -v
uv run ruff check daemon tests
uv run mypy daemon/src
glib-compile-schemas --strict extension/whisper-ptt@ibadat-ali86.github.io/schemas/
node --check \
  extension/whisper-ptt@ibadat-ali86.github.io/constants.js \
  extension/whisper-ptt@ibadat-ali86.github.io/extension.js \
  extension/whisper-ptt@ibadat-ali86.github.io/prefs.js
```

## Project Layout

- `daemon/src/whisper_ptt/` — Python 3.12 `systemd --user` daemon (`evdev`, `parecord`, `faster-whisper`, `dbus-fast`)
- `extension/whisper-ptt@ibadat-ali86.github.io/` — GNOME Shell 46 ESM extension, Adwaita preferences, GSettings schema, and styling
- `systemd/` — User systemd unit file
- `scripts/` — Idempotent install and uninstall scripts
- `tests/` — Unit and session D-Bus contract tests
