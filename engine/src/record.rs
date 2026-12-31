//! Validates one record and gives the first applicable reason (Spec section 2).
//!
//! Each step turns a weaker type into a stronger one:
//!
//! ```text
//! bytes -> Document -> RawFields -> ShapedFields -> Content -> Observation
//!          2, 3        4            5               6          7, 8   (reason number)
//! ```
//!
//! The manifest's `business_content` uses the same steps, so the two cannot drift apart.

use crate::digest::{self, Hash32};
use crate::domain::{Count, DurationUs, Identifier, is_canonical_uint};
use crate::scan::{self, Document, DocumentFault, KeyScratch, RawStr, Value};
use crate::time::{self, Timestamp};

/// Why a record is INVALID, in precedence order.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RowReason {
    LineTooLarge,
    InvalidJson,
    DuplicateKey,
    SchemaVersion,
    FieldShape,
    DomainRange,
    IdentityMismatch,
    DatasetMismatch,
}

impl RowReason {
    pub const ALL: [RowReason; 8] = [
        RowReason::LineTooLarge,
        RowReason::InvalidJson,
        RowReason::DuplicateKey,
        RowReason::SchemaVersion,
        RowReason::FieldShape,
        RowReason::DomainRange,
        RowReason::IdentityMismatch,
        RowReason::DatasetMismatch,
    ];

    pub fn as_str(self) -> &'static str {
        match self {
            RowReason::LineTooLarge => "LINE_TOO_LARGE",
            RowReason::InvalidJson => "INVALID_JSON",
            RowReason::DuplicateKey => "DUPLICATE_KEY",
            RowReason::SchemaVersion => "SCHEMA_VERSION",
            RowReason::FieldShape => "FIELD_SHAPE",
            RowReason::DomainRange => "DOMAIN_RANGE",
            RowReason::IdentityMismatch => "IDENTITY_MISMATCH",
            RowReason::DatasetMismatch => "DATASET_MISMATCH",
        }
    }
}

/// The typed business values of one observation, without its ID.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Content {
    pub dataset_id: Identifier,
    pub node_id: Identifier,
    pub source_seq: Count,
    pub observed_at: Timestamp,
    pub interval_us: DurationUs,
    pub region: Identifier,
    pub network_domain: Identifier,
    pub bytes_delta: Count,
    pub packets_sent: Count,
    pub packets_lost: Count,
    /// `None` means no sample, which is different from a sample of zero.
    pub latency_us: Option<Count>,
}

impl Content {
    /// `observed_at - interval_us`. `None` if it falls before the event range.
    pub fn interval_start(&self) -> Option<Timestamp> {
        self.observed_at
            .checked_sub(self.interval_us.get())
            .filter(|t| t.in_event_range())
    }

    pub fn event_id(&self) -> Hash32 {
        digest::event_id(&self.dataset_id, &self.node_id, self.source_seq.get())
    }

    /// The rules that relate two fields of one record.
    pub fn is_consistent(&self) -> bool {
        self.packets_lost <= self.packets_sent && self.interval_start().is_some()
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Observation {
    pub event_id: Hash32,
    pub content: Content,
}

/// Validates one framed record. `content` is `None` if it was over the length cap.
pub fn validate(
    content: Option<&[u8]>,
    manifest_dataset: &Identifier,
    scratch: &mut KeyScratch,
) -> Result<Observation, RowReason> {
    let bytes = content.ok_or(RowReason::LineTooLarge)?;
    let document = Document::check(bytes, scratch).map_err(|fault| match fault {
        DocumentFault::Scan(_) => RowReason::InvalidJson,
        // A root that is not an object is reason 2, so it wins over a duplicate key.
        DocumentFault::DuplicateKey if !scan::root_is_object(bytes) => RowReason::InvalidJson,
        DocumentFault::DuplicateKey => RowReason::DuplicateKey,
    })?;
    let fields = RawFields::collect(document.root()).ok_or(RowReason::InvalidJson)?;
    if !fields.has_schema_version_1() {
        return Err(RowReason::SchemaVersion);
    }
    let shaped = fields.shaped().ok_or(RowReason::FieldShape)?;
    let content = shaped.typed().ok_or(RowReason::DomainRange)?;
    if !content.is_consistent() {
        return Err(RowReason::DomainRange);
    }
    let event_id = content.event_id();
    if shaped.event_id() != Some(event_id) {
        return Err(RowReason::IdentityMismatch);
    }
    if content.dataset_id != *manifest_dataset {
        return Err(RowReason::DatasetMismatch);
    }
    Ok(Observation { event_id, content })
}

/// The members of a record, sorted into slots but not interpreted.
#[derive(Default)]
pub(crate) struct RawFields<'a> {
    schema_version: Option<Value<'a>>,
    dataset_id: Option<Value<'a>>,
    node_id: Option<Value<'a>>,
    stream_id: Option<Value<'a>>,
    source_seq: Option<Value<'a>>,
    event_id: Option<Value<'a>>,
    observed_at: Option<Value<'a>>,
    interval_us: Option<Value<'a>>,
    region: Option<Value<'a>>,
    network_domain: Option<Value<'a>>,
    bytes_delta: Option<Value<'a>>,
    packets_sent: Option<Value<'a>>,
    packets_lost: Option<Value<'a>>,
    latency_us: Option<Value<'a>>,
    pub(crate) ingested_at: Option<Value<'a>>,
    has_unknown: bool,
}

impl<'a> RawFields<'a> {
    /// `None` if the value is not an object.
    pub(crate) fn collect(value: Value<'a>) -> Option<Self> {
        let Value::Object(object) = value else {
            return None;
        };
        let mut f = RawFields::default();
        // No legal name is longer than the buffer; anything longer is unknown.
        let mut buf = [0; 16];
        for (key, value) in object.members() {
            let slot = match key.decode_into(&mut buf) {
                Some(b"schema_version") => &mut f.schema_version,
                Some(b"dataset_id") => &mut f.dataset_id,
                Some(b"node_id") => &mut f.node_id,
                Some(b"stream_id") => &mut f.stream_id,
                Some(b"source_seq") => &mut f.source_seq,
                Some(b"event_id") => &mut f.event_id,
                Some(b"observed_at") => &mut f.observed_at,
                Some(b"interval_us") => &mut f.interval_us,
                Some(b"region") => &mut f.region,
                Some(b"network_domain") => &mut f.network_domain,
                Some(b"bytes_delta") => &mut f.bytes_delta,
                Some(b"packets_sent") => &mut f.packets_sent,
                Some(b"packets_lost") => &mut f.packets_lost,
                Some(b"latency_us") => &mut f.latency_us,
                Some(b"ingested_at") => &mut f.ingested_at,
                _ => {
                    f.has_unknown = true;
                    continue;
                }
            };
            *slot = Some(value);
        }
        Some(f)
    }

    /// Exactly the number token `1`; `"1"`, `1.0`, `1e0` and null are all wrong.
    pub(crate) fn has_schema_version_1(&self) -> bool {
        matches!(self.schema_version, Some(Value::Number(b"1")))
    }

    /// Checks presence and JSON types, and that every number is written canonically.
    /// `None` is the FIELD_SHAPE outcome.
    pub(crate) fn shaped(&self) -> Option<ShapedFields<'a>> {
        if self.has_unknown {
            return None;
        }
        Some(ShapedFields {
            dataset_id: string(self.dataset_id)?,
            node_id: string(self.node_id)?,
            stream_id: string(self.stream_id)?,
            source_seq: uint(self.source_seq)?,
            event_id: string(self.event_id)?,
            observed_at: string(self.observed_at)?,
            interval_us: uint(self.interval_us)?,
            region: string(self.region)?,
            network_domain: string(self.network_domain)?,
            bytes_delta: uint(self.bytes_delta)?,
            packets_sent: uint(self.packets_sent)?,
            packets_lost: uint(self.packets_lost)?,
            latency_us: match self.latency_us {
                Some(Value::Null) => None,
                other => Some(uint(other)?),
            },
            ingested_at: match self.ingested_at {
                None => None, // the only optional field; an explicit null is not allowed
                present => Some(string(present)?),
            },
        })
    }
}

fn string(value: Option<Value<'_>>) -> Option<RawStr<'_>> {
    match value {
        Some(Value::String(s)) => Some(s),
        _ => None,
    }
}

fn uint(value: Option<Value<'_>>) -> Option<&[u8]> {
    match value {
        Some(Value::Number(text)) if is_canonical_uint(text) => Some(text),
        _ => None,
    }
}

/// Every field has the right JSON type, but its value is not checked yet.
pub(crate) struct ShapedFields<'a> {
    dataset_id: RawStr<'a>,
    node_id: RawStr<'a>,
    stream_id: RawStr<'a>,
    source_seq: &'a [u8],
    event_id: RawStr<'a>,
    observed_at: RawStr<'a>,
    interval_us: &'a [u8],
    region: RawStr<'a>,
    network_domain: RawStr<'a>,
    bytes_delta: &'a [u8],
    packets_sent: &'a [u8],
    packets_lost: &'a [u8],
    latency_us: Option<&'a [u8]>,
    ingested_at: Option<RawStr<'a>>,
}

impl ShapedFields<'_> {
    /// Checks each value on its own. `None` is a DOMAIN_RANGE outcome.
    pub(crate) fn typed(&self) -> Option<Content> {
        if !self.stream_id.is("interval-v1") {
            return None;
        }
        if let Some(text) = self.ingested_at {
            event_time(text)?; // provenance: must be legal, but is not kept
        }
        Some(Content {
            dataset_id: identifier(self.dataset_id)?,
            node_id: identifier(self.node_id)?,
            source_seq: Count::from_canonical(self.source_seq)?,
            observed_at: event_time(self.observed_at)?,
            interval_us: DurationUs::new(Count::from_canonical(self.interval_us)?)?,
            region: identifier(self.region)?,
            network_domain: identifier(self.network_domain)?,
            bytes_delta: Count::from_canonical(self.bytes_delta)?,
            packets_sent: Count::from_canonical(self.packets_sent)?,
            packets_lost: Count::from_canonical(self.packets_lost)?,
            latency_us: match self.latency_us {
                None => None,
                Some(text) => Some(Count::from_canonical(text)?),
            },
        })
    }

    pub(crate) fn event_id(&self) -> Option<Hash32> {
        hash(self.event_id)
    }
}

// Decoders for single values. Each buffer is as long as the longest legal text.

pub(crate) fn identifier(text: RawStr<'_>) -> Option<Identifier> {
    Identifier::new(text.decode_into(&mut [0; Identifier::MAX_LEN])?)
}

pub(crate) fn hash(text: RawStr<'_>) -> Option<Hash32> {
    Hash32::from_hex(text.decode_into(&mut [0; Hash32::HEX_LEN])?)
}

pub(crate) fn event_time(text: RawStr<'_>) -> Option<Timestamp> {
    Timestamp::parse_event(text.decode_into(&mut [0; time::TEXT_LEN])?)
}
