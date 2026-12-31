use std::io::{self, BufWriter};
use std::process::ExitCode;

fn main() -> ExitCode {
    // `println!` would panic on a closed pipe, so output goes through explicit writes.
    let mut out = BufWriter::new(io::stdout().lock());
    let args = std::env::args_os().skip(1);
    ExitCode::from(np_engine::cli::run(
        args,
        &mut out,
        &mut io::stderr().lock(),
    ))
}
