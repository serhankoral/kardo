use sha2::{Digest, Sha256};
use std::env;
use std::fs;
use std::path::PathBuf;

fn main() {
    tauri_build::build();

    let manifest_dir =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Cargo sets manifest dir"));
    let backend = manifest_dir.join("../../backend/build/frozen-backend/kardo-backend.exe");
    println!("cargo:rerun-if-changed={}", backend.display());

    if env::var("PROFILE").as_deref() == Ok("release") {
        let bytes = fs::read(&backend).unwrap_or_else(|error| {
            panic!(
                "packaged backend is required to build release: {} ({error})",
                backend.display()
            )
        });
        let digest = format!("{:x}", Sha256::digest(bytes));
        println!("cargo:rustc-env=KARDO_BACKEND_SHA256={digest}");
    }
}
