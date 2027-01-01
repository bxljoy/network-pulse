//! Inserts a batch into ClickHouse, and repeats it for as long as the problem is temporary.

use std::time::Duration;

use clickhouse::error::Error;
use clickhouse::{Client, RowOwned, RowWrite};
use serde_json::json;
use tokio::time::{sleep, timeout};

use crate::batch::Batch;
use crate::crash;
use crate::failure::Failure;

// The client has no time limits of its own. Without these, a server that accepts a connection
// and then says nothing would stop the consumer for ever, without any error.
const SEND_TIMEOUT: Duration = Duration::from_secs(10);
const END_TIMEOUT: Duration = Duration::from_secs(30);

const FIRST_WAIT: Duration = Duration::from_millis(100);
const LONGEST_WAIT: Duration = Duration::from_secs(10);

/// ClickHouse error numbers that usually go away: timeouts (159, 209), too many queries (202),
/// network trouble (210), memory limit (241) and too many parts (252).
const TEMPORARY_CODES: [u32; 6] = [159, 202, 209, 210, 241, 252];

pub struct Store {
    client: Client,
}

impl Store {
    pub fn new(url: &str, database: &str, password: &str) -> Self {
        let client = Client::default()
            .with_url(url)
            .with_user("networkpulse")
            .with_password(password)
            .with_database(database)
            // ClickHouse 26.8 may collect inserts in memory first. One insert here is already
            // a whole batch, and its success must mean that the rows are in the table.
            .with_setting("async_insert", "0");
        Store { client }
    }

    /// Returns `Ok` only when every row is in its table. Both tables are written again after
    /// a temporary error, because the outcome of a broken insert is unknown. That can store
    /// a row twice, and every query allows for it.
    pub async fn write(&self, batch: &Batch) -> Result<(), Failure> {
        let mut wait = FIRST_WAIT;
        loop {
            match self.try_write(batch).await {
                Ok(()) => return Ok(()),
                Err(error) if is_temporary(&error) => {
                    let wait_ms = wait.as_millis() as u64;
                    let error = error.to_string();
                    eprintln!(
                        "{}",
                        json!({"event": "insert_retry", "wait_ms": wait_ms, "error": error})
                    );
                    sleep(wait).await;
                    wait = (wait * 2).min(LONGEST_WAIT);
                }
                Err(error) => return Err(Failure::Store(error)),
            }
        }
    }

    async fn try_write(&self, batch: &Batch) -> Result<(), Error> {
        self.insert("observations", &batch.observations).await?;
        crash::reached("between-inserts");
        self.insert("rejects", &batch.rejects).await
    }

    async fn insert<T: RowOwned + RowWrite>(&self, table: &str, rows: &[T]) -> Result<(), Error> {
        if rows.is_empty() {
            return Ok(());
        }
        // The first insert into a table also asks the server for its columns. The client's
        // two timeouts do not cover that question, so it gets one here.
        let insert = timeout(SEND_TIMEOUT, self.client.insert::<T>(table)).await;
        let mut insert = insert
            .map_err(|_| Error::TimedOut)??
            .with_timeouts(Some(SEND_TIMEOUT), Some(END_TIMEOUT));
        for row in rows {
            insert.write(row).await?;
        }
        // Without `end`, dropping the insert would abort it. Only its success counts.
        insert.end().await
    }
}

/// When in doubt, the answer is no: the program stops without a commit, and a restart
/// continues at the same place.
fn is_temporary(error: &Error) -> bool {
    match error {
        Error::Network(_) | Error::TimedOut => true,
        Error::BadResponse(text) => {
            server_code(text).is_some_and(|code| TEMPORARY_CODES.contains(&code))
        }
        _ => false,
    }
}

/// Reads the number from "Code: 241. DB::Exception: ...". The client gives only the text.
fn server_code(text: &str) -> Option<u32> {
    let after = text.trim_start().strip_prefix("Code:")?;
    after.split('.').next()?.trim().parse().ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_known_problems_are_temporary() {
        let server = |text: &str| is_temporary(&Error::BadResponse(text.into()));
        assert!(server("Code: 241. DB::Exception: Memory limit exceeded"));
        assert!(server("Code: 252. DB::Exception: Too many parts"));
        assert!(!server("Code: 60. DB::Exception: Table does not exist"));
        assert!(!server("Code: 516. DB::Exception: Authentication failed"));
        assert!(!server("something about Code: 241"));
        assert!(is_temporary(&Error::TimedOut));
        assert!(!is_temporary(&Error::SchemaMismatch("x".into())));
    }
}
