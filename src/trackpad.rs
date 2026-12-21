//! The trackpad panel, owned by Hingeboard end to end (Bryson 2026-12-21: "the trackpad is 100% owed by hingeboard it
//! should complete take over a full screen"): the panel's touchscreen is grabbed (padtouch.rs: only Hingeboard sees
//! these fingers), gestures.rs turns the fingers into pointer actions, and Hingeboard's own virtual mouse (input.rs)
//! sends them. No compositor touchpad settings are involved, so it behaves the same on every phone OS. It runs on its
//! own thread: a touch moves the pointer at once, however busy the drawing is.
use crate::gestures::{Btn, Change, Config, Engine, Out};
use crate::input::Devices;
use crate::padtouch::{Finger, Frame};
use evdev::Key;
use std::sync::mpsc::{Receiver, RecvTimeoutError};
use std::time::{Duration, Instant, SystemTime};

/// The glide's frame time: 125 steps a second, above the panels' and most monitors' refresh rate.
const TICK: Duration = Duration::from_millis(8);

/// The hardware trackpad's way out: this many fingers held this long give the screen back.
const EXIT_FINGERS: usize = 5;
const EXIT_HOLD: Duration = Duration::from_secs(1);

/// The panel as a trackpad and nothing else (`hingeboard --hardware-trackpad`; Bryson 2026-12-21: "stop giving the os
/// the screen and hardware convert it to a trackpad"): no window, no compositor, only the grabbed touchscreen and the
/// virtual mouse. Returns when five fingers are held for a second; false if the touchscreen cannot be grabbed.
pub fn hardware(dev: Devices, name: &str, rot: i32) -> bool {
    let Some((rx, mm)) = crate::padtouch::open(name) else { return false };
    eprintln!("hingeboard: {name} is a trackpad now; hold {EXIT_FINGERS} fingers for a second to give it back");
    run(dev, rx, mm, rot, true);
    true
}

/// Grabs the touchscreen `name` and runs the gestures on it. `rot` is the way the trackpad is drawn (90 or 270: held
/// sideways). False if the touchscreen cannot be grabbed.
pub fn start(dev: &Devices, name: &str, rot: i32) -> bool {
    let Some((rx, mm)) = crate::padtouch::open(name) else { return false };
    let dev = dev.clone();
    std::thread::spawn(move || run(dev, rx, mm, rot, false));
    true
}

fn run(mut dev: Devices, rx: Receiver<Frame>, mm: (f64, f64), rot: i32, can_exit: bool) {
    let (mut down, mut hold) = (0usize, None::<Instant>);
    let (mut engine, t0, mut frac) = (Engine::new(Config::load()), Instant::now(), (0.0, 0.0));
    loop {
        let frame = if engine.busy() || hold.is_some() {
            rx.recv_timeout(TICK)
        } else {
            rx.recv().map_err(|_| RecvTimeoutError::Disconnected) // nothing to do: sleep until a touch
        };
        if let Ok(f) = &frame {
            down += f.fingers.iter().filter(|f| matches!(f, Finger::Down(..))).count();
            down = down.saturating_sub(f.fingers.iter().filter(|f| matches!(f, Finger::Up(_))).count());
            hold = if can_exit && down >= EXIT_FINGERS { hold.or(Some(Instant::now())) } else { None };
        }
        if hold.is_some_and(|h| h.elapsed() >= EXIT_HOLD) {
            return;
        }
        let now = t0.elapsed().as_secs_f64();
        let out = match frame {
            Ok(f) => {
                // when the touch happened, not when we got to it (on our own clock: the wall clock may jump)
                let age = SystemTime::now().duration_since(f.at).unwrap_or_default().as_secs_f64().min(0.05);
                let changes: Vec<Change> = f.fingers.iter().map(|f| change(f, mm, rot)).collect();
                engine.frame(&changes, now - age)
            }
            Err(RecvTimeoutError::Timeout) => engine.tick(now),
            Err(RecvTimeoutError::Disconnected) => return,
        };
        send(&mut dev, &out, &mut frac);
    }
}

/// A finger's panel position (0..1, native) in millimetres, turned the way the trackpad is held (as app::unrotate).
fn change(f: &Finger, (w, h): (f64, f64), rot: i32) -> Change {
    let place = |x: f64, y: f64| match rot {
        90 => (y * h, (1.0 - x) * w),
        270 => ((1.0 - y) * h, x * w),
        _ => (x * w, y * h),
    };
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
        }
    }
}
