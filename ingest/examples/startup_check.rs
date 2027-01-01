//! AC16, startup part: how long does a new consumer wait for its partitions?
//!
//! librdkafka 2.16.0 has an open problem where a consumer that starts at a bad moment waits
//! about 300 seconds. This starts a fresh group ten times against a healthy broker and fails
//! if any of them needs more than 30 seconds.

use std::time::{Duration, Instant};

use rdkafka::config::ClientConfig;
use rdkafka::consumer::{BaseConsumer, Consumer};

fn main() {
    let mut slow = 0;
    for round in 1..=10 {
        let started = Instant::now();
        let consumer: BaseConsumer = ClientConfig::new()
            .set("bootstrap.servers", "127.0.0.1:9092")
            .set("broker.address.family", "v4")
            .set(
                "group.id",
                format!("startup-check-{}-{round}", std::process::id()),
            )
            .set("topic.metadata.refresh.interval.ms", "5000")
            .set("enable.auto.commit", "false")
            .create()
            .expect("create the consumer");
        consumer
            .subscribe(&["telemetry.raw.v1"])
            .expect("subscribe");
        let assigned = loop {
            consumer.poll(Duration::from_millis(50));
            let count = consumer.assignment().expect("read the assignment").count();
            if count == 3 || started.elapsed() > Duration::from_secs(30) {
                break count;
            }
        };
        println!(
            "round {round}: {assigned} partitions after {:?}",
            started.elapsed()
        );
        slow += i32::from(assigned != 3);
    }
    println!("librdkafka {}", rdkafka::util::get_rdkafka_version().1);
    assert_eq!(
        slow, 0,
        "a consumer did not get its partitions within 30 seconds"
    );
}
