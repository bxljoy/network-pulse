//! AC7, property test: random orders of events against a small model of Kafka.
//!
//! It uses the real `Progress`, `Queue` and `Batch`. Kafka, ClickHouse and the other consumers
//! are a few plain collections, so the one rule that matters can be checked after every commit:
//! **everything before a committed offset is stored.**

use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::time::{Duration, Instant};

use tokio::sync::mpsc;

use crate::batch::tests::record;
use crate::batch::{Ack, Batch};
use crate::progress::Progress;
use crate::queue::Queue;

const PARTITIONS: i32 = 3;
const RECORDS: i64 = 40;

/// A tiny random number generator. The seed is printed, so a failure can be repeated.
struct Random(u64);

impl Random {
    fn below(&mut self, limit: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % limit
    }
    fn some_partitions(&mut self) -> Vec<i32> {
        (0..PARTITIONS).filter(|_| self.below(2) == 0).collect()
    }
}

/// Offsets have gaps: record number 5 of a partition has offset 10.
fn offsets() -> impl Iterator<Item = i64> {
    (0..RECORDS).map(|n| n * 2)
}

#[derive(Default)]
struct Kafka {
    committed: BTreeMap<i32, i64>,
    stored: BTreeSet<(i32, i64)>,
}

impl Kafka {
    /// The rule itself. It is checked when a commit is requested, and again when it takes
    /// effect: storage may have caught up in between and hidden an unsafe request.
    fn check(&self, commit: &BTreeMap<i32, i64>) {
        for (&p, &next) in commit {
            for offset in offsets().filter(|o| *o < next) {
                let safe = self.stored.contains(&(p, offset));
                assert!(
                    safe,
                    "partition {p}: commit {next}, but {offset} is not stored"
                );
            }
        }
    }

    fn commit(&mut self, commit: &BTreeMap<i32, i64>) {
        self.check(commit);
        self.committed.extend(commit);
    }

    /// What the consumer asks Kafka before it reports success.
    fn says_complete(&self, progress: &Progress) -> bool {
        let wanted = progress.unconfirmed();
        wanted.iter().all(|(p, next)| self.start(*p) >= *next)
    }

    fn start(&self, p: i32) -> i64 {
        self.committed.get(&p).copied().unwrap_or(0)
    }
}

fn one_story(seed: u64) -> (usize, usize) {
    let mut random = Random(seed);
    let mut now = Instant::now();
    let mut kafka = Kafka::default();
    let (sender, mut receiver) = mpsc::channel(4);
    let (mut progress, mut queue) = (Progress::default(), Queue::new(sender));
    // Partition -> where Kafka will continue to deliver.
    let mut owned: BTreeMap<i32, i64> = BTreeMap::new();
    let mut inserting: Option<Batch> = None;
    let mut acks: VecDeque<Ack> = VecDeque::new();
    let mut commit: Option<BTreeMap<i32, i64>> = None;
    let mut received: BTreeSet<(i32, i64)> = BTreeSet::new();
    let mut stale_acks = 0;

    for step in 0..3_000 {
        // The last part is quiet: everything is assigned, nothing fails, so all must finish.
        let quiet = step >= 1_500;
        if step == 1_500 {
            let missing: Vec<i32> = (0..PARTITIONS).filter(|p| !owned.contains_key(p)).collect();
            progress.assign(&missing);
            owned.extend(missing.iter().map(|p| (*p, kafka.start(*p))));
        }
        now += Duration::from_millis(random.below(400));
        match random.below(if quiet { 14 } else { 16 }) {
            // Kafka delivers a record. Paused or not makes no difference to safety.
            0..=4 => {
                let p = random.below(PARTITIONS as u64) as i32;
                if let Some(position) = owned.get_mut(&p)
                    && let Some(offset) = offsets().find(|o| *o >= *position)
                {
                    *position = offset + 1;
                    let generation = progress.received(p, offset).unwrap();
                    received.insert((p, offset));
                    queue.push(record(p, generation, offset));
                }
            }
            5 => queue.refill(),
            6..=7 if inserting.is_none() => {
                let mut batch = Batch::default();
                for _ in 0..=random.below(4) {
                    let Ok(r) = receiver.try_recv() else { break };
                    // Skipping stale records only saves work, so do it only sometimes.
                    let current = progress.generations();
                    let stale = current.get(&r.row.position().0) != Some(&r.generation);
                    if !(stale && random.below(2) == 0) {
                        batch.push(r).unwrap();
                    }
                }
                inserting = (batch.len() > 0).then_some(batch);
            }
            8..=9 => {
                if let Some(batch) = inserting.take() {
                    let positions = batch
                        .rejects
                        .iter()
                        .map(|r| (r.kafka_partition, r.kafka_offset));
                    kafka.stored.extend(positions);
                    acks.push_back(batch.into_ack());
                }
            }
            10..=11 => {
                if let Some(ack) = acks.pop_front() {
                    let current = progress.generations();
                    let old = |(p, g): &(i32, u64)| current.get(p) != Some(g);
                    stale_acks += usize::from(ack.reached.keys().any(old));
                    progress.stored(&ack.reached);
                }
            }
            12 => {
                if let Some(offsets) = progress.start_commit(now) {
                    assert!(commit.is_none(), "two commits at once");
                    kafka.check(&offsets);
                    commit = Some(offsets);
                }
            }
            13 => {
                if let Some(mut offsets) = commit.take() {
                    let success = quiet || random.below(3) > 0;
                    // After an error, nothing, a part or everything may have been committed.
                    offsets.retain(|_, _| success || random.below(2) == 0);
                    kafka.commit(&offsets);
                    progress.commit_answered(success, now);
                }
            }
            // A full or partial rebalance. Another consumer may work on the lost partitions.
            14 => {
                let mut lost = random.some_partitions();
                lost.retain(|p| owned.contains_key(p));
                let kept_before = progress.generations();
                progress.revoke(&lost);
                queue.forget(&lost);
                for p in &lost {
                    owned.remove(p);
                    let next = (kafka.start(*p) + random.below(20) as i64).min(RECORDS * 2);
                    kafka
                        .stored
                        .extend(offsets().filter(|o| *o < next).map(|o| (*p, o)));
                    kafka.commit(&BTreeMap::from([(*p, next)]));
                }
                for (p, generation) in progress.generations() {
                    assert_eq!(kept_before[&p], generation, "a kept partition changed");
                }
            }
            15 => {
                let mut gained = random.some_partitions();
                gained.retain(|p| !owned.contains_key(p));
                progress.assign(&gained);
                owned.extend(gained.iter().map(|p| (*p, kafka.start(*p))));
            }
            _ => {}
        }
        // The program may stop at any moment. "Complete" must then be true, and not only
        // look true because partitions are gone.
        if random.below(10) == 0 && kafka.says_complete(&progress) {
            for (p, offset) in &received {
                assert!(kafka.stored.contains(&(*p, *offset)) && *offset < kafka.start(*p));
            }
        }
    }
    assert!(kafka.says_complete(&progress) && !progress.is_committing());
    for p in 0..PARTITIONS {
        let end = RECORDS * 2 - 1;
        assert!(
            kafka.start(p) >= end,
            "partition {p} stopped at {}",
            kafka.start(p)
        );
    }
    (stale_acks, queue.longest_overflow)
}

#[test]
fn no_commit_ever_passes_an_unstored_record() {
    let (mut stale_acks, mut overflow) = (0, 0);
    for seed in 1..=2_000_u64 {
        let seed = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15);
        println!("seed {seed}"); // shown only if the test fails
        let (stale, longest) = one_story(seed);
        stale_acks += stale;
        overflow = overflow.max(longest);
    }
    // Without these the test would prove nothing.
    assert!(
        stale_acks > 1_000,
        "only {stale_acks} stale acknowledgements"
    );
    assert!(overflow > 3, "the overflow list was hardly used");
}
