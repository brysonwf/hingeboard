//! OpenDuo integration (the Surface Duo 2's Linux): lock the rotation while Hingeboard runs (Bryson 2026-12-17: "make
//! sure ... the orientation locks"), put it back on exit. Uses OpenDuo's own switch, the one behind the quick menu's
//! Auto-rotate tile: duo-shell-helper auto-rotate on|off (sudo for the GUI user, /etc/sudoers.d/duo-shell).
//! Elsewhere (no OpenDuo) it does nothing.
use std::process::Command;

const POSED_CONF: &str = "/etc/duo-posed.conf";
const HELPER: &str = "/usr/local/lib/duo-shell/duo-shell-helper";

/// OpenDuo's compositor has the screens. It may be installed beside another desktop: its switches are left alone then.
fn running() -> bool {
    std::path::Path::new("/run/duo-wc/admin.sock").exists()
}

fn auto_rotate_on() -> Option<bool> {
    let conf = std::fs::read_to_string(POSED_CONF).ok()?;
    conf.lines()
        .filter_map(|l| l.split_once('='))
        .find(|(k, _)| k.trim() == "auto_rotate")
        .map(|(_, v)| v.trim() == "on")
}

fn set_auto_rotate(on: bool) {
    let arg = if on { "on" } else { "off" };
    let root = std::env::var("USER").map(|u| u == "root").unwrap_or(false);
    let st = if root {
        Command::new(HELPER).args(["auto-rotate", arg]).status()
    } else {
        Command::new("sudo").args(["-n", HELPER, "auto-rotate", arg]).status()
    };
    if !matches!(st, Ok(s) if s.success()) {
        eprintln!("hingeboard: could not turn auto-rotate {arg}");
    }
}

/// Held while Hingeboard runs: auto-rotate off now, back on when dropped (only if it was on).
pub struct RotationLock {
    restore: bool,
}

impl RotationLock {
    pub fn take() -> Self {
        let was_on = running() && auto_rotate_on() == Some(true);
        if was_on {
            set_auto_rotate(false);
        }
        RotationLock { restore: was_on }
    }

    pub fn release(&mut self) {
        if std::mem::take(&mut self.restore) {
            set_auto_rotate(true);
        }
    }
}

impl Drop for RotationLock {
    fn drop(&mut self) {
        self.release();
    }
}

/// Both panels become the plugged-in computer's keyboard and trackpad (on), or the phone's own again: the service behind
/// the quick menu's Trackpad tile, which sees for itself that a computer is there.
pub fn peripheral(on: bool) {
    let _ = Command::new("sudo").args(["-n", HELPER, "trackpad", if on { "on" } else { "off" }]).spawn();
}

fn duoctl(args: &[&str]) -> bool {
    let ok =
        matches!(Command::new("duoctl").args(args).stdout(std::process::Stdio::null()).status(), Ok(s) if s.success());
    if !ok {
        eprintln!("hingeboard: duoctl {} failed", args.join(" "));
    }
    ok
}

pub fn external_connected() -> bool {
    std::fs::read_dir("/sys/class/drm")
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| ["-DP-", "-HDMI-"].iter().any(|c| e.file_name().to_string_lossy().contains(c)))
        .any(|e| std::fs::read_to_string(e.path().join("status")).map(|s| s.trim() == "connected").unwrap_or(false))
}

/// The laptop desktop, as Hingeboard 0.1's laptop session did (Bryson: "Hinge board needs to open up that desktop like
/// it opened up before"): OpenDuo's laptop mode puts a desk (floating windows + a taskbar with the app menu at the
/// bottom) on the other panel and the keyboard on ours; with a monitor plugged in, the desk is the monitor and the other
/// panel its trackpad. Turned back off on exit.
pub struct Desktop {
    on: bool,
    trackpad: bool,
}

impl Desktop {
    pub fn open(keys_output: &str) -> Self {
        if in_desktop_session() {
            return Desktop { on: false, trackpad: false }; // our own labwc + LXQt desktop
        }
        if !running() {
            return Desktop { on: false, trackpad: false }; // not OpenDuo
        }
        if crate::usbhid::dir().is_some() {
            return Desktop { on: false, trackpad: false }; // the computer has the desktop
        }
        let other = if keys_output == "DSI-1" { "DSI-2" } else { "DSI-1" };
        if external_connected() {
            let t = duoctl(&["set_trackpad", other]);
            return Desktop { on: false, trackpad: t };
        }
        let on = duoctl(&["set_laptop", "on", "keys", keys_output]);
        Desktop { on, trackpad: false }
    }

    pub fn close(&mut self) {
        if std::mem::take(&mut self.on) {
            duoctl(&["set_laptop", "off"]);
        }
        if std::mem::take(&mut self.trackpad) {
            duoctl(&["set_trackpad", "off"]);
        }
    }
}

impl Drop for Desktop {
    fn drop(&mut self) {
        self.close();
    }
}

/// Whether Hingeboard runs inside its own laptop session (hingeboard-session run: labwc + LXQt).
pub fn in_desktop_session() -> bool {
    std::env::var("HINGEBOARD_SESSION").map(|v| v == "desktop").unwrap_or(false)
}

/// Exit in the laptop session: back to the phone (hingeboard-session phone, allowed by sudoers for the session user).
pub fn back_to_phone() {
    if in_desktop_session() {
        let _ = Command::new("sudo").args(["-n", "/usr/local/bin/hingeboard-session", "phone"]).spawn();
    }
}

/// The laptop session's layout and screens commands (0.1's buttons): swap, flip, screens toggle. The session restarts
/// the keyboard for swap / flip (it moves to the other screen or turns over).
pub fn session(args: &[&str]) {
    if in_desktop_session() {
        let _ = Command::new("/usr/local/bin/hingeboard-session").args(args).spawn();
    }
}
