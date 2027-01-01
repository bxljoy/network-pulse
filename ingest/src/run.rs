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
use crate::metrics;
use crate::store::{Store, Tables};
use crate::writer::{Trouble, Writer};

/// After a stop signal: how long the writer may still try, how long we wait for Kafka, and when
/// the process ends in any case.
const WRITER_LIMIT: Duration = Duration::from_secs(8);
const KAFKA_LIMIT: Duration = Duration::from_secs(9);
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
            ("--metrics-listen", "off"),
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
    let metrics_port = metrics::listen(args.text("--metrics-listen"))?;
    let kafka = consume::connect(&args)?;

    // Two bounded channels, and a third that only ever holds the newest value.
    let (record_sender, records) = mpsc::channel(queue_records);
    let (acks, ack_receiver) = mpsc::channel(1);
    let (current_sender, current) = watch::channel(Default::default());
    let trouble = Arc::new(Trouble::default());
    if let Some(listener) = metrics_port {
        metrics::serve(listener, trouble.clone());
    }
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
    let asked_to_stop = listen_for_signals(stop.clone())?;
    runtime.block_on(async {
        // `poll` blocks its thread, so the consumer gets one of its own. Inside the runtime it
        // would stop the writer too.
        let (finished, consumer) = oneshot::channel();
        std::thread::spawn(move || finished.send(consume::run(kafka, links)));
        supervise(writer, consumer, asked_to_stop, &stop).await
    })
    // Returning from `main` ends the process, even if the consumer thread still runs.
}

/// The last resort. It runs on a thread of its own and only sleeps, so nothing that is stuck
/// elsewhere can hold it up: a commit, an insert, or a log line that nobody reads. For the same
/// reason it does not write a log line itself.
///
/// Ending here is as safe as `kill -9`: what is not committed comes again at the next start.
pub fn end_process_after_limit() {
    std::thread::sleep(PROCESS_LIMIT);
    std::process::exit(4);
}

/// Waits for SIGTERM or SIGINT on a separate thread, so that a blocked writer cannot hide them.
fn listen_for_signals(stop: Arc<AtomicBool>) -> Result<oneshot::Receiver<()>, Failure> {
    let broken = |e| Failure::Broken(format!("cannot listen for signals: {e}"));
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_io()
        .build()
        .map_err(broken)?;
    let (mut terminate, mut interrupt) = {
        let _inside = runtime.enter();
        let listen = |kind| signal(kind).map_err(broken);
        (
            listen(SignalKind::terminate())?,
            listen(SignalKind::interrupt())?,
        )
    };
    let (sender, asked_to_stop) = oneshot::channel();
    std::thread::spawn(move || {
        runtime.block_on(async {
            tokio::select! {
                _ = terminate.recv() => {}
                _ = interrupt.recv() => {}
            }
        });
        stop.store(true, Ordering::Relaxed);
        let _ = sender.send(()); // fails only if the program is ending already
        end_process_after_limit();
    });
    Ok(asked_to_stop)
}

async fn supervise<T: Tables>(
    writer: Writer<T>,
    mut consumer: oneshot::Receiver<Result<(), Failure>>,
    asked_to_stop: oneshot::Receiver<()>,
    stop: &AtomicBool,
) -> Result<(), Failure> {
    let mut writer = Box::pin(writer.run());

    // Normal operation: wait for the first thing that ends it.
    let mut written = None;
    tokio::select! {
        result = &mut writer => {
            written = Some(result);
            stop.store(true, Ordering::Relaxed);
            std::thread::spawn(end_process_after_limit);
        }
        result = &mut consumer => return answer(result),
        _ = asked_to_stop => {}
    }

    // The consumer now takes no new records and closes the queue. The writer ends by itself
    // when it has stored the rest.
    let asked = Instant::now();
    log::event(json!({"event": "stopping"}));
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
    let consumed = match timeout_at(asked + KAFKA_LIMIT, consumer).await {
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
