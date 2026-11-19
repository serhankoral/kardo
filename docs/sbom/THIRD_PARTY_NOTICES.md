# Third-party inventory and license review

Generated from the locked Cargo, Python requirements, and npm dependency inputs by `scripts/generate_sbom.py`.
CycloneDX tool versions: cargo-cyclonedx 0.5.10, cyclonedx-bom 8.0.1, npm 11.20.0.
Python package licenses come from metadata in the project backend virtual environment and are attached only to exact name/version matches.
Unknown license fields remain UNKNOWN; no license has been inferred from package names.
The Python requirements BOMs are flat lock inventories because requirements lockfiles do not encode a complete dependency graph.
The frozen backend includes a Python runtime; PyInstaller build dependencies are kept in a separate build-tool BOM.
The Tauri bundle lists the frozen backend sidecar as a resource. WebView2 is an external Windows runtime, not an application-bundled runtime in the Tauri resource list.
The bundled-runtime BOM records the build interpreter's CPython version and PyInstaller bootloader. It explicitly does not assert a byte-for-byte extracted runtime DLL comparison against the one-file sidecar.
License identifiers below are taken from the generated package metadata; this generated inventory does not reproduce the full license texts.
The frozen sidecar contains CPython runtime files and the PyInstaller one-file bootloader. PyInstaller documents its bootloader exception in its COPYING.txt: https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt.

## Component counts and unknown licenses

| Inventory | Components | Missing license metadata |
|---|---:|---:|
| `kardo-desktop-npm` | 132 | 0 |
| `kardo-desktop-rust` | 255 | 0 |
| `kardo-backend-python` | 20 | 0 |
| `kardo-backend-build-python` | 7 | 0 |
| `kardo-bundled-runtime` | 2 | 0 |

## License identifiers and packages

### kardo-desktop-npm

#### `Apache-2.0`

- `baseline-browser-mapping@2.11.37`
- `typescript@5.9.3`

#### `Apache-2.0 OR MIT`

- `@tauri-apps/api@2.12.3`
- `@tauri-apps/cli-darwin-arm64@2.12.2`
- `@tauri-apps/cli-darwin-x64@2.12.2`
- `@tauri-apps/cli-linux-arm-gnueabihf@2.12.2`
- `@tauri-apps/cli-linux-arm64-gnu@2.12.2`
- `@tauri-apps/cli-linux-arm64-musl@2.12.2`
- `@tauri-apps/cli-linux-riscv64-gnu@2.12.2`
- `@tauri-apps/cli-linux-x64-gnu@2.12.2`
- `@tauri-apps/cli-linux-x64-musl@2.12.2`
- `@tauri-apps/cli-win32-arm64-msvc@2.12.2`
- `@tauri-apps/cli-win32-ia32-msvc@2.12.2`
- `@tauri-apps/cli-win32-x64-msvc@2.12.2`
- `@tauri-apps/cli@2.12.2`

#### `BSD-3-Clause`

- `source-map-js@1.2.2`

#### `CC-BY-4.0`

- `caniuse-lite@1.0.30001826`

#### `ISC`

- `electron-to-chromium@1.5.485`
- `lru-cache@5.1.1`
- `picocolors@1.1.1`
- `semver@6.3.2`
- `yallist@3.1.1`

#### `MIT`

- `@babel/code-frame@7.29.7`
- `@babel/compat-data@7.29.7`
- `@babel/core@7.29.13`
- `@babel/generator@7.29.14`
- `@babel/helper-compilation-targets@7.29.13`
- `@babel/helper-globals@7.29.7`
- `@babel/helper-module-imports@7.29.7`
- `@babel/helper-module-transforms@7.29.14`
- `@babel/helper-plugin-utils@7.29.7`
- `@babel/helper-string-parser@7.29.14`
- `@babel/helper-validator-identifier@7.29.7`
- `@babel/helper-validator-option@7.29.7`
- `@babel/helpers@7.29.14`
- `@babel/parser@7.29.14`
- `@babel/plugin-transform-react-jsx-self@7.29.7`
- `@babel/plugin-transform-react-jsx-source@7.29.7`
- `@babel/template@7.29.7`
- `@babel/traverse@7.29.14`
- `@babel/types@7.29.14`
- `@esbuild/aix-ppc64@0.28.2`
- `@esbuild/android-arm64@0.28.2`
- `@esbuild/android-arm@0.28.2`
- `@esbuild/android-x64@0.28.2`
- `@esbuild/darwin-arm64@0.28.2`
- `@esbuild/darwin-x64@0.28.2`
- `@esbuild/freebsd-arm64@0.28.2`
- `@esbuild/freebsd-x64@0.28.2`
- `@esbuild/linux-arm64@0.28.2`
- `@esbuild/linux-arm@0.28.2`
- `@esbuild/linux-ia32@0.28.2`
- `@esbuild/linux-loong64@0.28.2`
- `@esbuild/linux-mips64el@0.28.2`
- `@esbuild/linux-ppc64@0.28.2`
- `@esbuild/linux-riscv64@0.28.2`
- `@esbuild/linux-s390x@0.28.2`
- `@esbuild/linux-x64@0.28.2`
- `@esbuild/netbsd-arm64@0.28.2`
- `@esbuild/netbsd-x64@0.28.2`
- `@esbuild/openbsd-arm64@0.28.2`
- `@esbuild/openbsd-x64@0.28.2`
- `@esbuild/openharmony-arm64@0.28.2`
- `@esbuild/sunos-x64@0.28.2`
- `@esbuild/win32-arm64@0.28.2`
- `@esbuild/win32-ia32@0.28.2`
- `@esbuild/win32-x64@0.28.2`
- `@jridgewell/gen-mapping@0.3.13`
- `@jridgewell/remapping@2.3.5`
- `@jridgewell/resolve-uri@3.1.3`
- `@jridgewell/sourcemap-codec@1.6.0`
- `@jridgewell/trace-mapping@0.3.31`
- `@rolldown/pluginutils@1.0.0-rc.3`
- `@rollup/rollup-android-arm-eabi@4.68.3`
- `@rollup/rollup-android-arm64@4.68.3`
- `@rollup/rollup-android-x64@4.68.3`
- `@rollup/rollup-darwin-arm64@4.68.3`
- `@rollup/rollup-darwin-x64@4.68.3`
- `@rollup/rollup-freebsd-arm64@4.68.3`
- `@rollup/rollup-freebsd-x64@4.68.3`
- `@rollup/rollup-linux-arm-gnueabihf@4.68.3`
- `@rollup/rollup-linux-arm-musleabihf@4.68.3`
- `@rollup/rollup-linux-arm64-gnu@4.68.3`
- `@rollup/rollup-linux-arm64-musl@4.68.3`
- `@rollup/rollup-linux-loong64-gnu@4.68.3`
- `@rollup/rollup-linux-loong64-musl@4.68.3`
- `@rollup/rollup-linux-ppc64-gnu@4.68.3`
- `@rollup/rollup-linux-ppc64-musl@4.68.3`
- `@rollup/rollup-linux-riscv64-gnu@4.68.3`
- `@rollup/rollup-linux-riscv64-musl@4.68.3`
- `@rollup/rollup-linux-s390x-gnu@4.68.3`
- `@rollup/rollup-linux-x64-gnu@4.68.3`
- `@rollup/rollup-linux-x64-musl@4.68.3`
- `@rollup/rollup-openbsd-x64@4.68.3`
- `@rollup/rollup-openharmony-arm64@4.68.3`
- `@rollup/rollup-win32-arm64-msvc@4.68.3`
- `@rollup/rollup-win32-ia32-msvc@4.68.3`
- `@rollup/rollup-win32-x64-gnu@4.68.3`
- `@rollup/rollup-win32-x64-msvc@4.68.3`
- `@types/babel__core@7.20.5`
- `@types/babel__generator@7.27.0`
- `@types/babel__template@7.4.4`
- `@types/babel__traverse@7.28.0`
- `@types/estree@1.0.10`
- `@types/react-dom@19.3.0`
- `@types/react@19.3.0`
- `@vitejs/plugin-react@5.1.4`
- `browserslist@4.29.5`
- `convert-source-map@2.0.0`
- `csstype@3.2.3`
- `debug@4.4.3`
- `esbuild@0.28.2`
- `escalade@3.2.0`
- `fdir@6.5.0`
- `fsevents@2.3.3`
- `gensync@1.0.0-beta.2`
- `js-tokens@4.0.0`
- `jsesc@3.1.0`
- `json5@2.2.3`
- `ms@2.1.3`
- `nanoid@3.3.20`
- `node-releases@2.0.64`
- `picomatch@4.0.7`
- `postcss@8.5.32`
- `react-dom@19.3.1`
- `react-refresh@0.18.0`
- `react@19.3.1`
- `rollup@4.68.3`
- `scheduler@0.28.0`
- `tinyglobby@0.2.17`
- `update-browserslist-db@1.3.4`
- `vite@7.3.8`

### kardo-desktop-rust

#### `(MIT OR Apache-2.0) AND Unicode-3.0`

- `unicode-ident@1.0.27`

#### `0BSD OR MIT OR Apache-2.0`

- `adler2@2.0.1`

#### `Apache-2.0`

- `tao@0.37.2`

#### `Apache-2.0  OR  MIT`

- `fnv@1.0.7`

#### `Apache-2.0 AND ISC`

- `ring@0.17.14`

#### `Apache-2.0 AND MIT`

- `dpi@0.1.2`

#### `Apache-2.0 OR BSL-1.0`

- `ryu@1.0.23`

#### `Apache-2.0 OR ISC OR MIT`

- `rustls@0.23.46`

#### `Apache-2.0 OR MIT`

- `autocfg@1.5.1`
- `bit-set@0.8.0`
- `bit-vec@0.8.0`
- `cargo_toml@1.0.1`
- `ctor@1.0.13`
- `equivalent@1.0.3`
- `fastrand@2.5.0`
- `idna_adapter@1.2.2`
- `indexmap@1.9.3`
- `indexmap@2.14.2`
- `muda@0.20.0`
- `pin-project-lite@0.2.17`
- `rustc-hash@2.1.3`
- `tauri-build@2.7.2`
- `tauri-codegen@2.7.4`
- `tauri-macros@2.7.4`
- `tauri-runtime-wry@2.12.3`
- `tauri-runtime@2.12.2`
- `tauri-utils@2.10.2`
- `tauri@2.12.3`
- `utf8_iter@1.1.0`
- `utf_types@1.0.0`
- `uuid@1.29.2`
- `window-vibrancy@0.8.1`
- `wry@0.57.2`
- `zeroize@1.9.1`

#### `BSD-3-Clause`

- `alloc-no-stdlib@3.0.0`
- `alloc-stdlib@0.3.0`
- `subtle@2.6.1`

#### `BSD-3-Clause AND MIT`

- `brotli@9.1.1`

#### `BSD-3-Clause OR MIT`

- `brotli-decompressor@6.3.1`

#### `CC0-1.0 OR MIT-0 OR Apache-2.0`

- `dunce@1.0.5`

#### `CDLA-Permissive-2.0`

- `webpki-roots@1.0.12`

#### `ISC`

- `rustls-webpki@0.103.17`
- `untrusted@0.9.0`

#### `MIT`

- `bytes@1.12.1`
- `cargo_metadata@0.19.2`
- `cfb@0.14.0`
- `darling@0.23.0`
- `darling_core@0.23.0`
- `darling_macro@0.23.0`
- `derive_more-impl@2.1.1`
- `derive_more@2.1.1`
- `dom_query@0.28.0`
- `embed-resource@3.0.12`
- `generic-array@0.14.7`
- `ico@0.6.0`
- `infer@0.22.0`
- `mio@1.2.5`
- `new_debug_unreachable@1.0.6`
- `phf@0.13.1`
- `phf_codegen@0.13.1`
- `phf_generator@0.13.1`
- `phf_macros@0.13.1`
- `phf_shared@0.13.1`
- `plist@1.10.3`
- `precomputed-hash@0.1.1`
- `quick-xml@0.42.0`
- `schemars@0.8.22`
- `schemars@0.9.0`
- `schemars@1.2.3`
- `schemars_derive@0.8.22`
- `simd-adler32@0.3.10`
- `strsim@0.11.1`
- `synstructure@0.14.0`
- `tauri-winres@0.3.7`
- `tokio@1.54.1`
- `tracing-core@0.1.36`
- `tracing@0.1.44`
- `urlpattern@0.6.0`
- `vswhom-sys@0.1.3`
- `vswhom@0.1.0`
- `webview2-com-macros@0.8.1`
- `webview2-com-sys@0.39.1`
- `webview2-com@0.39.1`
- `winnow@1.0.5`
- `winreg@0.56.0`

#### `MIT OR Apache-2.0`

- `anyhow@1.0.104`
- `base64@0.22.1`
- `base64@0.23.1`
- `bitflags@2.13.2`
- `block-buffer@0.10.4`
- `bs58@0.5.1`
- `camino@1.2.6`
- `cargo-platform@0.1.9`
- `cc@1.11.2`
- `cfg-if@1.0.5`
- `chrono@0.4.45`
- `cookie@0.18.2`
- `cookie_store@0.22.1`
- `cpufeatures@0.2.17`
- `crc32fast@1.5.5`
- `crossbeam-channel@0.5.17`
- `crossbeam-utils@0.8.23`
- `crypto-common@0.1.7`
- `deranged@0.5.9`
- `digest@0.10.7`
- `dirs-sys@0.5.0`
- `dirs@7.0.0`
- `displaydoc@0.2.7`
- `document-features@0.2.12`
- `dtoa@1.0.11`
- `dyn-clone@1.0.20`
- `erased-serde@0.4.11`
- `fdeflate@0.3.7`
- `find-msvc-tools@0.1.15`
- `flate2@1.1.11`
- `form_urlencoded@1.2.2`
- `getrandom@0.2.17`
- `getrandom@0.3.4`
- `getrandom@0.4.3`
- `glob@0.3.4`
- `hashbrown@0.12.3`
- `hashbrown@0.17.1`
- `heck@0.5.0`
- `hex@0.4.3`
- `html5ever@0.39.0`
- `http@1.5.0`
- `httparse@1.10.1`
- `ident_case@1.0.1`
- `idna@1.1.0`
- `itoa@1.0.19`
- `json-patch@4.2.0`
- `jsonptr@0.7.1`
- `keyboard-types@0.8.3`
- `libc@0.2.191`
- `litrs@1.0.1`
- `lock_api@0.4.14`
- `log@0.4.35`
- `markup5ever@0.39.0`
- `mime@0.3.18`
- `num-conv@0.2.2`
- `num-traits@0.2.19`
- `once_cell@1.21.4`
- `parking_lot@0.12.5`
- `parking_lot_core@0.9.12`
- `percent-encoding@2.3.2`
- `png@0.18.1`
- `powerfmt@0.2.1`
- `proc-macro2@1.0.107`
- `quote@1.0.47`
- `ref-cast-impl@1.0.27`
- `ref-cast@1.0.27`
- `regex-automata@0.4.18`
- `regex-syntax@0.8.11`
- `regex@1.13.1`
- `rustc_version@0.4.1`
- `rustls-pki-types@1.16.0`
- `scopeguard@1.2.0`
- `semver@1.0.28`
- `serde-untagged@0.1.9`
- `serde@1.0.228`
- `serde_core@1.0.228`
- `serde_derive@1.0.228`
- `serde_derive_internals@0.29.1`
- `serde_json@1.0.145`
- `serde_repr@0.1.21`
- `serde_spanned@1.1.3`
- `serde_with@3.22.0`
- `serde_with_macros@3.22.0`
- `serialize-to-javascript-impl@0.1.2`
- `serialize-to-javascript@0.1.2`
- `servo_arc@0.4.3`
- `sha2@0.10.9`
- `shlex@2.0.1`
- `siphasher@1.0.4`
- `smallvec@1.16.5`
- `socket2@0.6.5`
- `softbuffer@0.4.8`
- `stable_deref_trait@1.2.1`
- `string_cache@0.9.0`
- `string_cache_codegen@0.6.1`
- `syn@2.0.119`
- `syn@3.0.10`
- `tendril@0.5.1`
- `thiserror-impl@2.0.21`
- `thiserror@2.0.21`
- `time-core@0.1.9`
- `time-macros@0.2.32`
- `time@0.3.55`
- `toml@1.2.1+spec-1.1.0`
- `toml_datetime@1.1.3+spec-1.1.0`
- `toml_parser@1.1.5+spec-1.1.0`
- `toml_writer@1.2.0+spec-1.1.0`
- `tray-icon@0.25.1`
- `typeid@1.0.3`
- `typenum@1.20.1`
- `unicode-segmentation@1.13.3`
- `ureq-proto@0.5.3`
- `ureq@3.1.4`
- `url@2.5.8`
- `utf-8@0.7.6`
- `version_check@0.9.5`
- `web-time@1.1.0`
- `web_atoms@0.2.6`
- `windows-collections@0.3.2`
- `windows-core@0.62.2`
- `windows-future@0.3.2`
- `windows-implement@0.60.2`
- `windows-interface@0.59.3`
- `windows-link@0.2.1`
- `windows-numerics@0.3.1`
- `windows-result@0.4.1`
- `windows-strings@0.5.1`
- `windows-sys@0.61.2`
- `windows-threading@0.2.1`
- `windows-version@0.1.7`
- `windows@0.62.2`

#### `MIT OR Apache-2.0 OR Zlib`

- `raw-window-handle@0.6.2`

#### `MIT OR Zlib OR Apache-2.0`

- `miniz_oxide@0.8.9`
- `miniz_oxide@0.9.1`

#### `MPL-2.0`

- `cssparser-macros@0.7.1`
- `cssparser@0.37.0`
- `dtoa-short@0.3.5`
- `option-ext@0.2.0`
- `selectors@0.38.0`

#### `Unicode-3.0`

- `icu_collections@2.4.0`
- `icu_locale_core@2.4.0`
- `icu_normalizer@2.4.0`
- `icu_normalizer_data@2.4.0`
- `icu_properties@2.4.0`
- `icu_properties_data@2.4.0`
- `icu_provider@2.4.0`
- `litemap@0.8.3`
- `potential_utf@0.1.6`
- `tinystr@0.8.5`
- `writeable@0.6.4`
- `yoke-derive@0.8.4`
- `yoke@0.8.4`
- `zerofrom-derive@0.1.8`
- `zerofrom@0.1.8`
- `zerotrie@0.2.5`
- `zerovec-derive@0.11.7`
- `zerovec@0.11.9`

#### `Unlicense OR MIT`

- `aho-corasick@1.1.5`
- `byteorder@1.5.0`
- `jiff-core@0.1.5`
- `jiff-tzdb-platform@0.1.3`
- `jiff-tzdb@0.1.9`
- `jiff@0.2.43`
- `memchr@2.8.3`
- `same-file@1.0.6`
- `walkdir@2.5.0`
- `winapi-util@0.1.11`

#### `Zlib`

- `foldhash@0.2.0`
- `zlib-rs@0.6.8`

#### `Zlib OR Apache-2.0 OR MIT`

- `tinyvec@1.13.3`

### kardo-backend-python

#### `Apache-2.0`

- `opentelemetry-api@1.45.2`
- `tzdata@2026.6`

#### `BSD-3-Clause`

- `click@8.5.1`
- `httpcore@1.0.9`
- `httpx@0.28.1`
- `idna@3.20`
- `python-dateutil@4.0.0`
- `starlette@1.10.0`
- `uvicorn@0.54.0`

#### `License :: OSI Approved :: BSD License`

- `httpx@0.28.1`

#### `License :: OSI Approved :: Mozilla Public License 2.0 (MPL 2.0)`

- `certifi@2026.10.23`

#### `MIT`

- `annotated-doc@0.0.6`
- `annotated-types@0.8.0`
- `anyio@4.16.0`
- `fastapi@0.162.7`
- `github-copilot-sdk@1.0.34`
- `h11@0.16.0`
- `pydantic@2.14.3`
- `pydantic_core@2.50.4`
- `typing-inspection@0.4.5`

#### `MPL-2.0`

- `certifi@2026.10.23`

#### `PSF-2.0`

- `typing_extensions@4.16.0`

### kardo-backend-build-python

#### `Apache-2.0 OR BSD-2-Clause`

- `packaging@26.3`

#### `BSD-3-Clause`

- `pywin32-ctypes@0.2.3`

#### `GPL-2.0-only`

- `pyinstaller-hooks-contrib@2026.10`
- `pyinstaller@6.22.3`

#### `License :: OSI Approved :: Apache Software License`

- `pyinstaller-hooks-contrib@2026.10`

#### `MIT`

- `altgraph@0.17.5`
- `pefile@2024.8.26`
- `setuptools@84.2.1`

### kardo-bundled-runtime

#### `GPL-2.0-or-later WITH Bootloader-exception`

- `PyInstaller bootloader@6.22.3`

#### `Python Software Foundation License Version 2`

- `CPython runtime@3.12.14`


## Unresolved licenses

All listed package components had license identifiers or expressions in their source metadata. This is an inventory, not legal advice.
