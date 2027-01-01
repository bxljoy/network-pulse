//! Rows that are inserted together, and how far they reach in each partition.

use std::collections::BTreeMap;
use std::time::{Duration, Instant};

use crate::message::{Classified, ObservationRow, RejectRow};

/// A batch closes one second after its first record, even if it is small.
const MAX_AGE: Duration = Duration::from_secs(1);

#[derive(Debug, Default)]
pub struct Batch {
    pub observations: Vec<ObservationRow>,
    pub rejects: Vec<RejectRow>,
    /// For each partition, the offset after the last record in this batch.
    pub next_offsets: BTreeMap<i32, i64>,
    opened: Option<Instant>,
}

impl Batch {
    pub fn push(&mut self, row: Classified, now: Instant) {
        let (partition, offset) = match &row {
            Classified::Observation(r) => (r.kafka_partition, r.kafka_offset),
            Classified::Reject(r) => (r.kafka_partition, r.kafka_offset),
        };
        self.next_offsets.insert(partition, offset + 1);
        self.opened.get_or_insert(now);
        match row {
            Classified::Observation(r) => self.observations.push(r),
            Classified::Reject(r) => self.rejects.push(r),
        }
    }

    pub fn len(&self) -> usize {
        self.observations.len() + self.rejects.len()
    }

    pub fn is_due(&self, max_rows: usize, now: Instant) -> bool {
        self.len() >= max_rows || self.opened.is_some_and(|t| now - t >= MAX_AGE)
    }

    /// Forgets the records of partitions that now belong to another consumer. They were never
    /// committed, so their new owner receives them again.
    pub fn remove(&mut self, partitions: &[i32]) {
        let lost = |p: &i32| partitions.contains(p);
        self.observations.retain(|r| !lost(&r.kafka_partition));
        self.rejects.retain(|r| !lost(&r.kafka_partition));
        self.next_offsets.retain(|p, _| !lost(p));
        if self.len() == 0 {
            self.opened = None;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn reject(partition: i32, offset: i64) -> Classified {
        Classified::Reject(RejectRow {
            kafka_topic: "t".into(),
            kafka_partition: partition,
            kafka_offset: offset,
            reason: "INVALID_JSON".into(),
            dataset_id: "ds".into(),
            run_id: "r".into(),
            delivery_index: Some(0),
            raw_line_sha256: None,
            raw_size: None,
            broker_time: 0,
        })
    }

    #[test]
    fn closes_by_size_or_age() {
        let start = Instant::now();
        let mut batch = Batch::default();
        assert!(
            !batch.is_due(1, start + MAX_AGE),
            "an empty batch is never due"
        );
        batch.push(reject(0, 4), start);
        batch.push(reject(0, 5), start + MAX_AGE / 2);
        assert!(batch.is_due(2, start));
        assert!(!batch.is_due(3, start + MAX_AGE / 2));
        assert!(
            batch.is_due(3, start + MAX_AGE),
            "age counts from the first record"
        );
        assert_eq!(batch.next_offsets, BTreeMap::from([(0, 6)]));
    }

    #[test]
    fn removes_only_the_lost_partitions() {
        let now = Instant::now();
        let mut batch = Batch::default();
        batch.push(reject(0, 4), now);
        batch.push(reject(1, 7), now);
        batch.remove(&[0]);
        assert_eq!(
            (batch.len(), &batch.next_offsets),
            (1, &BTreeMap::from([(1, 8)]))
        );
        batch.remove(&[1]);
        assert!(!batch.is_due(1, now + MAX_AGE));
    }
}
