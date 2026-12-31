//! Shared access to the frozen fixtures. The expected values come from the approved
//! `expected.json` files, never from the code under test.
#![allow(dead_code)] // each test binary uses only some of these helpers

use std::cell::Cell;
use std::fs;
use std::io::{self, Cursor, Read};
use std::path::{Path, PathBuf};
use std::rc::Rc;

use np_engine::cli;
use np_engine::digest::Hash32;
use np_engine::error::RunError;
use np_engine::record::{Observation, RowReason};
use np_engine::snapshot::{self, Row, Snapshot};
use np_engine::source::{FileSource, Source};
use proptest::test_runner::{Config, FileFailurePersistence, RngSeed};
use serde_json::Value;

pub fn curated() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../tests/fixtures/curated")
}

/// A frozen case whose files are committed (not built from a recipe).
pub struct Case {
    pub id: String,
    meta: Value,
    dir: PathBuf,
}

impl Case {
    pub fn open(id: &str) -> Case {
        let dir = curated().join(id);
        let meta = json(&fs::read(dir.join("case.json")).unwrap());
        Case {
            id: id.to_owned(),
            meta,
            dir,
        }
    }

    /// The IDs of the recipe cases that must end in a run error. Their files are built when
    /// they are needed, so only their hashes are committed.
    pub fn failing_recipes() -> Vec<String> {
        let mut ids: Vec<String> = fs::read_dir(curated())
            .unwrap()
            .map(|e| Case::open(e.unwrap().file_name().to_str().unwrap()))
            .filter(|c| c.meta["mode"] == "evaluator_result" && c.meta["recipe"].is_string())
            .filter(|c| c.meta["expected_exit"] == 4)
            .map(|c| c.id)
            .collect();
        ids.sort();
        ids
    }

    /// Every committed `evaluator_result` case.
    pub fn all() -> Vec<Case> {
        let mut ids: Vec<String> = fs::read_dir(curated())
            .unwrap()
            .map(|e| e.unwrap().file_name().into_string().unwrap())
            .collect();
        ids.sort();
        ids.iter()
            .map(|id| Case::open(id))
            .filter(|c| c.meta["mode"] == "evaluator_result" && c.meta["files"].is_object())
            .collect()
    }

    fn path(&self, name: &str) -> PathBuf {
        self.dir.join(self.meta["files"][name].as_str().unwrap())
    }

    pub fn source(&self) -> FileSource {
        FileSource {
            manifest: self.path("manifest"),
            input: self.path("input"),
        }
    }

    pub fn manifest(&self) -> Vec<u8> {
        fs::read(self.path("manifest")).unwrap()
    }

    pub fn input(&self) -> Vec<u8> {
        fs::read(self.path("input")).unwrap()
    }

    pub fn expected(&self) -> Value {
        json(&fs::read(self.path("expected")).unwrap())
    }

    /// The line index of a labelled row.
    pub fn label(&self, name: &str) -> usize {
        self.meta["labels"][name].as_u64().unwrap() as usize
    }

    pub fn read(&self) -> (Vec<Row>, Result<Snapshot, Box<RunError>>) {
        let mut rows = Vec::new();
        let end = snapshot::read(&mut self.source(), |row| rows.push(row));
        (rows, end)
    }

    /// The outcome of one labelled row.
    pub fn row(&self, label: &str) -> Result<Observation, RowReason> {
        self.read().0[self.label(label)].outcome
    }

    /// The frozen `actual` side of every attempt.
    pub fn expected_rows(&self) -> Vec<ExpectedRow> {
        let expected = self.expected();
        let attempts = expected["reconciliation"]["attempts"].as_array().unwrap();
        attempts
            .iter()
            .map(|a| &a["actual"])
            .filter(|actual| !actual.is_null()) // planned but not delivered
            .map(|actual| ExpectedRow {
                sha256: text(&actual["raw_line_sha256"]).unwrap(),
                reason: text(&actual["reason"]),
                event_id: text(&actual["event_id"]),
            })
            .collect()
    }

    /// Checks every row's digest, reason and event ID, and both file hashes.
    ///
    /// Whether a good row is VALID, DUPLICATE or CONFLICT is decided by M1-C, so here
    /// they all just have to be accepted with the right ID.
    pub fn check_rows(&self) {
        let (rows, end) = self.read();
        let end = end.unwrap_or_else(|e| panic!("{}: {e}", self.id));
        let want = self.expected_rows();
        assert_eq!(rows.len(), want.len(), "{}: attempt count", self.id);
        assert_eq!(end.records, want.len(), "{}: record count", self.id);
        for (i, (row, want)) in rows.iter().zip(&want).enumerate() {
            assert_eq!(row.index, i);
            assert_eq!(&ExpectedRow::of(row), want, "{} row {i}", self.id);
        }
        let snapshot = &self.expected()["snapshot"];
        assert_eq!(
            snapshot["input_sha256"],
            end.input_sha256.to_string(),
            "{}",
            self.id
        );
        assert_eq!(
            snapshot["manifest_sha256"],
            end.manifest_sha256.to_string(),
            "{}",
            self.id
        );
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct ExpectedRow {
    pub sha256: String,
    pub reason: Option<String>,
    pub event_id: Option<String>,
}

impl ExpectedRow {
    pub fn of(row: &Row) -> Self {
        ExpectedRow {
            sha256: row.raw_line_sha256.to_string(),
            reason: row.outcome.err().map(|r| r.as_str().to_owned()),
            event_id: row.outcome.ok().map(|o| o.event_id.to_string()),
        }
    }
}

pub fn json(bytes: &[u8]) -> Value {
    serde_json::from_slice(bytes).unwrap()
}

fn text(value: &Value) -> Option<String> {
    value.as_str().map(str::to_owned)
}

pub fn sha256(bytes: &[u8]) -> String {
    Hash32::of(bytes).to_string()
}

/// Runs the evaluator and returns the exit code, stdout and stderr.
pub fn evaluate<S: Source>(source: &mut S) -> (u8, Vec<u8>, Vec<u8>) {
    let (mut out, mut err) = (Vec::new(), Vec::new());
    let code = cli::evaluate(source, &mut out, &mut err);
    (code, out, err)
}

/// What a program did with a [`Probe`]. Shared by `Rc`, because the reader itself is
/// moved into the code under test.
#[derive(Default)]
pub struct Counts {
    /// All `read` calls.
    pub calls: Cell<usize>,
    /// How many bytes had been delivered when the last call began.
    pub last_call_at: Cell<u64>,
    pub delivered: Cell<u64>,
}

/// A reader that counts calls and returns at most `step` bytes at a time.
pub struct Probe<R> {
    inner: R,
    step: usize,
    counts: Rc<Counts>,
}

impl<R: Read> Probe<R> {
    pub fn new(inner: R, step: usize) -> (Self, Rc<Counts>) {
        let counts = Rc::new(Counts::default());
        (
            Probe {
                inner,
                step,
                counts: Rc::clone(&counts),
            },
            counts,
        )
    }
}

impl<R: Read> Read for Probe<R> {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        self.counts.calls.set(self.counts.calls.get() + 1);
        self.counts.last_call_at.set(self.counts.delivered.get());
        let most = buf.len().min(self.step);
        let n = self.inner.read(&mut buf[..most])?;
        self.counts
            .delivered
            .set(self.counts.delivered.get() + n as u64);
        Ok(n)
    }
}

/// A source backed by any two readers, which also counts input opens.
pub struct Fake<M, I> {
    pub manifest: Option<M>,
    pub input: Option<I>,
    pub input_opens: usize,
}

impl<M: Read, I: Read> Fake<M, I> {
    pub fn new(manifest: M, input: I) -> Self {
        Fake {
            manifest: Some(manifest),
            input: Some(input),
            input_opens: 0,
        }
    }
}

impl<M: Read, I: Read> Source for Fake<M, I> {
    type Manifest = M;
    type Input = I;

    fn open_manifest(&mut self) -> io::Result<(M, Option<u64>)> {
        // `None` stands for a file that is missing.
        let manifest = self.manifest.take().ok_or(io::ErrorKind::NotFound)?;
        Ok((manifest, None))
    }

    fn open_input(&mut self) -> io::Result<I> {
        self.input_opens += 1;
        self.input
            .take()
            .ok_or_else(|| io::Error::other("opened twice"))
    }
}

/// Delivers `bytes`, then fails instead of reporting end of file.
pub fn fails_after(bytes: Vec<u8>) -> impl Read {
    struct Broken;
    impl Read for Broken {
        fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
            Err(io::Error::other("injected"))
        }
    }
    Cursor::new(bytes).chain(Broken)
}

/// The seed is fixed, so a run is repeatable. To explore other inputs, or to replay a
/// reported seed, set `PROPTEST_RNG_SEED`; `PROPTEST_CASES` sets the number of cases.
pub fn proptest_config(cases: u32) -> Config {
    let mut config = Config::default(); // reads the PROPTEST_* variables
    if config.rng_seed == RngSeed::Random {
        config.rng_seed = RngSeed::Fixed(20_261_231);
    }
    if std::env::var_os("PROPTEST_CASES").is_none() {
        config.cases = cases;
    }
    assert!(config.cases > 0, "PROPTEST_CASES=0 would test nothing");
    // A failure is saved in `tests/<test file>.regressions` and tried first in later runs.
    // Commit that file together with the fix (plan section 8).
    config.failure_persistence = Some(Box::new(FileFailurePersistence::WithSource("regressions")));
    config
}
