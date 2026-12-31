//! Run-level failures. Row problems are not errors; see [`crate::record::RowReason`].

use std::fmt;

use crate::digest::Hash32;
use crate::domain::Identifier;

/// `run_error_reason` in the result.
///
/// ARITHMETIC_ERROR joins in M1-C, together with the first code that can cause it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RunErrorReason {
    ManifestIo,
    ManifestInvalid,
    InputIo,
    ResourceLimit,
}

impl RunErrorReason {
    pub fn as_str(self) -> &'static str {
        match self {
            RunErrorReason::ManifestIo => "MANIFEST_IO",
            RunErrorReason::ManifestInvalid => "MANIFEST_INVALID",
            RunErrorReason::InputIo => "INPUT_IO",
            RunErrorReason::ResourceLimit => "RESOURCE_LIMIT",
        }
    }
}

/// A run that ended early, with only the facts that were established before it did.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RunError {
    pub reason: RunErrorReason,
    /// Set only once the manifest has been accepted.
    pub dataset_id: Option<Identifier>,
    /// Set only if the whole manifest was read.
    pub manifest_sha256: Option<Hash32>,
    /// Set only if the whole input was read. Nothing in M1-B fails after that point.
    pub input_sha256: Option<Hash32>,
}

impl fmt::Display for RunError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.reason.as_str())
    }
}

impl std::error::Error for RunError {}
