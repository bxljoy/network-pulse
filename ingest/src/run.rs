//! `np-ingest run`: starts the consumer thread and the writer task, and stops them in order.

use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

use serde_json::json;
use tokio::signal::unix::{SignalKind, signal};
use tokio::sync::{mpsc, oneshot, watch};
use tokio::time::{Instant, timeout_at};

use crate::args::{Args, BROKERS, GROUP};
use crate::consume::{self, Links};
use crate::failure::Failure;
use crate::log;
use crate::store::{Store, Tables};
use crate::writer::{Trouble, Writer};

/// After a stop signal: how long the writer may still try, and when the process ends anyway.
const WRITER_LIMIT: Duration = Duration::from_secs(8);
const PROCESS_LIMIT: Duration = Duration::from_secs(10);

pub fn command(args: &[String]) -> Result<(), Failure> {
    let args = Args::parse(
        args,
        &[
            BROKERS,
            GROUP,
            ("--clickhouse", "http://127.0.0.1:8123"),
            ("--database", "networkpulse"),
            ("--batch-rows", "10000"),
            ("--queue-records", "20000"),
            ("--max-poll-interval-ms", "300000"),
        ],
    )?;
    let password = std::env::var("CLICKHOUSE_PASSWORD")
        .map_err(|_| Failure::Usage("CLICKHOUSE_PASSWORD is not set".into()))?;
    let tables = Store::new(
        args.text("--clickhouse"),
        args.text("--database"),
        &password,
    );
    let batch_rows = args.number("--batch-rows")? as usize;
    let queue_records = args.number("--queue-records")? as usize;
    let kafka = consume::connect(&args)?;

    // Two bounded channels, and a third that only ever holds the newest value.
    let (record_sender, records) = mpsc::channel(queue_records);
    let (acks, ack_receiver) = mpsc::channel(1);
    let (current_sender, current) = watch::channel(Default::default());
    let trouble = Arc::new(Trouble::default());
    let stop = Arc::new(AtomicBool::new(false));
    let links = Links {
        records: record_sender,
        acks: ack_receiver,
        current: current_sender,
        trouble: trouble.clone(),
        stop: stop.clone(),
    };
    let writer = Writer {
        tables,
        batch_rows,
        records,
        acks,
        current,
        trouble,
    };

    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .map_err(|e| Failure::Broken(format!("cannot start the async runtime: {e}")))?;
    log::event(json!({"event": "started", "batch_rows": batch_rows, "queue": queue_records}));
    runtime.block_on(async {
        // `poll` blocks its thread, so the consumer gets one of its own. Inside the runtime it
        // would stop the writer too.
        let (finished, consumer) = oneshot::channel();
        std::thread::spawn(move || finished.send(consume::run(kafka, links)));
        supervise(writer, consumer, &stop).await
    })
    // Returning from `main` ends the process, even if the consumer thread still runs.
}

async fn supervise<T: Tables>(
    writer: Writer<T>,
    mut consumer: oneshot::Receiver<Result<(), Failure>>,
    stop: &AtomicBool,
) -> Result<(), Failure> {
    let listen = |kind| signal(kind).map_err(|e| Failure::Broken(format!("no signals: {e}")));
    let mut terminate = listen(SignalKind::terminate())?;
    let mut interrupt = listen(SignalKind::interrupt())?;
    let mut writer = Box::pin(writer.run());

    // Normal operation: wait for the first thing that ends it.
    let mut written = None;
    tokio::select! {
        result = &mut writer => written = Some(result),
        result = &mut consumer => return answer(result),
        _ = terminate.recv() => {}
        _ = interrupt.recv() => {}
    }

    // The consumer now takes no new records and closes the queue. The writer ends by itself
    // when it has stored the rest.
    stop.store(true, Ordering::Relaxed);
    log::event(json!({"event": "stopping"}));
    let asked = Instant::now();
    let written = match written {
        Some(result) => result,
        None => tokio::select! {
            result = timeout_at(asked + WRITER_LIMIT, &mut writer) => result.unwrap_or_else(|_| {
                Err(Failure::Refused(
                    "stopped before everything was stored; the rest comes again at the next start"
                        .into(),
                ))
            }),
            result = &mut consumer => return answer(result),
        },
    };
    // This closes the writer's ends of the channels. The consumer then knows that no more
    // acknowledgements will come, commits what is stored, and leaves the group.
    drop(writer);
    let consumed = match timeout_at(asked + PROCESS_LIMIT, consumer).await {
        Ok(result) => answer(result),
        Err(_) => Err(Failure::Refused(
            "Kafka did not answer in time; uncommitted records come again at the next start".into(),
        )),
    };
    written.and(consumed)
}

fn answer(result: Result<Result<(), Failure>, oneshot::error::RecvError>) -> Result<(), Failure> {
    result.unwrap_or_else(|_| Err(Failure::Broken("the consumer thread crashed".into())))
}
