//! NetworkPulse M1 telemetry core: pure, synchronous and offline.
//!
//! Suggested reading order: [`scan`] (bytes to tokens), [`framing`] (bytes to lines),
//! [`record`] (line to typed observation), [`manifest`] (the ordered E01 phases),
//! then [`snapshot`] and [`cli`], which connect them.

pub mod cli;
pub mod digest;
pub mod domain;
pub mod error;
pub mod framing;
pub mod limits;
pub mod manifest;
pub mod record;
pub mod result;
pub mod scan;
pub mod snapshot;
pub mod source;
pub mod time;
