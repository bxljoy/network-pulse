//! Validates the manifest in the fixed phase order of Errata E01 (plan 7.3).
//!
//! The first failing phase decides the reason, so [`parse`] reads as the list of phases:
//!
//! | Phase | Check | Failure |
//! |---|---|---|
//! | 1 | syntax, UTF-8, depth, in byte order | invalid, or limit at depth 33 |
//! | 2 | duplicate decoded keys | invalid |
//! | 3 | object root, then both list lengths | invalid, then limit |
//! | 4a | shape and every single value | invalid |
//! | 4b | window order and alignment | invalid |
//! | 4c | window count | limit |
//! | 4d | everything that relates two values | invalid |

use std::io::{self, Read};

use crate::digest::{self, Hash32};
use crate::domain::{Count, DurationUs, Identifier};
use crate::limits::{MAX_ATTEMPTS, MAX_MANIFEST_BYTES, MAX_MANIFEST_ENTRIES, MAX_WINDOWS};
use crate::record::{self, Observation, RawFields, RowReason};
use crate::scan::{Array, Document, DocumentFault, KeyScratch, Object, RawStr, ScanFault, Value};
use crate::time::{self, Timestamp};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ManifestFault {
    Invalid,
    Limit,
}

#[derive(Debug)]
pub enum ReadFault {
    /// More than 128 MiB.
    Limit,
    Io(io::Error),
}

#[derive(Debug)]
pub struct Manifest {
    pub dataset_id: Identifier,
    /// Present for the normal profile, absent for curated.
    pub generator: Option<Generator>,
    pub input_sha256: Hash32,
    pub windows: Windows,
    /// Sorted by event ID, with no repeats.
    pub logical: Vec<LogicalEntry>,
    /// Entry `i` is the plan for delivery index `i`.
    pub attempts: Vec<PlannedAttempt>,
}

#[derive(Debug, Clone, Copy)]
pub struct Generator {
    pub seed: Count,
    pub base_time: Timestamp,
    pub node_count: Count,
    pub observations_per_node: Count,
    pub interval_us: DurationUs,
    pub region: Identifier,
    pub network_domain: Identifier,
}

/// Aligned half-open windows covering `[start, end)`.
#[derive(Debug, Clone, Copy)]
pub struct Windows {
    pub width: DurationUs,
    pub start: Timestamp,
    pub end: Timestamp,
}

impl Windows {
    pub fn contains(&self, t: Timestamp) -> bool {
        self.start <= t && t < self.end
    }
}

#[derive(Debug, Clone, Copy)]
pub struct LogicalEntry {
    pub event_id: Hash32,
    pub payload_hash: Hash32,
    pub observation: Observation,
}

#[derive(Debug, Clone, Copy)]
pub struct PlannedAttempt {
    pub delivery_index: usize,
    pub raw_line_sha256: Hash32,
    pub plan: Plan,
}

/// The planned outcome. The ID sits inside the variants that need one and the reason
/// inside the one that needs it, so an impossible combination cannot be written down.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Plan {
    Valid(Hash32),
    Duplicate(Hash32),
    Conflict(Hash32),
    Invalid(RowReason),
}

/// Reads the whole file, or stops at the first byte past the cap.
pub fn read(reader: impl Read, size_hint: Option<u64>) -> Result<Vec<u8>, ReadFault> {
    let most = MAX_MANIFEST_BYTES + 1;
    // Reserve once. The spare byte lets the reader see end of file without growing.
    let reserve = size_hint.unwrap_or(0).saturating_add(1).min(most);
    let mut bytes = Vec::with_capacity(reserve as usize);
    // After `most` bytes, `take` reports end of file without calling the reader again.
    reader
        .take(most)
        .read_to_end(&mut bytes)
        .map_err(ReadFault::Io)?;
    if bytes.len() as u64 > MAX_MANIFEST_BYTES {
        return Err(ReadFault::Limit);
    }
    Ok(bytes)
}

pub fn parse(bytes: &[u8]) -> Result<Manifest, ManifestFault> {
    // Phases 1 and 2. The key workspace is freed at the end of this statement, before the
    // typed lists are built.
    let document = Document::check(bytes, &mut KeyScratch::default()).map_err(|f| match f {
        DocumentFault::Scan(ScanFault::Depth) => ManifestFault::Limit,
        DocumentFault::Scan(ScanFault::Syntax) | DocumentFault::DuplicateKey => {
            ManifestFault::Invalid
        }
    })?;
    // Phase 3.
    let Value::Object(root) = document.root() else {
        return Err(ManifestFault::Invalid);
    };
    if has_oversized_list(root) {
        return Err(ManifestFault::Limit);
    }
    // Phase 4a.
    let shaped = Shaped::read(root).ok_or(ManifestFault::Invalid)?;
    // Phases 4b and 4c.
    if !shaped.windows.are_ordered_and_aligned() {
        return Err(ManifestFault::Invalid);
    }
    if shaped.windows.count() > MAX_WINDOWS {
        return Err(ManifestFault::Limit);
    }
    // Phase 4d.
    shaped.into_consistent().ok_or(ManifestFault::Invalid)
}

/// Looks only at the two lists. Missing, wrongly typed and unknown members are left for
/// phase 4a, so a length over the cap wins over all of them.
fn has_oversized_list(root: Object<'_>) -> bool {
    root.members().any(|(key, value)| match value {
        Value::Array(list) if key.is("expected_logical") || key.is("expected_attempts") => {
            list.elements().nth(MAX_MANIFEST_ENTRIES).is_some()
        }
        _ => false,
    })
}

impl Windows {
    fn are_ordered_and_aligned(&self) -> bool {
        let aligned = |t: Timestamp| t.micros() % self.width.get() == 0;
        self.start < self.end && aligned(self.start) && aligned(self.end)
    }

    /// Exact once the range is ordered and aligned. Both ends are bounded timestamps, so
    /// the subtraction cannot overflow.
    pub fn count(&self) -> i64 {
        (self.end.micros() - self.start.micros()) / self.width.get()
    }
}

/// A manifest after phase 4a: every value is legal on its own, but nothing that relates
/// two values has been checked.
struct Shaped {
    dataset_id: Identifier,
    generator: Option<Generator>,
    input_sha256: Hash32,
    windows: Windows,
    logical: Vec<LogicalEntry>,
    attempts: Vec<ShapedAttempt>,
}

struct ShapedAttempt {
    delivery_index: usize,
    raw_line_sha256: Hash32,
    disposition: Disposition,
    reason: Option<RowReason>,
    event_id: Option<Hash32>,
}

#[derive(Clone, Copy)]
enum Disposition {
    Valid,
    Duplicate,
    Conflict,
    Invalid,
}

/// Reads an object that must have exactly the named members, in any order.
fn exact_members<'a, const N: usize>(
    object: Object<'a>,
    names: [&str; N],
) -> Option<[Value<'a>; N]> {
    let mut slots = [None; N];
    for (key, value) in object.members() {
        let i = names.iter().position(|name| key.is(name))?; // unknown member
        slots[i] = Some(value);
    }
    if slots.iter().any(Option::is_none) {
        return None; // missing member
    }
    Some(slots.map(|slot| slot.unwrap_or(Value::Null)))
}

impl Shaped {
    fn read(root: Object<'_>) -> Option<Self> {
        let [
            manifest_version,
            dataset_id,
            generator_version,
            seed,
            base_time,
            generator_config,
            profile,
            input_sha256,
            window_us,
            window_start,
            window_end,
            expected_logical,
            expected_attempts,
        ] = exact_members(
            root,
            [
                "manifest_version",
                "dataset_id",
                "generator_version",
                "seed",
                "base_time",
                "generator_config",
                "profile",
                "input_sha256",
                "window_us",
                "window_start",
                "window_end",
                "expected_logical",
                "expected_attempts",
            ],
        )?;
        if !matches!(manifest_version, Value::Number(b"1")) {
            return None;
        }
        let profile = string(profile)?;
        let generator = if profile.is("normal") {
            if !string(generator_version)?.is("np-gen-v1") {
                return None;
            }
            Some(Generator::read(seed, base_time, generator_config)?)
        } else if profile.is("curated") {
            let all = [generator_version, seed, base_time, generator_config];
            if !all.iter().all(|v| matches!(v, Value::Null)) {
                return None;
            }
            None
        } else {
            return None;
        };
        Some(Shaped {
            dataset_id: record::identifier(string(dataset_id)?)?,
            generator,
            input_sha256: record::hash(string(input_sha256)?)?,
            windows: Windows {
                width: DurationUs::new(decimal(window_us)?)?,
                start: boundary(window_start)?,
                end: boundary(window_end)?,
            },
            logical: read_list(array(expected_logical)?, LogicalEntry::read)?,
            attempts: read_list(array(expected_attempts)?, ShapedAttempt::read)?,
        })
    }
}

/// Phase 3 has already limited the length. Counting first avoids doubling the vector.
fn read_list<'a, T>(list: Array<'a>, read: impl Fn(Value<'a>) -> Option<T>) -> Option<Vec<T>> {
    let mut out = Vec::with_capacity(list.elements().count());
    for item in list.elements() {
        out.push(read(item)?);
    }
    Some(out)
}

impl Generator {
    fn read(seed: Value<'_>, base_time: Value<'_>, config: Value<'_>) -> Option<Self> {
        let Value::Object(config) = config else {
            return None;
        };
        let [
            node_count,
            observations_per_node,
            interval_us,
            region,
            network_domain,
            mode,
        ] = exact_members(
            config,
            [
                "node_count",
                "observations_per_node",
                "interval_us",
                "region",
                "network_domain",
                "mode",
            ],
        )?;
        if !string(mode)?.is("fixed") {
            return None;
        }
        let grid_side = |v| decimal(v).filter(|n| (1..=MAX_ATTEMPTS as i64).contains(&n.get()));
        Some(Generator {
            seed: decimal(seed)?,
            base_time: record::event_time(string(base_time)?)?,
            node_count: grid_side(node_count)?,
            observations_per_node: grid_side(observations_per_node)?,
            interval_us: DurationUs::new(decimal(interval_us)?)?,
            region: record::identifier(string(region)?)?,
            network_domain: record::identifier(string(network_domain)?)?,
        })
    }
}

impl LogicalEntry {
    fn read(value: Value<'_>) -> Option<Self> {
        let Value::Object(object) = value else {
            return None;
        };
        let [event_id, payload_hash, content] =
            exact_members(object, ["event_id", "payload_hash", "business_content"])?;
        let fields = RawFields::collect(content)?;
        if !fields.has_schema_version_1() || fields.ingested_at.is_some() {
            return None;
        }
        let shaped = fields.shaped()?;
        Some(LogicalEntry {
            event_id: record::hash(string(event_id)?)?,
            payload_hash: record::hash(string(payload_hash)?)?,
            observation: Observation {
                event_id: shaped.event_id()?,
                content: shaped.typed()?,
            },
        })
    }
}

impl ShapedAttempt {
    fn read(value: Value<'_>) -> Option<Self> {
        let Value::Object(object) = value else {
            return None;
        };
        let [
            delivery_index,
            raw_line_sha256,
            disposition,
            reason,
            event_id,
        ] = exact_members(
            object,
            [
                "delivery_index",
                "raw_line_sha256",
                "expected_disposition",
                "expected_reason",
                "event_id",
            ],
        )?;
        let index = usize::try_from(decimal(delivery_index)?.get()).ok()?;
        if index >= MAX_ATTEMPTS {
            return None;
        }
        let disposition = string(disposition)?;
        Some(ShapedAttempt {
            delivery_index: index,
            raw_line_sha256: record::hash(string(raw_line_sha256)?)?,
            disposition: [
                ("VALID", Disposition::Valid),
                ("DUPLICATE", Disposition::Duplicate),
                ("CONFLICT", Disposition::Conflict),
                ("INVALID", Disposition::Invalid),
            ]
            .into_iter()
            .find_map(|(name, d)| disposition.is(name).then_some(d))?,
            reason: nullable(reason, |text| {
                RowReason::ALL.into_iter().find(|r| text.is(r.as_str()))
            })?,
            event_id: nullable(event_id, record::hash)?,
        })
    }

    /// Phase 4d: the reason and ID must fit the disposition.
    fn plan(&self) -> Option<Plan> {
        match (self.disposition, self.reason, self.event_id) {
            (Disposition::Valid, None, Some(id)) => Some(Plan::Valid(id)),
            (Disposition::Duplicate, None, Some(id)) => Some(Plan::Duplicate(id)),
            (Disposition::Conflict, None, Some(id)) => Some(Plan::Conflict(id)),
            (Disposition::Invalid, Some(reason), None) => Some(Plan::Invalid(reason)),
            _ => None,
        }
    }
}

fn string(value: Value<'_>) -> Option<RawStr<'_>> {
    if let Value::String(s) = value {
        Some(s)
    } else {
        None
    }
}

fn array(value: Value<'_>) -> Option<Array<'_>> {
    if let Value::Array(a) = value {
        Some(a)
    } else {
        None
    }
}

/// A canonical decimal *string*: the manifest never uses JSON numbers for these.
fn decimal(value: Value<'_>) -> Option<Count> {
    Count::from_canonical(string(value)?.decode_into(&mut [0; 19])?)
}

fn boundary(value: Value<'_>) -> Option<Timestamp> {
    Timestamp::parse_boundary(string(value)?.decode_into(&mut [0; time::TEXT_LEN])?)
}

/// The outer `Option` is failure; the inner one is a legal null.
fn nullable<'a, T>(value: Value<'a>, read: impl Fn(RawStr<'a>) -> Option<T>) -> Option<Option<T>> {
    match value {
        Value::Null => Some(None),
        other => read(string(other)?).map(Some),
    }
}

impl Shaped {
    /// Phase 4d. `None` means some values contradict each other.
    fn into_consistent(mut self) -> Option<Manifest> {
        if !self.logical.iter().all(|entry| self.is_sound(entry)) {
            return None;
        }
        self.logical.sort_unstable_by_key(|entry| entry.event_id);
        if self
            .logical
            .windows(2)
            .any(|w| w[0].event_id == w[1].event_id)
        {
            return None;
        }

        // Once sorted, the indexes cover 0..n without gaps or repeats exactly when entry
        // i has index i.
        self.attempts.sort_unstable_by_key(|a| a.delivery_index);
        let mut attempts = Vec::with_capacity(self.attempts.len());
        for (i, a) in self.attempts.iter().enumerate() {
            if a.delivery_index != i {
                return None;
            }
            attempts.push(PlannedAttempt {
                delivery_index: i,
                raw_line_sha256: a.raw_line_sha256,
                plan: a.plan()?,
            });
        }
        if !plan_is_consistent(&self.logical, &attempts) {
            return None;
        }
        if let Some(generator) = &self.generator
            && !generator.matches_grid(&self.logical, &attempts)
        {
            return None;
        }
        Some(Manifest {
            dataset_id: self.dataset_id,
            generator: self.generator,
            input_sha256: self.input_sha256,
            windows: self.windows,
            logical: self.logical,
            attempts,
        })
    }

    fn is_sound(&self, entry: &LogicalEntry) -> bool {
        let Observation { event_id, content } = &entry.observation;
        content.dataset_id == self.dataset_id
            && content.is_consistent()
            && content
                .interval_start()
                .is_some_and(|t| self.windows.contains(t))
            && entry.event_id == *event_id
            && content.event_id() == *event_id
            && digest::payload_hash(event_id, content) == entry.payload_hash
    }
}

/// The planning rules of Spec section 4. `logical` is sorted by ID.
fn plan_is_consistent(logical: &[LogicalEntry], attempts: &[PlannedAttempt]) -> bool {
    let find = |id: &Hash32| {
        logical
            .binary_search_by_key(id, |entry| entry.event_id)
            .ok()
    };
    let mut has_valid = vec![false; logical.len()];
    let mut conflicts = Vec::new();
    // In delivery order, so "a DUPLICATE comes after its VALID" is simply "seen already".
    for attempt in attempts {
        match attempt.plan {
            Plan::Valid(id) => match find(&id) {
                Some(i) if !has_valid[i] => has_valid[i] = true,
                _ => return false, // no logical entry, or a second VALID
            },
            Plan::Duplicate(id) => match find(&id) {
                Some(i) if has_valid[i] => {}
                _ => return false,
            },
            // VALID and DUPLICATE need a logical entry and CONFLICT must not have one, so
            // no ID can mix them.
            Plan::Conflict(id) if find(&id).is_some() => return false,
            Plan::Conflict(id) => conflicts.push(id),
            Plan::Invalid(_) => {}
        }
    }
    conflicts.sort_unstable();
    has_valid.into_iter().all(|seen| seen)
        && conflicts
            .chunk_by(|a, b| a == b)
            .all(|same_id| same_id.len() >= 2)
}

impl Generator {
    /// The normal profile is a complete grid of nodes and sequence numbers.
    ///
    /// IDs are unique and recomputed from (node, seq). So if every entry lies on the grid
    /// and their number equals its size, every grid point is present exactly once.
    fn matches_grid(&self, logical: &[LogicalEntry], attempts: &[PlannedAttempt]) -> bool {
        // Each side is at most 100,000, so the product cannot overflow.
        let size = self.node_count.get() * self.observations_per_node.get();
        size <= MAX_ATTEMPTS as i64
            && logical.len() as i64 == size
            && attempts.len() as i64 == size
            && attempts.iter().all(|a| matches!(a.plan, Plan::Valid(_)))
            && logical.iter().all(|entry| self.is_on_grid(entry))
    }

    fn is_on_grid(&self, entry: &LogicalEntry) -> bool {
        let c = &entry.observation.content;
        let node = c.node_id.as_str();
        let index = node
            .strip_prefix("node-")
            .and_then(|digits| digits.parse::<i64>().ok());
        let seq = c.source_seq.get();
        // Comparing with the canonical text also rejects forms such as node-00001.
        index.is_some_and(|i| {
            (1..=self.node_count.get()).contains(&i) && node == format!("node-{i:04}")
        }) && seq < self.observations_per_node.get()
            && c.interval_us == self.interval_us
            && c.region == self.region
            && c.network_domain == self.network_domain
            // seq is below 100,000 here, so the product is at most 8.64e15.
            && self.base_time.checked_add((seq + 1) * self.interval_us.get()) == Some(c.observed_at)
    }
}
