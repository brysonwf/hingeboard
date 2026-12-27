//! Touches on the panel (keys, bar buttons, trackpad, gamepad): moved verbatim from app.rs (2026-12-21,
//! the small-files rule). A child module of app, so it sees app's private state; app re-exports begin /
//! update / end.
use super::*;

pub(crate) fn begin(
    st: &Rc<RefCell<State>>,
    area: &gtk::DrawingArea,
    win: &gtk::ApplicationWindow,
    id: usize,
    x: f64,
    y: f64,
) {
    let mut s = st.borrow_mut();
    if s.started.is_some_and(|t| t.elapsed().as_secs_f64() < SPLASH_S + SPLASH_FADE_S) {
        // a tap on the splash only takes it away (Bryson: "if they tap it goes away faster")
        s.started = Instant::now().checked_sub(std::time::Duration::from_secs(10));
        area.queue_draw();
        return;
    }
    let (aw, ah) = (area.width() as f64, area.height() as f64);
    let (w, h) = if s.rotate == 90 || s.rotate == 270 { (ah, aw) } else { (aw, ah) };
    let hit = Scene::new(w, h, s.pad_mode, s.px_per_mm).hit(x, y);
    if hit == Hit::Trackpad && s.trackpad_fingers() == 0 {
        s.two_tap = false; // a new gesture
    }
    if hit == Hit::Trackpad && s.last_tap.take().is_some_and(|t| t.elapsed().as_millis() < DRAG_GAP_MS) {
        s.dev.button(evdev::Key::BTN_LEFT, true);
        s.dragging = Some(id);
    }
    if !matches!(hit, Hit::Key(..)) {
        s.keys.not_alone();
    }
    match hit {
        Hit::Bar(Bar::LeftClick) => s.dev.button(evdev::Key::BTN_LEFT, true),
        Hit::Bar(Bar::RightClick) => s.dev.button(evdev::Key::BTN_RIGHT, true),
        Hit::Bar(Bar::Toggle) => s.pad_mode = !s.pad_mode,
        Hit::Bar(Bar::Mic) => {
            if let Some(rx) = s.dictate.toggle() {
                type_when_ready(st.clone(), rx);
            }
        }
        Hit::Bar(Bar::Exit) => win.close(),
        Hit::Bar(Bar::Swap) => crate::openduo::session(&["layout", "swap"]),
        Hit::Bar(Bar::Flip) => crate::openduo::session(&["layout", "flip"]),
        Hit::Bar(Bar::Peripheral) => {
            let on = crate::usbhid::dir().is_some();
            crate::openduo::peripheral(!on);
            win.close(); // the other mode has its own windows
        }
        Hit::Bar(Bar::Screens) => crate::openduo::session(&["screens", "toggle"]),
        Hit::Key(r, c) => {
            let code = ROWS[r][c].code;
            s.stop_repeat();
            let State { keys, dev, .. } = &mut *s;
            if keys.press(dev, code) {
                s.repeat = Some(start_repeat(st.clone(), code));
            }
        }
        Hit::Pad(PadCtl::Arrow(k)) => s.dev.key(k, true),
        Hit::Pad(PadCtl::Button(b)) => s.dev.pad_button(b, true),
        Hit::Stick(_) | Hit::Trackpad | Hit::Nothing => {}
    }
    let radius = Scene::new(w, h, s.pad_mode, s.px_per_mm).stick_radius();
    s.touches.insert(id, Touch { hit, radius, start: (x, y), last: (x, y), t0: Instant::now(), moved: false });
}

/// Hold a key: after 450 ms it repeats every 45 ms until the finger lifts.
fn start_repeat(st: Rc<RefCell<State>>, code: evdev::Key) -> glib::SourceId {
    glib::timeout_add_local_once(std::time::Duration::from_millis(450), move || {
        let s2 = st.clone();
        let id = glib::timeout_add_local(std::time::Duration::from_millis(45), move || {
            s2.borrow_mut().dev.tap(&[], code);
            glib::ControlFlow::Continue
        });
        st.borrow_mut().repeat = Some(id);
    })
}

pub(crate) fn update(st: &Rc<RefCell<State>>, id: usize, x: f64, y: f64) {
    let mut s = st.borrow_mut();
    let fingers = s.trackpad_fingers();
    let Some(t) = s.touches.get_mut(&id) else { return };
    let (dx, dy) = (x - t.last.0, y - t.last.1);
    t.last = (x, y);
    let was_moved = t.moved;
    if ((x - t.start.0).powi(2) + (y - t.start.1).powi(2)).sqrt() > MOVE_PX {
        t.moved = true;
    }
    let held = !was_moved && t.moved && t.t0.elapsed().as_millis() >= HOLD_DRAG_MS;
    if let Hit::Stick(side) = t.hit {
        let r = s_radius(t);
        let (vx, vy) = ((x - t.start.0) / r, (y - t.start.1) / r);
        s.dev.stick(side, vx, vy);
        return;
    }
    if t.hit != Hit::Trackpad {
        return;
    }
    if held && fingers == 1 && s.dragging.is_none() {
        s.dev.button(evdev::Key::BTN_LEFT, true);
        s.dragging = Some(id);
        eprintln!("hingeboard: hold-drag start");
    }
    if fingers >= 2 {
        s.scroll_acc.0 += dx;
        s.scroll_acc.1 += dy;
        let (sx, sy) = ((s.scroll_acc.0 / 40.0) as i32, (s.scroll_acc.1 / 40.0) as i32);
        if sx != 0 || sy != 0 {
            s.scroll_acc = (s.scroll_acc.0 - sx as f64 * 40.0, s.scroll_acc.1 - sy as f64 * 40.0);
            s.dev.scroll(-sx, sy);
        }
    } else {
        // keep the fractions: rounding each small step away made slow moves crawl
        let gain = POINTER_SPEED * (1.0 + (dx.hypot(dy) / ACCEL_PX).powf(1.5).min(ACCEL_MAX));
        s.move_acc = (s.move_acc.0 + dx * gain, s.move_acc.1 + dy * gain);
        let (mx, my) = (s.move_acc.0.trunc(), s.move_acc.1.trunc());
        s.move_acc = (s.move_acc.0 - mx, s.move_acc.1 - my);
        s.dev.motion(mx as i32, my as i32);
    }
}

fn s_radius(t: &Touch) -> f64 {
    t.radius.max(1.0)
}

/// The compositor took the finger away: no key was meant.
pub(super) fn cancel(st: &Rc<RefCell<State>>, id: usize) {
    st.borrow_mut().keys.not_alone();
    end(st, id)
}

pub(crate) fn end(st: &Rc<RefCell<State>>, id: usize) {
    let mut s = st.borrow_mut();
    let fingers = s.trackpad_fingers();
    let Some(t) = s.touches.remove(&id) else { return };
    if s.dragging == Some(id) {
        s.dev.button(evdev::Key::BTN_LEFT, false);
        s.dragging = None;
        return;
    }
    match t.hit {
        Hit::Bar(Bar::LeftClick) => s.dev.button(evdev::Key::BTN_LEFT, false),
        Hit::Bar(Bar::RightClick) => s.dev.button(evdev::Key::BTN_RIGHT, false),
        Hit::Key(r, c) => {
            s.stop_repeat();
            let State { keys, dev, .. } = &mut *s;
            keys.release(dev, ROWS[r][c].code, t.t0.elapsed().as_millis());
        }
        Hit::Pad(PadCtl::Arrow(k)) => s.dev.key(k, false),
        Hit::Pad(PadCtl::Button(b)) => s.dev.pad_button(b, false),
        Hit::Stick(side) => s.dev.stick(side, 0.0, 0.0),
        // a tap: one finger = left click (and arms tap-then-drag), two fingers = right click (Bryson 2026-12-18:
        // the pop-up right-click button was too small; "just have the two finger right click")
        Hit::Trackpad if !t.moved && t.t0.elapsed().as_millis() < TAP_MS => {
            if fingers >= 2 {
                s.dev.button(evdev::Key::BTN_RIGHT, true);
                s.dev.button(evdev::Key::BTN_RIGHT, false);
                s.two_tap = true;
            } else if !std::mem::take(&mut s.two_tap) {
                s.dev.button(evdev::Key::BTN_LEFT, true);
                s.dev.button(evdev::Key::BTN_LEFT, false);
                s.last_tap = Some(Instant::now());
            }
        }
        _ => {}
    }
}
