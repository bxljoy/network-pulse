//! Framing, values and row reasons, checked against the frozen fixtures.
//!
//! The test names are fixed by `tests/approved/COVERAGE.json`.

mod common;

use common::{Case, ExpectedRow, sha256};
use np_engine::digest::{self, Hash32};
use np_engine::domain::Identifier;
use np_engine::framing::{Framer, FramingError, Step};
use np_engine::limits::MAX_ATTEMPTS;
use np_engine::record::{self, RowReason};
use np_engine::scan::KeyScratch;

/// Every row of every committed snapshot, including all V03 reasons.
#[test]
fn every_frozen_row() {
    let mut rows = 0;
    for case in Case::all() {
        if !case.expected()["reconciliation"].is_null() {
            case.check_rows();
            rows += case.expected_rows().len();
        }
    }
    assert!(rows > 150, "only {rows} rows were checked");
}

#[test]
fn vectors_ds001() {
    let id = |s: &str| Identifier::new(s.as_bytes()).unwrap();
    // The two published vectors, written out here as well as in the fixture.
    let event = "16c692aeccd0a1d0fe6d4b5c4c7156d2e279b2ec6fa19183d261e6a72661bb87";
    let payload = "3a6153c31caca925bd7c0f152fb15823fde87de1d72028db4326d59e01df44b1";
    assert_eq!(
        digest::event_id(&id("ds-001"), &id("node-A"), 0).to_string(),
        event
    );

    let case = Case::open("v02-01-vectors-ds001");
    case.check_rows();
    let observation = case.read().0[0].outcome.unwrap();
    assert_eq!(observation.event_id.to_string(), event);
    let hash = digest::payload_hash(&observation.event_id, &observation.content);
    assert_eq!(hash.to_string(), payload);
}

// --- Framing -------------------------------------------------------------------------

/// Every V04 case (V04-01 to V04-10).
const FRAMING: [&str; 13] = [
    "v04-lf",
    "v04-crlf",
    "v04-no-final-lf",
    "v04-empty-file",
    "v04-blank-line",
    "v04-content-65536",
    "v04-65536-crlf",
    "v04-content-65537",
    "v04-65536-cr-eof",
    "v04-mid-line-cr",
    "v04-cr-cr-lf",
    "v04-oversize-then-valid",
    "v04-lf-to-crlf-old-manifest",
];

/// Checks the frozen rows, then returns the reason and digest of the first one.
fn first_row(id: &str) -> (Option<RowReason>, String) {
    let case = Case::open(id);
    case.check_rows();
    let row = case.read().0[0];
    (row.outcome.err(), row.raw_line_sha256.to_string())
}

#[test]
fn framing_lf() {
    let input = Case::open("v04-lf").input();
    let line = input.split(|&b| b == b'\n').next().unwrap();
    assert_eq!(first_row("v04-lf"), (None, sha256(line)));
}

#[test]
fn framing_crlf() {
    // The same content as v04-lf, so the line digests agree and only the file differs.
    assert_eq!(first_row("v04-crlf"), first_row("v04-lf"));
    let (lf, crlf) = (Case::open("v04-lf"), Case::open("v04-crlf"));
    assert_ne!(sha256(&lf.input()), sha256(&crlf.input()));
}

#[test]
fn framing_no_final_lf() {
    assert_ne!(Case::open("v04-no-final-lf").input().last(), Some(&b'\n'));
    assert_eq!(first_row("v04-no-final-lf"), first_row("v04-lf"));
}

#[test]
fn framing_content_65536() {
    let input = Case::open("v04-content-65536").input();
    assert_eq!(
        first_row("v04-content-65536"),
        (None, sha256(&input[..65_536]))
    );
}

#[test]
fn framing_65536_crlf() {
    let input = Case::open("v04-65536-crlf").input();
    assert_eq!(&input[65_536..65_538], b"\r\n");
    assert_eq!(
        first_row("v04-65536-crlf"),
        (None, sha256(&input[..65_536]))
    );
}

#[test]
fn framing_content_65537() {
    let input = Case::open("v04-content-65537").input();
    let want = (Some(RowReason::LineTooLarge), sha256(&input[..65_537]));
    assert_eq!(first_row("v04-content-65537"), want);
}

#[test]
fn framing_65536_cr_eof() {
    let input = Case::open("v04-65536-cr-eof").input();
    assert_eq!((input.len(), input.last()), (65_537, Some(&b'\r')));
    let want = (Some(RowReason::LineTooLarge), sha256(&input));
    assert_eq!(first_row("v04-65536-cr-eof"), want);
}

#[test]
fn framing_mid_line_cr() {
    let input = Case::open("v04-mid-line-cr").input();
    let line = input.strip_suffix(b"\n").unwrap();
    assert!(line.contains(&b'\r'));
    assert_eq!(first_row("v04-mid-line-cr"), (None, sha256(line)));
}

#[test]
fn framing_cr_cr_lf() {
    let input = Case::open("v04-cr-cr-lf").input();
    let line = input.strip_suffix(b"\r\n").unwrap();
    assert_eq!(line.last(), Some(&b'\r'));
    assert_eq!(first_row("v04-cr-cr-lf"), (None, sha256(line)));
}

/// (content digest, content) per record, then the file hash.
type Frames = (Vec<(Hash32, Option<Vec<u8>>)>, Hash32);

fn frames(input: &[u8], read_size: usize) -> Frames {
    let mut framer = Framer::with_read_size(input, read_size);
    let mut records = Vec::new();
    loop {
        match framer.next_record().unwrap() {
            Step::Record(r) => {
                assert_eq!(r.index, records.len());
                records.push((r.sha256, r.content.map(<[u8]>::to_vec)));
            }
            Step::End {
                input_sha256,
                records: n,
            } => {
                assert_eq!(n, records.len());
                return (records, input_sha256);
            }
        }
    }
}

#[test]
fn chunk_sizes() {
    for id in FRAMING {
        let case = Case::open(id);
        let input = case.input();
        let want: Vec<String> = case.expected_rows().into_iter().map(|r| r.sha256).collect();
        let reference = frames(&input, 65_536);
        for read_size in [1, 7, 65_536] {
            let got = frames(&input, read_size);
            assert_eq!(got, reference, "{id} at read size {read_size}");
            let digests: Vec<String> = got.0.iter().map(|(h, _)| h.to_string()).collect();
            assert_eq!(digests, want, "{id} at read size {read_size}");
            assert_eq!(got.1, Hash32::of(&input), "{id} at read size {read_size}");
        }
    }
}

#[test]
fn final_lf_is_not_a_record() {
    let mut input = vec![b'\n'; MAX_ATTEMPTS];
    let (records, hash) = frames(&input, 65_536);
    assert_eq!((records.len(), hash), (MAX_ATTEMPTS, Hash32::of(&input)));

    // One more line feed starts record 100,001.
    input.push(b'\n');
    let mut framer = Framer::new(input.as_slice());
    for _ in 0..MAX_ATTEMPTS {
        assert!(matches!(framer.next_record(), Ok(Step::Record(_))));
    }
    assert!(matches!(framer.next_record(), Err(FramingError::Limit)));
}

// --- Reason precedence -------------------------------------------------------------------

/// Audit finding D-01. A root that is not an object is INVALID_JSON, which comes before
/// DUPLICATE_KEY (Spec section 2). No frozen case has both faults in one row.
#[test]
fn root_type_comes_before_duplicate_keys() {
    let dataset = Identifier::new(b"d").unwrap();
    let reason = |line: &str| {
        record::validate(Some(line.as_bytes()), &dataset, &mut KeyScratch::default()).unwrap_err()
    };
    for line in [
        r#"[{"a":0,"a":1}]"#,
        r#" [[{"a":0,"a":1}]]"#,
        r#"[{"a":0,"\u0061":1}]"#,
        r#"[{"b":{"a":0,"a":1}},1]"#,
    ] {
        assert_eq!(reason(line), RowReason::InvalidJson, "{line}");
    }
    for line in [r#"{"a":0,"a":1}"#, r#" {"b":[{"a":0,"a":1}]}"#] {
        assert_eq!(reason(line), RowReason::DuplicateKey, "{line}");
    }
}

// --- Numbers and timestamps ------------------------------------------------------------

/// Compares a labelled row with the frozen result, and with the reason named here.
fn check_invalid(label: &str, reason: RowReason) {
    let case = Case::open("v05-invalid");
    let row = case.read().0[case.label(label)];
    assert_eq!(row.outcome, Err(reason), "{label}");
    assert_eq!(
        ExpectedRow::of(&row),
        case.expected_rows()[case.label(label)],
        "{label}"
    );
}

#[test]
fn num_above_2p53() {
    let case = Case::open("v05-valid");
    case.check_rows();
    let content = case.row("above-2p53").unwrap().content;
    // 2^53 + 1 is the first integer that an f64 cannot hold.
    let exact = (1i64 << 53) + 1;
    let line = case.input();
    let line = line
        .split(|&b| b == b'\n')
        .nth(case.label("above-2p53"))
        .unwrap();
    let raw = common::json(line);
    assert_eq!(raw["bytes_delta"].as_i64(), Some(content.bytes_delta.get()));
    assert!(content.bytes_delta.get() >= exact);
}

#[test]
fn num_i64_max() {
    let content = Case::open("v05-valid").row("i64-max").unwrap().content;
    assert_eq!(content.bytes_delta.get(), i64::MAX);
}

#[test]
fn ts_leap_day() {
    let content = Case::open("v05-valid").row("leap-day").unwrap().content;
    assert!(content.observed_at.to_string().starts_with("2028-02-29T"));
}

#[test]
fn ts_earliest() {
    let case = Case::open("v05-earliest");
    case.check_rows();
    let start = case.read().0[0]
        .outcome
        .unwrap()
        .content
        .interval_start()
        .unwrap();
    assert_eq!(start.to_string(), "2000-01-01T00:00:00.000000Z");
}

#[test]
fn ts_latest() {
    let case = Case::open("v05-latest");
    case.check_rows();
    let at = case.read().0[0].outcome.unwrap().content.observed_at;
    assert_eq!(at.to_string(), "2099-12-31T23:59:59.999999Z");
}

#[test]
fn num_i64_max_plus_1() {
    check_invalid("i64-max-plus-1", RowReason::DomainRange);
}

#[test]
fn num_lost_gt_sent() {
    check_invalid("lost-gt-sent", RowReason::DomainRange);
}

#[test]
fn ts_interval_underflow() {
    check_invalid("interval-underflow", RowReason::DomainRange);
}

#[test]
fn ts_bad_leap_day() {
    check_invalid("bad-leap-day", RowReason::DomainRange);
}

#[test]
fn ts_second_60() {
    check_invalid("second-60", RowReason::DomainRange);
}

#[test]
fn ts_offset() {
    check_invalid("offset", RowReason::DomainRange);
}

#[test]
fn ts_before_2000() {
    check_invalid("before-2000", RowReason::DomainRange);
}

#[test]
fn ts_after_2099() {
    check_invalid("after-2099", RowReason::DomainRange);
}

#[test]
fn num_negative_shape() {
    check_invalid("negative", RowReason::FieldShape);
}

#[test]
fn num_fraction_shape() {
    check_invalid("fraction", RowReason::FieldShape);
}

#[test]
fn num_exponent_shape() {
    check_invalid("exponent", RowReason::FieldShape);
}
