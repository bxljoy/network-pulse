//! Complete evaluations: frozen results, arrangement of reads, and late failures.

mod common;

use std::cell::RefCell;
use std::io::{self, Cursor, Read, Write};
use std::rc::Rc;

use common::{Case, Fake, Probe, evaluate, fails_after, json, sha256};
use np_engine::aggregate::{Overflow, Total, nearest_rank};
use np_engine::{cli, evaluation};
use serde_json::{Value, json};

fn exit_code(expected: &Value) -> u8 {
    match expected["status"].as_str().unwrap() {
        "complete" => 0,
        "conflicted" => 2,
        "incomplete" => 3,
        "run_error" => 4,
        other => panic!("unknown status {other}"),
    }
}

/// The harness makes the binding check. This one is quicker to run and to debug.
#[test]
fn every_committed_case_matches() {
    let cases = Case::all();
    assert!(cases.len() >= 200, "only {} cases were found", cases.len());
    for case in cases {
        let expected = case.expected();
        let (code, out, _) = evaluate(&mut case.source());
        assert_eq!(code, exit_code(&expected), "{}", case.id);
        assert_eq!(json(&out), expected, "{}", case.id);
    }
}

/// Audit finding D-01, end to end: only the reason the Spec gives may be certified.
#[test]
fn wrong_planned_reason_is_not_certified() {
    let input = br#"[{"a":0,"a":1}]"#;
    let run = |planned: &str| {
        let manifest = json!({
            "manifest_version": 1, "dataset_id": "d", "profile": "curated",
            "generator_version": null, "seed": null, "base_time": null, "generator_config": null,
            "input_sha256": sha256(input), "window_us": "1000000",
            "window_start": "2026-01-01T00:00:00.000000Z",
            "window_end": "2026-01-01T00:00:01.000000Z",
            "expected_logical": [],
            "expected_attempts": [{
                "delivery_index": "0", "raw_line_sha256": sha256(input),
                "expected_disposition": "INVALID", "expected_reason": planned, "event_id": null,
            }],
        });
        let manifest = manifest.to_string().into_bytes();
        let (code, out, _) = evaluate(&mut Fake::new(Cursor::new(manifest), &input[..]));
        let result = json(&out);
        (
            code,
            result["certified"].as_bool(),
            result["aggregates"].is_null(),
        )
    };
    assert_eq!(run("INVALID_JSON"), (0, Some(true), false));
    assert_eq!(run("DUPLICATE_KEY"), (3, Some(false), true));
}

#[test]
fn xxy_yxx_segments() {
    for id in ["v06-xxy", "v06-yxx"] {
        let case = Case::open(id);
        let (input, expected) = (case.input(), case.expected());
        for split in 0..=input.len() {
            // `chain` never fills one read from both parts, so a read ends at `split`.
            let (before, after) = input.split_at(split);
            let input = Cursor::new(before).chain(Cursor::new(after));
            let mut source = Fake::new(Cursor::new(case.manifest()), input);
            let (code, out, _) = evaluate(&mut source);
            assert_eq!((code, json(&out)), (2, expected.clone()), "{id} at {split}");
        }
    }
}

#[test]
fn segments() {
    for id in [
        "golden-v2",
        "v04-crlf",
        "v07-sorted-diagnostics",
        "v14-nested-coarse",
    ] {
        let case = Case::open(id);
        let expected = case.expected();
        for size in [1, 2, 7, 64, 1_000, 65_536] {
            let (manifest, _) = Probe::new(Cursor::new(case.manifest()), size);
            let (input, _) = Probe::new(Cursor::new(case.input()), size);
            let (code, out, _) = evaluate(&mut Fake::new(manifest, input));
            assert_eq!(code, exit_code(&expected), "{id} at {size}");
            assert_eq!(json(&out), expected, "{id} at {size}");
        }
    }
}

#[test]
fn io_after_conflict() {
    let case = Case::open("v06-xxy");
    // All conflicting rows arrive. Only the end of file is missing.
    let mut source = Fake::new(Cursor::new(case.manifest()), fails_after(case.input()));
    let (code, out, _) = evaluate(&mut source);
    let want = json!({
        "result_version": 1,
        "dataset_id": case.expected()["dataset_id"],
        "status": "run_error",
        "certified": false,
        "snapshot": { "manifest_sha256": sha256(&case.manifest()), "input_sha256": null },
        "run_error_reason": "INPUT_IO",
        "reconciliation": null,
        "aggregates": null,
    });
    assert_eq!((code, json(&out)), (4, want));
}

/// Output that the test can look at while the program is still reading.
#[derive(Clone, Default)]
struct SharedOutput(Rc<RefCell<Vec<u8>>>);

impl Write for SharedOutput {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.borrow_mut().write(bytes)
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

#[test]
fn no_status_before_eof() {
    /// Checks at every read, including the one that reports end of file.
    struct Watch {
        input: Cursor<Vec<u8>>,
        output: SharedOutput,
        saw_end: Rc<RefCell<bool>>,
    }
    impl Read for Watch {
        fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
            assert!(self.output.0.borrow().is_empty(), "output before the end");
            let most = buf.len().min(16);
            let n = self.input.read(&mut buf[..most])?;
            *self.saw_end.borrow_mut() |= n == 0;
            Ok(n)
        }
    }
    for id in ["golden-v2", "v06-xxy", "v07-logical-missing"] {
        let case = Case::open(id);
        let mut output = SharedOutput::default();
        let saw_end = Rc::default();
        let input = Watch {
            input: Cursor::new(case.input()),
            output: output.clone(),
            saw_end: Rc::clone(&saw_end),
        };
        let mut source = Fake::new(Cursor::new(case.manifest()), input);
        cli::evaluate(&mut source, &mut output, &mut io::sink());
        assert!(*saw_end.borrow(), "{id}: never reached the end");
        assert_eq!(json(&output.0.borrow()), case.expected(), "{id}");
    }
}

#[test]
fn accumulator_overflow() {
    let mut total = Total(i128::MAX - 1);
    assert_eq!(total.add(1), Ok(()));
    assert_eq!(total.add(1), Err(Overflow));
    assert_eq!(nearest_rank(&[1], i128::MAX), Err(Overflow));

    // Real input cannot overflow, so the error is handed to the reporting step here.
    let case = Case::open("golden-v2");
    let complete = evaluation::evaluate(&mut case.source()).unwrap();
    let error = evaluation::arithmetic_error(&complete.snapshot, Overflow);
    let mut out = Vec::new();
    let code = cli::report(Err(&error), &mut out, &mut io::sink());
    let expected = case.expected();
    let want = json!({
        "result_version": 1,
        "dataset_id": expected["dataset_id"],
        "status": "run_error",
        "certified": false,
        "snapshot": expected["snapshot"], // both hashes are kept
        "run_error_reason": "ARITHMETIC_ERROR",
        "reconciliation": null,
        "aggregates": null,
    });
    assert_eq!((code, json(&out)), (4, want));
}
