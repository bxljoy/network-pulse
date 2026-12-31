//! Reads one snapshot in the fixed order: all of the manifest, then the input.

use crate::digest::Hash32;
use crate::error::{RunError, RunErrorReason};
use crate::framing::{Framer, FramingError, Step};
use crate::manifest::{self, Manifest, ManifestFault, ReadFault};
use crate::record::{self, Observation, RowReason};
use crate::scan::KeyScratch;
use crate::source::Source;

/// One physical record after validation.
#[derive(Debug, Clone, Copy)]
pub struct Row {
    pub index: usize,
    pub raw_line_sha256: Hash32,
    pub outcome: Result<Observation, RowReason>,
}

/// Facts that hold only after both files were read to the end.
#[derive(Debug)]
pub struct Snapshot {
    pub manifest: Manifest,
    pub manifest_sha256: Hash32,
    pub input_sha256: Hash32,
    pub records: usize,
}

/// Validates the manifest, then streams every record to `on_row`.
///
/// An error means the rows seen so far are not a complete input and must be discarded.
pub fn read<S: Source>(source: &mut S, on_row: impl FnMut(Row)) -> Result<Snapshot, Box<RunError>> {
    let (manifest, manifest_sha256) = read_manifest(source)?;
    // Only now may the input be opened.
    read_input(source, &manifest, on_row)
        .map_err(|reason| {
            Box::new(RunError {
                reason,
                dataset_id: Some(manifest.dataset_id),
                manifest_sha256: Some(manifest_sha256),
                input_sha256: None,
            })
        })
        .map(|(input_sha256, records)| Snapshot {
            manifest,
            manifest_sha256,
            input_sha256,
            records,
        })
}

fn read_manifest<S: Source>(source: &mut S) -> Result<(Manifest, Hash32), Box<RunError>> {
    let fail = |reason, manifest_sha256| {
        Box::new(RunError {
            reason,
            dataset_id: None,
            manifest_sha256,
            input_sha256: None,
        })
    };
    let (reader, size) = source
        .open_manifest()
        .map_err(|_| fail(RunErrorReason::ManifestIo, None))?;
    let bytes = manifest::read(reader, size).map_err(|fault| match fault {
        ReadFault::Limit => fail(RunErrorReason::ResourceLimit, None),
        ReadFault::Io(_) => fail(RunErrorReason::ManifestIo, None),
    })?;
    let sha256 = Hash32::of(&bytes);
    let manifest = manifest::parse(&bytes).map_err(|fault| match fault {
        ManifestFault::Invalid => fail(RunErrorReason::ManifestInvalid, Some(sha256)),
        ManifestFault::Limit => fail(RunErrorReason::ResourceLimit, Some(sha256)),
    })?;
    // `bytes` is dropped here. The typed manifest borrows nothing from it.
    Ok((manifest, sha256))
}

fn read_input<S: Source>(
    source: &mut S,
    manifest: &Manifest,
    mut on_row: impl FnMut(Row),
) -> Result<(Hash32, usize), RunErrorReason> {
    let reader = source.open_input().map_err(|_| RunErrorReason::InputIo)?;
    let mut framer = Framer::new(reader);
    let mut scratch = KeyScratch::default();
    loop {
        let step = framer.next_record().map_err(|e| match e {
            FramingError::Limit => RunErrorReason::ResourceLimit,
            FramingError::Io(_) => RunErrorReason::InputIo,
        })?;
        match step {
            Step::Record(r) => on_row(Row {
                index: r.index,
                raw_line_sha256: r.sha256,
                outcome: record::validate(r.content, &manifest.dataset_id, &mut scratch),
            }),
            Step::End {
                input_sha256,
                records,
            } => return Ok((input_sha256, records)),
        }
    }
}
