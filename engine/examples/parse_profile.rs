//! Memory profile of reading, parsing and framing (plan 7.4). `make profile` runs it.
//!
//! ```text
//! parse_profile generate SCENARIO PATH   writes the test file, in small chunks
//! parse_profile manifest PATH            what np-eval does with a manifest
//! parse_profile input PATH               what np-eval does with an input
//! ```
//!
//! Generating and reading are separate processes, so the measured peak is only the reader.

use std::error::Error;
use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::Path;

use np_engine::digest::{self, Hash32};
use np_engine::domain::{Count, DurationUs, Identifier};
use np_engine::framing::{Framer, Step};
use np_engine::limits::{MAX_INPUT_BYTES, MAX_MANIFEST_BYTES, MAX_MANIFEST_ENTRIES};
use np_engine::manifest;
use np_engine::record::Content;
use np_engine::source::{FileSource, Source};
use np_engine::time::Timestamp;

type Outcome = Result<(), Box<dyn Error>>;

fn main() -> Outcome {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args[..] {
        ["generate", scenario, path] => generate(scenario, path),
        ["manifest", path] => read_manifest(path),
        ["input", path] => read_input(path),
        _ => Err("usage: parse_profile generate SCENARIO PATH | manifest PATH | input PATH".into()),
    }
}

fn read_manifest(path: &str) -> Outcome {
    let mut source = FileSource {
        manifest: path.into(),
        input: path.into(),
    };
    let (reader, size) = source.open_manifest()?;
    let bytes = manifest::read(reader, size).map_err(|e| format!("{e:?}"))?;
    let hash = Hash32::of(&bytes);
    let outcome = match manifest::parse(&bytes) {
        Ok(m) => format!(
            "accepted logical={} attempts={}",
            m.logical.len(),
            m.attempts.len()
        ),
        Err(fault) => format!("{fault:?}"),
    };
    println!("bytes={} sha256={hash} outcome={outcome}", bytes.len());
    Ok(())
}

fn read_input(path: &str) -> Outcome {
    let mut framer = Framer::new(File::open(path)?);
    let mut oversized = 0;
    loop {
        match framer.next_record().map_err(|e| format!("{e:?}"))? {
            Step::Record(r) => oversized += usize::from(r.content.is_none()),
            Step::End {
                input_sha256,
                records,
            } => {
                println!("sha256={input_sha256} records={records} oversized={oversized}");
                return Ok(());
            }
        }
    }
}

fn generate(scenario: &str, path: &str) -> Outcome {
    let mut out = BufWriter::new(File::create_new(Path::new(path))?);
    match scenario {
        "distinct-keys" => distinct_keys(&mut out)?,
        "repeated-keys" => repeated_keys(&mut out)?,
        "largest-legal" => largest_legal(&mut out)?,
        "padded" => padded(&mut out)?,
        "one-line" => fill(&mut out, b'x', MAX_INPUT_BYTES)?,
        _ => return Err("unknown scenario".into()),
    }
    out.flush()?;
    Ok(())
}

fn fill(out: &mut impl Write, byte: u8, mut count: u64) -> std::io::Result<()> {
    let block = [byte; 8192];
    while count > 0 {
        let n = count.min(block.len() as u64);
        out.write_all(&block[..n as usize])?;
        count -= n;
    }
    Ok(())
}

/// One object with as many short distinct keys as fit under 128 MiB.
fn distinct_keys(out: &mut impl Write) -> std::io::Result<()> {
    const DIGITS: &[u8] = b"0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_";
    let mut room = MAX_MANIFEST_BYTES - 2;
    out.write_all(b"{")?;
    for n in 0.. {
        let mut member = Vec::with_capacity(10);
        member.extend_from_slice(if n == 0 { b"\"" } else { b",\"" });
        let mut rest = n;
        loop {
            member.push(DIGITS[rest % DIGITS.len()]);
            rest /= DIGITS.len();
            if rest == 0 {
                break;
            }
        }
        member.extend_from_slice(b"\":0");
        if member.len() as u64 > room {
            break;
        }
        room -= member.len() as u64;
        out.write_all(&member)?;
    }
    out.write_all(b"}")
}

/// The most keys any 128 MiB file can hold: five bytes per member, all duplicates.
fn repeated_keys(out: &mut impl Write) -> std::io::Result<()> {
    let members = (MAX_MANIFEST_BYTES - 1) / 5; // {"":0,"":0,...,"":0}
    out.write_all(b"{\"\":0")?;
    for _ in 1..members {
        out.write_all(b",\"\":0")?;
    }
    out.write_all(b"}")
}

const START: &str = "2026-01-01T00:00:00.000000Z";
const END: &str = "2026-01-02T00:00:00.000000Z";

fn header(out: &mut impl Write, dataset: &str) -> std::io::Result<()> {
    write!(
        out,
        "{{\"manifest_version\":1,\"dataset_id\":\"{dataset}\",\"profile\":\"curated\",\
         \"generator_version\":null,\"seed\":null,\"base_time\":null,\"generator_config\":null,\
         \"window_us\":\"86400000000\",\"window_start\":\"{START}\",\"window_end\":\"{END}\",\
         \"input_sha256\":\"{:064}\",\"expected_logical\":[",
        0
    )
}

/// 100,000 logical entries and attempts with the longest legal identifiers and numbers.
fn largest_legal(out: &mut impl Write) -> Outcome {
    let long = "x".repeat(Identifier::MAX_LEN);
    let id = |text: &str| Identifier::new(text.as_bytes()).ok_or("identifier");
    let max = Count::from_canonical(i64::MAX.to_string().as_bytes()).ok_or("count")?;
    let interval = Count::from_canonical(b"1")
        .and_then(DurationUs::new)
        .ok_or("interval")?;
    let observed_at = Timestamp::parse_event(b"2026-01-01T12:00:00.000000Z").ok_or("time")?;
    let content = |n: usize| -> Result<Content, Box<dyn Error>> {
        Ok(Content {
            dataset_id: id(&long)?,
            node_id: id(&format!("n{n:0>63}"))?,
            source_seq: max,
            observed_at,
            interval_us: interval,
            region: id(&long)?,
            network_domain: id(&long)?,
            bytes_delta: max,
            packets_sent: max,
            packets_lost: max,
            latency_us: Some(max),
        })
    };
    header(out, &long)?;
    for n in 0..MAX_MANIFEST_ENTRIES {
        let c = content(n)?;
        let event_id = c.event_id();
        let payload = digest::payload_hash(&event_id, &c);
        let comma = if n == 0 { "" } else { "," };
        write!(
            out,
            "{comma}{{\"event_id\":\"{event_id}\",\"payload_hash\":\"{payload}\",\
             \"business_content\":{{\"schema_version\":1,\"dataset_id\":\"{long}\",\
             \"node_id\":\"{}\",\"stream_id\":\"interval-v1\",\"source_seq\":{max},\
             \"event_id\":\"{event_id}\",\"observed_at\":\"{observed_at}\",\"interval_us\":1,\
             \"region\":\"{long}\",\"network_domain\":\"{long}\",\"bytes_delta\":{max},\
             \"packets_sent\":{max},\"packets_lost\":{max},\"latency_us\":{max}}}}}",
            c.node_id.as_str(),
            max = max.get(),
        )?;
    }
    write!(out, "],\"expected_attempts\":[")?;
    for n in 0..MAX_MANIFEST_ENTRIES {
        let comma = if n == 0 { "" } else { "," };
        let event_id = content(n)?.event_id();
        write!(
            out,
            "{comma}{{\"delivery_index\":\"{n}\",\"raw_line_sha256\":\"{:064}\",\
             \"expected_disposition\":\"VALID\",\"expected_reason\":null,\
             \"event_id\":\"{event_id}\"}}",
            0
        )?;
    }
    write!(out, "]}}")?;
    Ok(())
}

/// A small legal manifest, padded with spaces to exactly 128 MiB.
fn padded(out: &mut impl Write) -> std::io::Result<()> {
    let mut small = Vec::new();
    header(&mut small, "padded")?;
    small.extend_from_slice(b"],\"expected_attempts\":[]}");
    out.write_all(&small)?;
    fill(out, b' ', MAX_MANIFEST_BYTES - small.len() as u64)
}
