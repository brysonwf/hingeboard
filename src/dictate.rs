//! The mic key (0.1's dictation, now with whisper.cpp on the phone): tap = start recording the phone's microphone,
//! tap again = stop; the words are recognised on the phone (nothing leaves it) and typed into the focused app.
//! Needs `arecord` (alsa-utils) and `whisper-cli` + a model (HINGEBOARD_WHISPER_MODEL, default Doorman's).
use evdev::Key;
use std::process::{Child, Command, Stdio};
use std::sync::mpsc;

const WAV: &str = "/tmp/hingeboard-dictate.wav";

fn model() -> String {
    std::env::var("HINGEBOARD_WHISPER_MODEL").unwrap_or_else(|_| "/usr/share/doorman/models/ggml-base.en.bin".into())
}

#[derive(Default)]
pub struct Dictation {
    rec: Option<Child>,
}

impl Dictation {
    pub fn recording(&self) -> bool {
        self.rec.is_some()
    }

    /// Start, or stop and recognise: the text comes back on the channel (empty when nothing was heard).
    pub fn toggle(&mut self) -> Option<mpsc::Receiver<String>> {
        if let Some(mut child) = self.rec.take() {
            let _ = Command::new("kill").args(["-INT", &child.id().to_string()]).status();
            let _ = child.wait();
            let (tx, rx) = mpsc::channel();
            std::thread::spawn(move || {
                let out = Command::new("whisper-cli")
                    .args(["-m", &model(), "-f", WAV, "-nt", "-np", "-t", "4"])
                    .stderr(Stdio::null())
                    .output();
                let text = out.map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string()).unwrap_or_default();
                let _ = std::fs::remove_file(WAV);
                let _ = tx.send(clean(&text));
            });
            return Some(rx);
        }
        self.rec = Command::new("arecord")
            .args(["-q", "-f", "S16_LE", "-r", "16000", "-c", "1", WAV])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|e| eprintln!("hingeboard: dictation could not record: {e}"))
            .ok();
        None
    }
}

/// whisper's text without its markers ("[BLANK_AUDIO]", "(music)") and extra spaces.
fn clean(text: &str) -> String {
    let mut out = String::new();
    let mut depth = 0;
    for ch in text.chars() {
        match ch {
            '[' | '(' => depth += 1,
            ']' | ')' => depth = (depth - 1).max(0),
            _ if depth == 0 => out.push(ch),
            _ => {}
        }
    }
    out.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// A character on a US keyboard: its key and whether Shift is needed. Other characters are skipped.
pub fn key_for(ch: char) -> Option<(Key, bool)> {
    const LETTERS: [Key; 26] = [
        Key::KEY_A,
        Key::KEY_B,
        Key::KEY_C,
        Key::KEY_D,
        Key::KEY_E,
        Key::KEY_F,
        Key::KEY_G,
        Key::KEY_H,
        Key::KEY_I,
        Key::KEY_J,
        Key::KEY_K,
        Key::KEY_L,
        Key::KEY_M,
        Key::KEY_N,
        Key::KEY_O,
        Key::KEY_P,
        Key::KEY_Q,
        Key::KEY_R,
        Key::KEY_S,
        Key::KEY_T,
        Key::KEY_U,
        Key::KEY_V,
        Key::KEY_W,
        Key::KEY_X,
        Key::KEY_Y,
        Key::KEY_Z,
    ];
    const DIGITS: [Key; 10] = [
        Key::KEY_0,
        Key::KEY_1,
        Key::KEY_2,
        Key::KEY_3,
        Key::KEY_4,
        Key::KEY_5,
        Key::KEY_6,
        Key::KEY_7,
        Key::KEY_8,
        Key::KEY_9,
    ];
    Some(match ch {
        'a'..='z' => (LETTERS[ch as usize - 'a' as usize], false),
        'A'..='Z' => (LETTERS[ch as usize - 'A' as usize], true),
        '0'..='9' => (DIGITS[ch as usize - '0' as usize], false),
        ' ' => (Key::KEY_SPACE, false),
        '.' => (Key::KEY_DOT, false),
        ',' => (Key::KEY_COMMA, false),
        '\'' => (Key::KEY_APOSTROPHE, false),
        '-' => (Key::KEY_MINUS, false),
        '/' => (Key::KEY_SLASH, false),
        ';' => (Key::KEY_SEMICOLON, false),
        '?' => (Key::KEY_SLASH, true),
        '!' => (Key::KEY_1, true),
        ':' => (Key::KEY_SEMICOLON, true),
        '"' => (Key::KEY_APOSTROPHE, true),
        _ => return None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn cleans_markers() {
        assert_eq!(clean(" [BLANK_AUDIO] Hello,  world (music) "), "Hello, world");
    }
    #[test]
    fn maps_keys() {
        assert_eq!(key_for('Q'), Some((Key::KEY_Q, true)));
        assert_eq!(key_for('?'), Some((Key::KEY_SLASH, true)));
        assert_eq!(key_for('é'), None);
    }
}
