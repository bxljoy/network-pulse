//! Properties of the scanner on generated input.
//!
//! The seed is fixed, so a run is repeatable. To explore other inputs, or to replay a
//! reported seed, set `PROPTEST_RNG_SEED`; `PROPTEST_CASES` sets the number of cases.

use np_engine::scan::{Document, DocumentFault, KeyScratch, ScanFault, Value};
use proptest::prelude::*;
use proptest::test_runner::RngSeed;

fn config() -> ProptestConfig {
    let mut config = ProptestConfig::default(); // reads the PROPTEST_* variables
    if config.rng_seed == RngSeed::Random {
        config.rng_seed = RngSeed::Fixed(20_261_231);
    }
    if std::env::var_os("PROPTEST_CASES").is_none() {
        config.cases = 4_000;
    }
    config.failure_persistence = None; // the seed is enough to reproduce a failure
    config
}

fn check(bytes: &[u8]) -> Result<(), DocumentFault> {
    Document::check(bytes, &mut KeyScratch::default()).map(|_| ())
}

/// Text that is JSON or close to it, which random bytes almost never are.
fn json_like() -> impl Strategy<Value = Vec<u8>> {
    let piece = prop::sample::select(vec![
        "{",
        "}",
        "[",
        "]",
        ",",
        ":",
        "\"",
        "\"a\"",
        "\"b\"",
        "\"\\u0061\"",
        "\"\\ud83d\\ude00\"",
        "\"\\ud83d\"",
        "\\",
        "0",
        "-0",
        "-",
        "12",
        "01",
        "1.5",
        "1.",
        "1e3",
        "1e",
        "true",
        "false",
        "null",
        "nul",
        " ",
        "\t",
        "\r",
        "\n",
        "\u{e9}",
        "\u{0}",
        "{\"a\":",
        "[1,",
        "{\"b\":2}",
    ]);
    prop::collection::vec(piece, 0..12).prop_map(|pieces| pieces.concat().into_bytes())
}

/// Legal JSON with nested containers, as text.
fn legal_json() -> impl Strategy<Value = String> {
    let leaf = prop_oneof![
        Just("null".to_owned()),
        Just("true".to_owned()),
        any::<i64>().prop_map(|n| n.to_string()),
        "[ -~é😀]{0,8}".prop_map(|s| serde_json::to_string(&s).unwrap()),
    ];
    leaf.prop_recursive(5, 40, 5, |inner| {
        prop_oneof![
            prop::collection::vec(inner.clone(), 0..5).prop_map(|v| format!("[{}]", v.join(" ,"))),
            prop::collection::btree_map("[a-e\\\\\"]{0,3}", inner, 0..5).prop_map(|m| {
                let members: Vec<String> = m
                    .iter()
                    .map(|(k, v)| format!("{}: {v}", serde_json::to_string(k).unwrap()))
                    .collect();
                format!("{{{}}}", members.join(","))
            }),
        ]
    })
}

/// serde_json is an independent parser that agrees with ours on syntax. Three differences
/// are not about syntax: it keeps the last of two equal keys, it allows more depth, and it
/// refuses numbers such as `1e312` that do not fit an `f64`, which we never convert.
fn assert_same_syntax(bytes: &[u8]) -> Result<(), TestCaseError> {
    let theirs = serde_json::from_slice::<serde_json::Value>(bytes);
    let ours = !matches!(check(bytes), Err(DocumentFault::Scan(ScanFault::Syntax)));
    let theirs = match theirs {
        Err(e) if e.to_string().starts_with("number out of range") => return Ok(()),
        other => other.is_ok(),
    };
    prop_assert_eq!(ours, theirs, "{:?}", String::from_utf8_lossy(bytes));
    Ok(())
}

/// Rebuilds the value through our navigation API, for comparison with serde_json's tree.
fn rebuild(value: Value<'_>) -> serde_json::Value {
    let text = |s: np_engine::scan::RawStr<'_>| String::from_utf8(s.decoded().collect()).unwrap();
    match value {
        Value::Object(o) => o.members().map(|(k, v)| (text(k), rebuild(v))).collect(),
        Value::Array(a) => a.elements().map(rebuild).collect(),
        Value::String(s) => text(s).into(),
        Value::Number(n) => serde_json::from_slice(n).unwrap(),
        Value::Bool => true.into(), // the generator only produces `true`
        Value::Null => serde_json::Value::Null,
    }
}

proptest! {
    #![proptest_config(config())]

    #[test]
    fn random_bytes_never_panic(bytes in prop::collection::vec(any::<u8>(), 0..64)) {
        assert_same_syntax(&bytes)?;
    }

    #[test]
    fn near_json_agrees_with_serde_json(bytes in json_like()) {
        assert_same_syntax(&bytes)?;
    }

    #[test]
    fn one_changed_byte_agrees_with_serde_json(
        text in legal_json(), at in any::<prop::sample::Index>(), byte in any::<u8>(),
    ) {
        let mut bytes = text.into_bytes();
        let at = at.index(bytes.len());
        bytes[at] = byte;
        assert_same_syntax(&bytes)?;
    }

    #[test]
    fn navigation_reads_the_same_values(text in legal_json()) {
        let mut scratch = KeyScratch::default();
        let document = Document::check(text.as_bytes(), &mut scratch).unwrap();
        let theirs: serde_json::Value = serde_json::from_str(&text).unwrap();
        prop_assert_eq!(rebuild(document.root()), theirs);
    }

    /// Any two spellings of one key are duplicates, wherever they are in the object.
    #[test]
    fn escaped_duplicates_are_found(
        key in "[a-z]{1,6}", others in prop::collection::btree_set("[A-Z]{1,6}", 0..6),
        escape in any::<prop::sample::Index>(),
    ) {
        let i = escape.index(key.len());
        let spelled = format!("{}\\u{:04x}{}", &key[..i], key.as_bytes()[i], &key[i + 1..]);
        let mut members = vec![format!("\"{key}\":1")];
        members.extend(others.iter().map(|k| format!("\"{k}\":1")));
        prop_assert_eq!(check(format!("{{{}}}", members.join(",")).as_bytes()), Ok(()));
        members.push(format!("\"{spelled}\":1"));
        let text = format!("{{{}}}", members.join(","));
        prop_assert_eq!(check(text.as_bytes()), Err(DocumentFault::DuplicateKey));
    }
}

#[test]
fn first_fault_in_byte_order_wins() {
    let deep = |n: usize| "[".repeat(n) + &"]".repeat(n);
    let depth = Err(DocumentFault::Scan(ScanFault::Depth));
    let syntax = Err(DocumentFault::Scan(ScanFault::Syntax));
    assert_eq!(check(deep(32).as_bytes()), Ok(()));
    assert_eq!(check(deep(33).as_bytes()), depth);
    assert_eq!(check(format!("{} x", deep(33)).as_bytes()), depth);
    assert_eq!(check(format!("[x,{}]", deep(33)).as_bytes()), syntax);
    // A duplicate key is a later phase, so any scan fault wins over it.
    assert_eq!(check(br#"{"a":1,"a":2} x"#), syntax);
    // Equal keys in different objects are fine.
    assert_eq!(check(br#"[{"a":{"a":1}},{"a":1}]"#), Ok(()));
}
