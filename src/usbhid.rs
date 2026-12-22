//! The phone as a USB keyboard and mouse for a computer it is plugged into (Bryson 2026-12-21: "plug this phone into a
//! computer and use it as a keyboard mouse and USB key"). HINGEBOARD_USB=DIR: the keys and the pointer go to DIR/kbd and
//! DIR/mouse (the kernel's HID gadget, /dev/hidg*, set up by packaging/hingeboard-usb) instead of this phone's own system.
//! Reports: keyboard = modifiers, 0, six keys (the boot layout); mouse = buttons, x, y (16 bit), wheel, sideways wheel.
use evdev::{EventType, InputEvent, Key, RelativeAxisType};
use std::fs::File;
use std::io::{self, Write};
use std::path::PathBuf;
use std::sync::mpsc::{channel, Receiver, Sender};

/// The folder of the computer's keyboard and mouse, when the phone is to be one.
pub fn dir() -> Option<PathBuf> {
    std::env::var_os("HINGEBOARD_USB").filter(|d| !d.is_empty()).map(PathBuf::from)
}

/// A computer is at the other end of the USB cable (it has set this phone up as a device; a charger never does).
pub fn computer_there() -> bool {
    std::fs::read_dir("/sys/class/udc")
        .into_iter()
        .flatten()
        .flatten()
        .any(|u| std::fs::read_to_string(u.path().join("state")).is_ok_and(|s| s.trim() == "configured"))
}

/// evdev key code -> HID keyboard usage, for every key Hingeboard has (0 = none).
fn usage(code: u16) -> u8 {
    #[rustfmt::skip]
    const FROM_ESC: [u8; 87] = [
        // Esc 1-0 - = Backspace Tab q-p [ ] Enter LCtrl a-l ; ' ` LShift \ z-/ RShift KP* LAlt Space Caps F1-F10
        0x29, 0x1e, 0x1f, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2d, 0x2e, 0x2a, 0x2b,
        0x14, 0x1a, 0x08, 0x15, 0x17, 0x1c, 0x18, 0x0c, 0x12, 0x13, 0x2f, 0x30, 0x28, 0xe0,
        0x04, 0x16, 0x07, 0x09, 0x0a, 0x0b, 0x0d, 0x0e, 0x0f, 0x33, 0x34, 0x35, 0xe1, 0x31,
        0x1d, 0x1b, 0x06, 0x19, 0x05, 0x11, 0x10, 0x36, 0x37, 0x38, 0xe5, 0x55, 0xe2, 0x2c, 0x39,
        0x3a, 0x3b, 0x3c, 0x3d, 0x3e, 0x3f, 0x40, 0x41, 0x42, 0x43,
        // NumLock ScrollLock KP7 8 9 - 4 5 6 + 1 2 3 0 . - 102nd F11
        0x53, 0x47, 0x5f, 0x60, 0x61, 0x56, 0x5c, 0x5d, 0x5e, 0x57, 0x59, 0x5a, 0x5b, 0x62, 0x63, 0, 0, 0x64, 0x44,
    ];
    match Key::new(code) {
        Key::KEY_F12 => 0x45,
        Key::KEY_RIGHTCTRL => 0xe4,
        Key::KEY_SYSRQ => 0x46,
        Key::KEY_RIGHTALT => 0xe6,
        Key::KEY_HOME => 0x4a,
        Key::KEY_UP => 0x52,
        Key::KEY_PAGEUP => 0x4b,
        Key::KEY_LEFT => 0x50,
        Key::KEY_RIGHT => 0x4f,
        Key::KEY_END => 0x4d,
        Key::KEY_DOWN => 0x51,
        Key::KEY_PAGEDOWN => 0x4e,
        Key::KEY_INSERT => 0x49,
        Key::KEY_DELETE => 0x4c,
        Key::KEY_LEFTMETA => 0xe3,
        Key::KEY_RIGHTMETA => 0xe7,
        _ => FROM_ESC.get((code as usize).wrapping_sub(1)).copied().unwrap_or(0),
    }
}

/// What is held on the keyboard, as the boot report says it.
#[derive(Default)]
struct Keys {
    mods: u8,
    down: Vec<u8>,
}

impl Keys {
    fn event(&mut self, ev: &InputEvent) -> Option<[u8; 8]> {
        let u = usage(ev.code());
        if ev.event_type() != EventType::KEY || u == 0 {
            return None;
        }
        let on = ev.value() != 0;
        if u >= 0xe0 {
            let bit = 1 << (u - 0xe0);
            self.mods = if on { self.mods | bit } else { self.mods & !bit };
        } else {
            self.down.retain(|k| *k != u);
            if on {
                self.down.push(u);
            }
        }
        let mut r = [self.mods, 0, 0, 0, 0, 0, 0, 0];
        r[2..].iter_mut().zip(&self.down).for_each(|(r, k)| *r = *k);
        Some(r)
    }
}

/// One mouse report's worth: the buttons held, and how far everything moved.
#[derive(Clone, Copy, Default, Debug, PartialEq)]
struct Mouse {
    buttons: u8,
    x: i32,
    y: i32,
    wheel: i32,
    pan: i32,
}

impl Mouse {
    /// `events` of one moment, on top of the buttons already held.
    fn after(self, events: &[InputEvent]) -> Mouse {
        let mut m = Mouse { buttons: self.buttons, ..Mouse::default() };
        for ev in events {
            let v = ev.value();
            if ev.event_type() == EventType::KEY {
                let bit = 1u8.checked_shl(ev.code().wrapping_sub(Key::BTN_LEFT.code()) as u32).unwrap_or(0);
                m.buttons = if v != 0 { m.buttons | bit } else { m.buttons & !bit };
            } else if ev.event_type() == EventType::RELATIVE {
                match RelativeAxisType(ev.code()) {
                    RelativeAxisType::REL_X => m.x += v,
                    RelativeAxisType::REL_Y => m.y += v,
                    RelativeAxisType::REL_WHEEL => m.wheel += v,
                    RelativeAxisType::REL_HWHEEL => m.pan += v,
                    _ => {} // the high-resolution copies of the wheels
                }
            }
        }
        m
    }

    fn still(&self) -> bool {
        (self.x, self.y, self.wheel, self.pan) == (0, 0, 0, 0)
    }

    /// The next report, and what did not fit in it.
    fn report(&mut self) -> [u8; 7] {
        let take = |v: &mut i32, max: i32| {
            let t = (*v).clamp(-max, max);
            *v -= t;
            t
        };
        let (x, y) = (take(&mut self.x, 32767) as i16, take(&mut self.y, 32767) as i16);
        let (w, p) = (take(&mut self.wheel, 127) as i8, take(&mut self.pan, 127) as i8);
        let ([a, b], [c, d]) = (x.to_le_bytes(), y.to_le_bytes());
        [self.buttons, a, b, c, d, w as u8, p as u8]
    }
}

enum Kind {
    Keyboard(Keys, Sender<[u8; 8]>),
    Mouse(Mouse, Sender<Mouse>),
}

/// The computer's keyboard or mouse; takes the events a uinput device would.
pub struct Usb(Kind);

impl Usb {
    pub fn keyboard(dir: &std::path::Path) -> io::Result<Usb> {
        let (mut f, (tx, rx)) = (open(dir, "kbd")?, channel::<[u8; 8]>());
        std::thread::spawn(move || rx.iter().for_each(|r| put(&mut f, &r)));
        Ok(Usb(Kind::Keyboard(Keys::default(), tx)))
    }

    pub fn mouse(dir: &std::path::Path) -> io::Result<Usb> {
        // the keyboard's click buttons are a mouse of their own: a button held there while the other panel (another
        // process) moves the pointer would else be let go by its next report. Computers add the two up.
        let name = if crate::scene::trackpad_role() { "mouse" } else { "mouse2" };
        let (f, (tx, rx)) = (open(dir, name).or_else(|_| open(dir, "mouse"))?, channel());
        std::thread::spawn(move || play(f, rx));
        Ok(Usb(Kind::Mouse(Mouse::default(), tx)))
    }

    pub fn emit(&mut self, events: &[InputEvent]) -> io::Result<()> {
        let gone = |_| io::Error::from(io::ErrorKind::BrokenPipe);
        match &mut self.0 {
            Kind::Keyboard(keys, tx) => {
                for r in events.iter().filter_map(|e| keys.event(e)) {
                    tx.send(r).map_err(|_| gone(()))?;
                }
            }
            Kind::Mouse(last, tx) => {
                let m = last.after(events);
                if m.buttons != last.buttons || !m.still() {
                    tx.send(m).map_err(|_| gone(()))?;
                }
                *last = m;
            }
        }
        Ok(())
    }
}

fn open(dir: &std::path::Path, name: &str) -> io::Result<File> {
    File::options().write(true).open(dir.join(name))
}

/// Waits until the computer took the report. Unplugged, it is dropped.
fn put(f: &mut File, report: &[u8]) {
    if let Err(e) = f.write_all(report) {
        eprintln!("hingeboard: the computer did not take a report: {e}");
        std::thread::sleep(std::time::Duration::from_millis(20));
    }
}

/// Moves that piled up while the computer was busy go out as one; a button change is always its own report.
fn play(mut f: File, rx: Receiver<Mouse>) {
    let mut next = None;
    while let Some(mut m) = next.take().or_else(|| rx.recv().ok()) {
        while let Ok(later) = rx.try_recv() {
            if later.buttons != m.buttons {
                next = Some(later);
                break;
            }
            (m.x, m.y, m.wheel, m.pan) = (m.x + later.x, m.y + later.y, m.wheel + later.wheel, m.pan + later.pan);
        }
        loop {
            put(&mut f, &m.report());
            if m.still() {
                break;
            }
        }
    }
}

#[cfg(test)]
#[path = "usbhid_tests.rs"]
mod tests;
