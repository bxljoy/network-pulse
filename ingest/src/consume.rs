//! `np-ingest run`: one loop that receives, stores and commits.
//!
//! This is the simple version (Phase 3). The loop waits for each insert, so nothing overlaps
//! and the order is easy to see. Its weakness is known: while it waits for ClickHouse it does
//! not call `poll`. After `max.poll.interval.ms` (5 minutes) Kafka then gives its partitions
//! away. No data is lost, but work is repeated. Phase 4 removes this weakness.

use std::collections::BTreeMap;
use std::sync::{Mutex, PoisonError};
use std::time::{Duration, Instant};

use np_engine::scan::KeyScratch;
use rdkafka::config::{ClientConfig, RDKafkaLogLevel};
use rdkafka::consumer::{BaseConsumer, CommitMode, Consumer, ConsumerContext, Rebalance};
use rdkafka::error::{KafkaError, KafkaResult, RDKafkaErrorCode};
use rdkafka::message::{BorrowedMessage, Headers, Message};
use rdkafka::{ClientContext, Offset, TopicPartitionList};
use serde_json::json;

use crate::args::{Args, BROKERS, GROUP, TOPIC};
use crate::batch::Batch;
use crate::crash;
use crate::failure::Failure;
use crate::message::{Incoming, classify};
use crate::progress::Progress;
use crate::store::Store;

const POLL: Duration = Duration::from_millis(100);
const COMMIT_RETRY: Duration = Duration::from_secs(1);

pub fn command(args: &[String]) -> Result<(), Failure> {
    let args = Args::parse(
        args,
        &[
            BROKERS,
            GROUP,
            ("--clickhouse", "http://127.0.0.1:8123"),
            ("--database", "networkpulse"),
            ("--batch-rows", "10000"),
        ],
    )?;
    let batch_rows = args.number("--batch-rows")? as usize;
    let password = std::env::var("CLICKHOUSE_PASSWORD")
        .map_err(|_| Failure::Usage("CLICKHOUSE_PASSWORD is not set".into()))?;
    let store = Store::new(
        args.text("--clickhouse"),
        args.text("--database"),
        &password,
    );

    let consumer: BaseConsumer<Events> = client_config(&args)
        // Kafka must never commit on its own: it cannot know what is stored.
        .set("enable.auto.commit", "false")
        .set("enable.auto.offset.store", "false")
        // Without a committed offset, stop. "latest" would skip records silently, and
        // "earliest" would hide that retention has deleted some.
        .set("auto.offset.reset", "error")
        .set("partition.assignment.strategy", "range")
        .set("queued.max.messages.kbytes", "16384")
        // How long the group waits for a consumer that has died.
        .set("session.timeout.ms", "10000")
        .create_with_context(Events::default())?;
    consumer.subscribe(&[TOPIC])?;

    // ClickHouse's client is async, and this loop is not. The runtime exists only to wait for
    // one insert at a time on this same thread.
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .map_err(|e| Failure::Broken(format!("cannot start the async runtime: {e}")))?;

    let mut progress = Progress::default();
    let mut batch = Batch::default();
    let mut scratch = KeyScratch::default();
    let mut commit_after = Instant::now();
    log(json!({"event": "started", "batch_rows": batch_rows}));

    loop {
        // Rebalance callbacks run inside `poll`, on this thread. They only write down what
        // happened. The loop acts on it before it looks at the next message.
        let polled = consumer.poll(POLL);
        for event in consumer.context().take()? {
            match event {
                Event::Assigned(partitions) => {
                    log(json!({"event": "assigned", "partitions": partitions}));
                    progress.assign(&partitions);
                }
                Event::Revoked(partitions) => {
                    log(json!({"event": "revoked", "partitions": partitions}));
                    progress.revoke(&partitions);
                    batch.remove(&partitions);
                }
            }
        }
        match polled {
            None => {}
            Some(Ok(message)) => {
                progress.received(message.partition(), message.offset())?;
                batch.push(classify(&incoming(&message), &mut scratch), Instant::now());
            }
            Some(Err(error)) => check(error)?,
        }

        if batch.is_due(batch_rows, Instant::now()) {
            runtime.block_on(store.write(&batch))?;
            progress.stored(&batch.next_offsets);
            crash::reached("before-commit");
            log(
                json!({"event": "stored", "observations": batch.observations.len(),
                       "rejects": batch.rejects.len()}),
            );
            batch = Batch::default();
        }

        let due = progress.due();
        if !due.is_empty() && Instant::now() >= commit_after {
            match commit(&consumer, &due) {
                Ok(()) => progress.committed(&due),
                // Nothing moves, so the same offsets are still due. A lost partition shows up
                // as a rebalance in the next poll.
                Err(error) => {
                    log(json!({"event": "commit_failed", "error": error.to_string()}));
                    commit_after = Instant::now() + COMMIT_RETRY;
                }
            }
        }
    }
}

/// Settings that every command of this program shares.
pub fn client_config(args: &Args) -> ClientConfig {
    let mut config = ClientConfig::new();
    config
        .set("bootstrap.servers", args.text(BROKERS.0))
        .set("group.id", args.text(GROUP.0))
        // Two precautions against the startup stall of librdkafka 2.16.0 (section 4).
        .set("topic.metadata.refresh.interval.ms", "5000")
        .set("broker.address.family", "v4");
    config
}

/// Commits and waits for the broker's answer.
pub fn commit<C: ConsumerContext>(
    consumer: &BaseConsumer<C>,
    offsets: &BTreeMap<i32, i64>,
) -> KafkaResult<()> {
    let mut list = TopicPartitionList::new();
    for (partition, next) in offsets {
        list.add_partition_offset(TOPIC, *partition, Offset::Offset(*next))?;
    }
    consumer.commit(&list, CommitMode::Sync)
}

fn incoming<'a>(message: &'a BorrowedMessage<'_>) -> Incoming<'a> {
    let headers = message.headers().map(|headers| {
        let pairs = headers.iter().map(|h| (h.key, h.value));
        pairs.collect()
    });
    Incoming {
        topic: message.topic(),
        partition: message.partition(),
        offset: message.offset(),
        broker_time_ms: message.timestamp().to_millis().unwrap_or(0),
        value: message.payload(),
        headers: headers.unwrap_or_default(),
    }
}

/// librdkafka reconnects by itself, so a lost broker is only logged. Everything else stops.
fn check(error: KafkaError) -> Result<(), Failure> {
    use RDKafkaErrorCode::{
        AllBrokersDown, AutoOffsetReset, BrokerTransportFailure, OperationTimedOut, PollExceeded,
    };
    match error {
        KafkaError::MessageConsumption(
            // PollExceeded: an insert took too long and the partitions are gone. The next
            // poll joins the group again.
            BrokerTransportFailure | AllBrokersDown | OperationTimedOut | PollExceeded,
        ) => {
            log(json!({"event": "kafka_unavailable", "error": error.to_string()}));
            Ok(())
        }
        KafkaError::MessageConsumption(AutoOffsetReset) => Err(Failure::Refused(
            "the group has no usable committed offset. For a new group, run np-ingest init-group. \
             Otherwise retention has deleted records that were never read: send the file again"
                .into(),
        )),
        other => Err(other.into()),
    }
}

enum Event {
    Assigned(Vec<i32>),
    Revoked(Vec<i32>),
}

/// Collects rebalance events. Everything happens on one thread, but `rdkafka` requires the
/// context to be shareable between threads, so the compiler insists on a `Mutex`.
#[derive(Default)]
struct Events {
    queue: Mutex<Vec<Event>>,
    failed: Mutex<Option<KafkaError>>,
}

impl Events {
    fn take(&self) -> Result<Vec<Event>, Failure> {
        // A poisoned lock means a panic while it was held. The data is still whole here.
        let failed = self
            .failed
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .take();
        match failed {
            Some(error) => Err(error.into()),
            None => Ok(std::mem::take(
                &mut *self.queue.lock().unwrap_or_else(PoisonError::into_inner),
            )),
        }
    }
}

impl ClientContext for Events {
    fn log(&self, level: RDKafkaLogLevel, facility: &str, message: &str) {
        if (level as i32) <= (RDKafkaLogLevel::Warning as i32) {
            log(json!({"event": "librdkafka", "facility": facility, "message": message}));
        }
    }

    fn error(&self, error: KafkaError, reason: &str) {
        log(json!({"event": "kafka_error", "error": error.to_string(), "reason": reason}));
    }
}

impl ConsumerContext for Events {
    fn pre_rebalance(&self, _: &BaseConsumer<Self>, rebalance: &Rebalance<'_>) {
        let partitions = |list: &TopicPartitionList| -> Vec<i32> {
            list.elements().iter().map(|e| e.partition()).collect()
        };
        let event = match rebalance {
            Rebalance::Assign(list) => Event::Assigned(partitions(list)),
            Rebalance::Revoke(list) => Event::Revoked(partitions(list)),
            Rebalance::Error(error) => {
                let mut failed = self.failed.lock().unwrap_or_else(PoisonError::into_inner);
                *failed = Some(error.clone());
                return;
            }
        };
        self.queue
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .push(event);
    }
}

/// One JSON object per line on standard error.
fn log(line: serde_json::Value) {
    eprintln!("{line}");
}
