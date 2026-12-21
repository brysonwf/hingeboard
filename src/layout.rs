//! The keyboard layout: rows of keys as (label, key code, width in key units), drawn for laptop posture.
use evdev::Key;

pub struct KeyDef {
    pub label: &'static str,
    pub code: Key,
    pub width: f64,
}

const fn k(label: &'static str, code: Key, width: f64) -> KeyDef {
    KeyDef { label, code, width }
}

pub const ROWS: &[&[KeyDef]] = &[
    &[
        k("Esc", Key::KEY_ESC, 1.0),
        k("1", Key::KEY_1, 1.0),
        k("2", Key::KEY_2, 1.0),
        k("3", Key::KEY_3, 1.0),
        k("4", Key::KEY_4, 1.0),
        k("5", Key::KEY_5, 1.0),
        k("6", Key::KEY_6, 1.0),
        k("7", Key::KEY_7, 1.0),
        k("8", Key::KEY_8, 1.0),
        k("9", Key::KEY_9, 1.0),
        k("0", Key::KEY_0, 1.0),
        k("-", Key::KEY_MINUS, 1.0),
        k("=", Key::KEY_EQUAL, 1.0),
        k("Bksp", Key::KEY_BACKSPACE, 1.6),
    ],
    &[
        k("Tab", Key::KEY_TAB, 1.4),
        k("q", Key::KEY_Q, 1.0),
        k("w", Key::KEY_W, 1.0),
        k("e", Key::KEY_E, 1.0),
        k("r", Key::KEY_R, 1.0),
        k("t", Key::KEY_T, 1.0),
        k("y", Key::KEY_Y, 1.0),
        k("u", Key::KEY_U, 1.0),
        k("i", Key::KEY_I, 1.0),
        k("o", Key::KEY_O, 1.0),
        k("p", Key::KEY_P, 1.0),
        k("[", Key::KEY_LEFTBRACE, 1.0),
        k("]", Key::KEY_RIGHTBRACE, 1.0),
        k(r"\", Key::KEY_BACKSLASH, 1.2),
    ],
    &[
        k("Caps", Key::KEY_CAPSLOCK, 1.7),
        k("a", Key::KEY_A, 1.0),
        k("s", Key::KEY_S, 1.0),
        k("d", Key::KEY_D, 1.0),
        k("f", Key::KEY_F, 1.0),
        k("g", Key::KEY_G, 1.0),
        k("h", Key::KEY_H, 1.0),
        k("j", Key::KEY_J, 1.0),
        k("k", Key::KEY_K, 1.0),
        k("l", Key::KEY_L, 1.0),
        k(";", Key::KEY_SEMICOLON, 1.0),
        k("'", Key::KEY_APOSTROPHE, 1.0),
        k("Enter", Key::KEY_ENTER, 1.9),
    ],
    &[
        k("Shift", Key::KEY_LEFTSHIFT, 2.2),
        k("z", Key::KEY_Z, 1.0),
        k("x", Key::KEY_X, 1.0),
        k("c", Key::KEY_C, 1.0),
        k("v", Key::KEY_V, 1.0),
        k("b", Key::KEY_B, 1.0),
        k("n", Key::KEY_N, 1.0),
        k("m", Key::KEY_M, 1.0),
        k(",", Key::KEY_COMMA, 1.0),
        k(".", Key::KEY_DOT, 1.0),
        k("/", Key::KEY_SLASH, 1.0),
        k("Shift", Key::KEY_RIGHTSHIFT, 2.4),
    ],
    &[
        k("Ctrl", Key::KEY_LEFTCTRL, 1.4),
        k("Super", Key::KEY_LEFTMETA, 1.3),
        k("Alt", Key::KEY_LEFTALT, 1.3),
        k("", Key::KEY_SPACE, 5.4),
        k("Alt", Key::KEY_RIGHTALT, 1.2),
        k("<", Key::KEY_LEFT, 1.0),
        k("^", Key::KEY_UP, 1.0),
        k("v", Key::KEY_DOWN, 1.0),
        k(">", Key::KEY_RIGHT, 1.0),
    ],
];

const SHIFT_FROM: &str = r#"1234567890-=[]\;',./`"#;
const SHIFT_TO: &str = r#"!@#$%^&*()_+{}|:"<>?~"#;

/// What a key shows with Shift or Caps Lock on.
pub fn label(def: &KeyDef, shift: bool, caps: bool) -> String {
    let l = def.label;
    if l.len() == 1 && l.chars().all(|c| c.is_ascii_lowercase()) {
        return if shift ^ caps { l.to_uppercase() } else { l.to_string() };
    }
    if shift && l.chars().count() == 1 {
        if let Some(i) = SHIFT_FROM.find(l) {
            return SHIFT_TO[i..].chars().next().map(String::from).unwrap_or_default();
        }
    }
    l.to_string()
}

pub fn is_modifier(code: Key) -> bool {
    matches!(
        code,
        Key::KEY_LEFTSHIFT
            | Key::KEY_RIGHTSHIFT
            | Key::KEY_LEFTCTRL
            | Key::KEY_LEFTMETA
            | Key::KEY_LEFTALT
            | Key::KEY_RIGHTALT
    )
}

pub fn is_letter(def: &KeyDef) -> bool {
    def.label.len() == 1 && def.label.chars().all(|c| c.is_ascii_lowercase())
}

/// Every key code the virtual keyboard must declare.
pub fn all_codes() -> impl Iterator<Item = Key> {
    ROWS.iter().flat_map(|r| r.iter().map(|d| d.code))
}
