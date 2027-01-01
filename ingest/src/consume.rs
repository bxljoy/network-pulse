//! The consumer thread. It owns everything that has to do with Kafka.
//!
//! It never waits for ClickHouse. Each turn of the loop takes what Kafka has, hands it to the
//! writer, reads the acknowledgements, and commits. `rdkafka` runs its callbacks inside
//! `poll`, on this same thread, so every decision about offsets is made in one place.
//!
//! One small helper thread waits for the answers to commits. See [`commit_all`].

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use np_engine::scan::KeyScratch;
use rdkafka::config::{ClientConfig, RDKafkaLogLevel};
use rdkafka::consumer::{BaseConsumer, CommitMode, Consumer, ConsumerContext, Rebalance};
use rdkafka::error::{KafkaError, KafkaResult, RDKafkaErrorCode};
use rdkafka::message::{BorrowedMessage, Headers, Message};
use rdkafka::{ClientContext, Offset, Statistics, TopicPartitionList};
use serde_json::json;
use tokio::sync::mpsc::error::TryRecvError;
use tokio::sync::{mpsc, watch};

use crate::args::{Args, BROKERS, GROUP, TOPIC};
use crate::batch::{Ack, Record};
use crate::failure::Failure;
use crate::group;
use crate::log;
use crate::message::{Classified, Incoming, classify};
use crate::progress::Progress;
use crate::queue::Queue;
use crate::writer::Trouble;

const POLL: Duration = Duration::from_millis(100);
/// How many records one turn of the loop takes at most before it looks at everything else.
const RECORDS_PER_TURN: usize = 1_000;

/// The consumer's ends of everything it shares with the rest of the program.
pub struct Links {
    pub records: mpsc::Sender<Record>,
    pub acks: mpsc::Receiver<Ack>,
    pub current: watch::Sender<BTreeMap<i32, u64>>,
    pub trouble: Arc<Trouble>,
    pub stop: Arc<AtomicBool>,
}

pub type Kafka = BaseConsumer<Events>;

pub fn connect(args: &Args) -> Result<Kafka, Failure> {
    let poll_interval = args.number("--max-poll-interval-ms")?;
    let consumer: Kafka = client_config(args)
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
        .set("max.poll.interval.ms", poll_interval.to_string())
        // Each report of statistics also writes one health line.
        .set("statistics.interval.ms", "5000")
        .create_with_context(Events::default())?;
    consumer.subscribe(&[TOPIC])?;
    Ok(consumer)
}

/// Runs until `stop` is set or the writer ends. Dropping `kafka` at the end leaves the group,
/// so another consumer gets the partitions at once.
pub fn run(kafka: Kafka, links: Links) -> Result<(), Failure> {
    let (commits, requests) = std::sync::mpsc::channel();
    let (answers, answered) = std::sync::mpsc::channel();
    // A scope ends only after its threads have ended, so the helper may simply borrow `kafka`.
    std::thread::scope(|scope| {
        scope.spawn(|| commit_all(&kafka, requests, answers));
        work(&kafka, links, commits, answered)
    })
}

/// Sends one commit after the other and waits for each answer.
///
/// The obvious way is an asynchronous commit, whose answer comes as a callback in `poll`. In
/// `rdkafka` 0.40.0 that callback is never called for a commit like ours, so a failure would
/// stay unknown. Waiting on the consumer thread instead would stop it from polling while Kafka
/// is away. So the waiting happens here, and every decision stays with the consumer thread.
fn commit_all(
    kafka: &Kafka,
    requests: std::sync::mpsc::Receiver<BTreeMap<i32, i64>>,
    answers: std::sync::mpsc::Sender<KafkaResult<()>>,
) {
    for offsets in requests {
        let answer = offset_list(&offsets).and_then(|list| kafka.commit(&list, CommitMode::Sync));
        if answers.send(answer).is_err() {
            return;
        }
    }
}

fn work(
    kafka: &Kafka,
    links: Links,
    commits: std::sync::mpsc::Sender<BTreeMap<i32, i64>>,
    answered: std::sync::mpsc::Receiver<KafkaResult<()>>,
) -> Result<(), Failure> {
    let mut state = State {
        progress: Progress::default(),
        queue: Queue::new(links.records),
        current: links.current,
        trouble: links.trouble,
        scratch: KeyScratch::default(),
        count: Count::default(),
        stopping: false,
        lost_while_stopping: false,
    };
    let mut acks = links.acks;
    let mut writer_ended = false;
    loop {
        let stopping = writer_ended || links.stop.load(Ordering::Relaxed);
        state.stopping = stopping;

        // 1. Kafka. Only the first poll of a turn waits.
        let mut wait = POLL;
        for _ in 0..RECORDS_PER_TURN {
            let polled = kafka.poll(wait);
            wait = Duration::ZERO;
            // The callbacks only wrote down what happened. Act on it before the message.
            for event in kafka.context().take() {
                state.handle(event)?;
            }
            match polled {
                None => break,
                // Not received means never committed, so the next start gets it again.
                Some(Ok(_)) if stopping => {}
                Some(Ok(message)) => state.receive(&message)?,
                Some(Err(error)) => check(kafka, &state.progress, error)?,
            }
        }

        // 2. The writer.
        state.queue.refill();
        loop {
            match acks.try_recv() {
                Ok(ack) => state.acknowledged(&ack),
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => {
                    writer_ended = true;
                    break;
                }
            }
        }

        // 3. Commit what is stored. The answer arrives in a later turn.
        if let Ok(answer) = answered.try_recv() {
            state.commit_answered(answer);
        }
        if let Some(offsets) = state.progress.start_commit(Instant::now())
            && commits.send(offsets).is_err()
        {
            return Err(Failure::Broken("the commit thread has stopped".into()));
        }

        // 4. Pause or resume, or finish.
        if stopping {
            set_paused(kafka, &state.progress, true);
            state.queue.close();
            if writer_ended && !state.progress.is_committing() {
                break;
            }
        } else if state.queue.should_pause() {
            set_paused(kafka, &state.progress, true);
        } else if state.queue.may_resume() {
            set_paused(kafka, &state.progress, false);
        }
    }
    let complete = state.progress.is_complete() && !state.lost_while_stopping;
    log::event(json!({"event": "stopped", "received": state.count.received,
                      "stored": state.count.stored, "complete": complete}));
    if complete {
        Ok(())
    } else {
        Err(Failure::Refused(
            "not everything received was stored and committed; the rest comes again at the next start".into(),
        ))
    }
}

/// For the health log.
#[derive(Default)]
struct Count {
    received: u64,
    valid: u64,
    rejected: u64,
    stored: u64,
    batches: u64,
    newest_broker_time: Option<i64>,
}

struct State {
    progress: Progress,
    queue: Queue,
    current: watch::Sender<BTreeMap<i32, u64>>,
    trouble: Arc<Trouble>,
    scratch: KeyScratch,
    count: Count,
    stopping: bool,
    /// Partitions were taken away during the shutdown, with work still open. In normal
    /// operation that is routine; here it means that the shutdown did not finish its job.
    lost_while_stopping: bool,
}

impl State {
    fn handle(&mut self, event: Event) -> Result<(), Failure> {
        match event {
            Event::Assigned(partitions, paused) => {
                self.progress.assign(&partitions);
                self.current.send_replace(self.progress.generations());
                log::event(json!({"event": "assigned", "partitions": partitions,
                                  "paused": paused, "generations": self.progress.generations()}));
            }
            Event::Revoked(partitions) => {
                log::event(json!({"event": "revoked", "partitions": partitions}));
                let open = self.progress.revoke(&partitions);
                self.lost_while_stopping |= open && self.stopping;
                self.queue.forget(&partitions);
                self.current.send_replace(self.progress.generations());
            }
            Event::Statistics(statistics, paused) => self.log_health(&statistics, paused),
            Event::Failed(error) => return Err(error.into()),
        }
        Ok(())
    }

    fn receive(&mut self, message: &BorrowedMessage<'_>) -> Result<(), Failure> {
        let generation = self
            .progress
            .received(message.partition(), message.offset())?;
        let row = classify(&incoming(message), &mut self.scratch);
        self.count.received += 1;
        match &row {
            Classified::Observation(_) => self.count.valid += 1,
            Classified::Reject(_) => self.count.rejected += 1,
        }
        self.queue.push(Record { generation, row });
        Ok(())
    }

    fn acknowledged(&mut self, ack: &Ack) {
        self.progress.stored(&ack.reached);
        self.count.batches += 1;
        self.count.stored += ack.rows as u64;
        let newest = self
            .count
            .newest_broker_time
            .max(Some(ack.newest_broker_time));
        self.count.newest_broker_time = newest;
    }

    /// A lost partition also shows up here as an error. Repeating is right in every case: the
    /// next attempt contains only partitions that are still ours.
    fn commit_answered(&mut self, result: KafkaResult<()>) {
        if let Err(error) = &result {
            log::event(json!({"event": "commit_failed", "error": error.to_string()}));
        }
        self.progress
            .commit_answered(result.is_ok(), Instant::now());
    }

    fn log_health(&self, statistics: &Statistics, paused: bool) {
        let now = SystemTime::now().duration_since(UNIX_EPOCH);
        let now_ms = now.map_or(0, |d| d.as_millis() as i64);
        let kafka_up = statistics.brokers.values().any(|b| b.state == "UP");
        let clickhouse_up = !self.trouble.now.load(Ordering::Relaxed);
        log::event(json!({
            "event": "health",
            "healthy": kafka_up && clickhouse_up,
            "kafka": if kafka_up { "up" } else { "down" },
            "clickhouse": if clickhouse_up { "up" } else { "retrying" },
            "received": self.count.received,
            "valid": self.count.valid,
            "rejected": self.count.rejected,
            "stored": self.count.stored,
            "batches": self.count.batches,
            "retries": self.trouble.retries.load(Ordering::Relaxed),
            "queue": self.queue.depth(),
            "overflow": self.queue.overflow(),
            "longest_overflow": self.queue.longest_overflow,
            "paused": paused,
            "generations": self.progress.generations(),
            "lag": self.lag(statistics),
            "freshness_ms": self.count.newest_broker_time.map(|t| now_ms - t),
        }));
    }

    /// Log end offset minus committed offset, over the partitions we own. `None` as long as
    /// one of the numbers is unknown.
    ///
    /// The end offset comes with fetched data. While paused nothing is fetched, so it is the
    /// last one seen, and the real lag may be larger.
    fn lag(&self, statistics: &Statistics) -> Option<i64> {
        let topic = statistics.topics.get(TOPIC)?;
        let mut lag = 0;
        for p in self.progress.generations().keys() {
            let seen = topic.partitions.get(p)?;
            let committed = self.progress.committed(*p);
            let committed = committed.unwrap_or(seen.committed_offset);
            if committed < 0 || seen.hi_offset < 0 {
                return None;
            }
            lag += (seen.hi_offset - committed).max(0);
        }
        Some(lag)
    }
}

/// Pauses or resumes every partition we own, if that is a change. A failure is only logged:
/// the queue is safe without pausing, and the next turn tries again.
fn set_paused(kafka: &Kafka, progress: &Progress, paused: bool) {
    let flag = &kafka.context().paused;
    if flag.load(Ordering::Relaxed) == paused {
        return;
    }
    let mut list = TopicPartitionList::new();
    for p in progress.generations().keys() {
        list.add_partition(TOPIC, *p);
    }
    let result = match paused {
        true => kafka.pause(&list),
        false => kafka.resume(&list),
    };
    match result {
        Ok(()) => {
            flag.store(paused, Ordering::Relaxed);
            log::event(json!({"event": if paused { "paused" } else { "resumed" }}));
        }
        Err(error) => {
            log::event(json!({"event": "pause_failed", "error": error.to_string()}));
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

pub fn offset_list(offsets: &BTreeMap<i32, i64>) -> KafkaResult<TopicPartitionList> {
    let mut list = TopicPartitionList::new();
    for (partition, next) in offsets {
        list.add_partition_offset(TOPIC, *partition, Offset::Offset(*next))?;
    }
    Ok(list)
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

/// librdkafka reconnects by itself, so a lost broker is no reason to stop. `Events::error` has
/// already logged it. Everything else stops.
fn check(kafka: &Kafka, progress: &Progress, error: KafkaError) -> Result<(), Failure> {
    use RDKafkaErrorCode::{
        AllBrokersDown, AutoOffsetReset, BrokerTransportFailure, OperationTimedOut, PollExceeded,
    };
    match error {
        KafkaError::MessageConsumption(
            // PollExceeded should not happen any more. If it does (a laptop that slept), the
            // partitions are gone and the next poll joins the group again.
            BrokerTransportFailure | AllBrokersDown | OperationTimedOut | PollExceeded,
        ) => Ok(()),
        KafkaError::MessageConsumption(AutoOffsetReset) => Err(unusable_offsets(kafka, progress)),
        other => Err(other.into()),
    }
}

/// Kafka only says that some offset is unusable. This finds out which, and what is there.
fn unusable_offsets(kafka: &Kafka, progress: &Progress) -> Failure {
    let partitions: Vec<i32> = progress.generations().into_keys().collect();
    let committed = match group::committed(kafka, &partitions) {
        Ok(committed) => committed,
        Err(failure) => return failure,
    };
    let mut problems = vec![];
    for p in partitions {
        let (low, high) = match kafka.fetch_watermarks(TOPIC, p, group::REQUEST) {
            Ok(range) => range,
            Err(error) => return error.into(),
        };
        match committed.get(&p) {
            None => problems.push(format!("{TOPIC} partition {p} has no committed offset")),
            Some(next) if !(low..=high).contains(next) => problems.push(format!(
                "{TOPIC} partition {p}: committed offset {next}, but Kafka has {low} to {high}"
            )),
            Some(_) => {}
        }
    }
    Failure::Refused(format!(
        "cannot continue at the committed offset. {}. For a new group, run np-ingest init-group. \
         Otherwise records were deleted before they were read: run make m2-reset and send the \
         files again",
        problems.join("; ")
    ))
}

pub enum Event {
    /// The flag says whether the partitions were paused at once.
    Assigned(Vec<i32>, bool),
    Revoked(Vec<i32>),
    Statistics(Box<Statistics>, bool),
    Failed(KafkaError),
}

/// Collects what the callbacks report. Everything happens on one thread, but `rdkafka` requires
/// the context to be shareable between threads, so the compiler insists on a `Mutex` and an
/// atomic flag.
#[derive(Default)]
pub struct Events {
    queue: Mutex<Vec<Event>>,
    paused: AtomicBool,
}

impl Events {
    fn take(&self) -> Vec<Event> {
        // A poisoned lock means a panic while it was held. The data is still whole here.
        std::mem::take(&mut *self.queue.lock().unwrap_or_else(PoisonError::into_inner))
    }

    fn add(&self, event: Event) {
        let mut queue = self.queue.lock().unwrap_or_else(PoisonError::into_inner);
        queue.push(event);
    }
}

impl ClientContext for Events {
    fn log(&self, level: RDKafkaLogLevel, facility: &str, message: &str) {
        if (level as i32) <= (RDKafkaLogLevel::Warning as i32) {
            log::event(json!({"event": "librdkafka", "facility": facility, "message": message}));
        }
    }

    fn error(&self, error: KafkaError, reason: &str) {
        log::event(json!({"event": "kafka_error", "error": error.to_string(), "reason": reason}));
    }

    fn stats(&self, statistics: Statistics) {
        let paused = self.paused.load(Ordering::Relaxed);
        self.add(Event::Statistics(Box::new(statistics), paused));
    }
}

impl ConsumerContext for Events {
    /// Runs while the partitions are still ours.
    ///
    /// librdkafka remembers that we paused a partition, even after it is taken away. If it came
    /// back later, it would stay silent for ever. So partitions are given back unpaused.
    fn pre_rebalance(&self, kafka: &Kafka, rebalance: &Rebalance<'_>) {
        if let Rebalance::Revoke(list) = rebalance
            && self.paused.load(Ordering::Relaxed)
            && let Err(error) = kafka.resume(list)
        {
            self.add(Event::Failed(error));
        }
    }

    /// Runs after librdkafka has taken over the new assignment, and before it delivers a
    /// record of it. Only here can new partitions be paused in time.
    fn post_rebalance(&self, kafka: &Kafka, rebalance: &Rebalance<'_>) {
        let partitions = |list: &TopicPartitionList| -> Vec<i32> {
            list.elements().iter().map(|e| e.partition()).collect()
        };
        self.add(match rebalance {
            Rebalance::Assign(list) => {
                let paused = self.paused.load(Ordering::Relaxed);
                match if paused { kafka.pause(list) } else { Ok(()) } {
                    Ok(()) => Event::Assigned(partitions(list), paused),
                    Err(error) => Event::Failed(error),
                }
            }
            Rebalance::Revoke(list) => Event::Revoked(partitions(list)),
            Rebalance::Error(error) => Event::Failed(error.clone()),
        });
    }
}
