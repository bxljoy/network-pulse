//! The writer task: collects records into batches and stores them. It never touches Kafka.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::time::Duration;

use serde_json::json;
use tokio::sync::{mpsc, watch};
use tokio::time::{Instant, sleep, timeout_at};

use crate::batch::{Ack, Batch, Record};
use crate::crash;
use crate::failure::Failure;
use crate::log;
use crate::metrics::Metrics;
use crate::store::{Tables, is_temporary};

/// A batch closes one second after its first record, even if it is small.
const MAX_AGE: Duration = Duration::from_secs(1);
const FIRST_WAIT: Duration = Duration::from_millis(100);
const LONGEST_WAIT: Duration = Duration::from_secs(10);

/// For the health log and the metrics only. During an outage no acknowledgement arrives, so
/// the consumer could not tell otherwise.
#[derive(Default)]
pub struct Trouble {
    pub retries: AtomicU64,
    pub now: AtomicBool,
    pub metrics: Metrics,
}

pub struct Writer<T> {
    pub tables: T,
    pub batch_rows: usize,
    pub records: mpsc::Receiver<Record>,
    pub acks: mpsc::Sender<Ack>,
    /// The generations that are valid at this moment, as far as the writer can know.
    pub current: watch::Receiver<BTreeMap<i32, u64>>,
    pub trouble: std::sync::Arc<Trouble>,
}

impl<T: Tables> Writer<T> {
    /// Runs until the consumer closes the queue and everything in it is stored.
    ///
    /// There is one batch in flight, and it is acknowledged only after both inserts. The
    /// acknowledgements are therefore in the same order as the records.
    pub async fn run(mut self) -> Result<(), Failure> {
        while let Some(batch) = self.next_batch().await? {
            self.store(&batch).await?;
            crash::reached("before-commit");
            log::event(
                json!({"event": "stored", "observations": batch.observations.len(),
                       "rejects": batch.rejects.len()}),
            );
            if self.acks.send(batch.into_ack()).await.is_err() {
                return Ok(()); // the consumer has stopped, and it reports why
            }
        }
        Ok(())
    }

    /// `None` when the queue is closed and empty.
    async fn next_batch(&mut self) -> Result<Option<Batch>, Failure> {
        let mut batch = Batch::default();
        let mut closes_at = None;
        while batch.len() < self.batch_rows {
            let received = match closes_at {
                None => self.records.recv().await,
                Some(time) => match timeout_at(time, self.records.recv()).await {
                    Ok(received) => received,
                    Err(_) => break, // one second has passed
                },
            };
            let Some(record) = received else { break };
            if self.is_stale(&record) {
                continue;
            }
            closes_at.get_or_insert_with(|| Instant::now() + MAX_AGE);
            batch.push(record)?;
        }
        Ok((batch.len() > 0).then_some(batch))
    }

    /// Another consumer may own the partition by now. Skipping its records only saves work:
    /// storing one is a harmless repeat, and its acknowledgement would be ignored.
    fn is_stale(&self, record: &Record) -> bool {
        let (partition, _) = record.row.position();
        self.current.borrow().get(&partition) != Some(&record.generation)
    }

    /// Repeats the same batch until it is stored, or the problem is not temporary.
    ///
    /// Both tables are written again, because the outcome of a broken insert is unknown. That
    /// can store a row twice, and every query allows for it.
    async fn store(&self, batch: &Batch) -> Result<(), Failure> {
        let mut wait = FIRST_WAIT;
        loop {
            let started = Instant::now();
            let result = self.tables.insert(batch).await;
            let metrics = &self.trouble.metrics;
            metrics.insert(started.elapsed(), result.is_ok());
            match result {
                Ok(()) => {
                    self.trouble.now.store(false, Ordering::Relaxed);
                    return Ok(());
                }
                Err(error) if is_temporary(&error) => {
                    self.trouble.now.store(true, Ordering::Relaxed);
                    self.trouble.retries.fetch_add(1, Ordering::Relaxed);
                    metrics.retry(&error);
                    log::event(json!({"event": "insert_retry", "error": error.to_string(),
                                      "wait_ms": wait.as_millis() as u64}));
                    sleep(wait).await;
                    wait = (wait * 2).min(LONGEST_WAIT);
                }
                Err(error) => return Err(Failure::Store(error)),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::sync::Arc;

    use clickhouse::error::Error;

    use super::*;
    use crate::batch::Reached;
    use crate::batch::tests::record;

    /// Gives the planned answers, then only successes. Remembers when it was asked.
    struct Fake {
        answers: RefCell<Vec<Error>>,
        asked: RefCell<Vec<(Instant, usize)>>,
    }

    impl Tables for &Fake {
        async fn insert(&self, batch: &Batch) -> Result<(), Error> {
            self.asked.borrow_mut().push((Instant::now(), batch.len()));
            self.answers.borrow_mut().pop().map_or(Ok(()), Err)
        }
    }

    fn fake(answers: Vec<Error>) -> Fake {
        Fake {
            answers: RefCell::new(answers),
            asked: RefCell::default(),
        }
    }

    struct Ends {
        records: mpsc::Sender<Record>,
        acks: mpsc::Receiver<Ack>,
        _current: watch::Sender<BTreeMap<i32, u64>>,
    }

    /// A writer with room for 100 records. Partition 0 is in generation 2.
    fn writer(tables: &Fake, batch_rows: usize) -> (Writer<&Fake>, Ends) {
        let (records_in, records) = mpsc::channel(100);
        let (acks, acks_out) = mpsc::channel(100);
        let (sender, current) = watch::channel(BTreeMap::from([(0, 2)]));
        let trouble = Arc::new(Trouble::default());
        let ends = Ends {
            records: records_in,
            acks: acks_out,
            _current: sender,
        };
        let writer = Writer {
            tables,
            batch_rows,
            records,
            acks,
            current,
            trouble,
        };
        (writer, ends)
    }

    // `start_paused` stops Tokio's clock. It jumps ahead whenever every task is waiting, so
    // waiting for minutes takes no time and the measured times are exact.
    #[tokio::test(start_paused = true)]
    async fn batches_close_by_size_by_age_and_at_the_end() {
        let tables = fake(vec![]);
        let (writer, mut ends) = writer(&tables, 2);
        let started = Instant::now();
        let feed = async move {
            for offset in 0..3 {
                ends.records.send(record(0, 2, offset)).await.unwrap();
            }
            ends.records.send(record(0, 1, 9)).await.unwrap(); // stale: skipped
            sleep(MAX_AGE * 3).await;
            ends.records.send(record(0, 2, 3)).await.unwrap();
            drop(ends.records);
            let mut reached = vec![];
            while let Some(ack) = ends.acks.recv().await {
                reached.push(ack.reached);
            }
            reached
        };
        let (result, reached) = tokio::join!(writer.run(), feed);
        result.unwrap();
        let asked: Vec<_> = tables
            .asked
            .borrow()
            .iter()
            .map(|(t, n)| (*t - started, *n))
            .collect();
        assert_eq!(asked, [(Duration::ZERO, 2), (MAX_AGE, 1), (MAX_AGE * 3, 1)]);
        assert_eq!(
            reached,
            [2, 3, 4].map(|next| Reached::from([((0, 2), next)]))
        );
    }

    #[tokio::test(start_paused = true)]
    async fn temporary_errors_are_repeated_with_longer_waits() {
        let tables = fake((0..10).map(|_| Error::TimedOut).collect());
        let (writer, mut ends) = writer(&tables, 1);
        ends.records.send(record(0, 2, 0)).await.unwrap();
        drop(ends.records);
        writer.run().await.unwrap();
        assert!(ends.acks.recv().await.is_some());
        let asked = tables.asked.borrow();
        let waits: Vec<_> = asked
            .windows(2)
            .map(|w| (w[1].0 - w[0].0).as_millis())
            .collect();
        assert_eq!(
            waits,
            [100, 200, 400, 800, 1600, 3200, 6400, 10_000, 10_000, 10_000]
        );
    }

    #[tokio::test(start_paused = true)]
    async fn any_other_error_stops_without_an_acknowledgement() {
        let missing = Error::BadResponse("Code: 60. DB::Exception: no such table".into());
        let tables = fake(vec![missing]);
        let (writer, mut ends) = writer(&tables, 1);
        ends.records.send(record(0, 2, 0)).await.unwrap();
        assert!(matches!(writer.run().await, Err(Failure::Store(_))));
        assert!(ends.acks.recv().await.is_none());
    }
}
