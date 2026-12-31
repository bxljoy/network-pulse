//! Compares what arrived with what the manifest planned (Spec section 5).
//!
//! Everything here needs the whole input. That is why [`reconcile`] takes a [`Snapshot`],
//! which exists only after end of file: no status can be computed from a partial read.

use crate::digest::{self, Hash32};
use crate::manifest::{LogicalEntry, Plan};
use crate::record::Observation;
use crate::snapshot::{Row, Snapshot};

/// What really happened to one attempt. It has the same shape as the plan, so comparing
/// the two is plain equality.
pub type Outcome = Plan;

#[derive(Debug, Clone, Copy)]
pub struct Attempt {
    pub raw_line_sha256: Hash32,
    pub outcome: Outcome,
}

/// One event ID that arrived with different business contents.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Conflict {
    pub event_id: Hash32,
    /// Sorted, without repeats.
    pub payload_hashes: Vec<Hash32>,
}

/// The status of a run that read both files. A run error is a `RunError` instead.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Status {
    Complete,
    Incomplete,
    Conflicted,
}

#[derive(Debug)]
pub struct Reconciliation {
    pub input_sha256_matched: bool,
    /// Entry `i` is delivery index `i`.
    pub attempts: Vec<Attempt>,
    /// One observation for each ID without a conflict, sorted by ID.
    pub canonical: Vec<Observation>,
    // Every list below is sorted and has no repeats.
    pub missing: Vec<Hash32>,
    pub unexpected: Vec<Hash32>,
    pub content_mismatches: Vec<Hash32>,
    pub out_of_range: Vec<Hash32>,
    pub conflicts: Vec<Conflict>,
}

/// `rows` are all the rows of `snapshot`, in delivery order.
pub fn reconcile(snapshot: &Snapshot, rows: &[Row]) -> Reconciliation {
    let manifest = &snapshot.manifest;
    let groups = Groups::of(rows);
    let canonical = groups.canonical;

    // Both sides are sorted by ID, so each lookup is a binary search.
    let expected = |id: &Hash32| -> Option<&LogicalEntry> {
        let found = manifest.logical.binary_search_by_key(id, |e| e.event_id);
        found.ok().map(|i| &manifest.logical[i])
    };
    let arrived = |id: &Hash32| canonical.binary_search_by_key(id, |o| o.event_id).is_ok();

    let missing = manifest
        .logical
        .iter()
        .map(|entry| entry.event_id)
        .filter(|id| !arrived(id))
        .collect();
    let mut unexpected = Vec::new();
    let mut content_mismatches = Vec::new();
    for observation in &canonical {
        match expected(&observation.event_id) {
            None => unexpected.push(observation.event_id),
            Some(entry) if entry.observation.content != observation.content => {
                content_mismatches.push(observation.event_id);
            }
            Some(_) => {}
        }
    }

    // Every valid version counts here, including those in conflict.
    let mut out_of_range: Vec<Hash32> = rows
        .iter()
        .filter_map(|row| row.outcome.ok())
        .filter(|o| {
            let start = o.content.interval_start();
            !start.is_some_and(|t| manifest.windows.contains(t))
        })
        .map(|o| o.event_id)
        .collect();
    out_of_range.sort_unstable();
    out_of_range.dedup();

    Reconciliation {
        input_sha256_matched: snapshot.input_sha256 == manifest.input_sha256,
        attempts: groups.attempts,
        canonical,
        missing,
        unexpected,
        content_mismatches,
        out_of_range,
        conflicts: groups.conflicts,
    }
}

impl Reconciliation {
    /// A conflict wins over every other difference.
    pub fn status(&self, snapshot: &Snapshot) -> Status {
        let planned = &snapshot.manifest.attempts;
        let attempts_match = planned.len() == self.attempts.len()
            && planned
                .iter()
                .zip(&self.attempts)
                .all(|(p, a)| p.raw_line_sha256 == a.raw_line_sha256 && p.plan == a.outcome);
        if !self.conflicts.is_empty() {
            Status::Conflicted
        } else if self.input_sha256_matched
            && attempts_match
            && self.missing.is_empty()
            && self.unexpected.is_empty()
            && self.content_mismatches.is_empty()
            && self.out_of_range.is_empty()
        {
            Status::Complete
        } else {
            Status::Incomplete
        }
    }
}

struct Groups {
    attempts: Vec<Attempt>,
    canonical: Vec<Observation>,
    conflicts: Vec<Conflict>,
}

impl Groups {
    /// Groups the valid rows by event ID across the whole file and decides each outcome.
    fn of(rows: &[Row]) -> Self {
        let mut attempts = Vec::with_capacity(rows.len());
        let mut valid = Vec::new();
        for (i, row) in rows.iter().enumerate() {
            attempts.push(Attempt {
                raw_line_sha256: row.raw_line_sha256,
                outcome: match row.outcome {
                    // Provisional. The group below may make it a duplicate or a conflict.
                    Ok(observation) => {
                        valid.push((i, observation));
                        Outcome::Valid(observation.event_id)
                    }
                    Err(reason) => Outcome::Invalid(reason),
                },
            });
        }
        // Equal IDs become neighbors, in delivery order.
        valid.sort_unstable_by_key(|(i, o)| (o.event_id, *i));

        let mut canonical = Vec::new();
        let mut conflicts = Vec::new();
        for group in valid.chunk_by(|(_, a), (_, b)| a.event_id == b.event_id) {
            let [(_, first), later @ ..] = group else {
                continue; // chunk_by never yields an empty group
            };
            let event_id = first.event_id;
            if later.iter().all(|(_, o)| o.content == first.content) {
                canonical.push(*first);
                for (i, _) in later {
                    attempts[*i].outcome = Outcome::Duplicate(event_id);
                }
            } else {
                for (i, _) in group {
                    attempts[*i].outcome = Outcome::Conflict(event_id);
                }
                let mut payload_hashes: Vec<Hash32> = group
                    .iter()
                    .map(|(_, o)| digest::payload_hash(&event_id, &o.content))
                    .collect();
                payload_hashes.sort_unstable();
                payload_hashes.dedup();
                conflicts.push(Conflict {
                    event_id,
                    payload_hashes,
                });
            }
        }
        Groups {
            attempts,
            canonical,
            conflicts,
        }
    }
}
