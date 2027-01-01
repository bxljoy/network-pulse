//! Rows that are inserted together, and how far they reach in each partition.

use std::collections::BTreeMap;

use crate::failure::Failure;
use crate::message::{Classified, ObservationRow, RejectRow};

/// For each partition and generation, the offset after the last record.
///
/// The generation is part of the key because one batch can hold records from before *and*
/// after a partition was lost and regained. Those are two separate stories.
pub type Reached = BTreeMap<(i32, u64), i64>;

/// A validated message on its way to the writer.
#[derive(Debug, Clone)]
pub struct Record {
    /// Which assignment of its partition it came from (see `progress`).
    pub generation: u64,
    pub row: Classified,
}

/// What the writer tells the consumer after both inserts succeeded.
#[derive(Debug, Clone, Default)]
pub struct Ack {
    pub reached: Reached,
    pub rows: usize,
    pub newest_broker_time: i64,
}

#[derive(Debug, Default)]
pub struct Batch {
    pub observations: Vec<ObservationRow>,
    pub rejects: Vec<RejectRow>,
    reached: Reached,
    newest_broker_time: i64,
}

impl Batch {
    /// The order is checked here once more, at the far end of the queue: an acknowledgement
    /// is only safe if nothing was overtaken on the way.
    pub fn push(&mut self, record: Record) -> Result<(), Failure> {
        let (partition, offset) = record.row.position();
        let key = (partition, record.generation);
        if self.reached.get(&key).is_some_and(|next| offset < *next) {
            return Err(Failure::Broken(format!(
                "offset {offset} of partition {partition} reached the writer out of order"
            )));
        }
        self.reached.insert(key, offset + 1);
        self.newest_broker_time = self.newest_broker_time.max(record.row.broker_time());
        match record.row {
            Classified::Observation(r) => self.observations.push(r),
            Classified::Reject(r) => self.rejects.push(r),
        }
        Ok(())
    }

    pub fn len(&self) -> usize {
        self.observations.len() + self.rejects.len()
    }

    /// Takes the batch by value: after this there is nothing left to insert by mistake.
    pub fn into_ack(self) -> Ack {
        Ack {
            rows: self.len(),
            reached: self.reached,
            newest_broker_time: self.newest_broker_time,
        }
    }
}

#[cfg(test)]
pub mod tests {
    use super::*;

    pub fn record(partition: i32, generation: u64, offset: i64) -> Record {
        let row = Classified::Reject(RejectRow {
            kafka_topic: "t".into(),
            kafka_partition: partition,
            kafka_offset: offset,
            reason: "INVALID_JSON".into(),
            dataset_id: "ds".into(),
            run_id: "r".into(),
            delivery_index: Some(0),
            raw_line_sha256: None,
            raw_size: None,
            broker_time: offset,
        });
        Record { generation, row }
    }

    #[test]
    fn generations_of_one_partition_stay_apart() {
        let mut batch = Batch::default();
        for r in [record(0, 1, 7), record(0, 1, 9), record(0, 2, 7)] {
            batch.push(r).unwrap();
        }
        assert!(batch.push(record(0, 2, 7)).is_err(), "not rising");
        let ack = batch.into_ack();
        assert_eq!(ack.reached, Reached::from([((0, 1), 10), ((0, 2), 8)]));
        assert_eq!((ack.rows, ack.newest_broker_time), (3, 9));
    }
}
