//! Whole runs: which file is opened, when reading stops, and what is reported.

mod common;

use std::fs;
use std::io::{self, Cursor, Read, Write};

use common::{Case, Fake, Probe, evaluate, fails_after, json, sha256};
use np_engine::cli::{self, UsageError};
use np_engine::framing::{Framer, FramingError, Step};
use np_engine::limits::{MAX_ATTEMPTS, MAX_INPUT_BYTES, MAX_MANIFEST_BYTES, MAX_MANIFEST_ENTRIES};
use np_engine::manifest::{self, ReadFault};
use serde_json::{Value, json};

fn run_error(reason: &str, dataset: Option<&str>, manifest: Option<String>) -> Value {
    json!({
        "result_version": 1,
        "dataset_id": dataset,
        "status": "run_error",
        "certified": false,
        "snapshot": { "manifest_sha256": manifest, "input_sha256": null },
        "run_error_reason": reason,
        "reconciliation": null,
        "aggregates": null,
    })
}

#[test]
fn manifest_rejection_never_opens_input() {
    let mut rejected = 0;
    for case in Case::all() {
        let expected = case.expected();
        // A run error without a dataset ID means the manifest was not accepted.
        if expected["status"] != "run_error" || !expected["dataset_id"].is_null() {
            continue;
        }
        rejected += 1;
        let mut source = Fake::new(Cursor::new(case.manifest()), io::empty());
        let (code, out, _) = evaluate(&mut source);
        println!("observed opens={}", source.input_opens);
        assert_eq!(source.input_opens, 0, "{}", case.id);
        assert_eq!((code, json(&out)), (4, expected), "{}", case.id);
    }
    assert!(
        rejected > 50,
        "only {rejected} rejected manifests were checked"
    );

    // The frozen set also has manifests that are built from recipes.
    let frozen = common::curated().join("../../approved/RECIPE_FINGERPRINTS.json");
    let frozen = json(&fs::read(frozen).unwrap());
    let mut from_recipes = 0;
    for id in Case::failing_recipes() {
        if ACCEPTED_RECIPES.contains(&id.as_str()) {
            continue;
        }
        from_recipes += 1;
        let recipe = &frozen["recipes"][&id];
        let manifest = recipe_manifest(&id);
        match &manifest {
            Some(bytes) => assert_eq!(recipe["manifest"]["sha256"], sha256(bytes), "{id}"),
            None => assert_eq!(recipe["manifest"]["absent"], true, "{id}"),
        }
        let mut source = Fake::new(Cursor::new(Vec::new()), io::empty());
        source.manifest = manifest.map(Cursor::new);
        let (code, out, _) = evaluate(&mut source);
        println!("observed opens={}", source.input_opens);
        assert_eq!((source.input_opens, code), (0, 4), "{id}");
        // Only the hash of the expected result is frozen: sorted keys, no whitespace.
        let result = json(&out).to_string();
        assert_eq!(
            recipe["expected"]["sha256"],
            sha256(result.as_bytes()),
            "{id}"
        );
    }
    assert_eq!(from_recipes, 6);
}

/// Recipe cases that fail only after their manifest was accepted.
const ACCEPTED_RECIPES: [&str; 5] = [
    "v08-08-cap-after-conflict",
    "v16-04-100001-records",
    "v16-05-extra-lf",
    "v16-07-input-256mib-plus-1",
    "v16-21-missing-input",
];

/// Rebuilds the manifest of a rejected recipe case, or `None` if the file must be missing.
/// The caller compares it with the frozen hash, so these are the exact approved bytes.
fn recipe_manifest(id: &str) -> Option<Vec<u8>> {
    let nothing = sha256(b"");
    let build = |dataset: &str, lists: String| {
        format!(
            "{{\"manifest_version\":1,\"dataset_id\":\"{dataset}\",\"generator_version\":null,\
             \"seed\":null,\"base_time\":null,\"generator_config\":null,\"profile\":\"curated\",\
             \"input_sha256\":\"{nothing}\",\"window_us\":\"60000000\",\
             \"window_start\":\"2026-01-01T12:00:00.000000Z\",\
             \"window_end\":\"2026-01-01T12:01:00.000000Z\",{lists}}}\n"
        )
        .into_bytes()
    };
    // One entry too many. The first attempt also lacks its digest.
    let attempts = || {
        let entry = |i: usize| {
            let digest = match i {
                0 => String::new(),
                _ => format!("\"raw_line_sha256\":\"{nothing}\","),
            };
            format!(
                "{{\"delivery_index\":\"{i}\",{digest}\"expected_disposition\":\"INVALID\",\
                 \"expected_reason\":\"INVALID_JSON\",\"event_id\":null}}"
            )
        };
        let entries: Vec<String> = (0..=MAX_MANIFEST_ENTRIES).map(entry).collect();
        entries.join(",")
    };
    let logical = |i: usize| {
        let zero = "0".repeat(64);
        format!(
            "{{\"event_id\":\"{zero}\",\"payload_hash\":\"{zero}\",\"business_content\":{{\
             \"schema_version\":1,\"dataset_id\":\"v16-log100k-v1\",\"node_id\":\"node-0001\",\
             \"stream_id\":\"interval-v1\",\"source_seq\":{i},\"event_id\":\"{zero}\",\
             \"observed_at\":\"2026-01-01T12:00:10.000000Z\",\"interval_us\":10000000,\
             \"region\":\"region-1\",\"network_domain\":\"core\",\"bytes_delta\":0,\
             \"packets_sent\":0,\"packets_lost\":0,\"latency_us\":null}}}}"
        )
    };
    let attempts_100k = "v16-att100k-v1";
    Some(match id {
        "v16-09-manifest-128mib-plus-1" => {
            let lists = "\"expected_logical\":[],\"expected_attempts\":[]";
            let mut bytes = build("v16-09-v1", lists.into());
            bytes.pop();
            bytes.resize(MAX_MANIFEST_BYTES as usize, b' ');
            bytes.push(b'\n');
            bytes
        }
        "v16-10-attempts-100001" => {
            let lists = format!(
                "\"expected_logical\":[],\"expected_attempts\":[{}]",
                attempts()
            );
            build(attempts_100k, lists)
        }
        "v16-11-logical-100001" => {
            let entries: Vec<String> = (0..=MAX_MANIFEST_ENTRIES).map(logical).collect();
            let entries = entries.join(",");
            let lists = format!("\"expected_logical\":[{entries}],\"expected_attempts\":[]");
            build("v16-log100k-v1", lists)
        }
        "v16-12-escaped-attempts-100001" => {
            let entries = attempts();
            let lists = format!("\"expected_logical\":[],\"expected\\u005fattempts\":[{entries}]");
            build(attempts_100k, lists)
        }
        "v16-13-logical-num-attempts-100001" => {
            let lists = format!(
                "\"expected_logical\":1,\"expected_attempts\":[{}]",
                attempts()
            );
            build(attempts_100k, lists)
        }
        "v16-21-missing-manifest" => return None,
        other => panic!("no builder for {other}"),
    })
}

#[test]
fn accepted_manifest_opens_input_once() {
    let case = Case::open("v04-lf");
    let mut source = Fake::new(Cursor::new(case.manifest()), Cursor::new(case.input()));
    let (code, out, err) = evaluate(&mut source);
    assert_eq!(source.input_opens, 1);
    assert_eq!((code, json(&out)), (0, case.expected()));
    assert!(err.is_empty());
}

#[test]
fn manifest_read_fails_partway() {
    let mut half = Case::open("v04-lf").manifest();
    half.truncate(half.len() / 2);
    let mut source = Fake::new(fails_after(half), io::empty());
    let (code, out, _) = evaluate(&mut source);
    assert_eq!(
        (code, json(&out)),
        (4, run_error("MANIFEST_IO", None, None))
    );
    assert_eq!(source.input_opens, 0);
}

#[test]
fn input_read_fails_partway() {
    let case = Case::open("v04-lf");
    let expected = case.expected();
    let dataset = expected["dataset_id"].as_str();
    // Failing halfway through a record, and after the last complete one.
    for keep in [case.input().len() / 2, case.input().len()] {
        let input = fails_after(case.input()[..keep].to_vec());
        let mut source = Fake::new(Cursor::new(case.manifest()), input);
        let (code, out, _) = evaluate(&mut source);
        let want = run_error("INPUT_IO", dataset, Some(sha256(&case.manifest())));
        assert_eq!((code, json(&out)), (4, want));
    }
}

/// Runs `read` on a counted input that goes on well past its cap.
///
/// `cap` is also the offset of the byte that proves the excess. The last read call must
/// have started at or before it: then no call was made once that byte had arrived.
fn check_stops(byte: u8, cap: u64, size: usize, read: impl Fn(Probe<io::Take<io::Repeat>>)) {
    let (probe, counts) = Probe::new(io::repeat(byte).take(cap + 200_000), size);
    read(probe);
    assert!(counts.delivered.get() > cap, "stopped before the proof");
    let late_reads = u32::from(counts.last_call_at.get() > cap);
    println!("observed late_reads={late_reads}");
    assert_eq!(
        late_reads, 0,
        "read on after byte {cap} at read size {size}"
    );
}

fn frame_to_cap(input: impl Read, size: usize) {
    let mut framer = Framer::with_read_size(input, size);
    loop {
        match framer.next_record() {
            Ok(Step::Record(_)) => {}
            Err(FramingError::Limit) => return,
            other => panic!("the cap was not enforced: {other:?}"),
        }
    }
}

#[test]
fn no_read_after_cap() {
    for size in [1, 65_536] {
        check_stops(b'\n', MAX_ATTEMPTS as u64, size, |input| {
            frame_to_cap(input, size)
        });
        check_stops(b'x', MAX_INPUT_BYTES, size, |input| {
            frame_to_cap(input, size)
        });
        check_stops(b' ', MAX_MANIFEST_BYTES, size, |manifest| {
            assert!(matches!(
                manifest::read(manifest, None),
                Err(ReadFault::Limit)
            ));
        });
    }
}

#[test]
fn interrupted_reads_are_retried() {
    struct Interrupted(bool);
    impl Read for Interrupted {
        fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
            if std::mem::replace(&mut self.0, true) {
                return Ok(0);
            }
            Err(io::ErrorKind::Interrupted.into())
        }
    }
    let mut framer = Framer::new(Interrupted(false));
    assert!(matches!(
        framer.next_record(),
        Ok(Step::End { records: 0, .. })
    ));
}

#[test]
fn failed_output_is_an_error() {
    struct Full;
    impl Write for Full {
        fn write(&mut self, _: &[u8]) -> io::Result<usize> {
            Err(io::ErrorKind::StorageFull.into())
        }
        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }
    let mut diagnostics = Vec::new();
    let mut source = Case::open("v18-05-empty").source();
    assert_eq!(cli::evaluate(&mut source, &mut Full, &mut diagnostics), 4);
    assert!(
        String::from_utf8(diagnostics)
            .unwrap()
            .contains("cannot write")
    );
}

#[test]
fn usage_errors() {
    let parse = |args: &[&str]| cli::parse_args(args.iter().map(Into::into)).err();
    let cases: [(&[&str], UsageError); 6] = [
        (&[], UsageError::Missing("--manifest")),
        (&["--manifest", "a"], UsageError::Missing("--input")),
        (&["--manifest"], UsageError::MissingValue("--manifest")),
        (
            &["--input", "a", "--input", "b"],
            UsageError::Repeated("--input"),
        ),
        (&["--input=a"], UsageError::UnknownArgument),
        (&["a"], UsageError::UnknownArgument),
    ];
    for (args, want) in cases {
        assert_eq!(parse(args), Some(want), "{args:?}");
    }
    // A flag-like token after a flag is that flag's value.
    assert_eq!(parse(&["--input", "--manifest", "--manifest", "m"]), None);
}
