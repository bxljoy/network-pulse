//! One JSON object per line on standard error.

pub fn event(line: serde_json::Value) {
    eprintln!("{line}");
}
