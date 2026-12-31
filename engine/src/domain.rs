//! Small domain types whose constructors check the rules.
//!
//! Each wraps a private field, so holding an [`Identifier`] or a [`Count`] is proof that
//! the text was legal. Later code never has to check again.

use std::fmt;

use crate::limits::MAX_INTERVAL_US;

/// `^[A-Za-z0-9_-]{1,64}$`, stored inline: no heap allocation, and cheap to copy.
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct Identifier {
    len: u8,
    bytes: [u8; Identifier::MAX_LEN],
}

impl Identifier {
    pub const MAX_LEN: usize = 64;

    pub fn new(text: &[u8]) -> Option<Self> {
        let legal = |b: &u8| b.is_ascii_alphanumeric() || *b == b'_' || *b == b'-';
        if text.is_empty() || text.len() > Self::MAX_LEN || !text.iter().all(legal) {
            return None;
        }
        let mut bytes = [0; Self::MAX_LEN];
        bytes[..text.len()].copy_from_slice(text);
        Some(Identifier {
            len: text.len() as u8,
            bytes,
        })
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes[..usize::from(self.len)]
    }

    pub fn as_str(&self) -> &str {
        std::str::from_utf8(self.as_bytes()).unwrap_or_default() // always ASCII
    }
}

impl fmt::Debug for Identifier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Debug::fmt(self.as_str(), f)
    }
}

/// An integer in `0..=i64::MAX`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Count(i64);

impl Count {
    /// Converts canonical digits. The digit count is compared first, so a 5000-digit
    /// number is rejected without any arithmetic on it.
    pub fn from_canonical(text: &[u8]) -> Option<Self> {
        if !is_canonical_uint(text) || text.len() > 19 {
            return None;
        }
        // Nineteen digits always fit u64, though not always i64.
        let value = text
            .iter()
            .fold(0u64, |acc, b| acc * 10 + u64::from(b - b'0'));
        i64::try_from(value).ok().map(Count)
    }

    pub fn get(self) -> i64 {
        self.0
    }
}

/// `0` or `[1-9][0-9]*`: no sign, fraction, exponent or leading zero.
pub fn is_canonical_uint(text: &[u8]) -> bool {
    match text {
        [b'0'] => true,
        [b'1'..=b'9', rest @ ..] => rest.iter().all(u8::is_ascii_digit),
        _ => false,
    }
}

/// An interval or window length in `1..=86400000000` microseconds.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct DurationUs(i64);

impl DurationUs {
    pub fn new(count: Count) -> Option<Self> {
        (1..=MAX_INTERVAL_US)
            .contains(&count.get())
            .then_some(DurationUs(count.get()))
    }

    pub fn get(self) -> i64 {
        self.0
    }
}
