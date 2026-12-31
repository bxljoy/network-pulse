//! `np-eval --manifest PATH --input PATH`: arguments and exit codes.

use std::ffi::OsString;
use std::fmt;
use std::io::Write;
use std::path::PathBuf;

use crate::result;
use crate::snapshot;
use crate::source::{FileSource, Source};

/// A run error, a usage error, or output that could not be written. The other codes
/// (0 complete, 2 conflicted, 3 incomplete) arrive with the evaluator in M1-C.
pub const EXIT_ERROR: u8 = 4;

/// Names a flag from the fixed list, never what the user typed.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum UsageError {
    UnknownArgument,
    Repeated(&'static str),
    Missing(&'static str),
    MissingValue(&'static str),
}

impl fmt::Display for UsageError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            UsageError::UnknownArgument => write!(f, "unknown or positional argument"),
            UsageError::Repeated(flag) => write!(f, "{flag}: repeated"),
            UsageError::Missing(flag) => write!(f, "{flag}: missing"),
            UsageError::MissingValue(flag) => write!(f, "{flag}: missing value"),
        }
    }
}

const MANIFEST: &str = "--manifest";
const INPUT: &str = "--input";

/// Works on OS strings, so a path that is not UTF-8 is an ordinary path.
pub fn parse_args(args: impl IntoIterator<Item = OsString>) -> Result<FileSource, UsageError> {
    let mut args = args.into_iter();
    let (mut manifest, mut input) = (None, None);
    while let Some(arg) = args.next() {
        let (flag, slot) = if arg == MANIFEST {
            (MANIFEST, &mut manifest)
        } else if arg == INPUT {
            (INPUT, &mut input)
        } else {
            return Err(UsageError::UnknownArgument);
        };
        if slot.is_some() {
            return Err(UsageError::Repeated(flag));
        }
        // The next token is always the value, even if it starts with "--".
        *slot = Some(PathBuf::from(
            args.next().ok_or(UsageError::MissingValue(flag))?,
        ));
    }
    Ok(FileSource {
        manifest: manifest.ok_or(UsageError::Missing(MANIFEST))?,
        input: input.ok_or(UsageError::Missing(INPUT))?,
    })
}

/// The whole program apart from process setup. Returns the exit code.
pub fn run(
    args: impl IntoIterator<Item = OsString>,
    out: &mut impl Write,
    diagnostics: &mut impl Write,
) -> u8 {
    match parse_args(args) {
        Ok(mut source) => evaluate(&mut source, out, diagnostics),
        Err(usage) => {
            // If stderr itself fails there is nobody left to tell, so ignore that.
            let _ = writeln!(diagnostics, "np-eval: usage error: {usage}");
            EXIT_ERROR
        }
    }
}

pub fn evaluate<S: Source>(
    source: &mut S,
    out: &mut impl Write,
    diagnostics: &mut impl Write,
) -> u8 {
    match snapshot::read(source, |_row| {}) {
        Ok(_snapshot) => {
            // Until M1-C there is nothing true to say about a readable snapshot, so
            // stdout stays empty (plan 7.1).
            let _ = writeln!(
                diagnostics,
                "np-eval: evaluation is not implemented yet (M1-C)"
            );
        }
        Err(error) => {
            if result::write_run_error(out, &error).is_err() {
                let _ = writeln!(diagnostics, "np-eval: cannot write the result");
            }
        }
    }
    EXIT_ERROR
}
