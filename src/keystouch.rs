//! The keyboard panel's own touchscreen, grabbed as the trackpad's is (HINGEBOARD_KEYS_TOUCH, under KDE Plasma): KWin
//! opens new windows on the screen that was touched last, so typing made them open behind the keyboard. The panel is
//! shared, unlike the trackpad's: it is let go while the screens are locked or dark, or while another window covers
//! the keyboard (the camera's picture). Without the grab the window's own touches work, as on any other desktop.
use crate::app::{cancel, State};
use crate::padtouch::{feed, find, Decoder, Finger, Frame, ID, SLOTS};
use evdev::{Device, Key};
use gtk::prelude::*;
use gtk::{gio, glib};
use std::cell::RefCell;
use std::os::fd::AsRawFd;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::{Duration, Instant};

/// On the session bus while a window lies over the keyboard and wants the touches.
const COVERED: &str = "io.github.brysonwf.Hingeboard.Covered";
const SAVER: &str = "org.freedesktop.ScreenSaver";
const SAVER_PATH: &str = "/ScreenSaver";
/// Plasma cannot see these fingers, so it is told that someone is there, at most this often.
const ACTIVE: Duration = Duration::from_secs(10);

struct Panel {
    dev: Device,
    decoder: Decoder,
    grabbed: bool,
    /// None: not known (yet), so no grab.
    locked: Option<bool>,
    covered: bool,
    dpms: Option<PathBuf>,
    /// The touchscreen is taller than wide.
    tall: bool,
    told: Option<Instant>,
    /// BTN_TOUCH was seen to follow the fingers: only then does it tell of a lost one.
    follows: bool,
    /// The last look found a finger here that the kernel no longer has.
    stale: bool,
}

/// Everything that decides about the grab, in one place.
struct Now {
    shown: bool,
    locked: Option<bool>,
    covered: bool,
    dark: bool,
    finger: bool,
}

/// Whether the touchscreen should be ours. Taken only between touches (half a touch is a stuck key), left at once.
fn ours(grabbed: bool, now: &Now) -> bool {
    now.shown && now.locked == Some(false) && !now.covered && !now.dark && (grabbed || !now.finger)
}

/// The kernel's switch of the screen `output`; None where there is none.
fn dpms(drm: &Path, output: &str) -> Option<PathBuf> {
    let end = format!("-{output}");
    let cards = std::fs::read_dir(drm).ok()?.flatten();
    cards
        .filter(|e| e.file_name().to_string_lossy().ends_with(&end))
        .map(|e| e.path().join("dpms"))
        .find(|p| p.exists())
}

impl Panel {
    fn dark(&self) -> bool {
        let state = self.dpms.as_ref().and_then(|p| std::fs::read_to_string(p).ok());
        state.is_some_and(|s| s.trim() != "On")
    }

    /// What the kernel says about fingers on the panel; None if this touchscreen does not tell.
    fn finger(&self) -> Option<bool> {
        self.dev.supported_keys().filter(|k| k.contains(Key::BTN_TOUCH))?;
        self.dev.get_key_state().ok().map(|k| k.contains(Key::BTN_TOUCH))
    }
}

/// The keyboard window with everything the grab needs.
#[derive(Clone)]
struct Keyboard {
    st: Rc<RefCell<State>>,
    area: gtk::DrawingArea,
    win: gtk::ApplicationWindow,
    panel: Rc<RefCell<Panel>>,
}

impl Keyboard {
    /// Takes or leaves the touchscreen, as things are now.
    fn settle(&self) {
        let mut p = self.panel.borrow_mut();
        let now = Now {
            // turned by Plasma, the touches would land on other keys: hingeboard-kwin turns it back
            shown: self.win.is_mapped() && (self.area.height() > self.area.width()) == p.tall,
            locked: p.locked,
            covered: p.covered,
            dark: p.dark(),
            finger: p.decoder.busy() || p.finger() == Some(true),
        };
        let want = ours(p.grabbed, &now);
        if want == p.grabbed {
            return;
        }
        if want {
            p.grabbed = p.dev.grab().is_ok(); // another program has it: tried again at the next look
        } else {
            if let Err(e) = p.dev.ungrab() {
                eprintln!("hingeboard: the keyboard's touchscreen: {e}");
            }
            p.grabbed = false;
            drop(p);
            self.lift();
        }
    }

    /// No finger any more: keys up, nothing repeats.
    fn lift(&self) {
        for i in 0..SLOTS {
            cancel(&self.st, ID + i);
        }
        self.area.queue_draw();
    }

    /// Reads what the touchscreen has to say. False when it is gone.
    fn read(&self) -> bool {
        let frames: Vec<Frame> = {
            let p = &mut *self.panel.borrow_mut();
            let Ok(events) = p.dev.fetch_events() else {
                p.grabbed = false;
                return false;
            };
            events.filter_map(|ev| p.decoder.feed(&ev)).collect()
        };
        for frame in frames {
            if frame.fingers.iter().any(|f| matches!(f, Finger::Down(..))) {
                let mut p = self.panel.borrow_mut();
                p.follows = p.follows || p.finger() == Some(true);
                drop(p);
                self.settle(); // dark since the last look: this touch is not a key
            }
            if self.panel.borrow().grabbed {
                self.tell();
                feed(&self.st, &self.area, &self.win, frame);
            }
        }
        if !self.panel.borrow().grabbed {
            self.settle();
        }
        true
    }

    /// Someone is there: the screens stay on, also with the gamepad, which Plasma does not count.
    fn tell(&self) {
        let mut p = self.panel.borrow_mut();
        if p.told.is_some_and(|t| t.elapsed() < ACTIVE) {
            return;
        }
        p.told = Some(Instant::now());
        if let Ok(bus) = gio::bus_get_sync(gio::BusType::Session, gio::Cancellable::NONE) {
            saver(&bus, "SimulateUserActivity", |_| {});
        }
    }

    /// Once a second: what sends no word (a dark panel, a hidden window), and a finger whose lifting got lost.
    fn look(&self) {
        let lost = {
            let mut p = self.panel.borrow_mut();
            let stale = p.follows && p.decoder.busy() && p.finger() == Some(false);
            let lost = stale && p.stale;
            p.stale = stale && !lost;
            if lost {
                p.decoder.clear();
            }
            lost && p.grabbed
        };
        if lost {
            self.lift();
        }
        self.settle();
    }

    /// The lock screen and windows over the keyboard, from the session bus.
    fn listen(&self, bus: &gio::DBusConnection) {
        let k = self.clone();
        let flags = gio::DBusSignalFlags::NONE;
        bus.signal_subscribe(
            Some(SAVER),
            Some(SAVER),
            Some("ActiveChanged"),
            None,
            None,
            flags,
            move |_, _, _, _, _, v| {
                k.lock(v.try_child_value(0).and_then(|v| v.get()));
            },
        );
        let k = self.clone();
        saver(bus, "GetActive", move |said| match said {
            Ok(v) => k.lock(v.try_child_value(0).and_then(|v| v.get())),
            Err(e) if e.matches(gio::DBusError::ServiceUnknown) || e.matches(gio::DBusError::NameHasNoOwner) => {
                k.lock(Some(false)) // no lock screen here
            }
            Err(e) => eprintln!("hingeboard: no word about the lock screen: {e}"),
        });
        let (over, free) = (self.clone(), self.clone());
        let none = gio::BusNameWatcherFlags::NONE;
        gio::bus_watch_name_on_connection(
            bus,
            COVERED,
            none,
            move |_, _, _| over.cover(true),
            move |_, _| free.cover(false),
        );
    }

    fn lock(&self, locked: Option<bool>) {
        self.panel.borrow_mut().locked = locked;
        self.settle();
    }

    fn cover(&self, covered: bool) {
        self.panel.borrow_mut().covered = covered;
        self.settle();
    }
}

fn saver(bus: &gio::DBusConnection, method: &str, done: impl FnOnce(Result<glib::Variant, glib::Error>) + 'static) {
    let flags = gio::DBusCallFlags::NO_AUTO_START;
    bus.call(Some(SAVER), SAVER_PATH, SAVER, method, None, None, flags, 5000, gio::Cancellable::NONE, done);
}

/// Takes the touchscreen HINGEBOARD_KEYS_TOUCH for the keyboard on `output`, whenever the keyboard has the panel.
pub fn attach(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow, output: &str) {
    let Some(name) = std::env::var("HINGEBOARD_KEYS_TOUCH").ok().filter(|n| !n.is_empty()) else { return };
    let Some((dev, decoder, mm)) = find(&name) else {
        return eprintln!("hingeboard: no touchscreen {name:?} to take for the keyboard");
    };
    let bus = match gio::bus_get_sync(gio::BusType::Session, gio::Cancellable::NONE) {
        Ok(bus) => bus,
        Err(e) => return eprintln!("hingeboard: the keyboard's touchscreen stays shared, no session bus: {e}"),
    };
    let fd = dev.as_raw_fd();
    let panel = Panel {
        dev,
        decoder,
        grabbed: false,
        locked: None,
        covered: false,
        dpms: dpms(Path::new("/sys/class/drm"), output),
        tall: mm.1 > mm.0,
        told: None,
        follows: false,
        stale: false,
    };
    let k = Keyboard { st: st.clone(), area: area.clone(), win: win.clone(), panel: Rc::new(RefCell::new(panel)) };
    k.listen(&bus);
    let looking = k.clone();
    glib::timeout_add_seconds_local(1, move || {
        looking.look();
        glib::ControlFlow::Continue
    });
    glib::unix_fd_add_local(
        fd,
        glib::IOCondition::IN | glib::IOCondition::HUP | glib::IOCondition::ERR,
        move |_, _| {
            if k.read() {
                return glib::ControlFlow::Continue;
            }
            k.lift();
            glib::ControlFlow::Break
        },
    );
}

#[cfg(test)]
#[path = "keystouch_tests.rs"]
mod tests;
