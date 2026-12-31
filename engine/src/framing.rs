//! Splits the input into physical records while hashing it (Spec section 2).
//!
//! Memory stays fixed whatever the input: one read buffer and one line buffer of at most
//! 65,536 bytes. A longer line is still hashed to its end, but not stored.

use std::io::{self, ErrorKind, Read};

use crate::digest::{Hash32, Hasher};
use crate::limits::{MAX_ATTEMPTS, MAX_INPUT_BYTES, MAX_LINE_BYTES, READ_BUFFER_BYTES};

#[derive(Debug)]
pub enum FramingError {
    /// The input is over 256 MiB or 100,000 records.
    Limit,
    Io(io::Error),
}

/// One physical record. `content` borrows the framer's line buffer, so the compiler
/// forces the caller to finish with it before asking for the next record.
#[derive(Debug)]
pub struct Record<'a> {
    pub index: usize,
    /// SHA-256 of the exact content, without the line ending.
    pub sha256: Hash32,
    /// `None` when the content is over 65,536 bytes.
    pub content: Option<&'a [u8]>,
}

#[derive(Debug)]
pub enum Step<'a> {
    Record(Record<'a>),
    /// End of file. This is the only way to get the input hash, so a partial hash can
    /// never be reported.
    End {
        input_sha256: Hash32,
        records: usize,
    },
}

pub struct Framer<R> {
    reader: R,
    buffer: Box<[u8]>,
    /// The unread part of `buffer`.
    unread: std::ops::Range<usize>,
    total_bytes: u64,
    /// Covers the bytes handed to records so far, not those still in `buffer`.
    file_hash: Hasher,
    records: usize,
    line: Line,
}

impl<R: Read> Framer<R> {
    pub fn new(reader: R) -> Self {
        Self::with_read_size(reader, READ_BUFFER_BYTES)
    }

    /// `read_size` must never change the result; tests use it to prove that.
    pub fn with_read_size(reader: R, read_size: usize) -> Self {
        Framer {
            reader,
            buffer: vec![0; read_size.max(1)].into_boxed_slice(),
            unread: 0..0,
            total_bytes: 0,
            file_hash: Hasher::new(),
            records: 0,
            line: Line::new(),
        }
    }

    pub fn next_record(&mut self) -> Result<Step<'_>, FramingError> {
        self.line.clear();
        loop {
            if self.unread.is_empty() && !self.fill()? {
                if !self.line.started {
                    let input_sha256 = self.file_hash.clone().finish();
                    return Ok(Step::End {
                        input_sha256,
                        records: self.records,
                    });
                }
                self.line.end_of_file();
                return Ok(self.finish_record());
            }
            // There is at least one more byte. If 100,000 records are complete, it starts
            // one too many, even if it is only a line feed.
            if self.records == MAX_ATTEMPTS {
                return Err(FramingError::Limit);
            }
            let bytes = &self.buffer[self.unread.clone()];
            match bytes.iter().position(|&b| b == b'\n') {
                Some(at) => {
                    self.file_hash.update(&bytes[..=at]);
                    self.line.push(&bytes[..at]);
                    self.line.line_feed();
                    self.unread.start += at + 1;
                    return Ok(self.finish_record());
                }
                None => {
                    self.file_hash.update(bytes);
                    self.line.push(bytes);
                    self.unread = 0..0;
                }
            }
        }
    }

    /// Reads once. Returns false at end of file. After an error no caller reads again.
    fn fill(&mut self) -> Result<bool, FramingError> {
        // Ask for at most one byte past the cap: that byte is enough to prove the excess.
        let allowed = MAX_INPUT_BYTES - self.total_bytes + 1;
        let want = usize::try_from(allowed).map_or(self.buffer.len(), |a| a.min(self.buffer.len()));
        let n = loop {
            match self.reader.read(&mut self.buffer[..want]) {
                Err(e) if e.kind() == ErrorKind::Interrupted => {}
                other => break other.map_err(FramingError::Io)?,
            }
        };
        self.total_bytes += n as u64;
        if self.total_bytes > MAX_INPUT_BYTES {
            return Err(FramingError::Limit);
        }
        self.unread = 0..n;
        Ok(n > 0)
    }

    fn finish_record(&mut self) -> Step<'_> {
        let index = self.records;
        self.records += 1;
        Step::Record(Record {
            index,
            sha256: self.line.hash.clone().finish(),
            content: (self.line.len <= MAX_LINE_BYTES).then_some(self.line.stored.as_slice()),
        })
    }
}

/// The record being assembled.
struct Line {
    /// True once any byte of the record has been seen, including a held CR.
    started: bool,
    /// A CR that may turn out to be part of the line ending. It counts as content only
    /// when something other than LF follows, and the two can arrive in different reads.
    held_cr: bool,
    len: usize,
    hash: Hasher,
    stored: Vec<u8>,
}

impl Line {
    fn new() -> Self {
        Line {
            started: false,
            held_cr: false,
            len: 0,
            hash: Hasher::new(),
            stored: Vec::with_capacity(MAX_LINE_BYTES),
        }
    }

    fn clear(&mut self) {
        self.started = false;
        self.held_cr = false;
        self.len = 0;
        self.hash = Hasher::new();
        self.stored.clear(); // keeps the allocation
    }

    /// Adds bytes that contain no LF.
    fn push(&mut self, bytes: &[u8]) {
        let Some((&last, before_last)) = bytes.split_last() else {
            return;
        };
        self.started = true;
        self.release_cr();
        if last == b'\r' {
            self.content(before_last);
            self.held_cr = true;
        } else {
            self.content(bytes);
        }
    }

    /// The held CR, if any, belongs to the line ending and is dropped.
    fn line_feed(&mut self) {
        self.held_cr = false;
    }

    /// Without a final LF, a trailing CR is content.
    fn end_of_file(&mut self) {
        self.release_cr();
    }

    fn release_cr(&mut self) {
        if std::mem::take(&mut self.held_cr) {
            self.content(b"\r");
        }
    }

    fn content(&mut self, bytes: &[u8]) {
        self.hash.update(bytes);
        self.len += bytes.len();
        if self.len <= MAX_LINE_BYTES {
            self.stored.extend_from_slice(bytes);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Audit finding D-11. The bytes that prove an excess are never hashed (plan 7.6). No
    /// output shows this, so the test looks inside.
    #[test]
    fn nothing_after_the_record_cap_is_hashed() {
        let input = vec![b'\n'; MAX_ATTEMPTS + 10];
        for read_size in [1, 65_536] {
            let mut framer = Framer::with_read_size(input.as_slice(), read_size);
            while let Ok(step) = framer.next_record() {
                assert!(matches!(step, Step::Record(_)));
            }
            let hashed = framer.file_hash.clone().finish();
            assert_eq!(hashed, Hash32::of(&input[..MAX_ATTEMPTS]), "{read_size}");
        }
    }
}
