#!/usr/bin/env python3
"""Generate reproducible CycloneDX inventories from the checked-in lockfiles."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SBOM_DIR = ROOT / "docs" / "sbom"
TOOLS_DIR = ROOT / ".tools" / "sbom-tools"
PYTHON_TOOL_DIR = TOOLS_DIR / "python"
CARGO_TOOL = TOOLS_DIR / "cargo" / "bin" / "cargo-cyclonedx.exe"
PYTHON_LOCKS = {
    "kardo-backend-python": ROOT / "apps" / "backend" / "requirements.lock",
    "kardo-backend-build-python": ROOT / "apps" / "backend" / "requirements-build.lock",
}
PYTHON_ENV_BOM = SBOM_DIR / "kardo-backend-python-environment.cdx.json"
OUTPUTS = {
    "kardo-desktop-npm": ROOT / "apps" / "desktop" / "package-lock.json",
    "kardo-desktop-rust": ROOT / "apps" / "desktop" / "src-tauri" / "Cargo.lock",
    **PYTHON_LOCKS,
}


def run(args: list[str], *, cwd: Path = ROOT, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=300,
    )
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {args!r}\n{result.stderr}")
    return result.stdout


def normalized_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def lock_packages(path: Path) -> dict[str, str]:
    packages: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        match = re.match(r"^([A-Za-z0-9_.-]+)==([A-Za-z0-9.+!-]+)(?:\s*;.*)?$", line)
        if not match:
            raise ValueError(f"Unsupported lock entry in {path}: {line!r}")
        packages[normalized_name(match.group(1))] = match.group(2)
    return packages


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def npm_command(*arguments: str) -> list[str]:
    npm_entry = shutil.which("npm")
    node = shutil.which("node")
    if not npm_entry or not node:
        raise FileNotFoundError("Node.js and npm are required to build the npm SBOM")
    npm_cli = Path(npm_entry).resolve().parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
    if not npm_cli.is_file():
        raise FileNotFoundError(f"Could not locate npm CLI JavaScript entry point: {npm_cli}")
    return [node, str(npm_cli), *arguments]


def deterministic_identity(data: dict, inputs: list[Path], label: str) -> None:
    digest = hashlib.sha256()
    digest.update(label.encode("utf-8"))
    for path in inputs:
        digest.update(path.relative_to(ROOT).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    identity = str(uuid.uuid5(uuid.NAMESPACE_URL, digest.hexdigest()))
    data["serialNumber"] = f"urn:uuid:{identity}"
    metadata = data.setdefault("metadata", {})
    metadata.pop("timestamp", None)
    metadata.setdefault("properties", []).append(
        {"name": "kardo:reproducible-input-sha256", "value": digest.hexdigest()}
    )


def overlay_python_licenses(bom: dict, environment_bom: dict, locked: dict[str, str]) -> list[str]:
    installed = {
        (normalized_name(component["name"]), component.get("version")): component
        for component in environment_bom.get("components", [])
        if component.get("name")
    }
    seen: set[tuple[str, str]] = set()
    unresolved: list[str] = []
    for component in bom.get("components", []):
        name = normalized_name(component["name"])
        version = str(component.get("version", ""))
        expected = locked.get(name)
        if expected != version:
            raise ValueError(f"SBOM lock mismatch for {component['name']}: {version} != {expected}")
        seen.add((name, version))
        source = installed.get((name, version))
        if source:
            for field in ("licenses", "description", "externalReferences"):
                if source.get(field):
                    component[field] = source[field]
        if not component.get("licenses"):
            component.setdefault("properties", []).append(
                {"name": "kardo:license-status", "value": "UNKNOWN"}
            )
            unresolved.append(f"{component['name']}=={version}")
    expected_set = {(name, version) for name, version in locked.items()}
    if seen != expected_set:
        missing = sorted(expected_set - seen)
        raise ValueError(f"CycloneDX output did not contain all lock entries: {missing}")
    return unresolved


def bundled_runtime_bom() -> dict:
    backend_python = ROOT / "apps" / "backend" / ".venv" / "Scripts" / "python.exe"
    details = json.loads(
        run(
            [
                str(backend_python), "-c",
                "import json, pathlib, sys; p=pathlib.Path(sys.base_prefix); "
                "print(json.dumps({'version': '.'.join(map(str, sys.version_info[:3])), "
                "'base_prefix': str(p), 'license': str(p / 'LICENSE.txt'), "
                "'dll': str(p / 'python312.dll')}))",
            ]
        )
    )
    build_locked = lock_packages(PYTHON_LOCKS["kardo-backend-build-python"])
    pyinstaller_version = build_locked.get("pyinstaller")
    if not pyinstaller_version:
        raise ValueError("PyInstaller is missing from the frozen-backend build lock")
    license_text = Path(details["license"]).read_text(encoding="utf-8", errors="replace")
    python_license_name = next(
        (line.strip().rstrip(".") for line in license_text.splitlines() if "Software Foundation License Version" in line),
        None,
    )
    if not python_license_name:
        raise ValueError("Could not identify the bundled CPython license title from LICENSE.txt")
    if not Path(details["dll"]).is_file():
        raise FileNotFoundError(f"Bundled Python runtime DLL input is missing: {details['dll']}")

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "name": "kardo-frozen-backend-runtime",
                "version": details["version"],
                "bom-ref": "pkg:generic/kardo-frozen-backend-runtime@" + details["version"],
            },
            "properties": [
                {"name": "kardo:runtime-evidence", "value": "Frozen with the locked PyInstaller build tool; CPython DLL is present in the selected build interpreter. Exact extracted sidecar DLL byte comparison is not asserted."},
                {"name": "kardo:external-runtime", "value": "WebView2 is supplied by Windows and is not bundled by the Tauri resource configuration."},
            ],
        },
        "components": [
            {
                "type": "framework",
                "name": "CPython runtime",
                "version": details["version"],
                "purl": "pkg:generic/cpython@" + details["version"],
                "licenses": [{"license": {"name": python_license_name}}],
                "properties": [{"name": "kardo:runtime-evidence", "value": "Build interpreter base contains python312.dll; one-file sidecar was not bytewise extracted for version verification."}],
            },
            {
                "type": "library",
                "name": "PyInstaller bootloader",
                "version": pyinstaller_version,
                "purl": f"pkg:pypi/pyinstaller@{pyinstaller_version}",
                "licenses": [{"expression": "GPL-2.0-or-later WITH Bootloader-exception"}],
                "externalReferences": [{"type": "website", "url": "https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt"}],
                "properties": [{"name": "kardo:runtime-evidence", "value": "Bootloader is embedded by the locked PyInstaller one-file build."}],
            },
        ],
    }


def generate() -> None:
    SBOM_DIR.mkdir(parents=True, exist_ok=True)
    for name, path in OUTPUTS.items():
        if not path.is_file():
            raise FileNotFoundError(f"SBOM input is missing: {path}")

    if not CARGO_TOOL.is_file():
        raise FileNotFoundError(f"Install cargo-cyclonedx 0.5.10 into {TOOLS_DIR / 'cargo'} first")
    if not PYTHON_TOOL_DIR.is_dir():
        raise FileNotFoundError(f"Install cyclonedx-bom 8.0.1 into {PYTHON_TOOL_DIR} first")

    npm_version = run(npm_command("--version")).strip()
    if npm_version != "11.20.0":
        raise RuntimeError(f"Expected npm 11.20.0, found {npm_version}")
    cargo_version = run([str(CARGO_TOOL), "cyclonedx", "--version"]).strip()
    if cargo_version != "cargo-cyclonedx-cyclonedx 0.5.10":
        raise RuntimeError(f"Expected cargo-cyclonedx 0.5.10, found {cargo_version}")
    python_env = os.environ.copy()
    python_env["PYTHONPATH"] = str(PYTHON_TOOL_DIR)
    python_version = run([sys.executable, "-m", "cyclonedx_py", "--version"], env=python_env).strip()
    if python_version != "8.0.1":
        raise RuntimeError(f"Expected cyclonedx-bom 8.0.1, found {python_version}")

    unresolved: dict[str, list[str]] = {}

    npm_output = run(
        npm_command(
            "sbom", "--package-lock-only", "--sbom-format", "cyclonedx",
            "--sbom-type", "application", "--prefix", str(ROOT / "apps" / "desktop"),
        )
    )
    npm_bom = json.loads(npm_output)
    deterministic_identity(npm_bom, [OUTPUTS["kardo-desktop-npm"]], "kardo-desktop-npm")
    write_json(SBOM_DIR / "kardo-desktop-npm.cdx.json", npm_bom)

    crate_dir = ROOT / "apps" / "desktop" / "src-tauri"
    cargo_generated = crate_dir / "kardo-desktop.cdx.json"
    if cargo_generated.exists():
        raise FileExistsError(f"Refusing to overwrite pre-existing file: {cargo_generated}")
    try:
        run(
            [
                str(CARGO_TOOL), "cyclonedx", "--manifest-path", str(crate_dir / "Cargo.toml"),
                "--format", "json", "--describe", "crate", "--target", "x86_64-pc-windows-msvc",
                "--spec-version", "1.6", "--quiet",
            ]
        )
        cargo_bom = read_json(cargo_generated)
    finally:
        cargo_generated.unlink(missing_ok=True)
    root_component = cargo_bom["metadata"]["component"]
    old_refs: dict[str, str] = {}
    stable_root_ref = f"pkg:cargo/{root_component['name']}@{root_component['version']}"
    old_refs[root_component["bom-ref"]] = stable_root_ref
    root_component["bom-ref"] = stable_root_ref
    root_component["purl"] = stable_root_ref
    for index, component in enumerate(root_component.get("components", [])):
        old = component.get("bom-ref")
        new = f"{stable_root_ref}#target-{index}"
        if old:
            old_refs[old] = new
            component["bom-ref"] = new
        component.pop("purl", None)
    for dependency in cargo_bom.get("dependencies", []):
        dependency["ref"] = old_refs.get(dependency["ref"], dependency["ref"])
        dependency["dependsOn"] = [old_refs.get(ref, ref) for ref in dependency.get("dependsOn", [])]
    deterministic_identity(cargo_bom, [OUTPUTS["kardo-desktop-rust"]], "kardo-desktop-rust")
    write_json(SBOM_DIR / "kardo-desktop-rust.cdx.json", cargo_bom)

    runtime_env_bom = SBOM_DIR / ".python-environment.cdx.json"
    try:
        run(
            [
                sys.executable, "-m", "cyclonedx_py", "environment",
                str(ROOT / "apps" / "backend" / ".venv"), "--pyproject",
                str(ROOT / "apps" / "backend" / "pyproject.toml"), "--output-reproducible",
                "--of", "JSON", "-o", str(runtime_env_bom),
            ],
            env=python_env,
        )
        environment_bom = read_json(runtime_env_bom)
    finally:
        runtime_env_bom.unlink(missing_ok=True)

    for name, lockfile in PYTHON_LOCKS.items():
        lock_bom_path = SBOM_DIR / f".{name}.raw.cdx.json"
        try:
            args = [
                sys.executable, "-m", "cyclonedx_py", "requirements", "--output-reproducible",
                "--of", "JSON", "-o", str(lock_bom_path),
            ]
            if name == "kardo-backend-python":
                args.extend(["--pyproject", str(ROOT / "apps" / "backend" / "pyproject.toml")])
            args.append(str(lockfile))
            run(args, env=python_env)
            python_bom = read_json(lock_bom_path)
        finally:
            lock_bom_path.unlink(missing_ok=True)
        locked = lock_packages(lockfile)
        unresolved[name] = overlay_python_licenses(python_bom, environment_bom, locked)
        deterministic_identity(python_bom, [lockfile], name)
        python_bom.setdefault("metadata", {}).setdefault("properties", []).append(
            {
                "name": "kardo:dependency-graph",
                "value": "Flat lockfile inventory; transitive dependency edges are not inferred",
            }
        )
        write_json(SBOM_DIR / f"{name}.cdx.json", python_bom)

    runtime_bom = bundled_runtime_bom()
    deterministic_identity(
        runtime_bom,
        [ROOT / "apps" / "backend" / "requirements-build.lock", ROOT / "apps" / "desktop" / "src-tauri" / "tauri.conf.json"],
        "kardo-bundled-runtime",
    )
    write_json(SBOM_DIR / "kardo-bundled-runtime.cdx.json", runtime_bom)

    counts: dict[str, int] = {}
    license_unknown: dict[str, list[str]] = {}
    license_groups: dict[str, dict[str, list[str]]] = {}
    for name in ("kardo-desktop-npm", "kardo-desktop-rust", *PYTHON_LOCKS.keys(), "kardo-bundled-runtime"):
        bom = read_json(SBOM_DIR / f"{name}.cdx.json")
        groups: dict[str, list[str]] = {}
        unknown: list[str] = []
        for component in bom.get("components", []):
            values = component.get("licenses", [])
            if not values:
                unknown.append(f"{component.get('name')}@{component.get('version')}")
                continue
            labels: set[str] = set()
            for item in values:
                if "license" in item:
                    license_data = item["license"]
                    label = license_data.get("id") or license_data.get("name") or "UNKNOWN"
                elif "expression" in item:
                    label = item["expression"]
                else:
                    label = "UNKNOWN"
                labels.add(label)
            package = f"{component.get('name')}@{component.get('version', 'unknown')}"
            for label in sorted(labels):
                groups.setdefault(label, []).append(package)
        counts[name] = len(bom.get("components", []))
        license_unknown[name] = sorted(unknown)
        license_groups[name] = {label: sorted(packages, key=str.casefold) for label, packages in sorted(groups.items())}

    report = [
        "# Third-party inventory and license review",
        "",
        "Generated from the locked Cargo, Python requirements, and npm dependency inputs by `scripts/generate_sbom.py`.",
        "CycloneDX tool versions: cargo-cyclonedx 0.5.10, cyclonedx-bom 8.0.1, npm 11.20.0.",
        "Python package licenses come from metadata in the project backend virtual environment and are attached only to exact name/version matches.",
        "Unknown license fields remain UNKNOWN; no license has been inferred from package names.",
        "The Python requirements BOMs are flat lock inventories because requirements lockfiles do not encode a complete dependency graph.",
        "The frozen backend includes a Python runtime; PyInstaller build dependencies are kept in a separate build-tool BOM.",
        "The Tauri bundle lists the frozen backend sidecar as a resource. WebView2 is an external Windows runtime, not an application-bundled runtime in the Tauri resource list.",
        "The bundled-runtime BOM records the build interpreter's CPython version and PyInstaller bootloader. It explicitly does not assert a byte-for-byte extracted runtime DLL comparison against the one-file sidecar.",
        "License identifiers below are taken from the generated package metadata; this generated inventory does not reproduce the full license texts.",
        "The frozen sidecar contains CPython runtime files and the PyInstaller one-file bootloader. PyInstaller documents its bootloader exception in its COPYING.txt: https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt.",
        "",
        "## Component counts and unknown licenses",
        "",
        "| Inventory | Components | Missing license metadata |",
        "|---|---:|---:|",
    ]
    for name, count in counts.items():
        report.append(f"| `{name}` | {count} | {len(license_unknown[name])} |")
    report.extend(["", "## License identifiers and packages", ""])
    for inventory, groups in license_groups.items():
        report.extend([f"### {inventory}", ""])
        for license_label, packages in groups.items():
            report.append(f"#### `{license_label}`")
            report.append("")
            report.extend(f"- `{package}`" for package in packages)
            report.append("")
    report.extend(["", "## Unresolved licenses", ""])
    any_unknown = False
    for name, packages in license_unknown.items():
        if packages:
            any_unknown = True
            report.append(f"### {name}")
            report.append("")
            report.extend(f"- `{package}` — UNKNOWN" for package in packages)
            report.append("")
    if not any_unknown:
        report.append("All listed package components had license identifiers or expressions in their source metadata. This is an inventory, not legal advice.")
    report.append("")
    (SBOM_DIR / "THIRD_PARTY_NOTICES.md").write_text("\n".join(report), encoding="utf-8")

    for path in SBOM_DIR.glob("*.cdx.json"):
        data = read_json(path)
        if data.get("bomFormat") != "CycloneDX" or not data.get("specVersion"):
            raise ValueError(f"Invalid CycloneDX document header: {path}")
        refs = {item.get("bom-ref") for item in data.get("components", []) if item.get("bom-ref")}
        refs.add(data.get("metadata", {}).get("component", {}).get("bom-ref"))
        for dependency in data.get("dependencies", []):
            if dependency.get("ref") not in refs:
                raise ValueError(f"Dangling dependency reference in {path}: {dependency.get('ref')}")
            dangling = set(dependency.get("dependsOn", [])) - refs
            if dangling:
                raise ValueError(f"Dangling dependencies in {path}: {sorted(dangling)}")

    print(json.dumps({"components": counts, "unknown_licenses": license_unknown}, indent=2))


if __name__ == "__main__":
    generate()
