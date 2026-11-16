use std::path::PathBuf;

fn main() {
    let mut args = std::env::args_os().skip(1);
    let (Some(data_dir), Some(result_path)) = (args.next(), args.next()) else {
        eprintln!("Usage: kardo-gui-lifecycle-probe <temporary-data-dir> <result-json-path>");
        std::process::exit(2);
    };
    if args.next().is_some() {
        eprintln!("Unexpected extra arguments.");
        std::process::exit(2);
    }

    let exit_code = kardo_desktop_lib::run_gui_lifecycle_probe(
        PathBuf::from(data_dir),
        PathBuf::from(result_path),
    );
    std::process::exit(exit_code);
}
