//! Typing: modifiers latch on a tap (tap again to drop them) and apply to the next key; Caps Lock toggles.
use crate::input::Devices;
use crate::layout::is_modifier;
use evdev::Key;

#[derive(Default)]
pub struct KeyState {
    pub latched: Vec<Key>,
    pub caps: bool,
}

impl KeyState {
    pub fn shift(&self) -> bool {
        self.latched.iter().any(|k| matches!(*k, Key::KEY_LEFTSHIFT | Key::KEY_RIGHTSHIFT))
    }

    pub fn is_latched(&self, code: Key) -> bool {
        self.latched.contains(&code)
    }

    /// A key was touched. Returns true when it typed something (so holding it may repeat).
    pub fn press(&mut self, dev: &mut Devices, code: Key) -> bool {
        if is_modifier(code) {
            match self.latched.iter().position(|k| *k == code) {
                Some(i) => {
                    self.latched.remove(i);
                }
                None => self.latched.push(code),
            }
            return false;
        }
        if code == Key::KEY_CAPSLOCK {
            self.caps = !self.caps;
            dev.tap(&[], code);
            return false;
        }
        let mods = std::mem::take(&mut self.latched);
        dev.tap(&mods, code);
        true
    }
}
