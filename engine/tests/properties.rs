//! Properties of whole evaluations on generated snapshots (plan section 8).
//!
//! The expected metrics come from [`model`], a slow and direct reading of the definitions
//! that shares no code with `aggregate.rs`.

mod common;

use std::collections::{BTreeMap, HashSet};
use std::io::Cursor;

use common::{Fake, Probe, evaluate, sha256};
use np_engine::digest;
use np_engine::domain::{Count, DurationUs, Identifier};
use np_engine::record::Content;
use np_engine::time::Timestamp;
use proptest::prelude::*;
use serde_json::{Value, json};

const BASE: &str = "2026-01-01T00:00:00.000000Z";
/// The whole range, in microseconds. Both window sizes divide it.
const RANGE: i64 = 24;
const FINE: i64 = 2;
const COARSE: i64 = 8;

fn at(offset: i64) -> Timestamp {
    let base = Timestamp::parse_event(BASE.as_bytes()).unwrap();
    base.checked_add(offset).unwrap()
}

fn count(n: i64) -> Count {
    Count::from_canonical(n.to_string().as_bytes()).unwrap()
}

fn id(text: &str) -> Identifier {
    Identifier::new(text.as_bytes()).unwrap()
}

/// Any legal count, often one of the extremes.
fn any_count() -> impl Strategy<Value = i64> {
    prop_oneof![0..5i64, Just(i64::MAX), Just((1 << 53) + 1), 0..=i64::MAX]
}

fn content(seq: usize) -> impl Strategy<Value = Content> {
    let packets = any_count().prop_flat_map(|sent| (Just(sent), 0..=sent));
    let latency = prop::option::weighted(0.8, prop_oneof![0..4i64, any_count()]);
    (0..RANGE, 1..50i64, any_count(), packets, latency).prop_map(
        move |(start, interval, bytes, (sent, lost), latency)| Content {
            dataset_id: id("prop"),
            node_id: id("node-0001"),
            source_seq: count(seq as i64),
            observed_at: at(start + interval),
            interval_us: DurationUs::new(count(interval)).unwrap(),
            region: id("region-1"),
            network_domain: id("core"),
            bytes_delta: count(bytes),
            packets_sent: count(sent),
            packets_lost: count(lost),
            latency_us: latency.map(count),
        },
    )
}

/// Unique observations, then the same deliveries in two orders. Some repeat an earlier
/// observation, and every observation is delivered at least once.
fn scenario() -> impl Strategy<Value = (Vec<Content>, Vec<usize>, Vec<usize>)> {
    (1..25usize)
        .prop_flat_map(|n| {
            let contents: Vec<_> = (0..n).map(content).collect();
            (contents, prop::collection::vec(0..n, 0..10))
        })
        .prop_flat_map(|(contents, repeats)| {
            let deliveries: Vec<usize> = (0..contents.len()).chain(repeats).collect();
            let order = Just(deliveries).prop_shuffle();
            (Just(contents), order.clone(), order)
        })
}

fn event_id(c: &Content) -> String {
    c.event_id().to_string()
}

fn business(c: &Content) -> Value {
    json!({
        "schema_version": 1,
        "dataset_id": c.dataset_id.as_str(),
        "node_id": c.node_id.as_str(),
        "stream_id": "interval-v1",
        "source_seq": c.source_seq.get(),
        "event_id": event_id(c),
        "observed_at": c.observed_at.to_string(),
        "interval_us": c.interval_us.get(),
        "region": c.region.as_str(),
        "network_domain": c.network_domain.as_str(),
        "bytes_delta": c.bytes_delta.get(),
        "packets_sent": c.packets_sent.get(),
        "packets_lost": c.packets_lost.get(),
        "latency_us": c.latency_us.map(Count::get),
    })
}

/// Lines in delivery order, and a manifest that plans exactly those lines. With no
/// conflict in `rows`, the first delivery of an ID is VALID and the rest are DUPLICATE.
fn snapshot(rows: &[&Content], logical: &[Content], window_us: i64) -> (Vec<u8>, Vec<u8>) {
    let (mut input, mut attempts, mut seen) = (Vec::new(), Vec::new(), HashSet::new());
    for (i, c) in rows.iter().enumerate() {
        let line = business(c).to_string();
        let first = seen.insert(event_id(c));
        attempts.push(json!({
            "delivery_index": i.to_string(),
            "raw_line_sha256": sha256(line.as_bytes()),
            "expected_disposition": if first { "VALID" } else { "DUPLICATE" },
            "expected_reason": null,
            "event_id": event_id(c),
        }));
        input.extend_from_slice(line.as_bytes());
        input.push(b'\n');
    }
    let logical: Vec<Value> = logical
        .iter()
        .map(|c| {
            json!({
                "event_id": event_id(c),
                "payload_hash": digest::payload_hash(&c.event_id(), c).to_string(),
                "business_content": business(c),
            })
        })
        .collect();
    let manifest = json!({
        "manifest_version": 1,
        "dataset_id": "prop",
        "generator_version": null,
        "seed": null,
        "base_time": null,
        "generator_config": null,
        "profile": "curated",
        "input_sha256": sha256(&input),
        "window_us": window_us.to_string(),
        "window_start": BASE,
        "window_end": at(RANGE).to_string(),
        "expected_logical": logical,
        "expected_attempts": attempts,
    });
    (manifest.to_string().into_bytes(), input)
}

fn run((manifest, input): &(Vec<u8>, Vec<u8>), read_size: usize) -> (u8, Value) {
    let (manifest, _) = Probe::new(Cursor::new(manifest), read_size);
    let (input, _) = Probe::new(Cursor::new(input), read_size);
    let (code, out, _) = evaluate(&mut Fake::new(manifest, input));
    (code, common::json(&out))
}

/// Every bucket, straight from the definitions.
fn model(contents: &[Content], window_us: i64) -> Value {
    let base = at(0).micros();
    let mut buckets: BTreeMap<i64, Vec<&Content>> = (0..RANGE / window_us)
        .map(|k| (k * window_us, Vec::new()))
        .collect();
    for c in contents {
        let start = c.observed_at.micros() - c.interval_us.get() - base;
        let (_, members) = buckets.range_mut(..=start).next_back().unwrap();
        members.push(c);
    }
    let bucket = |(&start, members): (&i64, &Vec<&Content>)| {
        let sum = |f: fn(&Content) -> i64| members.iter().map(|c| i128::from(f(c))).sum::<i128>();
        let ratio = |n: i128, d: i128| {
            (d > 0).then(|| json!({"numerator": n.to_string(), "denominator": d.to_string()}))
        };
        let samples: Vec<i64> = members
            .iter()
            .filter_map(|c| c.latency_us.map(Count::get))
            .collect();
        // The smallest sample that at least p percent of all samples do not exceed.
        let percentile = |p: usize| {
            let enough =
                |v: &&i64| samples.iter().filter(|s| s <= v).count() * 100 >= p * samples.len();
            samples.iter().filter(enough).min().map(i64::to_string)
        };
        let latency: i128 = samples.iter().copied().map(i128::from).sum();
        let (sent, lost) = (sum(|c| c.packets_sent.get()), sum(|c| c.packets_lost.get()));
        json!({
            "window_start": at(start).to_string(),
            "window_end": at(start + window_us).to_string(),
            "coverage": "complete",
            "observation_count": members.len().to_string(),
            "bytes_sum": sum(|c| c.bytes_delta.get()).to_string(),
            "packets_sent_sum": sent.to_string(),
            "packets_lost_sum": lost.to_string(),
            "packet_loss": ratio(lost, sent),
            "sample_count": samples.len().to_string(),
            "latency_sum_us": latency.to_string(),
            "latency_mean_us": ratio(latency, samples.len() as i128),
            "latency_p95_us": percentile(95),
            "latency_p99_us": percentile(99),
        })
    };
    buckets.iter().map(bucket).collect()
}

/// Adds one summed field over neighboring fine buckets.
fn merged(fine: &Value, field: &str) -> Vec<i128> {
    let values: Vec<i128> = fine
        .as_array()
        .unwrap()
        .iter()
        .map(|b| b[field].as_str().unwrap().parse().unwrap())
        .collect();
    let per_coarse = (COARSE / FINE) as usize;
    values.chunks(per_coarse).map(|c| c.iter().sum()).collect()
}

proptest! {
    #![proptest_config(common::proptest_config(1_000))]

    #[test]
    fn prop_invariants(
        (contents, order, other_order) in scenario(),
        read_size in 1..300usize,
        changed in any::<prop::sample::Index>(),
    ) {
        let deliver = |order: &[usize]| order.iter().map(|&i| contents[i]).collect::<Vec<_>>();
        let build = |rows: &[Content], width| {
            snapshot(&rows.iter().collect::<Vec<_>>(), &contents, width)
        };
        let rows = deliver(&order);

        // The metrics are right, for fine and for coarse windows.
        let fine_files = build(&rows, FINE);
        let (code, fine) = run(&fine_files, 65_536);
        prop_assert_eq!(code, 0);
        prop_assert_eq!(&fine["aggregates"], &model(&contents, FINE));
        let (code, coarse) = run(&build(&rows, COARSE), 65_536);
        prop_assert_eq!(code, 0);
        prop_assert_eq!(&coarse["aggregates"], &model(&contents, COARSE));

        // Coarse sums are the sums of the fine ones.
        for field in ["observation_count", "bytes_sum", "packets_sent_sum",
                      "packets_lost_sum", "sample_count", "latency_sum_us"] {
            let direct: Vec<i128> = coarse["aggregates"].as_array().unwrap().iter()
                .map(|b| b[field].as_str().unwrap().parse().unwrap())
                .collect();
            prop_assert_eq!(merged(&fine["aggregates"], field), direct, "{}", field);
        }

        // Read size changes nothing at all. Delivery order changes no metric.
        prop_assert_eq!(&run(&fine_files, read_size), &(0, fine.clone()));
        let (code, reordered) = run(&build(&deliver(&other_order), FINE), 65_536);
        prop_assert_eq!(code, 0);
        prop_assert_eq!(&reordered["aggregates"], &fine["aggregates"]);

        // One more version of any observation is a conflict, wherever it arrives.
        let mut version = contents[changed.index(contents.len())];
        version.region = id("region-2");
        let mut conflicts = Vec::new();
        for order in [&order, &other_order] {
            let mut rows = deliver(order);
            rows.insert(changed.index(rows.len() + 1), version);
            let (code, result) = run(&build(&rows, FINE), 65_536);
            prop_assert_eq!(code, 2);
            prop_assert_eq!(&result["aggregates"], &Value::Null);
            conflicts.push(result["reconciliation"]["conflicts"].clone());
        }
        prop_assert_eq!(&conflicts[0], &conflicts[1]);
        prop_assert_eq!(conflicts[0].as_array().unwrap().len(), 1);
        prop_assert_eq!(&conflicts[0][0]["event_id"], &json!(event_id(&version)));
    }
}
