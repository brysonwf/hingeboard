//! The taskbar's status popup (`hingeboard --status cell|wifi`, the click on the signal icons): a small dark card above
//! the taskbar's corner, like Windows' network flyout, with what `hingeboard-status info <what>` reports. A second
//! click closes it (the pid file), as do Escape and clicking elsewhere.
use gtk::prelude::*;
use gtk::{gdk, glib};
use gtk4_layer_shell::{Edge, KeyboardMode, Layer, LayerShell};

fn pid_file() -> std::path::PathBuf {
    std::path::PathBuf::from(std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| "/tmp".into()))
        .join("hingeboard-status.pid")
}

/// Closes an open popup instead of opening another; true if one was open.
fn toggled_off() -> bool {
    let Ok(pid) = std::fs::read_to_string(pid_file()) else { return false };
    let pid = pid.trim();
    let alive = std::fs::read_to_string(format!("/proc/{pid}/cmdline")).is_ok_and(|c| c.contains("--status"));
    if alive {
        let _ = std::process::Command::new("kill").arg(pid).status();
    }
    let _ = std::fs::remove_file(pid_file());
    alive
}

/// "Label<TAB>value" lines from the status script.
fn info(what: &str) -> Vec<(String, String)> {
    let out = std::process::Command::new("hingeboard-status").args(["info", what]).output();
    let text = out.map(|o| String::from_utf8_lossy(&o.stdout).into_owned()).unwrap_or_default();
    text.lines().filter_map(|l| l.split_once('\t')).map(|(a, b)| (a.to_string(), b.to_string())).collect()
}

/// The monitor to show on: HINGEBOARD_POPUP_OUTPUT, else the first that is not a phone panel (DSI-*).
fn monitor() -> Option<gdk::Monitor> {
    let want = std::env::var("HINGEBOARD_POPUP_OUTPUT").ok();
    let mons = gdk::Display::default()?.monitors();
    (0..mons.n_items()).filter_map(|i| mons.item(i)?.downcast::<gdk::Monitor>().ok()).find(|m| {
        let c = m.connector().map(|s| s.to_string()).unwrap_or_default();
        want.as_deref().map_or(!c.starts_with("DSI"), |w| c == w)
    })
}

const CSS: &str = "window.hb-status { background: transparent; }
.hb-card { background: #202328; color: #e8e8e8; border-radius: 10px; border: 1px solid #3a3e45; padding: 14px 18px; }
.hb-title { font-weight: 700; font-size: 15px; margin-bottom: 6px; }
.hb-key { color: #9aa0a8; } .hb-val { font-weight: 600; }";

fn build(app: &gtk::Application, what: &str) {
    let win = gtk::ApplicationWindow::new(app);
    win.add_css_class("hb-status");
    win.init_layer_shell();
    win.set_layer(Layer::Overlay);
    win.set_namespace(Some("hingeboard-status"));
    for (e, m) in [(Edge::Bottom, 48), (Edge::Right, 8)] {
        win.set_anchor(e, true);
        win.set_margin(e, m);
    }
    win.set_keyboard_mode(KeyboardMode::OnDemand);
    if let Some(m) = monitor() {
        win.set_monitor(Some(&m));
    }
    let css = gtk::CssProvider::new();
    css.load_from_string(CSS);
    gtk::style_context_add_provider_for_display(
        &gdk::Display::default().unwrap(),
        &css,
        gtk::STYLE_PROVIDER_PRIORITY_APPLICATION,
    );
    let card = gtk::Box::new(gtk::Orientation::Vertical, 4);
    card.add_css_class("hb-card");
    let title = gtk::Label::new(Some(if what == "wifi" { "Wi-Fi" } else { "Mobile network" }));
    title.add_css_class("hb-title");
    title.set_xalign(0.0);
    card.append(&title);
    let grid = gtk::Grid::builder().row_spacing(4).column_spacing(18).build();
    for (i, (k, v)) in info(what).iter().filter(|(_, v)| !v.trim().is_empty() && v.trim() != "%").enumerate() {
        let (kl, vl) = (gtk::Label::new(Some(k)), gtk::Label::new(Some(v)));
        kl.add_css_class("hb-key");
        vl.add_css_class("hb-val");
        kl.set_xalign(0.0);
        vl.set_xalign(0.0);
        grid.attach(&kl, 0, i as i32, 1, 1);
        grid.attach(&vl, 1, i as i32, 1, 1);
    }
    card.append(&grid);
    win.set_child(Some(&card));
    let keys = gtk::EventControllerKey::new();
    let w = win.clone();
    keys.connect_key_pressed(move |_, k, _, _| {
        if k == gdk::Key::Escape {
            w.close();
        }
        glib::Propagation::Proceed
    });
    win.add_controller(keys);
    // a click anywhere else takes the focus away: close then (as Windows' flyouts do)
    let w = win.clone();
    glib::timeout_add_local_once(std::time::Duration::from_millis(400), move || {
        w.connect_is_active_notify(|w| {
            if !w.is_active() {
                w.close()
            }
        });
    });
    win.connect_close_request(|_| {
        let _ = std::fs::remove_file(pid_file());
        glib::Propagation::Proceed
    });
    win.present();
}

/// `hingeboard --status <what>`.
pub fn run(what: String) -> glib::ExitCode {
    if toggled_off() {
        return glib::ExitCode::SUCCESS;
    }
    let _ = std::fs::write(pid_file(), std::process::id().to_string());
    let app = gtk::Application::builder()
        .application_id("io.github.brysonwf.Hingeboard.Status")
        .flags(gtk::gio::ApplicationFlags::NON_UNIQUE)
        .build();
    app.connect_activate(move |app| build(app, &what));
    app.run_with_args::<&str>(&[])
}
