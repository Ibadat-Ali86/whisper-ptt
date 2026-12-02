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
    {id: 'tiny.en', label: 'tiny.en (Fastest, English-only)'},
    {id: 'base.en', label: 'base.en (Balanced, English-only)'},
    {id: 'small.en', label: 'small.en (Accurate, English-only)'},
    {id: 'tiny', label: 'tiny (Fastest, Multilingual)'},
    {id: 'base', label: 'base (Balanced, Multilingual)'},
    {id: 'small', label: 'small (Accurate, Multilingual)'},
    {id: 'medium.en', label: 'medium.en (High accuracy, slower on CPU)'},
    {id: 'medium', label: 'medium (High accuracy, Multilingual)'},
];

export const LANGUAGE_OPTIONS = [
    {id: 'en', label: 'English (en)'},
    {id: 'auto', label: 'Auto-detect'},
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
