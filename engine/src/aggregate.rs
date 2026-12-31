//! Exact window metrics (Spec section 6). Integers only: no value is ever a float.

use std::fmt;

use crate::manifest::Windows;
use crate::record::Content;
use crate::time::Timestamp;

/// A checked operation overflowed or left its valid range. Real input cannot reach this (100,000 values below
/// 2^63 fit `i128` easily), but a wrong total must be impossible, not just unlikely.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Overflow;

impl fmt::Display for Overflow {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("arithmetic overflow")
    }
}

impl std::error::Error for Overflow {}

/// A running total.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Total(pub i128);

impl Total {
    pub fn add(&mut self, value: i64) -> Result<(), Overflow> {
        self.0 = self.0.checked_add(i128::from(value)).ok_or(Overflow)?;
        Ok(())
    }
}

/// Numerator and denominator as they were summed, never reduced.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ratio {
    pub numerator: i128,
    pub denominator: i128,
}

impl Ratio {
    /// `None` when there is nothing to divide by. That is not the same as zero.
    fn new(numerator: Total, denominator: Total) -> Option<Self> {
        (denominator.0 != 0).then_some(Ratio {
            numerator: numerator.0,
            denominator: denominator.0,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Bucket {
    pub start: Timestamp,
    pub end: Timestamp,
    pub observation_count: Total,
    pub bytes: Total,
    pub packets_sent: Total,
    pub packets_lost: Total,
    pub packet_loss: Option<Ratio>,
    pub sample_count: Total,
    pub latency_sum: Total,
    pub latency_mean: Option<Ratio>,
    pub latency_p95: Option<i64>,
    pub latency_p99: Option<i64>,
}

/// One bucket for each window, including empty ones. Each observation belongs whole to
/// the window that holds its interval start, even if the interval ends in a later one.
///
/// All of `contents` must start inside `windows`; a complete snapshot guarantees it.
pub fn aggregate<'a>(
    windows: &Windows,
    contents: impl IntoIterator<Item = &'a Content>,
) -> Result<Vec<Bucket>, Overflow> {
    let width = windows.width.get();
    let mut sums: Vec<Sums> = Vec::new();
    sums.resize_with(windows.count() as usize, Sums::default);
    for content in contents {
        let bucket = content
            .interval_start()
            .and_then(|start| start.micros().checked_sub(windows.start.micros()))
            .and_then(|offset| usize::try_from(offset / width).ok())
            .and_then(|i| sums.get_mut(i));
        // An observation outside every window would make the totals wrong, so fail.
        bucket.ok_or(Overflow)?.add(content)?;
    }
    let mut start = windows.start;
    sums.into_iter()
        .map(|sums| {
            let end = start.checked_add(width).ok_or(Overflow)?;
            let bucket = sums.finish(start, end)?;
            start = end;
            Ok(bucket)
        })
        .collect()
}

#[derive(Default)]
struct Sums {
    observations: Total,
    bytes: Total,
    sent: Total,
    lost: Total,
    latency: Total,
    samples: Vec<i64>,
}

impl Sums {
    fn add(&mut self, content: &Content) -> Result<(), Overflow> {
        self.observations.add(1)?;
        self.bytes.add(content.bytes_delta.get())?;
        self.sent.add(content.packets_sent.get())?;
        self.lost.add(content.packets_lost.get())?;
        if let Some(latency) = content.latency_us {
            self.latency.add(latency.get())?;
            self.samples.push(latency.get());
        }
        Ok(())
    }

    fn finish(mut self, start: Timestamp, end: Timestamp) -> Result<Bucket, Overflow> {
        self.samples.sort_unstable();
        let sample_count = Total(self.samples.len() as i128);
        Ok(Bucket {
            start,
            end,
            observation_count: self.observations,
            bytes: self.bytes,
            packets_sent: self.sent,
            packets_lost: self.lost,
            packet_loss: Ratio::new(self.lost, self.sent),
            sample_count,
            latency_sum: self.latency,
            latency_mean: Ratio::new(self.latency, sample_count),
            latency_p95: nearest_rank(&self.samples, 95)?,
            latency_p99: nearest_rank(&self.samples, 99)?,
        })
    }
}

/// The value at one-based rank `ceil(percent * n / 100)`, or `None` without samples.
/// `sorted` keeps repeated samples; `percent` is 1 to 100.
pub fn nearest_rank(sorted: &[i64], percent: i128) -> Result<Option<i64>, Overflow> {
    let product = percent.checked_mul(sorted.len() as i128).ok_or(Overflow)?;
    let rank = product.checked_add(99).ok_or(Overflow)? / 100;
    let index = usize::try_from(rank).map_err(|_| Overflow)?.checked_sub(1);
    Ok(index.and_then(|i| sorted.get(i)).copied())
}
