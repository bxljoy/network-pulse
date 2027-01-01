//! Every reason to stop. Temporary problems never get here; they are retried where they occur.

use std::fmt;

use rdkafka::error::KafkaError;

#[derive(Debug)]
pub enum Failure {
    Usage(String),
    Kafka(KafkaError),
    /// ClickHouse refused an insert for a reason that waiting will not fix.
    Store(clickhouse::error::Error),
    /// Something that the design says cannot happen. Going on could lose data.
    Broken(String),
    /// A check gave a clear "no", such as a run that did not finish in time.
    Refused(String),
}

impl fmt::Display for Failure {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Failure::Usage(text) => write!(f, "usage error: {text}"),
            Failure::Kafka(error) => write!(f, "Kafka error: {error}"),
            Failure::Store(error) => {
                write!(f, "ClickHouse error, this batch was not committed: {error}")
            }
            Failure::Broken(text) => write!(f, "internal error: {text}"),
            Failure::Refused(text) => f.write_str(text),
        }
    }
}

impl std::error::Error for Failure {}

/// Lets `?` turn a Kafka error into a `Failure`.
impl From<KafkaError> for Failure {
    fn from(error: KafkaError) -> Self {
        Failure::Kafka(error)
    }
}
