//! Two small commands about the group's committed offsets.

use std::collections::BTreeMap;
use std::time::{Duration, Instant};

use rdkafka::consumer::{BaseConsumer, CommitMode, Consumer, ConsumerContext};
use rdkafka::{Offset, TopicPartitionList};
use serde::Deserialize;

use crate::args::{Args, BROKERS, GROUP, TOPIC};
use crate::consume::{client_config, offset_list};
use crate::failure::Failure;

pub const REQUEST: Duration = Duration::from_secs(10);

/// `init-group`: commits the earliest offset of every partition, for a group that has none.
///
/// `run` refuses to start without committed offsets, so beginning to read a topic is always
/// a visible decision.
pub fn init(args: &[String]) -> Result<(), Failure> {
    let args = Args::parse(args, &[BROKERS, GROUP])?;
    let consumer: BaseConsumer = client_config(&args).create()?;
    let metadata = consumer.fetch_metadata(Some(TOPIC), REQUEST)?;
    let partitions: Vec<i32> = metadata
        .topics()
        .iter()
        .flat_map(|t| t.partitions().iter().map(|p| p.id()))
        .collect();
    if partitions.is_empty() {
        return Err(Failure::Refused("the topic does not exist".into()));
    }
    let existing = committed(&consumer, &partitions)?;
    if !existing.is_empty() {
        return Err(Failure::Refused(format!(
            "the group already has committed offsets {existing:?}; nothing was changed"
        )));
    }
    let mut earliest = BTreeMap::new();
    for p in partitions {
        let (low, _high) = consumer.fetch_watermarks(TOPIC, p, REQUEST)?;
        earliest.insert(p, low);
    }
    // One request for all partitions. The broker refuses it if the group has active members.
    consumer.commit(&offset_list(&earliest)?, CommitMode::Sync)?;
    println!("committed {earliest:?}");
    Ok(())
}

/// The part of the producer's report that matters here.
#[derive(Deserialize)]
struct Report {
    partitions: BTreeMap<String, Sent>,
}

#[derive(Deserialize)]
struct Sent {
    next_offset: i64,
}

/// `wait-for`: returns when the group has committed everything a run sent. Offsets are only
/// committed after storing, so every record of the run is then in ClickHouse.
pub fn wait_for(args: &[String]) -> Result<(), Failure> {
    let args = Args::parse(args, &[BROKERS, GROUP, ("--report", ""), ("--timeout", "")])?;
    let deadline = Instant::now() + Duration::from_secs(args.number("--timeout")?.into());
    let unreadable = || Failure::Usage("--report is not a readable run report".into());
    let text = std::fs::read(args.text("--report")).map_err(|_| unreadable())?;
    let report: Report = serde_json::from_slice(&text).map_err(|_| unreadable())?;
    let mut wanted = BTreeMap::new();
    for (partition, sent) in &report.partitions {
        wanted.insert(
            partition.parse().map_err(|_| unreadable())?,
            sent.next_offset,
        );
    }
    if wanted.is_empty() {
        return Ok(()); // an empty run is complete as soon as its report exists
    }

    let consumer: BaseConsumer = client_config(&args).create()?;
    let partitions: Vec<i32> = wanted.keys().copied().collect();
    loop {
        let current = committed(&consumer, &partitions)?;
        let reached = |(p, next): (&i32, &i64)| current.get(p).is_some_and(|c| c >= next);
        if wanted.iter().all(reached) {
            return Ok(());
        }
        if Instant::now() >= deadline {
            return Err(Failure::Refused(format!(
                "the run is not stored yet: committed {current:?}, needed {wanted:?}"
            )));
        }
        std::thread::sleep(Duration::from_millis(100));
    }
}

/// The group's committed offsets. Partitions without one are left out.
pub fn committed<C: ConsumerContext>(
    consumer: &BaseConsumer<C>,
    partitions: &[i32],
) -> Result<BTreeMap<i32, i64>, Failure> {
    let mut list = TopicPartitionList::new();
    for p in partitions {
        list.add_partition(TOPIC, *p);
    }
    let answer = consumer.committed_offsets(list, REQUEST)?;
    let mut offsets = BTreeMap::new();
    for element in answer.elements() {
        element.error()?;
        if let Offset::Offset(next) = element.offset() {
            offsets.insert(element.partition(), next);
        }
    }
    Ok(offsets)
}
