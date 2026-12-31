//! The normative output (Spec section 6).
//!
//! M1-B can only produce `run_error`, so only that shape exists. M1-C adds the others.

use std::io::{self, Write};

use serde::Serialize;

use crate::error::RunError;

#[derive(Serialize)]
struct RunErrorResult<'a> {
    result_version: u8,
    dataset_id: Option<&'a str>,
    status: &'static str,
    certified: bool,
    snapshot: SnapshotHashes,
    run_error_reason: &'static str,
    /// Always null for a run error, but the key is required.
    reconciliation: Option<()>,
    aggregates: Option<()>,
}

#[derive(Serialize)]
struct SnapshotHashes {
    manifest_sha256: Option<String>,
    input_sha256: Option<String>,
}

/// Writes one JSON object and a line feed. Every write error is returned, including the
/// flush, so the caller can never mistake partial output for a result.
pub fn write_run_error(out: &mut impl Write, error: &RunError) -> io::Result<()> {
    let result = RunErrorResult {
        result_version: 1,
        dataset_id: error.dataset_id.as_ref().map(|id| id.as_str()),
        status: "run_error",
        certified: false,
        snapshot: SnapshotHashes {
            manifest_sha256: error.manifest_sha256.map(|h| h.to_string()),
            input_sha256: error.input_sha256.map(|h| h.to_string()),
        },
        run_error_reason: error.reason.as_str(),
        reconciliation: None,
        aggregates: None,
    };
    serde_json::to_writer(&mut *out, &result)?;
    out.write_all(b"\n")?;
    out.flush()
}
