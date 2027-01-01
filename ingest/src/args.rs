//! Reads `--flag value` pairs. Unknown and repeated flags are errors, as in the M1 tools.

use std::collections::BTreeMap;

use crate::failure::Failure;

pub const TOPIC: &str = "telemetry.raw.v1";
pub const BROKERS: (&str, &str) = ("--brokers", "127.0.0.1:9092");
pub const GROUP: (&str, &str) = ("--group", "np-ingest");

#[derive(Debug)]
pub struct Args(BTreeMap<String, String>);

impl Args {
    /// `defaults` lists every allowed flag. An empty default marks a required one.
    pub fn parse(args: &[String], defaults: &[(&str, &str)]) -> Result<Self, Failure> {
        let mut given = BTreeMap::new();
        for pair in args.chunks(2) {
            let [flag, value] = pair else {
                return Err(Failure::Usage(format!("{} needs a value", pair[0])));
            };
            if !defaults.iter().any(|(name, _)| name == flag) {
                return Err(Failure::Usage("unknown flag".into()));
            }
            if given.insert(flag.clone(), value.clone()).is_some() {
                return Err(Failure::Usage(format!("{flag} is repeated")));
            }
        }
        for (name, default) in defaults {
            let value = given
                .entry(name.to_string())
                .or_insert_with(|| default.to_string());
            if value.is_empty() {
                return Err(Failure::Usage(format!("{name} is missing")));
            }
        }
        Ok(Args(given))
    }

    /// Panics only if the code asks for a flag it did not declare in `parse`.
    pub fn text(&self, flag: &str) -> &str {
        &self.0[flag]
    }

    pub fn number(&self, flag: &str) -> Result<u32, Failure> {
        match self.text(flag).parse() {
            Ok(n) if n > 0 => Ok(n),
            _ => Err(Failure::Usage(format!(
                "{flag} must be a whole number above 0"
            ))),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse(args: &[&str]) -> Result<Args, Failure> {
        let args: Vec<String> = args.iter().map(|a| a.to_string()).collect();
        Args::parse(&args, &[("--a", "1"), ("--b", "")])
    }

    #[test]
    fn defaults_and_required_flags() {
        let args = parse(&["--b", "7"]).unwrap();
        assert_eq!((args.text("--a"), args.number("--b").unwrap()), ("1", 7));
        for bad in [
            &[][..],
            &["--b"],
            &["--b", ""],
            &["--b", "1", "--b", "2"],
            &["--c", "1"],
        ] {
            assert!(matches!(parse(bad), Err(Failure::Usage(_))), "{bad:?}");
        }
        assert!(parse(&["--b", "0"]).unwrap().number("--b").is_err());
    }
}
