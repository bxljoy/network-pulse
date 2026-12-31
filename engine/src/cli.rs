//! `np-eval --manifest PATH --input PATH`: arguments and exit codes.

use std::ffi::OsString;
use std::fmt;
use std::io::Write;
use std::path::PathBuf;

use crate::error::RunError;
use crate::evaluation::{self, Evaluation, Verdict};
use crate::result;
use crate::source::{FileSource, Source};

pub const EXIT_COMPLETE: u8 = 0;
pub const EXIT_CONFLICTED: u8 = 2;
pub const EXIT_INCOMPLETE: u8 = 3;
/// A run error, a usage error, or output that could not be written.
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
    let run = evaluation::evaluate(source);
    report(run.as_ref().map_err(|error| &**error), out, diagnostics)
}

/// Writes the result and picks the exit code. A result that cannot be written is an
/// error, whatever its status.
pub fn report(
    run: Result<&Evaluation, &RunError>,
    out: &mut impl Write,
    diagnostics: &mut impl Write,
) -> u8 {
    if result::write(out, run).is_err() {
        let _ = writeln!(diagnostics, "np-eval: cannot write the result");
        return EXIT_ERROR;
    }
    match run.map(|evaluation| &evaluation.verdict) {
        Ok(Verdict::Complete(_)) => EXIT_COMPLETE,
        Ok(Verdict::Conflicted) => EXIT_CONFLICTED,
        Ok(Verdict::Incomplete) => EXIT_INCOMPLETE,
        Err(_) => EXIT_ERROR,
    }
}
