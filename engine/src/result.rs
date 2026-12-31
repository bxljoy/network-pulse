//! The normative output (Spec section 6).
//!
//! The private structs spell out the exact JSON keys. They borrow from the evaluation and
//! are written as a stream, so a large result never exists as one string in memory.

use std::fmt::Display;
use std::io::{self, Write};

use serde::{Serialize, Serializer};

use crate::aggregate::{Bucket, Ratio};
use crate::digest::Hash32;
use crate::error::RunError;
use crate::evaluation::{Evaluation, Verdict};
use crate::manifest::Plan;
use crate::reconcile::{Attempt, Conflict, Reconciliation};

/// Writes one JSON object and a line feed. Every write error is returned, including the
/// flush, so the caller can never mistake partial output for a result.
pub fn write(out: &mut impl Write, run: Result<&Evaluation, &RunError>) -> io::Result<()> {
    let output = match run {
        Ok(evaluation) => Output::of_evaluation(evaluation),
        Err(error) => Output::of_error(error),
    };
    serde_json::to_writer(&mut *out, &output)?;
    out.write_all(b"\n")?;
    out.flush()
}

/// Any displayable value as a JSON string. Metrics are decimal strings, because many
/// JSON readers turn large numbers into floats.
struct Text<T>(T);

impl<T: Display> Serialize for Text<T> {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_str(&self.0)
    }
}

/// An array whose items are built one at a time while writing.
struct List<F>(F);

impl<F, I> Serialize for List<F>
where
    F: Fn() -> I,
    I: Iterator<Item: Serialize>,
{
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_seq((self.0)())
    }
}

fn hashes(list: &[Hash32]) -> impl Serialize {
    List(move || list.iter().map(Text))
}

#[derive(Serialize)]
struct Output<'a> {
    result_version: u8,
    dataset_id: Option<&'a str>,
    status: &'static str,
    certified: bool,
    snapshot: SnapshotHashes,
    run_error_reason: Option<&'static str>,
    #[serde(serialize_with = "reconciliation")]
    reconciliation: Option<&'a Evaluation>,
    #[serde(serialize_with = "aggregates")]
    aggregates: Option<&'a [Bucket]>,
}

#[derive(Serialize)]
struct SnapshotHashes {
    manifest_sha256: Option<Text<Hash32>>,
    input_sha256: Option<Text<Hash32>>,
}

impl<'a> Output<'a> {
    fn of_evaluation(evaluation: &'a Evaluation) -> Self {
        let (status, aggregates) = match &evaluation.verdict {
            Verdict::Complete(buckets) => ("complete", Some(buckets.as_slice())),
            Verdict::Incomplete => ("incomplete", None),
            Verdict::Conflicted => ("conflicted", None),
        };
        let snapshot = &evaluation.snapshot;
        Output {
            result_version: 1,
            dataset_id: Some(snapshot.manifest.dataset_id.as_str()),
            status,
            certified: matches!(evaluation.verdict, Verdict::Complete(_)),
            snapshot: SnapshotHashes {
                manifest_sha256: Some(Text(snapshot.manifest_sha256)),
                input_sha256: Some(Text(snapshot.input_sha256)),
            },
            run_error_reason: None,
            reconciliation: Some(evaluation),
            aggregates,
        }
    }

    fn of_error(error: &'a RunError) -> Self {
        Output {
            result_version: 1,
            dataset_id: error.dataset_id.as_ref().map(|id| id.as_str()),
            status: "run_error",
            certified: false,
            snapshot: SnapshotHashes {
                manifest_sha256: error.manifest_sha256.map(Text),
                input_sha256: error.input_sha256.map(Text),
            },
            run_error_reason: Some(error.reason.as_str()),
            reconciliation: None,
            aggregates: None,
        }
    }
}

fn reconciliation<S: Serializer>(value: &Option<&Evaluation>, s: S) -> Result<S::Ok, S::Error> {
    #[derive(Serialize)]
    struct Object<A, H, C> {
        input_sha256_matched: bool,
        attempt_counts: AttemptCounts,
        attempts: A,
        missing_logical_ids: H,
        unexpected_logical_ids: H,
        logical_content_mismatches: H,
        out_of_range_logical_ids: H,
        conflicts: C,
    }
    let Some(evaluation) = value else {
        return s.serialize_none();
    };
    let r = &evaluation.reconciliation;
    let planned = &evaluation.snapshot.manifest.attempts;
    Object {
        input_sha256_matched: r.input_sha256_matched,
        attempt_counts: AttemptCounts::of(r),
        // Both lists start at index 0 without gaps, so the longer one is the union.
        attempts: List(|| {
            (0..planned.len().max(r.attempts.len())).map(|i| {
                let expected = planned.get(i).map(|p| Side::of(p.raw_line_sha256, p.plan));
                let actual = r.attempts.get(i).map(Side::of_attempt);
                AttemptPair {
                    delivery_index: Text(i),
                    matched: expected.is_some() && expected == actual,
                    expected,
                    actual,
                }
            })
        }),
        missing_logical_ids: hashes(&r.missing),
        unexpected_logical_ids: hashes(&r.unexpected),
        logical_content_mismatches: hashes(&r.content_mismatches),
        out_of_range_logical_ids: hashes(&r.out_of_range),
        conflicts: List(|| r.conflicts.iter().map(conflict)),
    }
    .serialize(s)
}

#[derive(Serialize)]
struct AttemptCounts {
    total: Text<usize>,
    valid: Text<usize>,
    duplicate: Text<usize>,
    conflict: Text<usize>,
    invalid: Text<usize>,
}

impl AttemptCounts {
    fn of(r: &Reconciliation) -> Self {
        let (mut valid, mut duplicate, mut conflict, mut invalid) = (0, 0, 0, 0);
        for attempt in &r.attempts {
            // No catch-all arm: a new outcome would not compile until it is counted.
            match attempt.outcome {
                Plan::Valid(_) => valid += 1,
                Plan::Duplicate(_) => duplicate += 1,
                Plan::Conflict(_) => conflict += 1,
                Plan::Invalid(_) => invalid += 1,
            }
        }
        AttemptCounts {
            total: Text(valid + duplicate + conflict + invalid),
            valid: Text(valid),
            duplicate: Text(duplicate),
            conflict: Text(conflict),
            invalid: Text(invalid),
        }
    }
}

#[derive(Serialize)]
struct AttemptPair {
    delivery_index: Text<usize>,
    expected: Option<Side>,
    actual: Option<Side>,
    matched: bool,
}

/// The expected or the actual half of one attempt.
#[derive(PartialEq, Eq)]
struct Side {
    raw_line_sha256: Hash32,
    outcome: Plan,
}

impl Side {
    fn of(raw_line_sha256: Hash32, outcome: Plan) -> Self {
        Side {
            raw_line_sha256,
            outcome,
        }
    }

    fn of_attempt(attempt: &Attempt) -> Self {
        Side::of(attempt.raw_line_sha256, attempt.outcome)
    }
}

impl Serialize for Side {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        #[derive(Serialize)]
        struct Object {
            raw_line_sha256: Text<Hash32>,
            disposition: &'static str,
            reason: Option<&'static str>,
            event_id: Option<Text<Hash32>>,
        }
        let (disposition, reason, event_id) = match self.outcome {
            Plan::Valid(id) => ("VALID", None, Some(id)),
            Plan::Duplicate(id) => ("DUPLICATE", None, Some(id)),
            Plan::Conflict(id) => ("CONFLICT", None, Some(id)),
            Plan::Invalid(reason) => ("INVALID", Some(reason.as_str()), None),
        };
        Object {
            raw_line_sha256: Text(self.raw_line_sha256),
            disposition,
            reason,
            event_id: event_id.map(Text),
        }
        .serialize(s)
    }
}

fn conflict(conflict: &Conflict) -> impl Serialize {
    #[derive(Serialize)]
    struct Object<H> {
        event_id: Text<Hash32>,
        payload_hashes: H,
    }
    Object {
        event_id: Text(conflict.event_id),
        payload_hashes: hashes(&conflict.payload_hashes),
    }
}

fn aggregates<S: Serializer>(value: &Option<&[Bucket]>, s: S) -> Result<S::Ok, S::Error> {
    match value {
        Some(buckets) => s.collect_seq(buckets.iter().map(BucketObject::of)),
        None => s.serialize_none(),
    }
}

#[derive(Serialize)]
struct BucketObject {
    window_start: Text<crate::time::Timestamp>,
    window_end: Text<crate::time::Timestamp>,
    coverage: &'static str,
    observation_count: Text<i128>,
    bytes_sum: Text<i128>,
    packets_sent_sum: Text<i128>,
    packets_lost_sum: Text<i128>,
    packet_loss: Option<RatioObject>,
    sample_count: Text<i128>,
    latency_sum_us: Text<i128>,
    latency_mean_us: Option<RatioObject>,
    latency_p95_us: Option<Text<i64>>,
    latency_p99_us: Option<Text<i64>>,
}

#[derive(Serialize)]
struct RatioObject {
    numerator: Text<i128>,
    denominator: Text<i128>,
}

impl BucketObject {
    fn of(b: &Bucket) -> Self {
        let ratio = |r: Ratio| RatioObject {
            numerator: Text(r.numerator),
            denominator: Text(r.denominator),
        };
        BucketObject {
            window_start: Text(b.start),
            window_end: Text(b.end),
            coverage: "complete",
            observation_count: Text(b.observation_count.0),
            bytes_sum: Text(b.bytes.0),
            packets_sent_sum: Text(b.packets_sent.0),
            packets_lost_sum: Text(b.packets_lost.0),
            packet_loss: b.packet_loss.map(ratio),
            sample_count: Text(b.sample_count.0),
            latency_sum_us: Text(b.latency_sum.0),
            latency_mean_us: b.latency_mean.map(ratio),
            latency_p95_us: b.latency_p95.map(Text),
            latency_p99_us: b.latency_p99.map(Text),
        }
    }
}
