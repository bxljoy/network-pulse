//! `np-ingest`: reads telemetry from Kafka, validates it with the M1 engine and stores it in
//! ClickHouse (M2 specification, sections 5 and 6).
//!
//! Suggested reading order: [`message`] (one Kafka message to one row), [`batch`] and
//! [`progress`] (what may be committed), [`store`] (inserts and retries), [`consume`] (the
//! loop that connects them), then [`group`] (the two helper commands).
//!
//! The rule everything serves: **store first, commit after.** A crash can then only repeat
//! work, never lose it.

mod args;
mod batch;
mod consume;
mod crash;
mod failure;
mod group;
mod message;
mod progress;
mod store;

use std::process::ExitCode;

use failure::Failure;

const USAGE: &str = "usage:
  np-ingest run        [--brokers HOST:PORT] [--group ID] [--clickhouse URL] [--database NAME] [--batch-rows N]
  np-ingest init-group [--brokers HOST:PORT] [--group ID]
  np-ingest wait-for   --report FILE --timeout SECONDS [--brokers HOST:PORT] [--group ID]
run reads the ClickHouse password from CLICKHOUSE_PASSWORD.";

fn main() -> ExitCode {
    let mut args = std::env::args().skip(1);
    let command = args.next().unwrap_or_default();
    let rest: Vec<String> = args.collect();
    let outcome = match command.as_str() {
        "run" => consume::command(&rest),
        "init-group" => group::init(&rest),
        "wait-for" => group::wait_for(&rest),
        _ => Err(Failure::Usage("unknown command".into())),
    };
    match outcome {
        Ok(()) => ExitCode::SUCCESS,
        Err(failure) => {
            eprintln!("np-ingest: {failure}");
            if matches!(failure, Failure::Usage(_)) {
                eprintln!("{USAGE}");
            }
            ExitCode::from(4)
        }
    }
}
