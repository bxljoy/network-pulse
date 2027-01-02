//! Inserts a batch into ClickHouse, once. Repeating is the writer's decision.

use std::time::Duration;

use clickhouse::error::Error;
use clickhouse::{Client, RowOwned, RowWrite};
use tokio::time::timeout;

use crate::batch::Batch;
use crate::crash;

// The client has no time limits of its own. Without these, a server that accepts a connection
// and then says nothing would stop the writer for ever, without any error.
const SEND_TIMEOUT: Duration = Duration::from_secs(10);
const END_TIMEOUT: Duration = Duration::from_secs(30);

/// ClickHouse error numbers that usually go away: timeouts (159, 209), too many queries (202),
/// network trouble (210), memory limit (241), too many parts (252), and a query that was
/// cancelled (394). ClickHouse cancels all running inserts when it is stopped.
const TEMPORARY_CODES: [u32; 7] = [159, 202, 209, 210, 241, 252, 394];

/// The client's whole text for an empty answer with this status. ClickHouse gives it to a
/// request that arrives while the server is closing. The text belongs to the pinned client
/// version. With any other words after it, the answer is unknown and not temporary.
const CLOSING: &str = "503 Service Unavailable";

/// The two tables as the writer sees them. Tests replace them with a fake.
pub trait Tables {
    /// Returns `Ok` only when every row of the batch is in its table.
    async fn insert(&self, batch: &Batch) -> Result<(), Error>;
}

pub struct Store {
    client: Client,
}

impl Tables for Store {
    async fn insert(&self, batch: &Batch) -> Result<(), Error> {
        self.insert_rows("observations", &batch.observations)
            .await?;
        crash::reached("between-inserts");
        self.insert_rows("rejects", &batch.rejects).await
    }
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

    async fn insert_rows<T: RowOwned + RowWrite>(
        &self,
        table: &str,
        rows: &[T],
    ) -> Result<(), Error> {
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
pub fn is_temporary(error: &Error) -> bool {
    match error {
        Error::Network(_) | Error::TimedOut => true,
        Error::BadResponse(text) => {
            text == CLOSING || server_code(text).is_some_and(|code| TEMPORARY_CODES.contains(&code))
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

    /// XIA-163: the answers of a server that is being stopped, as they were recorded.
    #[test]
    fn a_server_that_is_stopping_is_temporary() {
        let server = |text: &str| is_temporary(&Error::BadResponse(text.into()));
        assert!(server(
            "Code: 394. DB::Exception: Query was cancelled. (QUERY_WAS_CANCELLED) \
             (version 26.8.82.12 (official build))"
        ));
        assert!(server("503 Service Unavailable"));
        for other in [
            "503 Service Unavailable: no such table",
            "Code: 60. DB::Exception: 503 Service Unavailable",
            "500 Internal Server Error",
            "403 Forbidden",
            "404 Not Found",
            "503",
            "",
            "Code: 3940. DB::Exception: x",
            "Code: 497. DB::Exception: Not enough privileges",
        ] {
            assert!(!server(other), "{other}");
        }
    }
}
