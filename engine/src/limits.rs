//! Every resource cap in the contract (Spec sections 2 and 4), in one place.

/// Largest manifest file, in bytes (128 MiB, inclusive).
pub const MAX_MANIFEST_BYTES: u64 = 134_217_728;
/// Largest input file, in bytes including line endings (256 MiB, inclusive).
pub const MAX_INPUT_BYTES: u64 = 268_435_456;
/// Largest record content, excluding the line ending (inclusive).
pub const MAX_LINE_BYTES: usize = 65_536;
/// Most physical records in one input.
pub const MAX_ATTEMPTS: usize = 100_000;
/// Most entries in `expected_logical` and, separately, `expected_attempts`.
pub const MAX_MANIFEST_ENTRIES: usize = 100_000;
/// Most aggregation windows.
pub const MAX_WINDOWS: i64 = 100_000;
/// Deepest JSON nesting. The root container is depth 1.
pub const MAX_DEPTH: usize = 32;
/// Longest interval or window: one day in microseconds.
pub const MAX_INTERVAL_US: i64 = 86_400_000_000;
/// Default size of one read from the input.
pub const READ_BUFFER_BYTES: usize = 65_536;
