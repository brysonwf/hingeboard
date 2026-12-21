//! The trackpad as a USB multitouch touchpad (a Windows Precision Touchpad, which Linux knows too): the computer gets the
//! fingers themselves and does the pointer, scrolling, pinch and three-finger swipes its own way, as on a laptop. It asks
//! for that by setting the input mode; one that never does (a Mac, a BIOS) keeps the mouse (usbhid.rs, gestures.rs).
//! `hingeboard --usb-touchpad DEV DIR` answers the computer's questions while the phone is plugged in (the kernel's HID
//! gadget keeps the answers) and writes the mode it chose to DIR/touchpad-mode.
use crate::padtouch::Finger;
use std::fs::File;
use std::io::{self, Read, Write};
use std::os::fd::AsRawFd;
use std::path::Path;
use std::time::{Duration, Instant};

const CONTACTS: usize = 5;
/// The touchpad says it is this large (mm), the glass in the middle of it: computers ignore fingers near a touchpad's
/// edges (palms), and the trackpad owns the whole screen (as vtouchpad.rs).
const SIZE: (f64, f64) = (160.0, 130.0);
const PER_MM: f64 = 100.0;
/// The report ids.
const FINGERS: u8 = 1;
const CAPS: u8 = 2;
const CERT: u8 = 3;
const MODE: u8 = 4;
const SWITCHES: u8 = 5;
/// Input mode 3: the fingers. 0: a mouse.
const TOUCHPAD: u8 = 3;

/// Microsoft's published default for a touchpad without a certificate (Windows 10 and later only want an answer).
#[rustfmt::skip]
const DEFAULT_CERT: [u8; 256] = [
    0xfc, 0x28, 0xfe, 0x84, 0x40, 0xcb, 0x9a, 0x87, 0x0d, 0xbe, 0x57, 0x3c, 0xb6, 0x70, 0x09, 0x88,
    0x07, 0x97, 0x2d, 0x2b, 0xe3, 0x38, 0x34, 0xb6, 0x6c, 0xed, 0xb0, 0xf7, 0xe5, 0x9c, 0xf6, 0xc2,
    0x2e, 0x84, 0x1b, 0xe8, 0xb4, 0x51, 0x78, 0x43, 0x1f, 0x28, 0x4b, 0x7c, 0x2d, 0x53, 0xaf, 0xfc,
    0x47, 0x70, 0x1b, 0x59, 0x6f, 0x74, 0x43, 0xc4, 0xf3, 0x47, 0x18, 0x53, 0x1a, 0xa2, 0xa1, 0x71,
    0xc7, 0x95, 0x0e, 0x31, 0x55, 0x21, 0xd3, 0xb5, 0x1e, 0xe9, 0x0c, 0xba, 0xec, 0xb8, 0x89, 0x19,
    0x3e, 0xb3, 0xaf, 0x75, 0x81, 0x9d, 0x53, 0xb9, 0x41, 0x57, 0xf4, 0x6d, 0x39, 0x25, 0x29, 0x7c,
    0x87, 0xd9, 0xb4, 0x98, 0x45, 0x7d, 0xa7, 0x26, 0x9c, 0x65, 0x3b, 0x85, 0x68, 0x89, 0xd7, 0x3b,
    0xbd, 0xff, 0x14, 0x67, 0xf2, 0x2b, 0xf0, 0x2a, 0x41, 0x54, 0xf0, 0xfd, 0x2c, 0x66, 0x7c, 0xf8,
    0xc0, 0x8f, 0x33, 0x13, 0x03, 0xf1, 0xd3, 0xc1, 0x0b, 0x89, 0xd9, 0x1b, 0x62, 0xcd, 0x51, 0xb7,
    0x80, 0xb8, 0xaf, 0x3a, 0x10, 0xc1, 0x8a, 0x5b, 0xe8, 0x8a, 0x56, 0xf0, 0x8c, 0xaa, 0xfa, 0x35,
    0xe9, 0x42, 0xc4, 0xd8, 0x55, 0xc3, 0x38, 0xcc, 0x2b, 0x53, 0x5c, 0x69, 0x52, 0xd5, 0xc8, 0x73,
    0x02, 0x38, 0x7c, 0x73, 0xb6, 0x41, 0xe7, 0xff, 0x05, 0xd8, 0x2b, 0x79, 0x9a, 0xe2, 0x34, 0x60,
    0x8f, 0xa3, 0x32, 0x1f, 0x09, 0x78, 0x62, 0xbc, 0x80, 0xe3, 0x0f, 0xbd, 0x65, 0x20, 0x08, 0x13,
    0xc1, 0xe2, 0xee, 0x53, 0x2d, 0x86, 0x7e, 0xa7, 0x5a, 0xc5, 0xd3, 0x7d, 0x98, 0xbe, 0x31, 0x48,
    0x1f, 0xfb, 0xda, 0xaf, 0xa2, 0xa8, 0x6a, 0x89, 0xd6, 0xbf, 0xf2, 0xd3, 0x32, 0x2a, 0x9a, 0xe4,
    0xcf, 0x17, 0xb7, 0xb8, 0xf4, 0xe1, 0x33, 0x08, 0x24, 0x8b, 0xc4, 0x43, 0xa5, 0xe5, 0x24, 0xc2,
];

/// The report descriptor. Every contact: confidence, tip, id, x, y; then scan time (100 us), contact count, a button.
pub fn descriptor() -> Vec<u8> {
    let size = |mm: f64, unit: f64| ((mm * unit) as u16).to_le_bytes();
    let ([xl, xh], [yl, yh]) = (size(SIZE.0, PER_MM), size(SIZE.1, PER_MM));
    let ([pxl, pxh], [pyl, pyh]) = (size(SIZE.0, 10.0), size(SIZE.1, 10.0)); // physical: 0.1 mm
    let mut d = vec![0x05, 0x0d, 0x09, 0x05, 0xa1, 0x01, 0x85, FINGERS];
    for _ in 0..CONTACTS {
        d.extend([0x05, 0x0d, 0x09, 0x22, 0xa1, 0x02, 0x15, 0x00, 0x25, 0x01]);
        d.extend([0x09, 0x47, 0x09, 0x42, 0x75, 0x01, 0x95, 0x02, 0x81, 0x02]); // confidence, tip
        d.extend([0x09, 0x51, 0x25, 0x05, 0x75, 0x03, 0x95, 0x01, 0x81, 0x02, 0x81, 0x03]); // id, padding
        d.extend([0x05, 0x01, 0x55, 0x0e, 0x65, 0x11, 0x35, 0x00, 0x75, 0x10]); // 10^-2 cm, 16 bits
        d.extend([0x09, 0x30, 0x26, xl, xh, 0x46, pxl, pxh, 0x81, 0x02]);
        d.extend([0x09, 0x31, 0x26, yl, yh, 0x46, pyl, pyh, 0x81, 0x02]);
        d.extend([0x45, 0x00, 0x55, 0x00, 0x65, 0x00, 0xc0]);
    }
    d.extend([0x05, 0x0d, 0x55, 0x0c, 0x66, 0x01, 0x10, 0x47, 0xff, 0xff, 0, 0, 0x27, 0xff, 0xff, 0, 0]);
    d.extend([0x75, 0x10, 0x95, 0x01, 0x09, 0x56, 0x81, 0x02, 0x45, 0x00, 0x55, 0x00, 0x65, 0x00]); // scan time
    d.extend([0x09, 0x54, 0x25, 0x7f, 0x75, 0x08, 0x81, 0x02]); // contact count
    d.extend([0x05, 0x09, 0x09, 0x01, 0x25, 0x01, 0x75, 0x01, 0x81, 0x02, 0x95, 0x07, 0x81, 0x03]); // button
    d.extend([0x05, 0x0d, 0x85, CAPS, 0x09, 0x55, 0x09, 0x59, 0x75, 0x04, 0x95, 0x02, 0x25, 0x0f, 0xb1, 0x02]);
    d.extend([0x06, 0x00, 0xff, 0x85, CERT, 0x09, 0xc5, 0x26, 0xff, 0x00, 0x75, 0x08, 0x96, 0x00, 0x01, 0xb1, 0x02]);
    d.push(0xc0);
    // the configuration: input mode; surface and button switches
    d.extend([0x05, 0x0d, 0x09, 0x0e, 0xa1, 0x01, 0x85, MODE, 0x09, 0x22, 0xa1, 0x02]);
    d.extend([0x09, 0x52, 0x15, 0x00, 0x25, 0x0a, 0x75, 0x08, 0x95, 0x01, 0xb1, 0x02, 0xc0]);
    d.extend([0x09, 0x22, 0xa1, 0x00, 0x85, SWITCHES, 0x09, 0x57, 0x09, 0x58, 0x25, 0x01, 0x75, 0x01, 0x95, 0x02]);
    d.extend([0xb1, 0x02, 0x95, 0x06, 0xb1, 0x03, 0xc0, 0xc0]);
    d
}

/// Has the kernel answer GET_REPORT for `report` (its id first) with it from now on.
fn answer(dev: &File, report: &[u8]) -> io::Result<()> {
    extern "C" {
        fn ioctl(fd: i32, request: std::ffi::c_ulong, ...) -> i32;
    }
    // struct usb_hidg_report: id, wait for us?, length, data, 4 bytes of padding. 64 bytes of data in kernels as they
    // are, 264 in the module built for this (the certificate needs 257)
    let mut err = io::Error::from(io::ErrorKind::InvalidInput);
    for max in [264, 64] {
        let mut b = vec![0u8; max + 8];
        let n = report.len().min(max);
        b[0] = report[0];
        b[2..4].copy_from_slice(&(n as u16).to_ne_bytes());
        b[4..4 + n].copy_from_slice(&report[..n]);
        let write_get_report = (1u32 << 30) | ((b.len() as u32) << 16) | (u32::from(b'g') << 8) | 0x42;
        // SAFETY: the kernel reads b.len() bytes, the size in the request number
        if unsafe { ioctl(dev.as_raw_fd(), write_get_report as _, b.as_ptr()) } == 0 {
            return Ok(());
        }
        err = io::Error::last_os_error();
    }
    Err(err)
}

/// `--usb-touchpad DEV DIR`: waits for the gadget to be switched on, answers at once (the computer asks within moments and
/// waits for 2.5 s), then notes what mode the computer wants for as long as the phone is plugged in.
pub fn serve(dev: &Path, dir: &Path) -> io::Result<()> {
    let (t0, mode_file) = (Instant::now(), dir.join("touchpad-mode"));
    std::fs::write(&mode_file, "0")?;
    let mut f = loop {
        match File::options().read(true).write(true).open(dev) {
            Ok(f) => break f,
            Err(e) if t0.elapsed() > Duration::from_secs(20) => return Err(e),
            Err(_) => std::thread::sleep(Duration::from_millis(2)),
        }
    };
    answer(&f, &[CAPS, CONTACTS as u8])?; // the high half: pad type 0
    answer(&f, &[&[CERT][..], &DEFAULT_CERT].concat())?;
    answer(&f, &[MODE, 0])?;
    answer(&f, &[SWITCHES, 3])?;
    let mut b = [0u8; 64];
    loop {
        let Ok(n) = f.read(&mut b) else {
            // reset by the computer, or it sleeps: Windows then asks again, Linux counts on the mode it had
            std::thread::sleep(Duration::from_millis(50));
            continue;
        };
        if let Some(m) = mode_wanted(&b[..n]) {
            std::fs::write(&mode_file, m.to_string())?;
            eprintln!("hingeboard: the computer wants {}", if m == TOUCHPAD { "a touchpad" } else { "a mouse" });
        }
        if n >= 2 && [MODE, SWITCHES].contains(&b[0]) {
            answer(&f, &b[..2])?;
        }
    }
}

/// The input mode in a report the computer set. The switches are only set on touchpads in use: they stand for one too, as
/// the kernel keeps just the last report and the mode, sent right before, may be overtaken.
fn mode_wanted(report: &[u8]) -> Option<u8> {
    match *report {
        [MODE, m, ..] => Some(if m == TOUCHPAD { TOUCHPAD } else { 0 }),
        [SWITCHES, s, ..] if s & 3 != 0 => Some(TOUCHPAD),
        _ => None,
    }
}

/// The trackpad's side: the fingers as reports.
pub struct Pad {
    dev: File,
    mode_file: std::path::PathBuf,
    state: Contacts,
    t0: Instant,
}

impl Pad {
    /// The computer's touchpad in `dir`, if there is one, for a glass of `mm` (as it is held).
    pub fn open(dir: &Path, mm: (f64, f64)) -> Option<Pad> {
        let dev = File::options().write(true).open(dir.join("touchpad")).ok()?;
        let state = Contacts { at: Default::default(), offset: ((SIZE.0 - mm.0) / 2.0, (SIZE.1 - mm.1) / 2.0) };
        Some(Pad { dev, mode_file: dir.join("touchpad-mode"), state, t0: Instant::now() })
    }

    /// Whether the computer wants the fingers now (else it gets the mouse).
    pub fn wanted(&self) -> bool {
        std::fs::read_to_string(&self.mode_file).is_ok_and(|m| m.trim() == "3")
    }

    pub fn touched(&self) -> bool {
        self.state.at.iter().any(Option::is_some)
    }

    /// Sends a frame; an empty one says that resting fingers still rest (computers let go of silent ones after 0.1 s).
    pub fn frame(&mut self, fingers: &[Finger], place: impl Fn(f64, f64) -> (f64, f64)) {
        let scan = (self.t0.elapsed().as_micros() / 100) as u16;
        if let Err(e) = self.dev.write_all(&self.state.report(fingers, place, scan)) {
            eprintln!("hingeboard: the computer did not take the fingers: {e}");
            std::thread::sleep(Duration::from_millis(20));
        }
    }
}

#[derive(Default)]
struct Contacts {
    at: [Option<(u16, u16)>; CONTACTS],
    offset: (f64, f64),
}

impl Contacts {
    fn report(&mut self, fingers: &[Finger], place: impl Fn(f64, f64) -> (f64, f64), scan: u16) -> [u8; 30] {
        let mut lifted = [None; CONTACTS];
        for f in fingers {
            match *f {
                Finger::Up(i) if i < CONTACTS => lifted[i] = self.at[i].take(),
                Finger::Down(i, x, y) | Finger::Move(i, x, y) if i < CONTACTS => {
                    let (x, y) = place(x, y);
                    let unit = |v: f64, max: f64| (v.clamp(0.0, max) * PER_MM) as u16;
                    self.at[i] = Some((unit(x + self.offset.0, SIZE.0), unit(y + self.offset.1, SIZE.1)));
                }
                _ => {} // a sixth finger
            }
        }
        let mut r = [0u8; 30];
        r[0] = FINGERS;
        let mut n = 0;
        for i in 0..CONTACTS {
            let (tip, Some((x, y))) = (self.at[i].is_some(), self.at[i].or(lifted[i])) else { continue };
            let c = &mut r[1 + 5 * n..6 + 5 * n];
            c[0] = 1 | (tip as u8) << 1 | (i as u8) << 2; // confidence, tip, id
            c[1..3].copy_from_slice(&x.to_le_bytes());
            c[3..5].copy_from_slice(&y.to_le_bytes());
            n += 1;
        }
        r[26..28].copy_from_slice(&scan.to_le_bytes());
        r[28] = n as u8;
        r
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_fingers_come_and_go() {
        let mut c = Contacts { offset: (20.0, 25.0), ..Default::default() };
        let mm = |x: f64, y: f64| (x * 120.0, y * 80.0);
        let r = c.report(&[Finger::Down(0, 0.5, 0.5), Finger::Down(1, 0.0, 0.0)], mm, 7);
        assert_eq!(r[..6], [1, 0b011, 0x40, 0x1f, 0x64, 0x19]); // 80 mm, 65 mm
        assert_eq!(r[6..11], [0b111, 0xd0, 0x07, 0xc4, 0x09]); // id 1 at 20 mm, 25 mm
        assert_eq!(r[26..], [7, 0, 2, 0]);
        let r = c.report(&[Finger::Up(0)], mm, 8);
        assert_eq!((r[1], r[28]), (0b001, 2), "lifted, where it was last");
        assert_eq!(r[2..6], [0x40, 0x1f, 0x64, 0x19]);
        let r = c.report(&[], mm, 9);
        assert_eq!((r[1], r[28]), (0b111, 1), "only the other one is left, still resting");
    }

    #[test]
    fn what_the_computer_wants() {
        assert_eq!(mode_wanted(&[MODE, 3]), Some(3));
        assert_eq!(mode_wanted(&[MODE, 0]), Some(0));
        assert_eq!(mode_wanted(&[SWITCHES, 3]), Some(3));
        assert_eq!(mode_wanted(&[SWITCHES, 0]), None);
        assert_eq!(mode_wanted(&[]), None);
        assert!(descriptor().len() < 4096);
    }
}
