//! The trackpad panel, owned by Hingeboard end to end (Bryson 2026-12-21: "the trackpad is 100% owed by hingeboard it
//! should complete take over a full screen"): the panel's touchscreen is grabbed (padtouch.rs: only Hingeboard sees
//! these fingers), gestures.rs turns the fingers into pointer actions, and Hingeboard's own virtual mouse (input.rs)
//! sends them. No compositor touchpad settings are involved, so it behaves the same on every phone OS.
use crate::app::State;
use crate::gestures::{Btn, Config, Engine, Out};
use crate::padtouch::Finger;
use evdev::Key;
use gtk::glib;
use std::cell::RefCell;
use std::rc::Rc;
use std::time::Instant;

/// Grabs the touchscreen `name` and runs the gestures on it, every 8 ms on the GTK thread (the devices live there).
/// `rot` is the way the trackpad is drawn (90 or 270: held sideways). False if the touchscreen cannot be grabbed.
pub fn attach(st: &Rc<RefCell<State>>, name: &str, rot: i32) -> bool {
    let Some((rx, (w_mm, h_mm))) = crate::padtouch::open(name) else { return false };
    let mut engine = Engine::new(Config::default());
    let (st, t0, mut frac) = (st.clone(), Instant::now(), (0.0, 0.0));
    glib::timeout_add_local(std::time::Duration::from_millis(8), move || {
        let t = t0.elapsed().as_secs_f64();
        let mm = |x: f64, y: f64| {
            let (u, v) = held(rot, x, y);
            if rot == 90 || rot == 270 {
                (u * h_mm, v * w_mm)
            } else {
                (u * w_mm, v * h_mm)
            }
        };
        let mut out = Vec::new();
        while let Ok(f) = rx.try_recv() {
            out.extend(match f {
                Finger::Down(i, x, y) => {
                    let (x, y) = mm(x, y);
                    engine.down(i, x, y, t)
                }
                Finger::Move(i, x, y) => {
                    let (x, y) = mm(x, y);
                    engine.moved(i, x, y, t)
                }
                Finger::Up(i) => engine.up(i, t),
            });
        }
        out.extend(engine.tick(t));
        if !out.is_empty() {
            send(&mut st.borrow_mut(), &out, &mut frac);
        }
        glib::ControlFlow::Continue
    });
    true
}

/// Panel position (0..1, native) turned the way the trackpad is held (as app::unrotate).
fn held(rot: i32, x: f64, y: f64) -> (f64, f64) {
    match rot {
        90 => (y, 1.0 - x),
        270 => (1.0 - y, x),
        _ => (x, y),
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
fn send(s: &mut State, out: &[Out], frac: &mut (f64, f64)) {
    for o in out {
        match *o {
            Out::Move(dx, dy) => s.dev.motion(dx, dy),
            Out::Button(b, down) => s.dev.button(key(b), down),
            Out::Click(b) => {
                s.dev.button(key(b), true);
                s.dev.button(key(b), false);
            }
            Out::Scroll(h, v) => {
                *frac = (frac.0 + h, frac.1 + v);
                let (wh, wv) = (frac.0.trunc(), frac.1.trunc());
                *frac = (frac.0 - wh, frac.1 - wv);
                s.dev.scroll_smooth(wh as i32, wv as i32);
            }
            Out::Zoom(n) => s.dev.zoom(n),
        }
    }
}
