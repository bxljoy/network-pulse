//! UTC timestamps as integer microseconds since the UNIX epoch.
//!
//! The wire has one shape, `YYYY-MM-DDTHH:MM:SS.ffffffZ`, so a small parser is enough and
//! no date library is needed.

use std::fmt;

const MICROS_PER_DAY: i64 = 86_400_000_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Timestamp(i64);

/// Event times: 2000-01-01T00:00:00.000000Z to 2099-12-31T23:59:59.999999Z, inclusive.
const EVENT_MIN: i64 = days_from_civil(2000, 1, 1) * MICROS_PER_DAY;
const EVENT_MAX: i64 = days_from_civil(2100, 1, 1) * MICROS_PER_DAY - 1;
/// Window boundaries reach further, so that epoch-aligned windows can cover both ends.
const ANALYTICAL_MIN: i64 = days_from_civil(1999, 12, 31) * MICROS_PER_DAY;
const ANALYTICAL_MAX: i64 = days_from_civil(2100, 1, 2) * MICROS_PER_DAY;

impl Timestamp {
    /// Parses a timestamp in the event range.
    pub fn parse_event(text: &[u8]) -> Option<Self> {
        parse(text).filter(|t| t.in_event_range())
    }

    /// Parses a window boundary in the wider analytical range.
    pub fn parse_boundary(text: &[u8]) -> Option<Self> {
        parse(text).filter(|t| (ANALYTICAL_MIN..=ANALYTICAL_MAX).contains(&t.0))
    }

    pub fn in_event_range(self) -> bool {
        (EVENT_MIN..=EVENT_MAX).contains(&self.0)
    }

    pub fn micros(self) -> i64 {
        self.0
    }

    /// `None` on overflow; the result may lie outside every supported range.
    pub fn checked_add(self, micros: i64) -> Option<Self> {
        self.0.checked_add(micros).map(Timestamp)
    }

    pub fn checked_sub(self, micros: i64) -> Option<Self> {
        self.0.checked_sub(micros).map(Timestamp)
    }
}

/// The length of every timestamp on the wire.
pub const TEXT_LEN: usize = 27;

fn parse(text: &[u8]) -> Option<Timestamp> {
    let text: &[u8; TEXT_LEN] = text.try_into().ok()?;
    let shape = b"dddd-dd-ddTdd:dd:dd.ddddddZ";
    let matches = text.iter().zip(shape).all(|(b, s)| match s {
        b'd' => b.is_ascii_digit(),
        _ => b == s,
    });
    if !matches {
        return None;
    }
    // Safe to read digits by position now that the shape is known.
    let number = |from: usize, to: usize| {
        text[from..to]
            .iter()
            .fold(0i64, |acc, b| acc * 10 + i64::from(b - b'0'))
    };
    let (year, month, day) = (number(0, 4), number(5, 7), number(8, 10));
    let (hour, minute, second) = (number(11, 13), number(14, 16), number(17, 19));
    if !(1..=12).contains(&month)
        || !(1..=days_in_month(year, month)).contains(&day)
        || hour > 23
        || minute > 59
        || second > 59
    {
        return None;
    }
    let seconds = (hour * 60 + minute) * 60 + second;
    Some(Timestamp(
        days_from_civil(year, month, day) * MICROS_PER_DAY + seconds * 1_000_000 + number(20, 26),
    ))
}

fn days_in_month(year: i64, month: i64) -> i64 {
    match month {
        4 | 6 | 9 | 11 => 30,
        2 if year % 4 == 0 && (year % 100 != 0 || year % 400 == 0) => 29,
        2 => 28,
        _ => 31,
    }
}

/// Days from 1970-01-01 to a Gregorian date. Counting years from March puts the leap day
/// last, so month lengths follow one formula. Euclidean division keeps it right for every
/// year, not only those after 1970.
const fn days_from_civil(year: i64, month: i64, day: i64) -> i64 {
    let y = if month <= 2 { year - 1 } else { year };
    let era = y.div_euclid(400);
    let year_of_era = y.rem_euclid(400);
    let month_from_march = (month + 9) % 12;
    let day_of_year = (153 * month_from_march + 2) / 5 + day - 1;
    let day_of_era = year_of_era * 365 + year_of_era / 4 - year_of_era / 100 + day_of_year;
    era * 146_097 + day_of_era - 719_468
}

/// The inverse of [`days_from_civil`].
fn civil_from_days(days: i64) -> (i64, i64, i64) {
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = yoe + era * 400 + i64::from(month <= 2);
    (year, month, day)
}

impl fmt::Display for Timestamp {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let (year, month, day) = civil_from_days(self.0.div_euclid(MICROS_PER_DAY));
        let micros = self.0.rem_euclid(MICROS_PER_DAY);
        let seconds = micros / 1_000_000;
        write!(
            f,
            "{year:04}-{month:02}-{day:02}T{:02}:{:02}:{:02}.{:06}Z",
            seconds / 3600,
            seconds / 60 % 60,
            seconds % 60,
            micros % 1_000_000
        )
    }
}
