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
//!
//! **Generations.** A partition can be lost and regained while its old records are still in
//! the queue. Kafka then starts again at the committed offset, and an old acknowledgement
//! would describe a different sequence of records. So each assignment of a partition gets a
//! number that is never used again, and an acknowledgement with an old number is ignored.

use std::collections::BTreeMap;
use std::time::{Duration, Instant};

use crate::batch::Reached;
use crate::failure::Failure;

const COMMIT_RETRY: Duration = Duration::from_secs(1);

#[derive(Debug)]
struct Partition {
    generation: u64,
    /// `None` until something happens in this assignment.
    received_next: Option<i64>,
    stored_next: Option<i64>,
    committed_next: Option<i64>,
}

impl Partition {
    /// The offset that a commit must reach before everything received counts as finished.
    fn open(&self) -> Option<i64> {
        self.received_next
            .filter(|_| self.received_next > self.committed_next)
    }
}

/// The state of the partitions this consumer owns now.
#[derive(Debug, Default)]
pub struct Progress {
    partitions: BTreeMap<i32, Partition>,
    /// Only ever increases, so no two assignments share a number.
    last_generation: u64,
    /// The one commit that Kafka has not answered yet.
    commit: Option<Reached>,
    retry_after: Option<Instant>,
    /// Partitions that were taken away with open work, and how far that work reached.
    left_open: BTreeMap<i32, i64>,
}

impl Progress {
    /// Each named partition starts fresh: Kafka continues at the committed offset, whoever
    /// committed it. Partitions that are not named keep everything.
    pub fn assign(&mut self, partitions: &[i32]) {
        for &p in partitions {
            self.last_generation += 1;
            let fresh = Partition {
                generation: self.last_generation,
                received_next: None,
                stored_next: None,
                committed_next: None,
            };
            self.partitions.insert(p, fresh);
        }
    }

    /// Their next owner receives open records again. We still remember them: losing a partition
    /// does not finish its work.
    pub fn revoke(&mut self, partitions: &[i32]) {
        for p in partitions {
            if let Some(next) = self.partitions.remove(p).and_then(|state| state.open()) {
                let reached = self.left_open.entry(*p).or_insert(next);
                *reached = next.max(*reached);
            }
        }
    }

    pub fn generations(&self) -> BTreeMap<i32, u64> {
        let pairs = self.partitions.iter().map(|(p, s)| (*p, s.generation));
        pairs.collect()
    }

    /// Returns the generation that the record belongs to.
    ///
    /// Kafka promises rising offsets within an assignment; gaps are allowed. If that ever
    /// fails, committing would be unsafe, so the program stops.
    pub fn received(&mut self, partition: i32, offset: i64) -> Result<u64, Failure> {
        let Some(state) = self.partitions.get_mut(&partition) else {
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
        Ok(state.generation)
    }

    /// Applies an acknowledgement: both inserts succeeded for everything in it.
    pub fn stored(&mut self, reached: &Reached) {
        for (state, next) in self.current(reached) {
            state.stored_next = Some(next);
        }
    }

    /// What to commit now, if anything. It counts as outstanding until `commit_answered`.
    ///
    /// This is asked on every turn of the loop, so a failed commit is repeated even if no
    /// new record ever arrives.
    pub fn start_commit(&mut self, now: Instant) -> Option<BTreeMap<i32, i64>> {
        if self.commit.is_some() || self.retry_after.is_some_and(|t| now < t) {
            return None;
        }
        let due: Reached = self
            .partitions
            .iter()
            .filter(|(_, s)| s.stored_next > s.committed_next)
            .filter_map(|(p, s)| s.stored_next.map(|next| ((*p, s.generation), next)))
            .collect();
        if due.is_empty() {
            return None;
        }
        let offsets = due.iter().map(|((p, _), next)| (*p, *next)).collect();
        self.commit = Some(due);
        Some(offsets)
    }

    /// After a failure nothing moves, so the next attempt takes the newest `stored_next`.
    pub fn commit_answered(&mut self, success: bool, now: Instant) {
        let Some(reached) = self.commit.take() else {
            return;
        };
        if success {
            self.retry_after = None;
            for (state, next) in self.current(&reached) {
                state.committed_next = Some(next);
            }
        } else {
            self.retry_after = Some(now + COMMIT_RETRY);
        }
    }

    pub fn committed(&self, partition: i32) -> Option<i64> {
        self.partitions.get(&partition)?.committed_next
    }

    /// True when a commit is outstanding or still has to be made.
    pub fn is_committing(&self) -> bool {
        let due = |s: &Partition| s.stored_next > s.committed_next;
        self.commit.is_some() || self.partitions.values().any(due)
    }

    /// Everything ever received for which we have seen no commit: for each partition, the
    /// offset that the group's committed offset must reach. Empty means that all is done.
    ///
    /// Work on a lost partition may have been finished by its next owner. Only Kafka can tell.
    pub fn unconfirmed(&self) -> BTreeMap<i32, i64> {
        let mut wanted = self.left_open.clone();
        wanted.retain(|p, next| self.committed(*p) < Some(*next));
        for (p, state) in &self.partitions {
            if let Some(next) = state.open() {
                let reached = wanted.entry(*p).or_insert(next);
                *reached = next.max(*reached);
            }
        }
        wanted
    }

    /// The entries that describe a current assignment. All others are old news.
    fn current<'a>(
        &'a mut self,
        reached: &'a Reached,
    ) -> impl Iterator<Item = (&'a mut Partition, i64)> {
        self.partitions.iter_mut().filter_map(|(p, state)| {
            let next = reached.get(&(*p, state.generation))?;
            Some((state, *next))
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn commit(progress: &mut Progress, now: Instant) -> BTreeMap<i32, i64> {
        progress.start_commit(now).unwrap_or_default()
    }

    #[test]
    fn only_stored_offsets_are_committed() {
        let now = Instant::now();
        let mut progress = Progress::default();
        progress.assign(&[0, 1]);
        for offset in [10, 11, 15] {
            progress.received(0, offset).unwrap(); // 12 to 14 are a gap, which is legal
        }
        assert!(
            progress.start_commit(now).is_none(),
            "received is not stored"
        );
        progress.stored(&Reached::from([((0, 1), 16)]));
        assert_eq!(progress.unconfirmed(), BTreeMap::from([(0, 16)]));
        assert_eq!(commit(&mut progress, now), BTreeMap::from([(0, 16)]));
        assert!(progress.start_commit(now).is_none(), "one at a time");
        progress.commit_answered(true, now);
        assert!(progress.start_commit(now).is_none(), "nothing new");
        assert!(progress.unconfirmed().is_empty() && !progress.is_committing());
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

    /// AC8: no new record arrives, and the commit is still repeated.
    #[test]
    fn a_failed_commit_is_repeated() {
        let now = Instant::now();
        let mut progress = Progress::default();
        progress.assign(&[0]);
        progress.received(0, 5).unwrap();
        progress.stored(&Reached::from([((0, 1), 6)]));
        assert_eq!(commit(&mut progress, now), BTreeMap::from([(0, 6)]));
        progress.commit_answered(false, now);
        assert!(progress.start_commit(now).is_none(), "not at once");
        assert!(progress.is_committing(), "but it is not forgotten");
        let later = now + COMMIT_RETRY;
        assert_eq!(commit(&mut progress, later), BTreeMap::from([(0, 6)]));
    }

    /// AC7: partition 0 is lost and regained; partition 1 is kept all the time.
    #[test]
    fn an_old_acknowledgement_counts_only_for_partitions_that_were_kept() {
        let now = Instant::now();
        let mut progress = Progress::default();
        progress.assign(&[0, 1]); // generations 1 and 2
        progress.received(0, 5).unwrap();
        progress.received(1, 5).unwrap();
        progress.revoke(&[0]);
        progress.assign(&[0]); // generation 3
        // It starts again at the committed offset, so a lower one is legal.
        assert_eq!(progress.received(0, 2).unwrap(), 3);
        // The batch from before the rebalance is acknowledged only now.
        progress.stored(&Reached::from([((0, 1), 6), ((1, 2), 6)]));
        assert_eq!(commit(&mut progress, now), BTreeMap::from([(1, 6)]));

        // The same for an answer to a commit: 0 is lost again while it is on the way.
        progress.commit_answered(true, now);
        progress.stored(&Reached::from([((0, 3), 3)]));
        assert_eq!(commit(&mut progress, now), BTreeMap::from([(0, 3)]));
        progress.revoke(&[0]);
        progress.assign(&[0]); // generation 4
        progress.commit_answered(true, now);
        assert_eq!(
            (progress.committed(0), progress.committed(1)),
            (None, Some(6))
        );
        assert_eq!(progress.generations(), BTreeMap::from([(0, 4), (1, 2)]));
    }

    /// Review finding B1: with no partitions left, "everything" looked finished.
    #[test]
    fn losing_a_partition_does_not_finish_its_work() {
        let now = Instant::now();
        let mut progress = Progress::default();
        progress.assign(&[0, 1]); // generations 1 and 2
        progress.received(0, 8).unwrap();
        progress.received(1, 3).unwrap();
        progress.stored(&Reached::from([((1, 2), 4)]));
        progress.start_commit(now).unwrap();
        progress.commit_answered(true, now);
        progress.revoke(&[0, 1]);
        let open = BTreeMap::from([(0, 9)]);
        assert_eq!(progress.unconfirmed(), open, "1 was committed, 0 was not");

        progress.assign(&[0]); // generation 3
        assert_eq!(
            progress.unconfirmed(),
            open,
            "having it back changes nothing"
        );
        progress.received(0, 8).unwrap();
        progress.stored(&Reached::from([((0, 3), 9)]));
        assert_eq!(progress.unconfirmed(), open, "stored is not committed");
        progress.start_commit(now).unwrap();
        progress.commit_answered(true, now);
        assert!(progress.unconfirmed().is_empty());
    }
}
