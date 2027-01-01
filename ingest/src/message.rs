//! Turns one Kafka message into exactly one row: an observation or a reject.
//!
//! This is a pure function of the message. The same message always gives the same row, which
//! is what makes a redelivery harmless.

use clickhouse::Row;
use np_engine::digest::{self, Hash32};
use np_engine::domain::{Identifier, is_canonical_uint};
use np_engine::limits::MAX_LINE_BYTES;
use np_engine::record::{self, Observation, RowReason};
use np_engine::scan::KeyScratch;
use serde::Serialize;

/// Exists only in M2, so it is not one of the engine's reasons.
pub const TRANSPORT_INVALID: &str = "TRANSPORT_INVALID";
const MAX_INDEX: u32 = 99_999;

/// What the consumer knows about a message. It borrows everything from Kafka's own buffer.
pub struct Incoming<'a> {
    pub topic: &'a str,
    pub partition: i32,
    pub offset: i64,
    pub broker_time_ms: i64,
    /// `None` is a null value; `Some(&[])` is a blank line. They are different messages.
    pub value: Option<&'a [u8]>,
    pub headers: Vec<(&'a str, Option<&'a [u8]>)>,
}

/// Field names and order follow `infra/clickhouse/schema.sql`. The client compares the types
/// with the real table before the first insert. Times are integers: microseconds for
/// `DateTime64(6)` and milliseconds for `DateTime64(3)`.
#[derive(Debug, Clone, PartialEq, Row, Serialize)]
pub struct ObservationRow {
    pub dataset_id: String,
    pub event_id: String,
    pub payload_hash: String,
    pub node_id: String,
    pub source_seq: i64,
    pub observed_at: i64,
    pub interval_us: i64,
    pub interval_start: i64,
    pub region: String,
    pub network_domain: String,
    pub bytes_delta: i64,
    pub packets_sent: i64,
    pub packets_lost: i64,
    pub latency_us: Option<i64>,
    pub run_id: String,
    pub delivery_index: u32,
    pub raw_line_sha256: String,
    pub kafka_topic: String,
    pub kafka_partition: i32,
    pub kafka_offset: i64,
    pub broker_time: i64,
}

#[derive(Debug, Clone, PartialEq, Row, Serialize)]
pub struct RejectRow {
    pub kafka_topic: String,
    pub kafka_partition: i32,
    pub kafka_offset: i64,
    pub reason: String,
    pub dataset_id: String,
    pub run_id: String,
    pub delivery_index: Option<u32>,
    pub raw_line_sha256: Option<String>,
    pub raw_size: Option<u32>,
    pub broker_time: i64,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Classified {
    Observation(ObservationRow),
    Reject(RejectRow),
}

impl Classified {
    /// Partition and offset.
    pub fn position(&self) -> (i32, i64) {
        match self {
            Classified::Observation(r) => (r.kafka_partition, r.kafka_offset),
            Classified::Reject(r) => (r.kafka_partition, r.kafka_offset),
        }
    }

    /// Milliseconds since 1970, from the broker's clock.
    pub fn broker_time(&self) -> i64 {
        match self {
            Classified::Observation(r) => r.broker_time,
            Classified::Reject(r) => r.broker_time,
        }
    }
}

/// Applies the checks in the order of section 5.2.
pub fn classify(message: &Incoming<'_>, scratch: &mut KeyScratch) -> Classified {
    let dataset = header(message, "np-dataset-id").and_then(Identifier::new);
    let run = header(message, "np-run-id").and_then(Identifier::new);
    let index = header(message, "np-delivery-index").and_then(delivery_index);

    // `let ... else` leaves the function early unless all four are present.
    let (Some(value), Some(dataset_id), Some(run_id), Some(delivery_index)) =
        (message.value, dataset, run, index)
    else {
        return reject(message, TRANSPORT_INVALID, dataset, run, index);
    };
    // The engine takes `None` for a line over the cap, because M1's reader never keeps one.
    let content = (value.len() <= MAX_LINE_BYTES).then_some(value);
    let checked = record::validate(content, &dataset_id, scratch)
        .and_then(|o| interval_start(&o).map(|start| (o, start)));
    match checked {
        Err(reason) => reject(message, reason.as_str(), dataset, run, index),
        Ok((Observation { event_id, content }, interval_start)) => {
            Classified::Observation(ObservationRow {
                dataset_id: content.dataset_id.as_str().to_owned(),
                event_id: event_id.to_string(),
                payload_hash: digest::payload_hash(&event_id, &content).to_string(),
                node_id: content.node_id.as_str().to_owned(),
                source_seq: content.source_seq.get(),
                observed_at: content.observed_at.micros(),
                interval_us: content.interval_us.get(),
                interval_start,
                region: content.region.as_str().to_owned(),
                network_domain: content.network_domain.as_str().to_owned(),
                bytes_delta: content.bytes_delta.get(),
                packets_sent: content.packets_sent.get(),
                packets_lost: content.packets_lost.get(),
                latency_us: content.latency_us.map(|l| l.get()),
                run_id: run_id.as_str().to_owned(),
                delivery_index,
                raw_line_sha256: Hash32::of(value).to_string(),
                kafka_topic: message.topic.to_owned(),
                kafka_partition: message.partition,
                kafka_offset: message.offset,
                broker_time: message.broker_time_ms,
            })
        }
    }
}

/// The engine has already refused a record whose interval starts too early, so the error is
/// unreachable. It is written out instead of `unwrap`, which would stop the consumer.
fn interval_start(observation: &Observation) -> Result<i64, RowReason> {
    let start = observation.content.interval_start();
    start.map(|t| t.micros()).ok_or(RowReason::DomainRange)
}

fn reject(
    message: &Incoming<'_>,
    reason: &str,
    dataset: Option<Identifier>,
    run: Option<Identifier>,
    delivery_index: Option<u32>,
) -> Classified {
    // Only legal header text is stored. An illegal one could be very long.
    let text = |id: Option<Identifier>| id.map(|id| id.as_str().to_owned()).unwrap_or_default();
    Classified::Reject(RejectRow {
        kafka_topic: message.topic.to_owned(),
        kafka_partition: message.partition,
        kafka_offset: message.offset,
        reason: reason.to_owned(),
        dataset_id: text(dataset),
        run_id: text(run),
        delivery_index,
        raw_line_sha256: message.value.map(|v| Hash32::of(v).to_string()),
        // Kafka's own message limit is far below 4 GiB, so this never saturates.
        raw_size: message
            .value
            .map(|v| u32::try_from(v.len()).unwrap_or(u32::MAX)),
        broker_time: message.broker_time_ms,
    })
}

/// The value of a header that appears exactly once. Kafka allows repeated headers; taking the
/// first or the last one would be a silent guess.
fn header<'a>(message: &Incoming<'a>, name: &str) -> Option<&'a [u8]> {
    let mut found = message.headers.iter().filter(|(key, _)| *key == name);
    let (_, value) = found.next()?;
    if found.next().is_some() {
        return None;
    }
    *value
}

fn delivery_index(text: &[u8]) -> Option<u32> {
    if !is_canonical_uint(text) {
        return None;
    }
    let number: u32 = std::str::from_utf8(text).ok()?.parse().ok()?;
    (number <= MAX_INDEX).then_some(number)
}

#[cfg(test)]
mod tests {
    use super::*;

    const VALID: &[u8] = include_bytes!("../../tests/fixtures/curated/v04-lf/input.jsonl");

    fn headers() -> Vec<(&'static str, Option<&'static [u8]>)> {
        vec![
            ("np-dataset-id", Some(b"ds")),
            ("np-run-id", Some(b"r1")),
            ("np-delivery-index", Some(b"0")),
        ]
    }

    fn incoming<'a>(
        value: Option<&'a [u8]>,
        headers: Vec<(&'a str, Option<&'a [u8]>)>,
    ) -> Incoming<'a> {
        Incoming {
            topic: "t",
            partition: 1,
            offset: 5,
            broker_time_ms: 9,
            value,
            headers,
        }
    }

    fn rejected(value: Option<&[u8]>, headers: Vec<(&str, Option<&[u8]>)>) -> RejectRow {
        match classify(&incoming(value, headers), &mut KeyScratch::default()) {
            Classified::Reject(row) => row,
            Classified::Observation(row) => panic!("accepted: {row:?}"),
        }
    }

    #[test]
    fn a_valid_line_becomes_an_observation() {
        let line = VALID.split(|&b| b == b'\n').next().unwrap();
        let json: serde_json::Value = serde_json::from_slice(line).unwrap();
        let dataset = json["dataset_id"].as_str().unwrap();
        let mut h = headers();
        h[0].1 = Some(dataset.as_bytes());
        h.push(("other", Some(b"ignored")));
        match classify(&incoming(Some(line), h), &mut KeyScratch::default()) {
            Classified::Observation(row) => {
                assert_eq!(row.event_id, json["event_id"].as_str().unwrap());
                assert_eq!(row.interval_start, row.observed_at - row.interval_us);
                assert_eq!(
                    (row.kafka_partition, row.kafka_offset, row.broker_time),
                    (1, 5, 9)
                );
            }
            Classified::Reject(row) => panic!("{row:?}"),
        }
        // The same line under another dataset's header is that dataset's reject.
        assert_eq!(rejected(Some(line), headers()).reason, "DATASET_MISMATCH");
    }

    #[test]
    fn null_empty_and_oversized_values_are_different() {
        let null = rejected(None, headers());
        assert_eq!(null.reason, TRANSPORT_INVALID);
        assert_eq!((null.raw_size, null.raw_line_sha256), (None, None));
        assert_eq!(
            (null.dataset_id.as_str(), null.delivery_index),
            ("ds", Some(0))
        );

        let empty = rejected(Some(b""), headers());
        assert_eq!(
            (empty.reason.as_str(), empty.raw_size),
            ("INVALID_JSON", Some(0))
        );

        let longest = vec![b'x'; 65_536];
        assert_eq!(rejected(Some(&longest), headers()).reason, "INVALID_JSON");
        let too_long = vec![b'x'; 65_537];
        let row = rejected(Some(&too_long), headers());
        assert_eq!(
            (row.reason.as_str(), row.raw_size),
            ("LINE_TOO_LARGE", Some(65_537))
        );
    }

    #[test]
    fn each_required_header_must_be_legal_and_appear_once() {
        let long = vec![b'a'; 1_000_000];
        for at in 0..3 {
            let mut variants = vec![headers(); 4];
            variants[0].remove(at);
            let copy = variants[1][at];
            variants[1].push(copy);
            variants[2][at].1 = None;
            variants[3][at].1 = Some(&long);
            for h in variants {
                // The header check comes first, even for a value that is too long.
                let row = rejected(Some(&long), h);
                assert_eq!(row.reason, TRANSPORT_INVALID);
                // The bad header is stored as unknown, the other two as they are.
                let known = [
                    row.dataset_id == "ds",
                    row.run_id == "r1",
                    row.delivery_index == Some(0),
                ];
                for (i, known) in known.into_iter().enumerate() {
                    assert_eq!(known, i != at);
                }
            }
        }
    }

    #[test]
    fn delivery_index_is_canonical_and_bounded() {
        assert_eq!(delivery_index(b"0"), Some(0));
        assert_eq!(delivery_index(b"99999"), Some(99_999));
        for bad in [
            &b""[..],
            b"01",
            b"+1",
            b"-1",
            b"1.0",
            b"100000",
            b"99999999999999999999",
            b"\xff",
        ] {
            assert_eq!(delivery_index(bad), None, "{bad:?}");
        }
    }
}
