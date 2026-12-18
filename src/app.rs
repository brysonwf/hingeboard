//! The window and the touch handling: every finger is tracked by its touch sequence, so modifiers, the gamepad and
//! the trackpad all work with several fingers at once.
use crate::input::Devices;
use crate::keys::KeyState;
use crate::layout::{all_codes, ROWS};
use crate::scene::{Bar, Hit, PadCtl, Scene};
use crate::{draw, Options};
use gtk::prelude::*;
use gtk::{gdk, glib};
use gtk4_layer_shell::{Edge, KeyboardMode, Layer, LayerShell};
use std::cell::RefCell;
use std::collections::HashMap;
use std::rc::Rc;
use std::time::Instant;

// pointer, like a Mac trackpad (Bryson 2026-12-18: 3x-9x was "a bit fast"): slow moves about 1:1 for precise
// aiming, ramping smoothly to 4x on quick flicks to cross the 2560-wide monitor
const POINTER_SPEED: f64 = 1.0;
const ACCEL_PX: f64 = 8.0;
const ACCEL_MAX: f64 = 3.0;
const TAP_MS: u128 = 220;
/// tap, then touch again within this and move: drag (the left button held until the finger lifts), as on a Mac
const DRAG_GAP_MS: u128 = 350;
/// the pop-up right-click button: its radius, how far beside the finger, and how long it stays after the last finger
const RC_R: f64 = 34.0;
// beside the finger where a mouse's right button would be: to the right, a little ahead (Bryson 2026-12-18)
const RC_DX: f64 = 130.0;
const RC_DY: f64 = -20.0;
const RC_STAY_MS: u64 = 1500;
const MOVE_PX: f64 = 10.0;

struct Touch {
    hit: Hit,
    /// The thumbstick's travel for this touch (pixels), fixed when it lands.
    radius: f64,
    start: (f64, f64),
    last: (f64, f64),
    t0: Instant,
    moved: bool,
}

/// The launch splash (app name + altbryson.com): shown this long, then a short fade; a tap ends it.
const SPLASH_S: f64 = 1.2;
const SPLASH_FADE_S: f64 = 0.3;

pub(crate) struct State {
    dev: Devices,
    keys: KeyState,
    pad_mode: bool,
    touches: HashMap<usize, Touch>,
    repeat: Option<glib::SourceId>,
    scroll_acc: (f64, f64),
    move_acc: (f64, f64),
    /// the pop-up right-click button (trackpad role): where, and when it goes once no finger is down
    rc: Option<(f64, f64)>,
    rc_hide: Option<Instant>,
    pad_size: (f64, f64),
    last_tap: Option<Instant>,
    dragging: Option<usize>,
    started: Option<Instant>,
    pub(crate) rotate: i32,
    /// logical pixels per millimetre of the keyboard panel (fingertip-sized gamepad buttons)
    px_per_mm: f64,
    dictate: crate::dictate::Dictation,
}

impl State {
    fn pressed(&self) -> Vec<Hit> {
        self.touches.values().map(|t| t.hit).collect()
    }
    fn sticks(&self) -> Vec<((f64, f64), (f64, f64))> {
        self.touches.values().filter(|t| matches!(t.hit, Hit::Stick(_))).map(|t| (t.start, t.last)).collect()
    }
    fn trackpad_fingers(&self) -> usize {
        self.touches.values().filter(|t| t.hit == Hit::Trackpad).count()
    }
    /// A finger on the trackpad: on the pop-up button it is a right click; otherwise it moves the pointer, and the
    /// first finger brings the button up beside it, toward the middle of the panel.
    fn pop_right_click(&mut self, x: f64, y: f64, w: f64, h: f64) -> Hit {
        if let Some((bx, by)) = self.rc {
            if (x - bx).hypot(y - by) <= RC_R * 1.3 {
                return Hit::Bar(Bar::RightClick);
            }
        }
        self.pad_size = (w, h);
        if self.trackpad_fingers() == 0 {
            self.follow(x, y);
            self.rc_hide = None;
        }
        Hit::Trackpad
    }
    /// The pop-up right-click button rides beside the tracking finger.
    fn follow(&mut self, x: f64, y: f64) {
        let (w, h) = self.pad_size;
        self.rc = Some(((x + RC_DX).clamp(RC_R, (w - RC_R).max(RC_R)), (y + RC_DY).clamp(RC_R, (h - RC_R).max(RC_R))));
    }
    fn stop_repeat(&mut self) {
        if let Some(id) = self.repeat.take() {
            id.remove();
        }
    }
}

/// Puts the window on its panel; returns that panel's logical pixels per millimetre when known.
fn place(win: &gtk::ApplicationWindow, opts: &Options) -> Option<f64> {
    if opts.windowed || !gtk4_layer_shell::is_supported() {
        win.set_default_size(1100, 780);
        return None;
    }
    win.init_layer_shell();
    win.set_layer(Layer::Overlay);
    win.set_namespace(Some("hingeboard"));
    win.set_keyboard_mode(KeyboardMode::None);                 // never steal focus: keys go to the app in front
    win.set_exclusive_zone(-1);                                // the whole panel, over the status bar too
    for e in [Edge::Top, Edge::Bottom, Edge::Left, Edge::Right] {
        win.set_anchor(e, true);
    }
    // Our panel only, never another screen: right after a layout change (swap, a monitor plugged in) the panel can
    // take a moment to appear; wait for it (up to 10 s), and give up rather than open on the monitor.
    let display = gdk::Display::default()?;
    for _ in 0..100 {
        let monitors = display.monitors();
        for i in 0..monitors.n_items() {
            let m = monitors.item(i).and_downcast::<gdk::Monitor>();
            if let Some(m) = m.filter(|m| m.connector().as_deref() == Some(opts.output.as_str())) {
                win.set_monitor(Some(&m));
                let (g, mm) = (m.geometry(), m.width_mm().min(m.height_mm()));
                return (mm > 0).then(|| g.width().min(g.height()) as f64 / mm as f64);
            }
        }
        while glib::MainContext::default().iteration(false) {}
        std::thread::sleep(std::time::Duration::from_millis(100));
    }
    eprintln!("hingeboard: no screen called {} - not opening on another one", opts.output);
    std::process::exit(1);
}

pub fn build(app: &gtk::Application, opts: Rc<Options>) {
    let dev = match Devices::new(all_codes()) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("hingeboard: cannot create input devices (/dev/uinput: is the udev rule installed?): {e}");
            app.quit();
            return;
        }
    };
    let st = Rc::new(RefCell::new(State { dev, keys: KeyState::default(), pad_mode: false, touches: HashMap::new(),
                                          repeat: None, scroll_acc: (0.0, 0.0), move_acc: (0.0, 0.0), rc: None, rc_hide: None, pad_size: (0.0, 0.0), last_tap: None, dragging: None, started: None,
                                          rotate: opts.rotate, px_per_mm: 6.4,
                                          dictate: Default::default() }));
    let lock = Rc::new(RefCell::new((crate::openduo::RotationLock::take(), crate::openduo::Desktop::open(&opts.output))));
    let win = gtk::ApplicationWindow::new(app);
    win.set_title(Some("Hingeboard"));
    if let Some(p) = place(&win, &opts) {
        st.borrow_mut().px_per_mm = p;
    }
    let area = gtk::DrawingArea::new();
    area.set_hexpand(true);
    area.set_vexpand(true);
    let s = st.clone();
    area.set_draw_func(move |_, cr, w, h| {
        s.borrow_mut().started.get_or_insert_with(Instant::now);
        paint(&s.borrow(), cr, w as f64, h as f64)
    });
    let legacy = gtk::EventControllerLegacy::new();
    let (s, a, w) = (st.clone(), area.clone(), win.clone());
    legacy.connect_event(move |_, ev| on_event(&s, &a, &w, ev));
    area.add_controller(legacy);
    win.set_child(Some(&area));
    let l = lock.clone();
    win.connect_close_request(move |_| { { let mut g = l.borrow_mut(); g.1.close(); g.0.release(); } crate::openduo::back_to_phone(); glib::Propagation::Proceed });
    let l = lock.clone();
    glib::unix_signal_add_local(15, move || { { let mut g = l.borrow_mut(); g.1.close(); g.0.release(); } std::process::exit(0) });
    let l = lock;
    glib::unix_signal_add_local(2, move || { { let mut g = l.borrow_mut(); g.1.close(); g.0.release(); } std::process::exit(0) });
    let (s, a) = (st.clone(), area.clone());
    glib::timeout_add_local(std::time::Duration::from_millis(50), move || {
        a.queue_draw();
        glib::ControlFlow::from(s.borrow().started.is_none_or(|t| t.elapsed().as_secs_f64() < SPLASH_S + SPLASH_FADE_S + 0.3))
    });
    if crate::scene::trackpad_role() {
        crate::padtouch::attach(&st, &area, &win);
    }
    win.present();
}

/// Hides the pop-up right-click button once its time is up (polled by padtouch).
pub(crate) fn expire_right_click(st: &Rc<RefCell<State>>) -> bool {
    let mut s = st.borrow_mut();
    if s.rc_hide.is_some_and(|t| Instant::now() >= t) {
        (s.rc, s.rc_hide) = (None, None);
        return true;
    }
    false
}

/// The panel as drawn: rotated for laptop posture (the hinge at the top). Returns the drawing size.
fn rotate(cr: &gtk::cairo::Context, deg: i32, w: f64, h: f64) -> (f64, f64) {
    match deg {
        90 => { cr.translate(w, 0.0); cr.rotate(std::f64::consts::FRAC_PI_2); (h, w) }
        270 => { cr.translate(0.0, h); cr.rotate(-std::f64::consts::FRAC_PI_2); (h, w) }
        _ => (w, h),
    }
}

/// A touch on the panel, in drawing coordinates.
pub(crate) fn unrotate(deg: i32, w: f64, h: f64, x: f64, y: f64) -> (f64, f64) {
    match deg {
        90 => (y, w - x),
        270 => (h - y, x),
        _ => (x, y),
    }
}

fn paint(st: &State, cr: &gtk::cairo::Context, w: f64, h: f64) {
    cr.set_source_rgb(0.0, 0.0, 0.0);
    let _ = cr.paint();
    let (w, h) = rotate(cr, st.rotate, w, h);
    let sc = Scene::new(w, h, st.pad_mode, st.px_per_mm);
    let mut pressed = st.pressed();
    if st.dictate.recording() {
        pressed.push(Hit::Bar(Bar::Mic));       // lit while it listens
    }
    if let Some(r) = &sc.pad_area {
        let _ = r;
        if let Some(p) = st.rc {
            draw::right_click(cr, p, RC_R, pressed.contains(&Hit::Bar(Bar::RightClick)));
        }
    } else if st.pad_mode {
        draw::gamepad(cr, &sc, &pressed, &st.sticks());
    } else {
        draw::bar(cr, &sc, &pressed);
        draw::keyboard(cr, &sc, &st.keys, &pressed);
    }
    let t = st.started.map_or(0.0, |s| s.elapsed().as_secs_f64());
    if t < SPLASH_S + SPLASH_FADE_S {
        draw::splash(cr, w, h, if t < SPLASH_S { 1.0 } else { (SPLASH_S + SPLASH_FADE_S - t) / SPLASH_FADE_S });
    }
}

/// One id per finger (0 for a mouse, which has no touch sequence).
fn seq_id(ev: &gdk::Event) -> usize {
    let s = ev.event_sequence();
    glib::translate::ToGlibPtr::<*mut gdk::ffi::GdkEventSequence>::to_glib_none(&s).0 as usize
}

fn on_event(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow,
            ev: &gdk::Event) -> glib::Propagation {
    let Some((px, py)) = ev.position() else { return glib::Propagation::Proceed };
    let rot = st.borrow().rotate;
    let (x, y) = unrotate(rot, area.width() as f64, area.height() as f64, px, py);
    let id = seq_id(ev);
    use gdk::EventType as T;
    match ev.event_type() {
        T::TouchBegin | T::ButtonPress => begin(st, area, win, id, x, y),
        T::TouchUpdate | T::MotionNotify => update(st, id, x, y),
        T::TouchEnd | T::TouchCancel | T::ButtonRelease => end(st, id),
        _ => return glib::Propagation::Proceed,
    }
    area.queue_draw();
    glib::Propagation::Stop
}

pub(crate) fn begin(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow, id: usize, x: f64, y: f64) {
    let mut s = st.borrow_mut();
    if s.started.is_some_and(|t| t.elapsed().as_secs_f64() < SPLASH_S + SPLASH_FADE_S) {
        // a tap on the splash only takes it away (Bryson: "if they tap it goes away faster")
        s.started = Instant::now().checked_sub(std::time::Duration::from_secs(10));
        area.queue_draw();
        return;
    }
    let (aw, ah) = (area.width() as f64, area.height() as f64);
    let (w, h) = if s.rotate == 90 || s.rotate == 270 { (ah, aw) } else { (aw, ah) };
    let mut hit = Scene::new(w, h, s.pad_mode, s.px_per_mm).hit(x, y);
    if hit == Hit::Trackpad {
        hit = s.pop_right_click(x, y, w, h);
    }
    if hit == Hit::Trackpad && s.last_tap.take().is_some_and(|t| t.elapsed().as_millis() < DRAG_GAP_MS) {
        s.dev.button(evdev::Key::BTN_LEFT, true);
        s.dragging = Some(id);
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
    if ((x - t.start.0).powi(2) + (y - t.start.1).powi(2)).sqrt() > MOVE_PX {
        t.moved = true;
    }
    if let Hit::Stick(side) = t.hit {
        let r = s_radius(t);
        let (vx, vy) = ((x - t.start.0) / r, (y - t.start.1) / r);
        s.dev.stick(side, vx, vy);
        return;
    }
    if t.hit != Hit::Trackpad {
        return;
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
        if s.rc.is_some() {
            s.follow(x, y);
        }
        s.move_acc = (s.move_acc.0 - mx, s.move_acc.1 - my);
        s.dev.motion(mx as i32, my as i32);
    }
}

fn s_radius(t: &Touch) -> f64 {
    t.radius.max(1.0)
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
        Hit::Bar(Bar::RightClick) => {
            s.dev.button(evdev::Key::BTN_RIGHT, false);
            (s.rc, s.rc_hide) = (None, None);                    // the pop-up button goes once used
        }
        Hit::Key(..) => s.stop_repeat(),
        Hit::Pad(PadCtl::Arrow(k)) => s.dev.key(k, false),
        Hit::Pad(PadCtl::Button(b)) => s.dev.pad_button(b, false),
        Hit::Stick(side) => s.dev.stick(side, 0.0, 0.0),
        Hit::Trackpad if s.rc.is_some() && s.trackpad_fingers() == 0 => {
            if !t.moved && t.t0.elapsed().as_millis() < TAP_MS {
                s.dev.button(evdev::Key::BTN_LEFT, true);
                s.dev.button(evdev::Key::BTN_LEFT, false);
                s.last_tap = Some(Instant::now());
            }
            s.rc_hide = Some(Instant::now() + std::time::Duration::from_millis(RC_STAY_MS));
        }
        Hit::Trackpad if !t.moved && t.t0.elapsed().as_millis() < TAP_MS => {
            let b = if fingers >= 2 { evdev::Key::BTN_RIGHT } else { evdev::Key::BTN_LEFT };
            s.dev.button(b, true);
            s.dev.button(b, false);
        }
        _ => {}
    }
}

/// Types the recognised words once whisper is done (polled on the main loop; the keyboard stays usable meanwhile).
fn type_when_ready(st: Rc<RefCell<State>>, rx: std::sync::mpsc::Receiver<String>) {
    glib::timeout_add_local(std::time::Duration::from_millis(150), move || match rx.try_recv() {
        Ok(text) => {
            let mut s = st.borrow_mut();
            for ch in text.chars() {
                if let Some((key, shift)) = crate::dictate::key_for(ch) {
                    let mods: &[evdev::Key] = if shift { &[evdev::Key::KEY_LEFTSHIFT] } else { &[] };
                    s.dev.tap(mods, key);
                }
            }
            glib::ControlFlow::Break
        }
        Err(std::sync::mpsc::TryRecvError::Empty) => glib::ControlFlow::Continue,
        Err(_) => glib::ControlFlow::Break,
    });
}
