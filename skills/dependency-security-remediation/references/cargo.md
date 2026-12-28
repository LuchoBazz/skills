# Cargo

## Detect

`Cargo.toml`. In a workspace, the root `Cargo.toml` has `[workspace]` and there is one root `Cargo.lock`. Treat it as one target.

## Audit

```bash
cargo audit --json
```

* No `Cargo.lock` (common in libraries): run `cargo generate-lockfile`, and remove it afterwards if the repo ignores it.
* Tool missing: `cargo install cargo-audit --locked` installs into the user's Cargo home, so ask first. `osv-scanner scan -L Cargo.lock` also works if it is already installed.
* Severity comes as a CVSS **vector** in `advisory.cvss`, not a label. Get the label from the GHSA id in `advisory.aliases` (SKILL.md, Section 2).
* `versions.patched` lists the secure ranges.
* `warnings` (unmaintained, unsound, yanked) are not vulnerabilities. List them in the report and don't act on them.
* `cargo tree -i <crate>` shows which parents bring it in. Use `<crate>@<version>` if there are several versions.

## Direct fix

* Within the declared range: `cargo update -p <crate> --precise <secure-version>`.
* Outside it: edit the requirement in `Cargo.toml` (or in `[workspace.dependencies]` if it is inherited), keeping its features. Then run `cargo update -p <crate>` to lock the new requirement, and `cargo update -p <crate> --precise <secure-version>` to move to the version you chose. The order matters: right after a manifest edit, `--precise` alone can still lock the newest version. Confirm the result in `Cargo.lock`.

## Transitive fix

1. `cargo update -p <crate> --precise <secure-version>`. This works only if every parent's range allows it.
2. If Cargo refuses, upgrade the parent named in the error.
3. Cargo has **no equivalent of npm `overrides`**. `[patch.crates-io]` in the root manifest replaces a crate's source, for example with a fork that backports the fix, and the patched version must still satisfy the parent's range. It adds a source the user must trust, so propose it instead of applying it.

Do not add the crate as a direct dependency to force a version. For an incompatible major, Cargo keeps both copies and the vulnerable one is still compiled in.

## Verify

`cargo check --workspace --all-targets`, `cargo test --workspace`, then `cargo audit`. If CI enables features, use the same ones.

## Gotchas

* The lowest range in `versions.patched` can be an abandoned release line, such as 0.2.x when 0.3.x is current. Check the crate's recent releases before choosing it.
* `cargo update` with no crate name updates everything. Always name the crate.
* A crate can appear at several versions. Each vulnerable copy needs its own fix.
* Check `rust-version` and `rust-toolchain.toml`: a secure version may need a newer compiler.
