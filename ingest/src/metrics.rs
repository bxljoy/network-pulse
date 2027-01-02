//! Numbers for Prometheus, and the small thread that hands them out (M5 specification,
//! sections 4 and 5.1).
//!
//! The consumer thread and the writer task only add to a counter or set a gauge, and no
//! decision of the program reads a metric. Counters and gauges are atomics. A histogram has a
//! lock inside the library, held for a few additions only.

use std::collections::BTreeMap;
use std::fmt;
use std::io::{self, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use clickhouse::error::Error;
use nix::sys::resource::{UsageWho, getrusage};
use nix::sys::time::TimeValLike;
use np_engine::record::RowReason;
use prometheus_client::collector::Collector;
use prometheus_client::encoding::prometheus_text::{CONTENT_TYPE, encode};
use prometheus_client::encoding::{DescriptorEncoder, EncodeMetric};
use prometheus_client::metrics::MetricType;
use prometheus_client::metrics::counter::{ConstCounter, Counter};
use prometheus_client::metrics::family::Family;
use prometheus_client::metrics::gauge::{ConstGauge, Gauge};
use prometheus_client::metrics::histogram::Histogram;
use prometheus_client::registry::{Metric, Registry};

use crate::failure::Failure;
use crate::message::TRANSPORT_INVALID;
use crate::writer::Trouble;

/// For one whole connection, so that a client sending single bytes cannot hold the thread.
const CONNECTION_LIMIT: Duration = Duration::from_secs(2);
const REQUEST_BYTES: usize = 4096;
/// Seconds. One attempt can take up to 50 (see the timeouts in [`crate::store`]).
const INSERT_BUCKETS: [f64; 13] = [
    0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0,
];

/// One label. `&'static str` is text that is part of the program. Text from a record does not
/// live that long, so the compiler refuses it as a label.
type Label = [(&'static str, &'static str); 1];

/// One counter for each value of a fixed list.
type Counters = BTreeMap<&'static str, Counter>;

pub struct Metrics {
    registry: Registry,
    records: Counters,
    rejects: Counters,
    stored: Counter,
    insert_ok: Histogram,
    insert_failed: Histogram,
    retries: Counters,
    sink_retrying: Gauge,
    queue: Gauge,
    queue_capacity: Gauge,
    overflow: Gauge,
    paused: Gauge,
    pauses: Counter,
    commits: Counters,
    partitions: Gauge,
    loop_time: Gauge<f64, AtomicU64>,
}

/// What the consumer loop sees at the end of a turn.
pub struct Turn {
    pub queue: usize,
    pub capacity: usize,
    pub overflow: usize,
    pub paused: bool,
    pub partitions: usize,
}

impl Default for Metrics {
    fn default() -> Self {
        let mut r = Registry::with_prefix("np_ingest");
        // Cloning a metric copies a pointer: the registry and the program share the number.
        fn add<M: Metric + Clone>(r: &mut Registry, name: &str, help: &str, metric: M) -> M {
            r.register(name, help, metric.clone());
            metric
        }
        // Each value exists from the start, with 0. Otherwise the first failure would be the
        // first value of its series, and Prometheus sees no increase in a first value.
        fn fixed(
            r: &mut Registry,
            name: &str,
            help: &str,
            label: &'static str,
            values: &[&'static str],
        ) -> Counters {
            let family = add(r, name, help, Family::<Label, Counter>::default());
            let counter = |v: &&'static str| (*v, family.get_or_create_owned(&[(label, *v)]));
            values.iter().map(counter).collect()
        }

        // The library adds "_total" to the names of counters, and a full stop to the help.
        let records = fixed(
            &mut r,
            "records",
            "Records received and validated, repeats included",
            "outcome",
            &["accepted", "rejected"],
        );
        let mut reasons: Vec<_> = RowReason::ALL.iter().map(|r| r.as_str()).collect();
        reasons.push(TRANSPORT_INVALID);
        let rejects = fixed(&mut r, "rejects", "Rejected records", "reason", &reasons);
        let stored = add(
            &mut r,
            "stored_records",
            "Records confirmed in ClickHouse, repeats included",
            Counter::default(),
        );
        let inserts = add(
            &mut r,
            "insert_seconds",
            "Duration of one attempt to store one batch",
            Family::<Label, Histogram, fn() -> Histogram>::new_with_constructor(|| {
                Histogram::new(INSERT_BUCKETS)
            }),
        );
        let retries = fixed(
            &mut r,
            "insert_retries",
            "Attempts that failed and are repeated",
            "cause",
            &["network", "timeout", "server"],
        );
        let commits = fixed(
            &mut r,
            "commits",
            "Answers to offset commits",
            "result",
            &["ok", "failed"],
        );
        let mut gauge = |name, help| add(&mut r, name, help, Gauge::default());
        let metrics = Metrics {
            records,
            rejects,
            stored,
            insert_ok: inserts.get_or_create_owned(&[("outcome", "ok")]),
            insert_failed: inserts.get_or_create_owned(&[("outcome", "failed")]),
            retries,
            commits,
            sink_retrying: gauge(
                "sink_retrying",
                "1 if the last attempt failed and is being repeated",
            ),
            queue: gauge("queue_records", "Records waiting for the writer"),
            queue_capacity: gauge("queue_capacity_records", "Size of the queue"),
            overflow: gauge(
                "overflow_records",
                "Records that did not fit into the queue",
            ),
            paused: gauge("paused", "1 if the partitions are paused"),
            partitions: gauge("assigned_partitions", "Partitions owned now"),
            pauses: add(
                &mut r,
                "pauses",
                "How often a full queue paused the partitions",
                Counter::default(),
            ),
            loop_time: add(
                &mut r,
                "loop_timestamp_seconds",
                "Unix time of the last turn of the consumer loop",
                Gauge::default(),
            ),
            registry: {
                r.register_collector(Box::new(Process));
                r
            },
        };
        metrics.turned(); // otherwise the loop would look stuck since 1970
        metrics
    }
}

impl Metrics {
    /// `reject` is the reason, or `None` for an accepted record.
    pub fn received(&self, reject: Option<&str>) {
        match reject {
            None => count(&self.records, "accepted"),
            Some(reason) => {
                count(&self.records, "rejected");
                count(&self.rejects, reason);
            }
        }
    }

    pub fn stored(&self, rows: usize) {
        self.stored.inc_by(rows as u64);
    }

    /// One attempt to store a batch has ended.
    pub fn insert(&self, took: Duration, ok: bool) {
        let histogram = if ok {
            &self.insert_ok
        } else {
            &self.insert_failed
        };
        histogram.observe(took.as_secs_f64());
        if ok {
            self.sink_retrying.set(0);
        }
    }

    /// The attempt failed, and the same batch will be sent again.
    pub fn retry(&self, error: &Error) {
        self.sink_retrying.set(1);
        let cause = match error {
            Error::Network(_) => "network",
            Error::TimedOut => "timeout",
            _ => "server",
        };
        count(&self.retries, cause);
    }

    pub fn commit(&self, ok: bool) {
        count(&self.commits, if ok { "ok" } else { "failed" });
    }

    /// The queue is full and the partitions are paused. The pause at shutdown does not count.
    pub fn backpressure(&self) {
        self.pauses.inc();
    }

    pub fn turn(&self, now: &Turn) {
        self.queue.set(now.queue as i64);
        self.queue_capacity.set(now.capacity as i64);
        self.overflow.set(now.overflow as i64);
        self.paused.set(now.paused.into());
        self.partitions.set(now.partitions as i64);
        self.turned();
    }

    fn turned(&self) {
        let now = SystemTime::now().duration_since(UNIX_EPOCH);
        self.loop_time.set(now.map_or(0.0, |d| d.as_secs_f64()));
    }

    fn text(&self) -> Result<String, fmt::Error> {
        let mut text = String::new();
        encode(&mut text, &self.registry)?;
        Ok(text)
    }
}

/// An unknown value is not counted. A test makes sure that every reject reason is known.
fn count(counters: &Counters, value: &str) {
    if let Some(counter) = counters.get(value) {
        counter.inc();
    }
}

/// CPU time and memory. The system keeps these numbers, so they are read at the scrape.
#[derive(Debug)]
struct Process;

impl Collector for Process {
    fn encode(&self, mut encoder: DescriptorEncoder) -> fmt::Result {
        // Without an answer both are left out. Unknown is not 0.
        let Ok(usage) = getrusage(UsageWho::RUSAGE_SELF) else {
            return Ok(());
        };
        let micros = (usage.user_time() + usage.system_time()).num_microseconds();
        let cpu = ConstCounter::new(micros as f64 / 1e6);
        let out = encoder.encode_descriptor(
            "cpu_seconds",
            "CPU time of this process",
            None,
            cpu.metric_type(),
        )?;
        cpu.encode(out)?;
        // macOS gives bytes. (Linux would give units of 1024 bytes.)
        let memory = ConstGauge::new(usage.max_rss());
        let out = encoder.encode_descriptor(
            "max_resident_bytes",
            "Highest memory use so far",
            None,
            MetricType::Gauge,
        )?;
        memory.encode(out)
    }
}

/// Opens the port, or does nothing for "off". Called before anything else is started, so a
/// taken port stops the program before it touches Kafka.
pub fn listen(address: &str) -> Result<Option<TcpListener>, Failure> {
    if address == "off" {
        return Ok(None);
    }
    // Only a literal address counts. A name could point somewhere else tomorrow.
    match address.parse::<SocketAddr>() {
        Ok(a) if a.ip().is_loopback() => TcpListener::bind(a).map(Some).map_err(|e| {
            Failure::Refused(format!("cannot listen on --metrics-listen {address}: {e}"))
        }),
        _ => Err(Failure::Usage(
            "--metrics-listen must be off, or a loopback address like 127.0.0.1:9464".into(),
        )),
    }
}

/// Answers one connection after the other, on a thread of its own and outside the async
/// runtime. A writer that is stuck therefore cannot hide the metrics.
pub fn serve(listener: TcpListener, trouble: Arc<Trouble>) {
    std::thread::spawn(move || {
        for stream in listener.incoming() {
            // A client that fails has only itself to blame: no log line, which could block.
            let answered = stream.and_then(|stream| answer(stream, &trouble.metrics));
            if answered.is_err() {
                std::thread::sleep(Duration::from_millis(10)); // never a busy loop
            }
        }
    });
}

fn answer(mut stream: TcpStream, metrics: &Metrics) -> io::Result<()> {
    let ends = Instant::now() + CONNECTION_LIMIT;
    let request = read_head(&mut stream, ends)?;
    let (status, body) = if !request.starts_with(b"GET /metrics HTTP/1.") {
        ("404 Not Found", "only GET /metrics\n".to_owned())
    } else {
        match metrics.text() {
            Ok(text) => ("200 OK", text),
            Err(_) => ("500 Internal Server Error", String::new()),
        }
    };
    let kind = if status.starts_with("200") {
        CONTENT_TYPE
    } else {
        "text/plain"
    };
    let length = body.len();
    let answer = format!(
        "HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {length}\r\n\
         Connection: close\r\n\r\n{body}"
    );
    let mut rest = answer.as_bytes();
    while !rest.is_empty() {
        stream.set_write_timeout(Some(left(ends)?))?;
        let written = stream.write(rest)?;
        rest = &rest[written..];
    }
    Ok(())
}

/// Reads until the empty line that ends the head. More than 4 KiB is an error.
fn read_head(stream: &mut TcpStream, ends: Instant) -> io::Result<Vec<u8>> {
    let mut buffer = [0; REQUEST_BYTES];
    let mut used = 0;
    while !buffer[..used].windows(4).any(|w| w == b"\r\n\r\n") {
        stream.set_read_timeout(Some(left(ends)?))?;
        match stream.read(&mut buffer[used..])? {
            0 => return Err(io::ErrorKind::InvalidData.into()), // closed early, or full
            n => used += n,
        }
    }
    Ok(buffer[..used].to_vec())
}

/// The time that is left. None left is an error, and a timeout of 0 would be one too.
fn left(ends: Instant) -> io::Result<Duration> {
    let left = ends.saturating_duration_since(Instant::now());
    if left.is_zero() {
        return Err(io::ErrorKind::TimedOut.into());
    }
    Ok(left)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn has(metrics: &Metrics, line: &str) -> bool {
        metrics.text().unwrap().lines().any(|l| l == line)
    }

    #[test]
    fn every_label_value_exists_from_the_start_with_zero() {
        let metrics = Metrics::default();
        let text = metrics.text().unwrap();
        let series = |prefix: &str| text.lines().filter(|l| l.starts_with(prefix)).count();
        assert_eq!(series("np_ingest_rejects_total{"), 9);
        assert_eq!(series("np_ingest_records_total{"), 2);
        assert_eq!(series("np_ingest_insert_retries_total{"), 3);
        assert_eq!(series("np_ingest_commits_total{"), 2);
        // 13 limits and +Inf, for two outcomes.
        assert_eq!(series("np_ingest_insert_seconds_bucket{"), 28);
        assert!(has(
            &metrics,
            "np_ingest_rejects_total{reason=\"TRANSPORT_INVALID\"} 0"
        ));
        assert!(!text.contains("_total_total"));
        let lines = text.lines().filter(|l| !l.starts_with('#')).count();
        assert!(lines < 100, "{lines} series");
    }

    #[test]
    fn counts_appear_under_their_names() {
        let metrics = Metrics::default();
        metrics.received(None);
        for reason in RowReason::ALL {
            metrics.received(Some(reason.as_str()));
        }
        metrics.stored(9);
        metrics.insert(Duration::from_millis(30), false);
        metrics.retry(&Error::TimedOut);
        metrics.retry(&Error::Network("x".into()));
        metrics.retry(&Error::BadResponse("x".into()));
        metrics.retry(&Error::BadResponse("y".into()));
        metrics.commit(true);
        metrics.commit(true);
        metrics.commit(false);
        metrics.backpressure();
        assert!(has(&metrics, "np_ingest_sink_retrying 1"));
        metrics.insert(Duration::from_millis(3), false);
        assert!(
            has(&metrics, "np_ingest_sink_retrying 1"),
            "still not stored"
        );
        metrics.insert(Duration::from_millis(3), true);
        metrics.turn(&Turn {
            queue: 4,
            capacity: 5,
            overflow: 6,
            paused: true,
            partitions: 3,
        });
        for line in [
            "np_ingest_records_total{outcome=\"accepted\"} 1",
            "np_ingest_records_total{outcome=\"rejected\"} 8",
            "np_ingest_rejects_total{reason=\"DUPLICATE_KEY\"} 1",
            "np_ingest_stored_records_total 9",
            "np_ingest_insert_retries_total{cause=\"timeout\"} 1",
            "np_ingest_insert_retries_total{cause=\"network\"} 1",
            "np_ingest_insert_retries_total{cause=\"server\"} 2",
            "np_ingest_commits_total{result=\"ok\"} 2",
            "np_ingest_commits_total{result=\"failed\"} 1",
            "np_ingest_pauses_total 1",
            "np_ingest_insert_seconds_bucket{outcome=\"failed\",le=\"0.025\"} 1",
            "np_ingest_insert_seconds_bucket{outcome=\"failed\",le=\"0.05\"} 2",
            "np_ingest_insert_seconds_count{outcome=\"ok\"} 1",
            "np_ingest_sink_retrying 0",
            "np_ingest_queue_records 4",
            "np_ingest_queue_capacity_records 5",
            "np_ingest_overflow_records 6",
            "np_ingest_paused 1",
            "np_ingest_assigned_partitions 3",
        ] {
            assert!(has(&metrics, line), "{line}\n{}", metrics.text().unwrap());
        }
    }

    /// Assumption P4: macOS gives the memory peak in bytes, and not in KiB.
    #[test]
    fn memory_is_in_bytes() {
        let block = vec![1u8; 64 << 20]; // written to, so it is really used
        let text = Metrics::default().text().unwrap();
        let peak = text
            .lines()
            .find_map(|l| l.strip_prefix("np_ingest_max_resident_bytes "));
        let peak: u64 = peak.unwrap().parse().unwrap();
        assert!(
            (64 << 20..1 << 34).contains(&peak),
            "{peak} with {}",
            block.len()
        );
    }

    #[test]
    fn only_a_loopback_address_is_accepted() {
        assert!(listen("off").unwrap().is_none());
        for bad in [
            "0.0.0.0:0",
            "localhost:0",
            "127.0.0.1",
            ":9464",
            "192.168.1.2:0",
        ] {
            assert!(matches!(listen(bad), Err(Failure::Usage(_))), "{bad}");
        }
        let first = listen("127.0.0.1:0").unwrap().unwrap();
        let taken = first.local_addr().unwrap().to_string();
        assert!(matches!(listen(&taken), Err(Failure::Refused(_))));
    }

    fn ask(address: SocketAddr, request: &[u8]) -> String {
        let mut stream = TcpStream::connect(address).unwrap();
        stream.write_all(request).unwrap();
        let mut answer = vec![];
        let _ = stream.read_to_end(&mut answer); // a refused request may end with a reset
        String::from_utf8(answer).unwrap()
    }

    /// AC8: wrong, large and slow clients get nothing, and the next one is served.
    #[test]
    fn bad_clients_do_no_harm() {
        let listener = listen("127.0.0.1:0").unwrap().unwrap();
        let address = listener.local_addr().unwrap();
        serve(listener, Arc::default());
        let good = b"GET /metrics HTTP/1.1\r\nHost: x\r\n\r\n";

        let answer = ask(address, good);
        let (head, body) = answer.split_once("\r\n\r\n").unwrap();
        assert!(head.starts_with("HTTP/1.1 200 OK"));
        assert!(head.contains(&format!("Content-Length: {}", body.len())));
        for wrong in [
            "POST /metrics HTTP/1.1\r\n\r\n",
            "GET / HTTP/1.1\r\n\r\n",
            "x\r\n\r\n",
        ] {
            assert!(ask(address, wrong.as_bytes()).starts_with("HTTP/1.1 404"));
        }
        assert_eq!(ask(address, &[b'x'; 2 * REQUEST_BYTES]), "");

        // One byte every 200 ms would keep a limit per read alive for ever.
        let started = Instant::now();
        let mut slow = TcpStream::connect(address).unwrap();
        let sender = std::thread::spawn(move || {
            while slow.write_all(b"x").is_ok() && started.elapsed() < Duration::from_secs(6) {
                std::thread::sleep(Duration::from_millis(200));
            }
        });
        std::thread::sleep(Duration::from_millis(100));
        assert!(ask(address, good).starts_with("HTTP/1.1 200"));
        assert!(
            started.elapsed() < Duration::from_secs(3),
            "{:?}",
            started.elapsed()
        );
        sender.join().unwrap();
    }
}
