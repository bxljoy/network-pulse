//! Which offsets are safe to commit. Plain data, with no Kafka inside, so it is easy to test.
//!
//! A committed offset means "everything before this is stored". For each partition:
//!
//! ```text
//! committed_next  <=  stored_next  <=  received_next
//! confirmed by        in both          handed over
//! Kafka               tables           by Kafka
//! ```
//!
//! Only `stored_next` is ever committed.

use std::collections::BTreeMap;

use crate::failure::Failure;

#[derive(Debug, Default)]
struct Partition {
    /// `None` until something happens in this assignment.
    received_next: Option<i64>,
    stored_next: Option<i64>,
    committed_next: Option<i64>,
}

/// The state of the partitions this consumer owns now.
#[derive(Debug, Default)]
pub struct Progress(BTreeMap<i32, Partition>);

impl Progress {
    /// A new assignment starts fresh: Kafka continues at the committed offset, whoever
    /// committed it. Partitions that are not named keep their state.
    pub fn assign(&mut self, partitions: &[i32]) {
        for &p in partitions {
            self.0.insert(p, Partition::default());
        }
    }

    pub fn revoke(&mut self, partitions: &[i32]) {
        for p in partitions {
            self.0.remove(p);
        }
    }

    /// Kafka promises rising offsets within an assignment; gaps are allowed. If that ever
    /// fails, committing would be unsafe, so the program stops.
    pub fn received(&mut self, partition: i32, offset: i64) -> Result<(), Failure> {
        let Some(state) = self.0.get_mut(&partition) else {
            return Err(Failure::Broken(format!(
                "a record from partition {partition}, which is not assigned"
            )));
        };
        if state.received_next.is_some_and(|next| offset < next) {
            return Err(Failure::Broken(format!(
                "offset {offset} of partition {partition} arrived out of order"
            )));
        }
        state.received_next = Some(offset + 1);
        Ok(())
    }

    /// Call this only after the inserts into both tables succeeded.
    pub fn stored(&mut self, next_offsets: &BTreeMap<i32, i64>) {
        for (p, next) in next_offsets {
            if let Some(state) = self.0.get_mut(p) {
                state.stored_next = Some(*next);
            }
        }
    }

    /// What should be committed now. It stays due until `committed` confirms it, so a failed
    /// commit is repeated even if no new record ever arrives.
    pub fn due(&self) -> BTreeMap<i32, i64> {
        self.0
            .iter()
            .filter(|(_, s)| s.stored_next > s.committed_next)
            .filter_map(|(p, s)| s.stored_next.map(|next| (*p, next)))
            .collect()
    }

    pub fn committed(&mut self, offsets: &BTreeMap<i32, i64>) {
        for (p, next) in offsets {
            if let Some(state) = self.0.get_mut(p) {
                state.committed_next = Some(*next);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_stored_offsets_become_due() {
        let mut progress = Progress::default();
        progress.assign(&[0, 1]);
        for offset in [10, 11, 15] {
            progress.received(0, offset).unwrap(); // 12 to 14 are a gap, which is legal
        }
        assert!(progress.due().is_empty(), "received is not stored");
        progress.stored(&BTreeMap::from([(0, 16)]));
        let due = BTreeMap::from([(0, 16)]);
        assert_eq!(progress.due(), due);
        assert_eq!(progress.due(), due, "due until the commit is confirmed");
        progress.committed(&due);
        assert!(progress.due().is_empty());
    }

    #[test]
    fn offsets_must_rise() {
        let mut progress = Progress::default();
        assert!(progress.received(0, 0).is_err(), "not assigned");
        progress.assign(&[0]);
        progress.received(0, 5).unwrap();
        assert!(progress.received(0, 5).is_err());
        assert!(progress.received(0, 4).is_err());
    }

    #[test]
    fn a_rebalance_changes_only_the_named_partitions() {
        let mut progress = Progress::default();
        progress.assign(&[0, 1]);
        progress.received(0, 5).unwrap();
        progress.received(1, 5).unwrap();
        progress.stored(&BTreeMap::from([(0, 6), (1, 6)]));
        progress.revoke(&[0]);
        assert_eq!(progress.due(), BTreeMap::from([(1, 6)]));
        // Regained: it starts again at the committed offset, so a lower one is legal.
        progress.assign(&[0]);
        progress.received(0, 2).unwrap();
        assert_eq!(progress.due(), BTreeMap::from([(1, 6)]));
    }
}
