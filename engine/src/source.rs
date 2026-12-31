//! Where the two files come from.
//!
//! The trait exists so tests can count opens and reads and inject failures. Production
//! uses [`FileSource`]; the generic code compiles to direct calls either way.

use std::fs::File;
use std::io::{self, Read};
use std::path::PathBuf;

pub trait Source {
    type Manifest: Read;
    type Input: Read;

    /// Also returns the size, if known. It only helps to reserve memory; the byte cap is
    /// enforced while reading.
    fn open_manifest(&mut self) -> io::Result<(Self::Manifest, Option<u64>)>;

    /// Called only after the manifest has been accepted.
    fn open_input(&mut self) -> io::Result<Self::Input>;
}

pub struct FileSource {
    pub manifest: PathBuf,
    pub input: PathBuf,
}

impl Source for FileSource {
    type Manifest = File;
    type Input = File;

    fn open_manifest(&mut self) -> io::Result<(File, Option<u64>)> {
        let file = File::open(&self.manifest)?;
        let size = file.metadata().ok().map(|m| m.len());
        Ok((file, size))
    }

    fn open_input(&mut self) -> io::Result<File> {
        File::open(&self.input)
    }
}
