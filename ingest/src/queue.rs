//! The consumer's end of the queue to the writer, and the rule for a full queue (section 6.5).
//!
//! The consumer thread must never wait here: if it stopped polling, Kafka would give its
//! partitions away. It must never drop a record either. So a record that does not fit goes
//! into a local list, in order, and the partitions are paused until the list is empty.

use std::collections::VecDeque;

use tokio::sync::mpsc::{Sender, error::TrySendError};

use crate::batch::Record;

pub struct Queue {
    /// `None` after `close`.
    sender: Option<Sender<Record>>,
    /// Records that did not fit, oldest first. Almost always empty.
    overflow: VecDeque<Record>,
    pub longest_overflow: usize,
}

impl Queue {
    pub fn new(sender: Sender<Record>) -> Self {
        Queue {
            sender: Some(sender),
            overflow: VecDeque::new(),
            longest_overflow: 0,
        }
    }

    pub fn push(&mut self, record: Record) {
        // Everything goes through the list. A new record can then never overtake an old one.
        self.overflow.push_back(record);
        self.refill();
        self.longest_overflow = self.longest_overflow.max(self.overflow.len());
    }

    /// Moves waiting records into the queue while there is space.
    pub fn refill(&mut self) {
        let Some(sender) = &self.sender else { return };
        while let Some(record) = self.overflow.pop_front() {
            match sender.try_send(record) {
                Ok(()) => {}
                // The error hands the record back, so it cannot get lost here.
                // `Closed` means that the writer has stopped. The consumer notices that at
                // its next look at the acknowledgements, and stops without a commit.
                Err(TrySendError::Full(record) | TrySendError::Closed(record)) => {
                    self.overflow.push_front(record);
                    return;
                }
            }
        }
    }

    /// Forgets waiting records of partitions that were taken away. They were never committed,
    /// so the next owner receives them.
    pub fn forget(&mut self, partitions: &[i32]) {
        let lost = |r: &Record| partitions.contains(&r.row.position().0);
        self.overflow.retain(|r| !lost(r));
    }

    /// Records in the queue, without the overflow.
    pub fn depth(&self) -> usize {
        let used = |s: &Sender<Record>| s.max_capacity() - s.capacity();
        self.sender.as_ref().map_or(0, used)
    }

    pub fn overflow(&self) -> usize {
        self.overflow.len()
    }

    /// From 90% on. The exact number is only policy: `push` is safe without it.
    pub fn should_pause(&self) -> bool {
        !self.overflow.is_empty() || self.depth() * 10 >= self.capacity() * 9
    }

    /// Below 50%. The distance to 90% avoids switching back and forth all the time.
    pub fn may_resume(&self) -> bool {
        self.overflow.is_empty() && self.depth() * 2 < self.capacity()
    }

    /// Tells the writer that nothing more will come. It still gets all that is queued.
    pub fn close(&mut self) {
        if self.overflow.is_empty() {
            self.sender = None;
        }
    }

    fn capacity(&self) -> usize {
        self.sender.as_ref().map_or(1, Sender::max_capacity)
    }
}

#[cfg(test)]
mod tests {
    use tokio::sync::mpsc;

    use super::*;
    use crate::batch::tests::record;

    #[test]
    fn a_full_queue_keeps_every_record_in_order() {
        let (sender, mut receiver) = mpsc::channel(2);
        let mut queue = Queue::new(sender);
        for offset in 0..5 {
            queue.push(record(0, 1, offset));
        }
        queue.push(record(1, 2, 0));
        assert_eq!((queue.depth(), queue.overflow()), (2, 4));
        assert!(queue.should_pause() && !queue.may_resume());
        queue.close();
        assert!(queue.sender.is_some(), "not while records are waiting");

        queue.forget(&[1]);
        let mut seen = vec![];
        while let Ok(r) = receiver.try_recv() {
            seen.push(r.row.position());
            if seen.len() == 1 {
                queue.push(record(0, 1, 5)); // arrives while others still wait
            }
            queue.refill();
        }
        assert_eq!(seen, (0..6).map(|o| (0, o)).collect::<Vec<_>>());
        assert!(!queue.should_pause() && queue.may_resume());
        assert_eq!(queue.longest_overflow, 4);
    }
}
