//! Tests of the reports a computer gets.
use super::*;

fn key(k: Key, v: i32) -> InputEvent {
    InputEvent::new(EventType::KEY, k.code(), v)
}
fn rel(a: RelativeAxisType, v: i32) -> InputEvent {
    InputEvent::new(EventType::RELATIVE, a.0, v)
}

#[test]
fn every_key_of_the_keyboard_has_its_usage() {
    let known = [
        (Key::KEY_ESC, 0x29),
        (Key::KEY_1, 0x1e),
        (Key::KEY_BACKSPACE, 0x2a),
        (Key::KEY_Q, 0x14),
        (Key::KEY_P, 0x13),
        (Key::KEY_ENTER, 0x28),
        (Key::KEY_A, 0x04),
        (Key::KEY_L, 0x0f),
        (Key::KEY_APOSTROPHE, 0x34),
        (Key::KEY_BACKSLASH, 0x31),
        (Key::KEY_Z, 0x1d),
        (Key::KEY_SLASH, 0x38),
        (Key::KEY_RIGHTSHIFT, 0xe5),
        (Key::KEY_SPACE, 0x2c),
        (Key::KEY_CAPSLOCK, 0x39),
        (Key::KEY_F1, 0x3a),
        (Key::KEY_F10, 0x43),
        (Key::KEY_KP7, 0x5f),
        (Key::KEY_KPDOT, 0x63),
        (Key::KEY_102ND, 0x64),
        (Key::KEY_F11, 0x44),
        (Key::KEY_F12, 0x45),
        (Key::KEY_LEFTMETA, 0xe3),
        (Key::KEY_DOWN, 0x51),
    ];
    for (k, u) in known {
        assert_eq!(usage(k.code()), u, "{k:?}");
    }
    for k in crate::layout::all_codes() {
        assert_ne!(usage(k.code()), 0, "{k:?} would not reach the computer");
    }
}

#[test]
fn shift_a_and_letting_go() {
    let mut k = Keys::default();
    assert_eq!(k.event(&key(Key::KEY_LEFTSHIFT, 1)), Some([2, 0, 0, 0, 0, 0, 0, 0]));
    assert_eq!(k.event(&key(Key::KEY_A, 1)), Some([2, 0, 4, 0, 0, 0, 0, 0]));
    assert_eq!(k.event(&key(Key::KEY_A, 0)), Some([2, 0, 0, 0, 0, 0, 0, 0]));
    assert_eq!(k.event(&key(Key::KEY_LEFTSHIFT, 0)), Some([0; 8]));
}

#[test]
fn the_mouse_keeps_its_buttons_and_loses_no_way() {
    let m = Mouse::default().after(&[key(Key::BTN_LEFT, 1)]);
    let mut m = m.after(&[rel(RelativeAxisType::REL_X, -3), rel(RelativeAxisType::REL_Y, 40000)]);
    assert_eq!(m.report(), [1, 0xfd, 0xff, 0xff, 0x7f, 0, 0]);
    assert!(!m.still());
    assert_eq!(m.report(), [1, 0, 0, 0x41, 0x1c, 0, 0]);
    assert!(m.still());
    let mut w = m.after(&[key(Key::BTN_LEFT, 0), rel(RelativeAxisType::REL_WHEEL, -1)]);
    assert_eq!(w.report(), [0, 0, 0, 0, 0, 0xff, 0]);
}
