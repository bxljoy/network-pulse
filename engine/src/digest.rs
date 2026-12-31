//! SHA-256 values and the two contract preimages (Spec section 3).

use std::fmt::{self, Write as _};

use sha2::{Digest as _, Sha256};

use crate::domain::Identifier;
use crate::record::Content;

/// A SHA-256 value as 32 bytes, half the size of its text. Byte order and lowercase hex
/// order are the same, so sorting these sorts the text too.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Hash32([u8; 32]);

impl Hash32 {
    pub const HEX_LEN: usize = 64;

    pub fn of(bytes: &[u8]) -> Self {
        let mut h = Hasher::new();
        h.update(bytes);
        h.finish()
    }

    /// Accepts exactly 64 lowercase hex digits.
    pub fn from_hex(text: &[u8]) -> Option<Self> {
        if text.len() != Self::HEX_LEN {
            return None;
        }
        let digit = |b: u8| match b {
            b'0'..=b'9' => Some(b - b'0'),
            b'a'..=b'f' => Some(b - b'a' + 10),
            _ => None,
        };
        let mut out = [0; 32];
        for (byte, &[high, low]) in out.iter_mut().zip(text.as_chunks().0) {
            *byte = digit(high)? << 4 | digit(low)?;
        }
        Some(Hash32(out))
    }
}

impl fmt::Display for Hash32 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.0.iter().try_for_each(|b| write!(f, "{b:02x}"))
    }
}

impl fmt::Debug for Hash32 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}

/// Incremental SHA-256, so lines and files are hashed without being held in memory.
#[derive(Clone)]
pub struct Hasher(Sha256);

impl Hasher {
    #[allow(clippy::new_without_default)]
    pub fn new() -> Self {
        Hasher(Sha256::new())
    }

    pub fn update(&mut self, bytes: &[u8]) {
        self.0.update(bytes);
    }

    pub fn finish(self) -> Hash32 {
        Hash32(self.0.finalize().into())
    }
}

/// Lets `write!` format straight into the hash, without building a string.
impl fmt::Write for Hasher {
    fn write_str(&mut self, s: &str) -> fmt::Result {
        self.update(s.as_bytes());
        Ok(())
    }
}

/// `np-id-v1|dataset_id|node_id|stream_id|source_seq`. Time and measures are left out on
/// purpose: changed content under the same ID must be detectable (ADR-001).
pub fn event_id(dataset: &Identifier, node: &Identifier, source_seq: i64) -> Hash32 {
    let mut h = Hasher::new();
    let _ = write!(
        h,
        "np-id-v1|{}|{}|interval-v1|{source_seq}",
        dataset.as_str(),
        node.as_str()
    );
    h.finish()
}

pub fn payload_hash(event_id: &Hash32, c: &Content) -> Hash32 {
    let mut h = Hasher::new();
    // Writing into a hasher cannot fail, so the results are ignored.
    let _ = write!(
        h,
        "np-payload-v1|1|{}|{}|interval-v1|{}|{event_id}|{}|{}|{}|{}|{}|{}|{}|",
        c.dataset_id.as_str(),
        c.node_id.as_str(),
        c.source_seq.get(),
        c.observed_at,
        c.interval_us.get(),
        c.region.as_str(),
        c.network_domain.as_str(),
        c.bytes_delta.get(),
        c.packets_sent.get(),
        c.packets_lost.get(),
    );
    let _ = match c.latency_us {
        Some(v) => write!(h, "{}", v.get()),
        None => write!(h, "null"),
    };
    h.finish()
}
