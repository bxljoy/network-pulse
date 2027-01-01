//! Named places where a test can stop the program and then send `kill -9` (AC6).
//!
//! Without the `crash-points` feature, `reached` is an empty function and compiles to
//! nothing. A normal build cannot be made to stop here.

#[cfg(not(feature = "crash-points"))]
pub fn reached(_name: &str) {}

/// Stops for ever if NP_CRASH_POINT names this place. The process stays alive, so the test
/// decides the exact moment of the kill and no cleanup code can run.
#[cfg(feature = "crash-points")]
pub fn reached(name: &str) {
    if std::env::var("NP_CRASH_POINT").is_ok_and(|wanted| wanted == name) {
        eprintln!("crash-point:{name}");
        loop {
            std::thread::park();
        }
    }
}
