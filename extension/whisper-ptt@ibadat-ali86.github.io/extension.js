import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {
    DBUS_IFACE,
    DBUS_NAME,
    DBUS_PATH,
    TERMINAL_WM_CLASSES,
    hotkeyLabel,
} from './constants.js';

const PASTE_DELAY_MS = 45;
const SUBMIT_DELAY_MS = 75;
const OSD_HIDE_DELAY_MS = 1600;
const OSD_BOTTOM_OFFSET_PX = 96;

export default class WhisperPttExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._daemonPresent = false;
        this._state = 'offline';
        this._timeouts = new Set();
        this._dbusSignals = [];
        this._virtualKeyboard = null;

        this._buildPanelIndicator();
        this._buildOsdPill();
        this._connectSettings();
        this._watchDaemon();
    }

    disable() {
        this._clearTimeouts();

        if (this._nameWatcherId) {
            Gio.bus_unwatch_name(this._nameWatcherId);
            this._nameWatcherId = 0;
        }

        for (const subId of this._dbusSignals)
            Gio.DBus.session.signal_unsubscribe(subId);
        this._dbusSignals = [];

        if (this._settingsChangedId && this._settings) {
            this._settings.disconnect(this._settingsChangedId);
            this._settingsChangedId = 0;
        }

        if (this._osd) {
            Main.layoutManager.removeChrome(this._osd);
            this._osd.destroy();
            this._osd = null;
        }

        if (this._indicator) {
            this._indicator.destroy();
            this._indicator = null;
        }

        this._virtualKeyboard = null;
        this._settings = null;
    }

    _buildPanelIndicator() {
        this._indicator = new PanelMenu.Button(0.0, this.metadata.name, false);

        const box = new St.BoxLayout({style_class: 'whisper-ptt-panel-box'});
        this._panelIcon = new St.Icon({
            icon_name: 'audio-input-microphone-symbolic',
            style_class: 'system-status-icon whisper-ptt-panel-offline',
        });
        this._panelLabel = new St.Label({
            text: '',
            y_align: Clutter.ActorAlign.CENTER,
            visible: false,
        });
        box.add_child(this._panelIcon);
        box.add_child(this._panelLabel);
        this._indicator.add_child(box);

        this._statusItem = new PopupMenu.PopupMenuItem(_('Daemon offline — start whisper-ptt.service'), {
            reactive: false,
        });
        this._indicator.menu.addMenuItem(this._statusItem);
        this._indicator.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._toggleItem = new PopupMenu.PopupMenuItem(_('Start Listening'));
        this._toggleItem.connect('activate', () => this._toggleListening());
        this._indicator.menu.addMenuItem(this._toggleItem);

        const autoPasteItem = new PopupMenu.PopupSwitchMenuItem(
            _('Auto-paste on release'),
            this._settings.get_boolean('auto-paste')
        );
        this._settings.bind('auto-paste', autoPasteItem, 'active', Gio.SettingsBindFlags.DEFAULT);
        this._indicator.menu.addMenuItem(autoPasteItem);

        const autoSubmitItem = new PopupMenu.PopupSwitchMenuItem(
            _('Auto-press Enter after paste'),
            this._settings.get_boolean('auto-submit')
        );
        this._settings.bind('auto-submit', autoSubmitItem, 'active', Gio.SettingsBindFlags.DEFAULT);
        this._indicator.menu.addMenuItem(autoSubmitItem);

        this._indicator.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        const prefsItem = new PopupMenu.PopupMenuItem(_('Preferences'));
        prefsItem.connect('activate', () => this.openPreferences());
        this._indicator.menu.addMenuItem(prefsItem);

        Main.panel.addToStatusArea(this.uuid, this._indicator);
    }

    _buildOsdPill() {
        this._osd = new St.BoxLayout({
            style_class: 'whisper-ptt-pill',
            visible: false,
            reactive: false,
            can_focus: false,
        });

        this._osdIcon = new St.Icon({
            icon_name: 'audio-input-microphone-symbolic',
            style_class: 'whisper-ptt-pill-icon',
        });
        this._osdLabel = new St.Label({
            text: '',
            style_class: 'whisper-ptt-pill-label',
            y_align: Clutter.ActorAlign.CENTER,
        });

        this._osd.add_child(this._osdIcon);
        this._osd.add_child(this._osdLabel);

        Main.layoutManager.addChrome(this._osd, {
            affectsInputRegion: false,
            trackFullscreen: true,
        });
    }

    _connectSettings() {
        this._settingsChangedId = this._settings.connect('changed', (_settings, key) => {
            if (key === 'hotkey' || key === 'model-size' || key === 'language')
                this._pushConfigToDaemon();
            if (this._daemonPresent && this._state === 'idle')
                this._updateStatusDisplay('idle', '');
        });
    }

    _watchDaemon() {
        this._dbusSignals.push(
            Gio.DBus.session.signal_subscribe(
                DBUS_NAME,
                DBUS_IFACE,
                'StateChanged',
                DBUS_PATH,
                null,
                Gio.DBusSignalFlags.NONE,
                (_conn, _sender, _path, _iface, _signal, params) => {
                    const [state, detail] = params.deepUnpack();
                    this._onStateChanged(state, detail);
                }
            )
        );

        this._dbusSignals.push(
            Gio.DBus.session.signal_subscribe(
                DBUS_NAME,
                DBUS_IFACE,
                'TranscriptReady',
                DBUS_PATH,
                null,
                Gio.DBusSignalFlags.NONE,
                (_conn, _sender, _path, _iface, _signal, params) => {
                    const [text] = params.deepUnpack();
                    this._deliverTranscript(text);
                }
            )
        );

        this._dbusSignals.push(
            Gio.DBus.session.signal_subscribe(
                DBUS_NAME,
                DBUS_IFACE,
                'ErrorOccurred',
                DBUS_PATH,
                null,
                Gio.DBusSignalFlags.NONE,
                (_conn, _sender, _path, _iface, _signal, params) => {
                    const [_code, message] = params.deepUnpack();
                    this._showTransientOsd('error', message || _('Transcription error'));
                }
            )
        );

        this._nameWatcherId = Gio.bus_watch_name(
            Gio.BusType.SESSION,
            DBUS_NAME,
            Gio.BusNameWatcherFlags.NONE,
            () => {
                this._daemonPresent = true;
                this._pushConfigToDaemon();
                this._fetchDaemonStatus();
            },
            () => {
                this._daemonPresent = false;
                this._onStateChanged('offline', '');
            }
        );
    }

    _callDaemon(methodName, parameters = null, onReply = null) {
        Gio.DBus.session.call(
            DBUS_NAME,
            DBUS_PATH,
            DBUS_IFACE,
            methodName,
            parameters,
            null,
            Gio.DBusCallFlags.NONE,
            5000,
            null,
            (conn, res) => {
                try {
                    const reply = conn.call_finish(res);
                    if (onReply)
                        onReply(reply);
                } catch (err) {
                    logError(err, `Whisper PTT D-Bus call ${methodName} failed`);
                }
            }
        );
    }

    _fetchDaemonStatus() {
        this._callDaemon('GetStatus', null, reply => {
            const [state, _model, _hotkey, lastError] = reply.deepUnpack();
            this._onStateChanged(state, lastError);
        });
    }

    _pushConfigToDaemon() {
        if (!this._daemonPresent || !this._settings)
            return;

        const model = this._settings.get_string('model-size');
        const hotkey = this._settings.get_string('hotkey');
        const language = this._settings.get_string('language');

        this._callDaemon(
            'SetConfig',
            new GLib.Variant('(sss)', [model, hotkey, language])
        );
    }

    _toggleListening() {
        if (!this._daemonPresent) {
            this._showTransientOsd('error', _('Daemon offline'));
            return;
        }
        if (this._state === 'listening')
            this._callDaemon('StopRecording');
        else if (this._state === 'idle')
            this._callDaemon('StartRecording');
    }

    _onStateChanged(state, detail) {
        this._state = state;
        this._updateStatusDisplay(state, detail);
    }

    _updateStatusDisplay(state, detail) {
        if (!this._panelIcon || !this._statusItem)
            return;

        const hotkey = hotkeyLabel(this._settings.get_string('hotkey'));
        const model = this._settings.get_string('model-size');

        this._panelIcon.remove_style_class_name('whisper-ptt-panel-listening');
        this._panelIcon.remove_style_class_name('whisper-ptt-panel-transcribing');
        this._panelIcon.remove_style_class_name('whisper-ptt-panel-offline');

        if (state === 'listening') {
            this._panelIcon.add_style_class_name('whisper-ptt-panel-listening');
            this._panelLabel.text = _('Listening');
            this._panelLabel.visible = true;
            this._statusItem.label.text = _('Listening… (release key to transcribe)');
            this._toggleItem.label.text = _('Stop Listening');
            this._showOsd('listening', _('Listening…'));
        } else if (state === 'transcribing') {
            this._panelIcon.add_style_class_name('whisper-ptt-panel-transcribing');
            this._panelLabel.text = _('Transcribing');
            this._panelLabel.visible = true;
            this._statusItem.label.text = _('Transcribing with faster-whisper…');
            this._toggleItem.label.text = _('Transcribing…');
            this._showOsd('transcribing', _('Transcribing…'));
        } else if (state === 'loading') {
            this._panelLabel.text = _('Loading');
            this._panelLabel.visible = true;
            this._statusItem.label.text = _(`Loading ${model}…`);
            this._toggleItem.label.text = _('Loading model…');
            this._showOsd('transcribing', _(`Loading ${model}…`));
        } else if (state === 'idle') {
            this._panelLabel.visible = false;
            this._statusItem.label.text = _(`Ready (${model}) · Hold ${hotkey}`);
            this._toggleItem.label.text = _('Start Listening');
            this._hideOsd();
        } else if (state === 'error') {
            this._panelLabel.visible = false;
            this._statusItem.label.text = _(`Error: ${detail || 'Check logs'}`);
            this._toggleItem.label.text = _('Start Listening');
            this._showTransientOsd('error', detail || _('Error'));
        } else {
            this._panelIcon.add_style_class_name('whisper-ptt-panel-offline');
            this._panelLabel.visible = false;
            this._statusItem.label.text = _('Daemon offline — systemctl --user start whisper-ptt');
            this._toggleItem.label.text = _('Daemon Offline');
            this._hideOsd();
        }
    }

    _showOsd(mode, text) {
        if (!this._osd || !this._settings?.get_boolean('show-osd'))
            return;

        this._cancelOsdHideTimeout();
        this._osd.remove_style_class_name('whisper-ptt-pill-listening');
        this._osd.remove_style_class_name('whisper-ptt-pill-transcribing');
        this._osd.remove_style_class_name('whisper-ptt-pill-ready');
        this._osd.remove_style_class_name('whisper-ptt-pill-error');

        this._osdIcon.remove_style_class_name('whisper-ptt-pill-icon-listening');
        this._osdIcon.remove_style_class_name('whisper-ptt-pill-icon-transcribing');
        this._osdIcon.remove_style_class_name('whisper-ptt-pill-icon-ready');
        this._osdIcon.remove_style_class_name('whisper-ptt-pill-icon-error');

        this._osd.add_style_class_name(`whisper-ptt-pill-${mode}`);
        this._osdIcon.add_style_class_name(`whisper-ptt-pill-icon-${mode}`);
        this._osdLabel.text = text;
        this._osd.visible = true;

        const monitor = Main.layoutManager.primaryMonitor;
        if (monitor) {
            const x = Math.round(monitor.x + (monitor.width - this._osd.width) / 2);
            const y = Math.round(monitor.y + monitor.height - this._osd.height - OSD_BOTTOM_OFFSET_PX);
            this._osd.set_position(x, y);
        }
    }

    _showTransientOsd(mode, text) {
        this._showOsd(mode, text);
        this._cancelOsdHideTimeout();
        this._osdHideId = this._scheduleTimeout(OSD_HIDE_DELAY_MS, () => {
            this._osdHideId = 0;
            this._hideOsd();
        });
    }

    _hideOsd() {
        this._cancelOsdHideTimeout();
        if (this._osd)
            this._osd.visible = false;
    }

    _cancelOsdHideTimeout() {
        if (this._osdHideId) {
            GLib.source_remove(this._osdHideId);
            this._timeouts.delete(this._osdHideId);
            this._osdHideId = 0;
        }
    }

    _deliverTranscript(text) {
        const cleaned = (text ?? '').trim();
        if (!cleaned) {
            this._showTransientOsd('error', _('No speech detected'));
            return;
        }

        St.Clipboard.get_default().set_text(St.ClipboardType.CLIPBOARD, cleaned);

        if (!this._settings?.get_boolean('auto-paste')) {
            this._showTransientOsd('ready', _('Copied to clipboard'));
            return;
        }

        this._scheduleTimeout(PASTE_DELAY_MS, () => {
            this._sendPasteShortcut();
            if (this._settings?.get_boolean('auto-submit')) {
                this._scheduleTimeout(SUBMIT_DELAY_MS, () => {
                    this._sendKeyCombo([Clutter.KEY_Return]);
                    this._showTransientOsd('ready', _('Submitted'));
                });
            } else {
                this._showTransientOsd('ready', _('Pasted'));
            }
        });
    }

    _ensureVirtualKeyboard() {
        if (!this._virtualKeyboard) {
            const seat = Clutter.get_default_backend().get_default_seat();
            this._virtualKeyboard = seat.create_virtual_device(
                Clutter.InputDeviceType.KEYBOARD_DEVICE
            );
        }
        return this._virtualKeyboard;
    }

    _isTerminalFocused() {
        const focusWin = global.display.focus_window;
        if (!focusWin)
            return false;
        const wmClass = (focusWin.get_wm_class() ?? '').toLowerCase();
        const wmInstance = (focusWin.get_wm_class_instance?.() ?? '').toLowerCase();
        return TERMINAL_WM_CLASSES.has(wmClass) || TERMINAL_WM_CLASSES.has(wmInstance);
    }

    _sendPasteShortcut() {
        if (this._isTerminalFocused())
            this._sendKeyCombo([Clutter.KEY_Control_L, Clutter.KEY_Shift_L, Clutter.KEY_V]);
        else
            this._sendKeyCombo([Clutter.KEY_Control_L, Clutter.KEY_v]);
    }

    _sendKeyCombo(keyvals) {
        const vkbd = this._ensureVirtualKeyboard();
        const nowUs = GLib.get_monotonic_time();

        for (const keyval of keyvals)
            vkbd.notify_keyval(nowUs, keyval, Clutter.KeyState.PRESSED);

        for (let i = keyvals.length - 1; i >= 0; i--)
            vkbd.notify_keyval(nowUs + 1000, keyvals[i], Clutter.KeyState.RELEASED);
    }

    _scheduleTimeout(delayMs, callback) {
        let id = 0;
        id = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delayMs, () => {
            this._timeouts.delete(id);
            callback();
            return GLib.SOURCE_REMOVE;
        });
        this._timeouts.add(id);
        return id;
    }

    _clearTimeouts() {
        for (const id of this._timeouts)
            GLib.source_remove(id);
        this._timeouts.clear();
        this._osdHideId = 0;
    }
}
