export const DBUS_NAME = 'com.github.ibadatali86.WhisperPtt';
export const DBUS_PATH = '/com/github/ibadatali86/WhisperPtt';
export const DBUS_IFACE = 'com.github.ibadatali86.WhisperPtt';

export const HOTKEY_OPTIONS = [
    {id: 'KEY_RIGHTALT', label: 'Right Alt'},
    {id: 'KEY_RIGHTCTRL', label: 'Right Ctrl'},
    {id: 'KEY_F8', label: 'F8'},
    {id: 'KEY_F9', label: 'F9'},
    {id: 'KEY_F10', label: 'F10'},
    {id: 'KEY_F12', label: 'F12'},
    {id: 'KEY_PAUSE', label: 'Pause / Break'},
    {id: 'KEY_SCROLLLOCK', label: 'Scroll Lock'},
    {id: 'KEY_CAPSLOCK', label: 'Caps Lock'},
];

export const MODEL_OPTIONS = [
    {id: 'small', label: 'small (Multilingual · Best CPU Balance)'},
    {id: 'medium', label: 'medium (Multilingual · High Accuracy)'},
    {id: 'base', label: 'base (Multilingual · Fast)'},
    {id: 'tiny', label: 'tiny (Multilingual · Fastest)'},
    {id: 'base.en', label: 'base.en (English-only · Balanced)'},
    {id: 'tiny.en', label: 'tiny.en (English-only · Fastest)'},
    {id: 'small.en', label: 'small.en (English-only · Accurate)'},
    {id: 'medium.en', label: 'medium.en (English-only · Heavy CPU)'},
];

export const LANGUAGE_OPTIONS = [
    {id: 'auto', label: 'Auto-detect (Urdu / Hindi / English)'},
    {id: 'ur', label: 'Urdu (ur)'},
    {id: 'hi', label: 'Hindi (hi)'},
    {id: 'en', label: 'English (en)'},
];

export const TASK_OPTIONS = [
    {id: 'translate', label: 'Translate to English'},
    {id: 'transcribe', label: 'Transcribe original language'},
];

export const TERMINAL_WM_CLASSES = new Set([
    'gnome-terminal-server',
    'org.gnome.terminal',
    'org.gnome.console',
    'kgx',
    'alacritty',
    'kitty',
    'wezterm',
    'org.wezfurlong.wezterm',
    'tilix',
    'terminator',
    'konsole',
    'foot',
    'xterm',
    'urxvt',
    'xfce4-terminal',
    'mate-terminal',
]);

export function hotkeyLabel(id) {
    return HOTKEY_OPTIONS.find(opt => opt.id === id)?.label ?? id;
}

export function languageShortLabel(id) {
    const map = {auto: 'Auto', ur: 'Urdu', hi: 'Hindi', en: 'EN'};
    return map[id] ?? id;
}
