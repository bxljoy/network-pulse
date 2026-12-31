//! Turns a fully read snapshot into a verdict.

use crate::aggregate::{self, Bucket, Overflow};
use crate::error::{RunError, RunErrorReason};
use crate::reconcile::{self, Reconciliation, Status};
use crate::snapshot::{self, Row, Snapshot};
use crate::source::Source;

#[derive(Debug)]
pub struct Evaluation {
    pub snapshot: Snapshot,
    pub reconciliation: Reconciliation,
    pub verdict: Verdict,
}

/// Aggregates sit inside `Complete`, so no other status can carry them by mistake.
#[derive(Debug)]
pub enum Verdict {
    Complete(Vec<Bucket>),
    Incomplete,
    Conflicted,
}

/// Reads both files to the end, then evaluates them.
pub fn evaluate<S: Source>(source: &mut S) -> Result<Evaluation, Box<RunError>> {
    let mut rows = Vec::new();
    let snapshot = snapshot::read(source, |row| rows.push(row))?;
    judge(snapshot, &rows)
}

fn judge(snapshot: Snapshot, rows: &[Row]) -> Result<Evaluation, Box<RunError>> {
    let reconciliation = reconcile::reconcile(&snapshot, rows);
    let verdict = match reconciliation.status(&snapshot) {
        Status::Complete => {
            let contents = reconciliation.canonical.iter().map(|o| &o.content);
            let buckets = aggregate::aggregate(&snapshot.manifest.windows, contents)
                .map_err(|overflow| Box::new(arithmetic_error(&snapshot, overflow)))?;
            Verdict::Complete(buckets)
        }
        Status::Incomplete => Verdict::Incomplete,
        Status::Conflicted => Verdict::Conflicted,
    };
    Ok(Evaluation {
        snapshot,
        reconciliation,
        verdict,
    })
}

/// Both files were read to the end, so both hashes are facts and stay in the result.
pub fn arithmetic_error(snapshot: &Snapshot, _: Overflow) -> RunError {
    RunError {
        reason: RunErrorReason::ArithmeticError,
        dataset_id: Some(snapshot.manifest.dataset_id),
        manifest_sha256: Some(snapshot.manifest_sha256),
        input_sha256: Some(snapshot.input_sha256),
    }
}
