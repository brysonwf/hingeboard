//! The trackpad panel, owned by Hingeboard end to end (Bryson 2026-12-21: "the trackpad is 100% owed by hingeboard it
//! should complete take over a full screen"): the panel's touchscreen is grabbed (padtouch.rs: only Hingeboard sees
//! these fingers), gestures.rs turns the fingers into pointer actions, and Hingeboard's own virtual mouse (input.rs)
//! sends them. No compositor touchpad settings are involved, so it behaves the same on every phone OS. It runs on its
//! own thread: a touch moves the pointer at once, however busy the drawing is.
use crate::gestures::{Btn, Change, Config, Engine, Out, Way};
use crate::input::Devices;
use crate::padtouch::{Finger, Frame};
use evdev::Key;
use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::time::{Duration, Instant, SystemTime};

/// The glide's frame time: 125 steps a second, above the panels' and most monitors' refresh rate.
const TICK: Duration = Duration::from_millis(8);

/// The panel as a trackpad and nothing else (`hingeboard --hardware-trackpad`; Bryson 2026-12-21: "stop giving the os
/// the screen and hardware convert it to a trackpad"): no window, no compositor, only the grabbed touchscreen and the
/// virtual mouse. Runs until Hingeboard is closed: the kernel then gives the touchscreen back, however it ended.
/// Returns only if the touchscreen cannot be grabbed or goes away.
pub fn hardware(dev: Devices, name: &str, rot: i32) {
    let Some((rx, mm)) = crate::padtouch::open(name) else { return };
    eprintln!("hingeboard: {name} is a trackpad until Hingeboard closes");
    run(dev, rx, mm, rot);
}

/// Grabs the touchscreen `name` and runs the gestures on it. `rot` is the way the trackpad is drawn (90 or 270: held
/// sideways). False if the touchscreen cannot be grabbed.
pub fn start(dev: &Devices, name: &str, rot: i32) -> bool {
    let Some((rx, mm)) = crate::padtouch::open(name) else { return false };
    let dev = dev.clone();
    std::thread::spawn(move || run(dev, rx, mm, rot));
    true
}

fn run(mut dev: Devices, rx: Receiver<Frame>, mm: (f64, f64), rot: i32) {
    let cfg = Config::load();
    let computer = crate::usbhid::dir().is_some();
    if cfg.touchpad && !computer {
        match crate::vtouchpad::build(if rot == 0 { mm } else { (mm.1, mm.0) }) {
            Ok(pad) => return crate::vtouchpad::run(pad, rx, |x, y| place(x, y, mm, rot)),
            Err(e) => eprintln!("hingeboard: no touchpad device ({e}): the trackpad works as a mouse"),
        }
    }
    // the computer's own touchpad, when it knows such things; it is asked at every first finger
    let held = if rot == 0 { mm } else { (mm.1, mm.0) };
    let mut usb = crate::usbhid::dir().and_then(|d| crate::usbpad::Pad::open(&d, held));
    let (mut native, mut down) = (false, 0usize);
    let (mut engine, t0, mut frac) = (Engine::new(cfg), Instant::now(), (0.0, 0.0));
    loop {
        let resting = usb.as_ref().is_some_and(|p| p.touched());
        let frame = if engine.busy() || resting {
            rx.recv_timeout(TICK)
        } else {
            rx.recv().map_err(|_| RecvTimeoutError::Disconnected) // nothing to do: sleep until a touch
        };
        if let Some(pad) = &mut usb {
            if let Ok(f) = &frame {
                let count = |up: bool| {
                    f.fingers
                        .iter()
                        .filter(|f| matches!(f, Finger::Up(..)) == up && !matches!(f, Finger::Move(..)))
                        .count()
                };
                if down == 0 && count(false) > 0 {
                    native = pad.wanted();
                }
                down = (down + count(false)).saturating_sub(count(true));
            }
            match &frame {
                Ok(f) if native => {
                    pad.frame(&f.fingers, |x, y| place(x, y, mm, rot));
                    continue;
                }
                Err(RecvTimeoutError::Timeout) if resting => {
                    pad.frame(&[], |x, y| (x, y));
                    continue;
                }
                _ => {}
            }
        }
        let now = t0.elapsed().as_secs_f64();
        let out = match frame {
            Ok(f) => {
                // when the touch happened, not when we got to it (on our own clock: the wall clock may jump)
                let age = SystemTime::now().duration_since(f.at).unwrap_or_default().as_secs_f64().min(0.05);
                if f.fingers.iter().any(|f| matches!(f, Finger::Down(..))) {
                    let monitor = computer || crate::openduo::external_connected();
                    engine.cfg.screen = if monitor { 1.0 } else { engine.cfg.phone_speed };
                }
                let changes: Vec<Change> = f.fingers.iter().map(|f| change(f, mm, rot)).collect();
                engine.frame(&changes, now - age)
            }
            Err(RecvTimeoutError::Timeout) => engine.tick(now),
            Err(RecvTimeoutError::Disconnected) => return,
        };
        send(&mut dev, &out, &mut frac);
    }
}

/// A panel position (0..1, native) in millimetres, turned the way the trackpad is held (as app::unrotate).
fn place(x: f64, y: f64, (w, h): (f64, f64), rot: i32) -> (f64, f64) {
    match rot {
        90 => (y * h, (1.0 - x) * w),
        270 => ((1.0 - y) * h, x * w),
        _ => (x * w, y * h),
    }
}

fn change(f: &Finger, mm: (f64, f64), rot: i32) -> Change {
    let place = |x: f64, y: f64| place(x, y, mm, rot);
    match *f {
        Finger::Down(i, x, y) => {
            let (x, y) = place(x, y);
            Change::Down(i, x, y)
        }
        Finger::Move(i, x, y) => {
            let (x, y) = place(x, y);
            Change::Move(i, x, y)
        }
        Finger::Up(i) => Change::Up(i),
    }
}

fn key(b: Btn) -> Key {
    match b {
        Btn::Left => Key::BTN_LEFT,
        Btn::Right => Key::BTN_RIGHT,
        Btn::Middle => Key::BTN_MIDDLE,
    }
}

/// Plays the actions on the virtual mouse; `frac` keeps the scroll fractions between frames (slow scrolls add up).
fn send(dev: &mut Devices, out: &[Out], frac: &mut (f64, f64)) {
    for o in out {
        match *o {
            Out::Move(dx, dy) => dev.motion(dx, dy),
            Out::Button(b, down) => dev.button(key(b), down),
            Out::Click(b) => {
                dev.button(key(b), true);
                dev.button(key(b), false);
            }
            Out::Scroll(h, v) => {
                *frac = (frac.0 + h, frac.1 + v);
                let (wh, wv) = (frac.0.trunc(), frac.1.trunc());
                *frac = (frac.0 - wh, frac.1 - wv);
                dev.scroll_smooth(wh as i32, wv as i32);
            }
            Out::Zoom(n) => dev.zoom(n),
            // the keys most Linux desktops have for their desktops; hingeboard-mate-setup gives up and down to the dock's
            // view of all windows. The fingers push the desktops, so left goes to the one on the right.
            Out::Swipe(way) => {
                let code = match way {
                    Way::Up => Key::KEY_UP,
                    Way::Down => Key::KEY_DOWN,
                    Way::Left => Key::KEY_RIGHT,
                    Way::Right => Key::KEY_LEFT,
                };
                dev.tap(&[Key::KEY_LEFTCTRL, Key::KEY_LEFTALT], code);
            }
        }
    }
}
