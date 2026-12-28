//! Hingeboard: laptop mode for two-screen Linux phones. One panel becomes a keyboard with a trackpad below it (or a
//! gamepad); keys, pointer and pad go out as kernel input devices, so every app and compositor sees them.
//! Usage: hingeboard [--output DSI-1] [--rotate 0|90|270] [--windowed] [--render OUT.png [--pad]]
mod app;
mod dictate;
mod draw;
mod gestures;
mod gestures_cfg;
mod icons;
mod input;
mod keys;
mod keystouch;
mod layout;
mod openduo;
mod padtouch;
mod popup;
mod scene;
mod scroll;
mod trackpad;
mod usbhid;
mod usbpad;
mod vtouchpad;

use gtk::glib;
use gtk::prelude::*;

pub struct Options {
    pub output: String,
    pub windowed: bool,
    /// 0, 90 or 270: 90 = laptop posture with the hinge at the top (the default).
    pub rotate: i32,
}

fn arg(args: &[String], name: &str) -> Option<String> {
    args.iter().position(|a| a == name).and_then(|i| args.get(i + 1).cloned())
}

/// Draws the panel into a PNG without a screen or input devices (for screenshots and tests).
fn render(out: &str, pad_mode: bool) -> Result<(), Box<dyn std::error::Error>> {
    let (w, h) = (1892.0, 1344.0); // one Surface Duo 2 panel in landscape
    let surf = gtk::cairo::ImageSurface::create(gtk::cairo::Format::ARgb32, w as i32, h as i32)?;
    let cr = gtk::cairo::Context::new(&surf)?;
    cr.set_source_rgb(0.0, 0.0, 0.0);
    cr.paint()?;
    let sc = scene::Scene::new(w, h, pad_mode, 15.8); // the Duo 2 panel: ~401 dpi = 15.8 px/mm
    if pad_mode {
        draw::gamepad(&cr, &sc, &[], &[((560.0, 1150.0), (640.0, 1090.0))]);
    } else {
        draw::bar(&cr, &sc, &[]);
        draw::keyboard(&cr, &sc, &keys::KeyState::default(), &[]);
    }
    let mut f = std::fs::File::create(out)?;
    surf.write_to_png(&mut f)?;
    Ok(())
}

/// gtk4-layer-shell must load before libwayland-client, or the compositor's layer shell is not seen (the window falls
/// back to a normal one). Re-run once with the library preloaded.
fn preload_layer_shell() {
    use std::os::unix::process::CommandExt;
    if std::env::var_os("HINGEBOARD_PRELOADED").is_some() {
        return;
    }
    let libs = ["/usr/lib/aarch64-linux-gnu", "/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/lib"];
    let Some(lib) =
        libs.iter().map(|d| format!("{d}/libgtk4-layer-shell.so.0")).find(|p| std::path::Path::new(p).exists())
    else {
        return;
    };
    let pre = match std::env::var("LD_PRELOAD") {
        Ok(p) if !p.is_empty() => format!("{lib}:{p}"),
        _ => lib,
    };
    if let Ok(exe) = std::env::current_exe() {
        let err = std::process::Command::new(exe)
            .args(std::env::args().skip(1))
            .env("LD_PRELOAD", pre)
            .env("HINGEBOARD_PRELOADED", "1")
            .exec();
        eprintln!("hingeboard: re-run with the layer shell preloaded failed: {err}");
    }
}

/// `--hardware-trackpad`: the panel's touchscreen (--touch NAME) as a trackpad, without a window.
fn hardware_trackpad(args: &[String]) -> glib::ExitCode {
    let touch = arg(args, "--touch").or_else(|| std::env::var("HINGEBOARD_TOUCH").ok()).unwrap_or_default();
    let rot = arg(args, "--rotate").or_else(|| std::env::var("HINGEBOARD_ROTATE").ok());
    let rot = rot.and_then(|r| r.parse().ok()).unwrap_or(90);
    match input::Devices::new([evdev::Key::KEY_LEFTCTRL]) {
        Ok(dev) => trackpad::hardware(dev, &touch, rot),
        Err(e) => eprintln!("hingeboard: cannot create the virtual mouse (/dev/uinput): {e}"),
    }
    eprintln!("hingeboard: no trackpad on touchscreen {touch:?} (--touch NAME, as in /proc/bus/input/devices)");
    glib::ExitCode::FAILURE
}

fn main() -> glib::ExitCode {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|a| a == "--hardware-trackpad") {
        return hardware_trackpad(&args);
    }
    if args.iter().any(|a| a == "--usb-touchpad-descriptor") {
        use std::io::Write;
        return match std::io::stdout().write_all(&usbpad::descriptor()) {
            Ok(()) => glib::ExitCode::SUCCESS,
            Err(_) => glib::ExitCode::FAILURE,
        };
    }
    if let [_, a, dev, dir] = &args[..] {
        if a == "--usb-touchpad" {
            if let Err(e) = usbpad::serve(dev.as_ref(), dir.as_ref()) {
                eprintln!("hingeboard: the computer's touchpad {dev}: {e}");
            }
            return glib::ExitCode::FAILURE; // it only ends when something is wrong or it is stopped
        }
    }
    if !args.iter().any(|a| a == "--render") {
        preload_layer_shell();
    }
    if let Some(out) = arg(&args, "--render") {
        return match render(&out, args.iter().any(|a| a == "--pad")) {
            Ok(()) => glib::ExitCode::SUCCESS,
            Err(e) => {
                eprintln!("render: {e}");
                glib::ExitCode::FAILURE
            }
        };
    }
    if let Some(what) = arg(&args, "--status") {
        return popup::run(what);
    }
    let opts = Options {
        output: arg(&args, "--output")
            .or_else(|| std::env::var("HINGEBOARD_OUTPUT").ok())
            .unwrap_or_else(|| "DSI-1".into()),
        windowed: args.iter().any(|a| a == "--windowed"),
        rotate: arg(&args, "--rotate")
            .or_else(|| std::env::var("HINGEBOARD_ROTATE").ok())
            .and_then(|r| r.parse().ok())
            .unwrap_or(90),
    };
    // NON_UNIQUE: the keyboard and the trackpad window are two processes of the same app
    let app = gtk::Application::builder()
        .application_id("io.github.brysonwf.Hingeboard")
        .flags(gtk::gio::ApplicationFlags::NON_UNIQUE)
        .build();
    let opts = std::rc::Rc::new(opts);
    app.connect_activate(move |app| app::build(app, opts.clone()));
    app.run_with_args::<&str>(&[])
}
