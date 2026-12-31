//! Whole runs: which file is opened, when reading stops, and what is reported.

mod common;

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

    // The frozen set also has limits that are built from recipes. These have the same
    // faults; the harness runs the frozen files themselves (V16-09 to V16-13).
    let too_long = format!("[{}0]", "0,".repeat(MAX_MANIFEST_ENTRIES));
    let limits: [Box<dyn Read>; 4] = [
        Box::new(io::repeat(b' ').take(MAX_MANIFEST_BYTES + 1)),
        Box::new(Cursor::new(format!("{{\"expected_attempts\":{too_long}}}"))),
        Box::new(Cursor::new(format!(
            "{{\"expected\\u005flogical\":{too_long}}}"
        ))),
        Box::new(Cursor::new(format!(
            "{{\"expected_logical\":0,\"expected_attempts\":{too_long}}}"
        ))),
    ];
    for (i, manifest) in limits.into_iter().enumerate() {
        let mut source = Fake::new(manifest, io::empty());
        let (code, out, _) = evaluate(&mut source);
        println!("observed opens={}", source.input_opens);
        assert_eq!((source.input_opens, code), (0, 4), "limit {i}");
        assert_eq!(
            json(&out)["run_error_reason"],
            "RESOURCE_LIMIT",
            "limit {i}"
        );
    }
}

#[test]
fn accepted_manifest_opens_input_once() {
    let case = Case::open("v04-lf");
    let mut source = Fake::new(Cursor::new(case.manifest()), Cursor::new(case.input()));
    let (code, out, err) = evaluate(&mut source);
    assert_eq!(source.input_opens, 1);
    // Temporary until M1-C: an honest refusal, never a made-up result.
    assert_eq!((code, out.len()), (4, 0));
    assert!(String::from_utf8(err).unwrap().contains("not implemented"));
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
