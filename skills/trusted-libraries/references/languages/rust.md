---
language: Rust
registry: cargo
verified: 2026-12-29
---

# Rust

Contents: [Project facts](#project-facts) · [Standard library first](#standard-library-first) · [Catalog](#catalog) · [Contested choices](#contested-choices) · [Commands](#commands) · [Known traps](#known-traps)

## Project facts

- **Toolchain version**: `rust-version` in `Cargo.toml` (the minimum supported version), then `rust-toolchain.toml`, then `rustc --version`. Pass the lowest one as `--runtime`.
- **Workspace**: if the root `Cargo.toml` has `[workspace.dependencies]`, add the version there and use `workspace = true` in the member crate.
- **Library or application**: a library should keep its dependencies and enabled features few, because every user inherits them, and avoid exposing dependency types in its public API.
- **Async or not**: check for `tokio` before adding anything that needs a runtime. Do not make a program async for one HTTP call; `reqwest` has a `blocking` feature.

## Standard library first

"Since" is the Rust version that stabilised the feature. If the project's minimum version is lower, use the crate instead.

| Need | Built-in | Since | Use the crate when |
| --- | --- | --- | --- |
| Lazy or one-time globals | `std::sync::LazyLock` | 1.80 | Never; replaces `lazy_static` and most uses of `once_cell` (`OnceLock` is available from 1.70) |
| Terminal detection | `std::io::IsTerminal` | 1.70 | Never; replaces `atty` |
| Threads that borrow local data | `std::thread::scope` | 1.63 | You want a work-stealing pool: `rayon` |
| Channel, many senders and one receiver | `std::sync::mpsc` | 1.0 | You need several receivers or `select!`: `crossbeam`. In async code: `tokio::sync` |
| File locks | `File::lock`, `File::try_lock` | 1.89 | Older toolchains |
| Read one directory | `std::fs::read_dir` | 1.0 | You need recursion, symlink control or pruning: `walkdir` |
| One or two positional arguments | `std::env::args` | 1.0 | You need flags, help or subcommands: `clap` |
| Elapsed time, timestamps | `std::time::{Instant, Duration, SystemTime}` | 1.0 | You need calendar dates, parsing or formatting: see [Dates](#dates) |
| Error type for one or two cases | `enum` with `impl std::error::Error` | 1.0 | There are more variants or sources: `thiserror` |
| Iterator chains | `std::iter`, `[T]::as_chunks` (1.88), `is_sorted` (1.82) | see left | You need `join`, `sorted`, `unique`, `tuple_windows`: `itertools` |
| Simple text search | `str::find`, `split_once`, `strip_prefix` | 1.0 | There is a real pattern: `regex` |
| Unit and integration tests | `#[test]`, `cargo test` | 1.0 | You need statistical benchmarks: `criterion` |
| Code generation | `macro_rules!` | 1.0 | You need derive or attribute macros: `syn`, `quote`, `proc-macro2` |

The standard library has no random numbers, regex, JSON, HTTP, TLS or cryptographic hashes. Use the catalog, and never use `std::hash` for security.

## Catalog

| Need | Use | Notes |
| --- | --- | --- |
| Serialization | `serde` | Enable the `derive` feature |
| JSON | `serde_json` | Prefer typed structs over `Value` |
| TOML | `toml` | For reading and writing config. To edit a file and keep its comments, use `toml_edit` from the same project |
| Async runtime | `tokio` | Applications can use `full`. Libraries should enable only the features they need |
| Async combinators | `futures` | For streams, `join_all` and similar. `tokio` alone covers basic tasks and `select!` |
| Byte buffers | `bytes` | For network protocols and zero-copy sharing. Otherwise `Vec<u8>` |
| Errors in applications | `anyhow` | Add context with `.context()` at each boundary |
| Errors in libraries | `thiserror` | Callers can match on variants. Often used together with `anyhow`: libraries define, applications report |
| CLI arguments | `clap` | Enable the `derive` feature |
| Regular expressions | `regex` | Compile once, in a `LazyLock`. No look-around or backreferences, by design |
| HTTP client | `reqwest` | Reuse one `Client`. `json`, `form` and `query` are separate features |
| Low-level HTTP | `hyper` | Only for building a server, proxy or framework. As a client, use `reqwest` |
| Service middleware | `tower` | Timeouts, retries, limits. Usually arrives with a web framework |
| TLS | `rustls` | Usually enabled through `reqwest` or `sqlx` features. Add directly only to configure TLS yourself |
| Structured logs and spans | `tracing` | Applications and anything async. Applications also need `tracing-subscriber` |
| Logging facade | `log` | Small synchronous libraries. `tracing` can emit and collect `log` records, so both can coexist |
| Data parallelism | `rayon` | CPU-bound work over collections. Not for I/O; keep it off async threads |
| Concurrency primitives | `crossbeam` | Multi-receiver channels, queues, `CachePadded` |
| Random numbers | `rand` | For keys and tokens, use the operating system's generator that it exposes |
| Dates | `time` | Default for new code. See [Dates](#dates) |
| Database access | `sqlx` / `diesel` | Contested: [Database layer](#database-layer) |
| Iterator helpers | `itertools` | Only where `std::iter` does not fit |
| Recursive directory walk | `walkdir` | To respect `.gitignore`, use `ignore` |
| Temporary files | `tempfile` | Handles unique names and cleanup. Do not build temporary paths by hand |
| Password hashing | `argon2` | Use the PHC string API, which stores parameters and salt with the hash |
| Checksum, standard formats | `sha2` | When a protocol, file format or partner requires SHA-2 |
| Fast content hash | `blake3` | Your own cache keys, deduplication and integrity checks |
| Procedural macros | `syn`, `quote`, `proc-macro2` | Always used together. Enable only the `syn` features you need |
| Benchmarks | `criterion` | Dev dependency, with `harness = false` for the bench target |

Neither `sha2` nor `blake3` is suitable for passwords.

## Contested choices

Ask the user, unless SKILL.md says the answer is settled.

### Database layer

| Option | Choose it when | Cost |
| --- | --- | --- |
| `sqlx` | The code is async, and you want to write SQL. Its `query!` macros check queries at compile time | The macros need a database at build time, or committed `.sqlx` metadata. Needs a recent toolchain |
| `diesel` | You want a typed query builder and ORM, and compile-time checks with no database at build time | Synchronous; async needs `diesel-async`. More schema and trait code |

### Dates

Use `time` for new code. It is the only maintained date crate in the owner's list.

| Option | Choose it when | Cost |
| --- | --- | --- |
| `time` | UTC timestamps, fixed offsets, parsing and formatting. Both database crates support it | No named time zones such as `America/Bogota` |
| `jiff` | You need named time zones or daylight-saving arithmetic. Recommended by chrono's own maintainers | Outside the owner's list, so ask before adding it. `sqlx` needs `jiff-sqlx` |
| `chrono` | Only where the project already uses it | Unmaintained: see [Known traps](#known-traps) |

## Commands

| Action | Command |
| --- | --- |
| Add | `cargo add <crate>@<version> --features <a,b>` |
| Add as dev dependency | `cargo add --dev <crate>@<version>` |
| Update one crate | `cargo update -p <crate> --precise <version>` |
| Reproducible build | `cargo build --locked` |
| List what would update | `cargo update --dry-run --verbose` |
| Audit | `cargo audit` (separate install) or `cargo deny check advisories` |

`serde = "1.0.230"` in `Cargo.toml` means "this or any compatible newer version". The lockfile pins the real one, so commit `Cargo.lock` for applications and libraries alike.

**Resolve a version by hand** if the script cannot run: open `https://crates.io/crates/<name>/versions`, and pick the newest version with no prerelease label that is not yanked and is 7 or more days old. `cargo info <crate>@<version>` shows its `rust-version` and features.

**Make the 7-day wait permanent.** From Rust 1.100, Cargo can apply it to transitive dependencies too. Offer the setting; do not add it unasked.

```toml
# .cargo/config.toml
[registry]
global-min-publish-age = "7 days"
```

## Known traps

- **`chrono` is unmaintained** (RUSTSEC-2026-0543), and `chrono-tz` no longer gets time zone updates. Do not add either to a project that lacks them. In a project that uses `chrono`, keep using it for the task at hand, tell the user about the advisory, and offer a migration as separate work.
- **Minimum Rust version.** `sqlx`, `diesel`, `time` and `criterion` require recent toolchains. Always pass `--runtime` when resolving them.
- **`0.x` crates break on minor versions.** For Cargo, `0.12` to `0.13` is a major change. Treat it as one, for example in `reqwest`, `rand`, `sqlx`, `rustls` and `sha2`.
- **`reqwest` 0.13** uses `rustls` by default, and moved `query` and `form` into optional features. Older examples do not compile unchanged.
- **RustCrypto crates move together.** `argon2`, `sha2` and other crates built on `digest` or `password-hash` must use compatible generations. If traits do not match, check for two versions with `cargo tree -d`.
- **Do not add** `lazy_static`, `atty` or `failure`. The standard library, `anyhow` and `thiserror` replace them.
