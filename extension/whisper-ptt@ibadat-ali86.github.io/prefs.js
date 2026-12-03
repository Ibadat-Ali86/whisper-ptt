import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences, gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

import {HOTKEY_OPTIONS, LANGUAGE_OPTIONS, MODEL_OPTIONS, TASK_OPTIONS} from './constants.js';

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
        window.set_default_size(540, 560);

        const page = new Adw.PreferencesPage({
            title: _('Whisper PTT'),
            icon_name: 'audio-input-microphone-symbolic',
        });

        const hotkeyGroup = new Adw.PreferencesGroup({
            title: _('Voice Trigger & Translation'),
            description: _('Hold the key to speak Urdu, Hindi, or English; release to translate & paste.'),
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
            _('Use small or medium for Urdu/Hindi translation; .en models are English-only'),
            MODEL_OPTIONS,
            settings,
            'model-size'
        ));

        hotkeyGroup.add(createComboRow(
            _('Spoken Language'),
            _('Pick Urdu/Hindi for short phrases, or Auto-detect for mixed Hinglish/Urdu-English'),
            LANGUAGE_OPTIONS,
            settings,
            'language'
        ));

        hotkeyGroup.add(createComboRow(
            _('Output Mode'),
            _('Translate converts spoken Urdu/Hindi/etc. directly into English text'),
            TASK_OPTIONS,
            settings,
            'task'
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
            title: _('Show floating animated pill'),
            subtitle: _('Displays an animated Listening / Translating / Pasted indicator on screen'),
        });
        settings.bind('show-osd', osdRow, 'active', Gio.SettingsBindFlags.DEFAULT);
        behaviorGroup.add(osdRow);

        page.add(hotkeyGroup);
        page.add(behaviorGroup);
        window.add(page);
    }
}
