//! One test per rule that a mutant breaks (plan 9.4).
//!
//! Each test prints the value it observed. `mutants.py` requires the recorded wrong value,
//! so a test that fails for some other reason does not count as catching the mutant.

mod common;

use common::{Case, ExpectedRow, Fake, evaluate};
use np_engine::manifest::{self, ManifestFault};
use std::io::Cursor;

fn check_reason(case: &str, label: &str, want: &str) {
    let case = Case::open(case);
    let i = case.label(label);
    let got = ExpectedRow::of(&case.read().0[i]).reason;
    let got = got.as_deref().unwrap_or("VALID");
    println!("observed {got}");
    assert_eq!(got, want);
    assert_eq!(case.expected_rows()[i].reason.as_deref(), Some(want));
}

#[test]
fn foreign_dataset_is_rejected() {
    check_reason("v03-identity", "foreign-valid", "DATASET_MISMATCH");
}

#[test]
fn domain_comes_before_identity() {
    check_reason("v03-pairs", "p62", "DOMAIN_RANGE");
}

#[test]
fn version_comes_before_shape() {
    check_reason("v03-pairs", "p55", "SCHEMA_VERSION");
}

#[test]
fn line_ending_is_not_hashed() {
    let case = Case::open("v04-crlf");
    let got = ExpectedRow::of(&case.read().0[0]).sha256;
    println!("observed {got}");
    assert_eq!(got, case.expected_rows()[0].sha256);
}

#[test]
fn manifest_identity_is_recomputed() {
    for case in ["v18-08-wrong-event-id", "v18-08-wrong-payload-hash"] {
        let got = match manifest::parse(&Case::open(case).manifest()) {
            Ok(_) => "accepted",
            Err(ManifestFault::Invalid) => "MANIFEST_INVALID",
            Err(ManifestFault::Limit) => "RESOURCE_LIMIT",
        };
        println!("observed {got}");
        assert_eq!(got, "MANIFEST_INVALID", "{case}");
    }
}

#[test]
fn rejected_manifest_means_no_open() {
    let case = Case::open("v18-08-wrong-event-id");
    let mut source = Fake::new(Cursor::new(case.manifest()), Cursor::new(case.input()));
    evaluate(&mut source);
    println!("observed {}", source.input_opens);
    assert_eq!(source.input_opens, 0);
}
