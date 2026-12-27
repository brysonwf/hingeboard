//! Typing: modifiers latch on a tap (tap again to drop them) and apply to the next key; Caps Lock toggles.
//! Super is a key of its own too: a short tap on it alone sends it (OpenDuo's Start opens). Held a moment it latches like
//! the others, and with another key touched meanwhile it is that key's modifier.
use crate::input::Devices;
use crate::layout::is_modifier;
use evdev::Key;

/// A finger on Super for less than this is a tap; longer, it latches.
const SUPER_TAP_MS: u128 = 350;

#[derive(Default)]
pub struct KeyState {
    pub latched: Vec<Key>,
    pub caps: bool,
    /// Super was just touched, and nothing else since: letting it go may send it alone.
    alone: bool,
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
            self.latch(code);
            return false;
        }
        self.not_alone();
        if code == Key::KEY_CAPSLOCK {
            self.caps = !self.caps;
            dev.tap(&[], code);
            return false;
        }
        let mods = std::mem::take(&mut self.latched);
        dev.tap(&mods, code);
        true
    }

    /// The finger left a key, `held` ms after it landed.
    pub fn release(&mut self, dev: &mut Devices, code: Key, held: u128) {
        if self.sends_alone(code, held) {
            dev.tap(&[], code);
        }
    }

    /// Something else was touched, or the touch was taken away: Super is not a key of its own this time.
    pub fn not_alone(&mut self) {
        self.alone = false;
    }

    fn latch(&mut self, code: Key) {
        match self.latched.iter().position(|k| *k == code) {
            Some(i) => {
                self.latched.remove(i);
                self.alone = false;
            }
            None => {
                self.alone = code == Key::KEY_LEFTMETA && self.latched.is_empty();
                self.latched.push(code);
            }
        }
    }

    /// Super let go after a short tap with nothing else: it is no modifier any more, but typed itself.
    fn sends_alone(&mut self, code: Key, held: u128) -> bool {
        if code != Key::KEY_LEFTMETA || !std::mem::take(&mut self.alone) || held >= SUPER_TAP_MS {
            return false;
        }
        self.latched.retain(|k| *k != code);
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const SUPER: Key = Key::KEY_LEFTMETA;

    #[test]
    fn a_short_tap_on_super_sends_it() {
        let mut k = KeyState::default();
        for _ in 0..2 {
            k.latch(SUPER); // the second tap too: Start closes again
            assert!(k.sends_alone(SUPER, 90));
            assert!(k.latched.is_empty());
        }
    }

    #[test]
    fn held_super_latches_for_the_next_key() {
        let mut k = KeyState::default();
        k.latch(SUPER);
        assert!(!k.sends_alone(SUPER, SUPER_TAP_MS));
        assert!(k.is_latched(SUPER));
        k.latch(SUPER); // a tap drops it, as with the other modifiers, and opens nothing
        assert!(!k.sends_alone(SUPER, 90));
        assert!(k.latched.is_empty());
    }

    #[test]
    fn super_with_another_key_is_a_modifier() {
        let mut k = KeyState::default();
        k.latch(SUPER);
        k.not_alone(); // what press does for an arrow
        assert!(!k.sends_alone(SUPER, 90));
        for order in [[SUPER, Key::KEY_LEFTSHIFT], [Key::KEY_LEFTSHIFT, SUPER]] {
            let mut k = KeyState::default();
            order.iter().for_each(|m| k.latch(*m));
            assert!(!k.sends_alone(SUPER, 90));
            assert_eq!(k.latched, order);
        }
    }

    #[test]
    fn the_other_modifiers_only_latch() {
        let mut k = KeyState::default();
        k.latch(Key::KEY_LEFTCTRL);
        assert!(!k.sends_alone(Key::KEY_LEFTCTRL, 90));
        assert!(k.is_latched(Key::KEY_LEFTCTRL));
    }
}
