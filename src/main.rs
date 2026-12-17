//! Hingeboard: laptop mode for two-screen Linux phones. One panel becomes a keyboard with a trackpad below it (or a
//! gamepad); keys, pointer and pad go out as kernel input devices, so every app and compositor sees them.
//! Usage: hingeboard [--output DSI-1] [--windowed] [--render OUT.png [--pad]]
mod app;
mod draw;
mod input;
mod keys;
mod layout;
mod scene;

use gtk::glib;
use gtk::prelude::*;

pub struct Options {
    pub output: String,
    pub windowed: bool,
}

fn arg(args: &[String], name: &str) -> Option<String> {
    args.iter().position(|a| a == name).and_then(|i| args.get(i + 1).cloned())
}

/// Draws the panel into a PNG without a screen or input devices (for screenshots and tests).
fn render(out: &str, pad_mode: bool) -> Result<(), Box<dyn std::error::Error>> {
    let (w, h) = (1892.0, 1344.0);                 // one Surface Duo 2 panel in landscape
    let surf = gtk::cairo::ImageSurface::create(gtk::cairo::Format::ARgb32, w as i32, h as i32)?;
    let cr = gtk::cairo::Context::new(&surf)?;
    cr.set_source_rgb(0.0, 0.0, 0.0);
    cr.paint()?;
    let sc = scene::Scene::new(w, h, pad_mode);
    draw::bar(&cr, &sc, pad_mode);
    if pad_mode {
        draw::gamepad(&cr, &sc, &[]);
    } else {
        draw::keyboard(&cr, &sc, &keys::KeyState::default(), &[]);
    }
    let mut f = std::fs::File::create(out)?;
    surf.write_to_png(&mut f)?;
    Ok(())
}

fn main() -> glib::ExitCode {
    let args: Vec<String> = std::env::args().collect();
    if let Some(out) = arg(&args, "--render") {
        return match render(&out, args.iter().any(|a| a == "--pad")) {
            Ok(()) => glib::ExitCode::SUCCESS,
            Err(e) => { eprintln!("render: {e}"); glib::ExitCode::FAILURE }
        };
    }
    let opts = Options {
        output: arg(&args, "--output").or_else(|| std::env::var("HINGEBOARD_OUTPUT").ok())
            .unwrap_or_else(|| "DSI-1".into()),
        windowed: args.iter().any(|a| a == "--windowed"),
    };
    let app = gtk::Application::builder().application_id("io.github.brysonwf.Hingeboard").build();
    let opts = std::rc::Rc::new(opts);
    app.connect_activate(move |app| app::build(app, opts.clone()));
    app.run_with_args::<&str>(&[])
}
