//! A small strict JSON scanner over a byte slice.
//!
//! It builds no tree and converts no numbers: it hands out *spans*, which borrow from
//! the caller's buffer. The lifetime `'a` on [`Token`]-derived types is that borrow, so
//! the compiler rejects any code that would keep a span after the buffer is gone.
//!
//! There are two layers:
//! - [`Scanner`] walks tokens and reports the first fault in byte order.
//! - [`Document`] is proof that a whole buffer has been checked. Only a `Document` gives
//!   access to [`Value`]s, so unchecked bytes cannot be navigated by mistake.

use std::cmp::Ordering;

use crate::limits::MAX_DEPTH;

/// The first fault found in byte order.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ScanFault {
    /// Bad syntax, UTF-8, escape or surrogate.
    Syntax,
    /// An object or array opened at depth 33.
    Depth,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Kind {
    ObjectStart,
    ObjectEnd,
    ArrayStart,
    ArrayEnd,
    Key,
    String,
    Number,
    Bool,
    Null,
}

/// `start..end` covers the token's bytes; for keys and strings, without the quotes.
#[derive(Debug, Clone, Copy)]
struct Token {
    kind: Kind,
    start: usize,
    end: usize,
}

/// What the grammar allows next.
#[derive(Clone, Copy)]
enum Expect {
    Value,
    ValueOrArrayEnd,
    Key,
    KeyOrObjectEnd,
    /// A comma or closing bracket, or the end of the document at depth 0.
    AfterValue,
}

struct Scanner<'a> {
    bytes: &'a [u8],
    pos: usize,
    depth: usize,
    /// For each open container, whether it is an object.
    is_object: [bool; MAX_DEPTH],
    expect: Expect,
}

impl<'a> Scanner<'a> {
    fn new(bytes: &'a [u8]) -> Self {
        Scanner {
            bytes,
            pos: 0,
            depth: 0,
            is_object: [false; MAX_DEPTH],
            expect: Expect::Value,
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn skip_whitespace(&mut self) {
        while let Some(b' ' | b'\t' | b'\n' | b'\r') = self.peek() {
            self.pos += 1;
        }
    }

    /// Returns the next token, or `None` after one complete value and optional whitespace.
    fn next(&mut self) -> Result<Option<Token>, ScanFault> {
        loop {
            self.skip_whitespace();
            let next = self.peek();
            match (self.expect, next) {
                (Expect::AfterValue, None) if self.depth == 0 => return Ok(None),
                (_, None) => return Err(ScanFault::Syntax),
                (Expect::ValueOrArrayEnd, Some(b']')) => {
                    return Ok(Some(self.close(Kind::ArrayEnd)));
                }
                (Expect::Value | Expect::ValueOrArrayEnd, Some(b)) => {
                    return self.value(b).map(Some);
                }
                (Expect::KeyOrObjectEnd, Some(b'}')) => {
                    return Ok(Some(self.close(Kind::ObjectEnd)));
                }
                (Expect::Key | Expect::KeyOrObjectEnd, Some(b'"')) => return self.key().map(Some),
                (Expect::Key | Expect::KeyOrObjectEnd, Some(_)) => return Err(ScanFault::Syntax),
                (Expect::AfterValue, Some(b)) => {
                    let in_object = match self.depth {
                        0 => return Err(ScanFault::Syntax), // trailing content
                        d => self.is_object[d - 1],
                    };
                    match (b, in_object) {
                        (b'}', true) => return Ok(Some(self.close(Kind::ObjectEnd))),
                        (b']', false) => return Ok(Some(self.close(Kind::ArrayEnd))),
                        (b',', true) => self.expect = Expect::Key,
                        (b',', false) => self.expect = Expect::Value,
                        _ => return Err(ScanFault::Syntax),
                    }
                    self.pos += 1; // the comma; go round again for the next token
                }
            }
        }
    }

    fn close(&mut self, kind: Kind) -> Token {
        let start = self.pos;
        self.pos += 1;
        self.depth -= 1;
        self.expect = Expect::AfterValue;
        Token {
            kind,
            start,
            end: self.pos,
        }
    }

    fn open(&mut self, kind: Kind) -> Result<Token, ScanFault> {
        if self.depth == MAX_DEPTH {
            return Err(ScanFault::Depth);
        }
        let object = kind == Kind::ObjectStart;
        self.is_object[self.depth] = object;
        self.depth += 1;
        self.expect = if object {
            Expect::KeyOrObjectEnd
        } else {
            Expect::ValueOrArrayEnd
        };
        let start = self.pos;
        self.pos += 1;
        Ok(Token {
            kind,
            start,
            end: self.pos,
        })
    }

    fn value(&mut self, first: u8) -> Result<Token, ScanFault> {
        let token = match first {
            b'{' => return self.open(Kind::ObjectStart),
            b'[' => return self.open(Kind::ArrayStart),
            b'"' => self.string(Kind::String)?,
            b'-' | b'0'..=b'9' => self.number()?,
            b't' => self.literal(b"true", Kind::Bool)?,
            b'f' => self.literal(b"false", Kind::Bool)?,
            b'n' => self.literal(b"null", Kind::Null)?,
            _ => return Err(ScanFault::Syntax),
        };
        self.expect = Expect::AfterValue;
        Ok(token)
    }

    fn key(&mut self) -> Result<Token, ScanFault> {
        let token = self.string(Kind::Key)?;
        self.skip_whitespace();
        if self.peek() != Some(b':') {
            return Err(ScanFault::Syntax);
        }
        self.pos += 1;
        self.expect = Expect::Value;
        Ok(token)
    }

    fn literal(&mut self, text: &[u8], kind: Kind) -> Result<Token, ScanFault> {
        let start = self.pos;
        if !self.bytes[start..].starts_with(text) {
            return Err(ScanFault::Syntax);
        }
        self.pos += text.len();
        Ok(Token {
            kind,
            start,
            end: self.pos,
        })
    }

    /// `-? (0 | [1-9][0-9]*) (. [0-9]+)? ([eE] [+-]? [0-9]+)?`
    ///
    /// For `01` this returns `0`, and the following `1` then fails as a missing comma.
    fn number(&mut self) -> Result<Token, ScanFault> {
        let start = self.pos;
        if self.peek() == Some(b'-') {
            self.pos += 1;
        }
        match self.peek() {
            Some(b'0') => self.pos += 1,
            _ => self.digits()?,
        }
        if self.peek() == Some(b'.') {
            self.pos += 1;
            self.digits()?;
        }
        if let Some(b'e' | b'E') = self.peek() {
            self.pos += 1;
            if let Some(b'+' | b'-') = self.peek() {
                self.pos += 1;
            }
            self.digits()?;
        }
        Ok(Token {
            kind: Kind::Number,
            start,
            end: self.pos,
        })
    }

    fn digits(&mut self) -> Result<(), ScanFault> {
        let start = self.pos;
        while let Some(b'0'..=b'9') = self.peek() {
            self.pos += 1;
        }
        if self.pos == start {
            Err(ScanFault::Syntax)
        } else {
            Ok(())
        }
    }

    fn string(&mut self, kind: Kind) -> Result<Token, ScanFault> {
        self.pos += 1; // opening quote
        let start = self.pos;
        loop {
            match self.peek().ok_or(ScanFault::Syntax)? {
                b'"' => {
                    let end = self.pos;
                    self.pos += 1;
                    return Ok(Token { kind, start, end });
                }
                b'\\' => self.escape()?,
                0..=0x1f => return Err(ScanFault::Syntax),
                0x20..=0x7f => self.pos += 1,
                lead => self.multibyte(lead)?,
            }
        }
    }

    /// Checks one non-ASCII character. `from_utf8` also rejects overlong forms and
    /// encoded surrogates.
    fn multibyte(&mut self, lead: u8) -> Result<(), ScanFault> {
        let width = match lead {
            0xc2..=0xdf => 2,
            0xe0..=0xef => 3,
            0xf0..=0xf4 => 4,
            _ => return Err(ScanFault::Syntax),
        };
        let end = self.pos + width;
        let bytes = self.bytes.get(self.pos..end).ok_or(ScanFault::Syntax)?;
        std::str::from_utf8(bytes).map_err(|_| ScanFault::Syntax)?;
        self.pos = end;
        Ok(())
    }

    fn escape(&mut self) -> Result<(), ScanFault> {
        let rest = &self.bytes[self.pos + 1..];
        let used = match rest.first() {
            Some(b'"' | b'\\' | b'/' | b'b' | b'f' | b'n' | b'r' | b't') => 1,
            Some(b'u') => unicode_escape(&rest[1..]).ok_or(ScanFault::Syntax)?.1 + 1,
            _ => return Err(ScanFault::Syntax),
        };
        self.pos += 1 + used;
        Ok(())
    }
}

/// Decodes what follows `\u`: four hex digits, or a surrogate pair. Returns the character
/// and the number of bytes used. A lone surrogate is not a character, so it gives `None`.
fn unicode_escape(rest: &[u8]) -> Option<(char, usize)> {
    let first = hex4(rest)?;
    if !(0xd800..0xdc00).contains(&first) {
        return Some((char::from_u32(first)?, 4)); // from_u32 rejects a lone low surrogate
    }
    let second = hex4(rest.get(4..)?.strip_prefix(b"\\u")?)?;
    if !(0xdc00..0xe000).contains(&second) {
        return None;
    }
    let code = 0x10000 + ((first - 0xd800) << 10) + (second - 0xdc00);
    Some((char::from_u32(code)?, 10))
}

fn hex4(bytes: &[u8]) -> Option<u32> {
    bytes
        .get(..4)?
        .iter()
        .try_fold(0, |acc, &b| Some(acc << 4 | (b as char).to_digit(16)?))
}

/// The inside of a checked JSON string, still in its escaped form.
#[derive(Debug, Clone, Copy)]
pub struct RawStr<'a>(&'a [u8]);

impl<'a> RawStr<'a> {
    /// The decoded bytes, produced one at a time without allocating.
    pub fn decoded(self) -> impl Iterator<Item = u8> + 'a {
        Decoded {
            rest: self.0,
            pending: [0; 4],
            pending_range: 0..0,
        }
    }

    pub fn is(self, text: &str) -> bool {
        if self.has_escape() {
            self.decoded().eq(text.bytes())
        } else {
            self.0 == text.as_bytes()
        }
    }

    /// Decodes into `buf`. Returns `None` if the text does not fit, so an attacker-sized
    /// string costs no more than the longest legal value.
    pub fn decode_into(self, buf: &mut [u8]) -> Option<&[u8]> {
        let mut len = 0;
        for b in self.decoded() {
            *buf.get_mut(len)? = b;
            len += 1;
        }
        Some(&buf[..len])
    }

    fn has_escape(self) -> bool {
        self.0.contains(&b'\\')
    }

    fn cmp_decoded(self, other: Self) -> Ordering {
        if self.has_escape() || other.has_escape() {
            self.decoded().cmp(other.decoded())
        } else {
            self.0.cmp(other.0)
        }
    }
}

struct Decoded<'a> {
    rest: &'a [u8],
    /// Bytes of a decoded `\u` character that have not been returned yet.
    pending: [u8; 4],
    pending_range: std::ops::Range<usize>,
}

impl Iterator for Decoded<'_> {
    type Item = u8;

    fn next(&mut self) -> Option<u8> {
        if let Some(i) = self.pending_range.next() {
            return Some(self.pending[i]);
        }
        let (&first, rest) = self.rest.split_first()?;
        self.rest = rest;
        if first != b'\\' {
            return Some(first);
        }
        let (&code, rest) = self.rest.split_first()?;
        self.rest = rest;
        Some(match code {
            b'b' => 0x08,
            b'f' => 0x0c,
            b'n' => b'\n',
            b'r' => b'\r',
            b't' => b'\t',
            b'u' => {
                let (c, used) = unicode_escape(rest)?;
                self.rest = &rest[used..];
                self.pending_range = 0..c.encode_utf8(&mut self.pending).len();
                return self.next();
            }
            same => same, // quote, backslash, slash
        })
    }
}

/// Start and length of a key. Eight bytes instead of a 16-byte slice, because a hostile
/// 128 MiB manifest can hold about 27 million keys. Every buffer is far below 4 GiB.
#[derive(Clone, Copy)]
struct KeySpan {
    start: u32,
    len: u32,
}

impl KeySpan {
    fn of(self, bytes: &[u8]) -> RawStr<'_> {
        let start = self.start as usize;
        RawStr(&bytes[start..start + self.len as usize])
    }
}

/// Reusable workspace for the duplicate-key check.
#[derive(Default)]
pub struct KeyScratch {
    /// Keys of all *open* objects. Each open object owns the tail from its start.
    spans: Vec<KeySpan>,
}

/// Why a buffer is not a usable document.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DocumentFault {
    Scan(ScanFault),
    /// Two decoded keys in one object are equal. Reported only if the scan succeeds.
    DuplicateKey,
}

/// A buffer that holds exactly one JSON value with legal syntax, legal depth and no
/// duplicate keys.
#[derive(Debug, Clone, Copy)]
pub struct Document<'a> {
    root: Value<'a>,
}

impl<'a> Document<'a> {
    pub fn check(bytes: &'a [u8], scratch: &mut KeyScratch) -> Result<Self, DocumentFault> {
        let spans = &mut scratch.spans;
        spans.clear();
        let mut starts = [0usize; MAX_DEPTH]; // where each open object's keys begin
        let mut duplicate = false;
        let mut scanner = Scanner::new(bytes);
        // A duplicate only sets a flag: a later syntax or depth fault still wins.
        while let Some(token) = scanner.next().map_err(DocumentFault::Scan)? {
            match token.kind {
                Kind::ObjectStart => starts[scanner.depth - 1] = spans.len(),
                Kind::Key if !duplicate => spans.push(KeySpan {
                    start: token.start as u32,
                    len: (token.end - token.start) as u32,
                }),
                Kind::ObjectEnd if !duplicate => {
                    let start = starts[scanner.depth]; // depth has already dropped
                    let keys = &mut spans[start..];
                    // In place: an unstable sort needs no second buffer.
                    keys.sort_unstable_by(|a, b| a.of(bytes).cmp_decoded(b.of(bytes)));
                    duplicate = keys
                        .windows(2)
                        .any(|w| w[0].of(bytes).cmp_decoded(w[1].of(bytes)).is_eq());
                    spans.truncate(start); // closed objects keep nothing
                }
                _ => {}
            }
        }
        if duplicate {
            return Err(DocumentFault::DuplicateKey);
        }
        let mut scanner = Scanner::new(bytes);
        let root = scanner
            .read_value()
            .ok_or(DocumentFault::Scan(ScanFault::Syntax))?;
        Ok(Document { root })
    }

    pub fn root(self) -> Value<'a> {
        self.root
    }
}

/// Whether the first token opens an object. If the whole buffer is legal JSON, that token
/// is the root.
pub fn root_is_object(bytes: &[u8]) -> bool {
    matches!(Scanner::new(bytes).next(), Ok(Some(t)) if t.kind == Kind::ObjectStart)
}

/// One value inside a checked document. Containers are spans too, and are walked on
/// demand.
#[derive(Debug, Clone, Copy)]
pub enum Value<'a> {
    Object(Object<'a>),
    Array(Array<'a>),
    String(RawStr<'a>),
    /// The exact number text. Nothing here ever becomes a float.
    Number(&'a [u8]),
    Bool,
    Null,
}

#[derive(Debug, Clone, Copy)]
pub struct Object<'a>(&'a [u8]);

#[derive(Debug, Clone, Copy)]
pub struct Array<'a>(&'a [u8]);

// The iterators below run only on bytes that already passed `Document::check`, so the
// scanner cannot fail. If it ever did, iteration would end early and the caller would see
// a missing member, which is rejected.
impl<'a> Scanner<'a> {
    fn read_value(&mut self) -> Option<Value<'a>> {
        let token = self.next().ok()??;
        let text = &self.bytes[token.start..token.end];
        Some(match token.kind {
            Kind::ObjectStart => Value::Object(Object(self.rest_of_container(token.start)?)),
            Kind::ArrayStart => Value::Array(Array(self.rest_of_container(token.start)?)),
            Kind::String => Value::String(RawStr(text)),
            Kind::Number => Value::Number(text),
            Kind::Bool => Value::Bool,
            Kind::Null => Value::Null,
            Kind::Key | Kind::ObjectEnd | Kind::ArrayEnd => return None,
        })
    }

    fn rest_of_container(&mut self, start: usize) -> Option<&'a [u8]> {
        let outside = self.depth - 1;
        while self.depth > outside {
            self.next().ok()??;
        }
        Some(&self.bytes[start..self.pos])
    }
}

impl<'a> Object<'a> {
    pub fn members(self) -> impl Iterator<Item = (RawStr<'a>, Value<'a>)> {
        let mut scanner = Scanner::new(self.0);
        let _ = scanner.next(); // the opening brace
        std::iter::from_fn(move || {
            let token = scanner.next().ok()??;
            if token.kind != Kind::Key {
                return None; // the closing brace
            }
            let key = RawStr(&scanner.bytes[token.start..token.end]);
            Some((key, scanner.read_value()?))
        })
    }
}

impl<'a> Array<'a> {
    pub fn elements(self) -> impl Iterator<Item = Value<'a>> {
        let mut scanner = Scanner::new(self.0);
        let _ = scanner.next(); // the opening bracket
        std::iter::from_fn(move || scanner.read_value()) // None at the closing bracket
    }
}
