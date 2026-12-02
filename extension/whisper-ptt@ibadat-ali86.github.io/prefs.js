import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences, gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

import {HOTKEY_OPTIONS, LANGUAGE_OPTIONS, MODEL_OPTIONS} from './constants.js';

function createComboRow(title, subtitle, options, settings, key) {
    const labels = options.map(opt => opt.label);
    const model = Gtk.StringList.new(labels);
    const row = new Adw.ComboRow({
        title,
        subtitle,
        model,
    });

    const syncFromSettings = () => {
        const current = settings.get_string(key);
        const idx = options.findIndex(opt => opt.id === current);
        if (idx >= 0 && row.selected !== idx)
            row.selected = idx;
    };

    syncFromSettings();

    row.connect('notify::selected', () => {
        const chosen = options[row.selected];
        if (chosen && chosen.id !== settings.get_string(key))
            settings.set_string(key, chosen.id);
    });

    settings.connect(`changed::${key}`, syncFromSettings);
    return row;
}

export default class WhisperPttPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        const settings = this.getSettings();
        window.set_default_size(520, 480);

        const page = new Adw.PreferencesPage({
            title: _('Whisper PTT'),
            icon_name: 'audio-input-microphone-symbolic',
        });

        const hotkeyGroup = new Adw.PreferencesGroup({
            title: _('Voice Trigger & Model'),
            description: _('Hold the selected key to record. Release to transcribe and paste.'),
        });

        hotkeyGroup.add(createComboRow(
            _('Push-to-Talk Key'),
            _('Global evdev key detected across all Wayland and X11 apps'),
            HOTKEY_OPTIONS,
            settings,
            'hotkey'
        ));

        hotkeyGroup.add(createComboRow(
            _('Faster-Whisper Model'),
            _('Larger models improve accuracy at the cost of CPU time and RAM'),
            MODEL_OPTIONS,
            settings,
            'model-size'
        ));

        hotkeyGroup.add(createComboRow(
            _('Language'),
            _('Fixing English reduces latency and prevents mis-detection'),
            LANGUAGE_OPTIONS,
            settings,
            'language'
        ));

        const behaviorGroup = new Adw.PreferencesGroup({
            title: _('Transcript Delivery'),
        });

        const autoPasteRow = new Adw.SwitchRow({
            title: _('Auto-paste into active window'),
            subtitle: _('Uses Ctrl+V in apps/IDEs/browsers and Ctrl+Shift+V in terminals'),
        });
        settings.bind('auto-paste', autoPasteRow, 'active', Gio.SettingsBindFlags.DEFAULT);
        behaviorGroup.add(autoPasteRow);

        const autoSubmitRow = new Adw.SwitchRow({
            title: _('Auto-press Enter after paste'),
            subtitle: _('Immediately submits the transcript to the focused AI agent'),
        });
        settings.bind('auto-submit', autoSubmitRow, 'active', Gio.SettingsBindFlags.DEFAULT);
        behaviorGroup.add(autoSubmitRow);

        const osdRow = new Adw.SwitchRow({
            title: _('Show floating status pill'),
            subtitle: _('Displays a compact Listening / Transcribing indicator on screen'),
        });
        settings.bind('show-osd', osdRow, 'active', Gio.SettingsBindFlags.DEFAULT);
        behaviorGroup.add(osdRow);

        page.add(hotkeyGroup);
        page.add(behaviorGroup);
        window.add(page);
    }
}
