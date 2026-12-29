#!/usr/bin/env python3
"""Find the version of a package that the trusted-libraries policy allows.

    latest_stable.py npm zod pino --runtime 22.17.0
    latest_stable.py cargo serde --runtime 1.88.0
    latest_stable.py npm typescript --below 6.1.0

Policy: newest stable release, at least --min-age days old, compatible with
--runtime. If that release has a known vulnerability and a newer stable release
does not, the newer one is chosen without waiting.

Only the Python standard library is used. To support another registry, add an
entry to ECOSYSTEMS; references/adding-a-language.md lists what it needs.

Exit status: 0 if every package resolved, 1 if any did not.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

TIMEOUT_SECONDS = 30
USER_AGENT = "trusted-libraries-skill (version lookup)"
ADVISORIES_UNCHECKED = (
    "Advisories NOT checked: service not reachable. Run the package manager's audit."
)


class LookupFailed(Exception):
    """A package could not be resolved. The message is shown to the user."""


# --- Versions ---------------------------------------------------------------

SEMVER = re.compile(
    r"^(\d+)\.(\d+)\.(\d+)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?"
    r"(?:\+[0-9A-Za-z.-]+)?$"
)

Version = tuple[int, ...]
Parsed = tuple[Version, bool]  # (release numbers, is_prerelease)


def parse_semver(text: str) -> Parsed | None:
    """Parse a SemVer version. Returns None if the text is not SemVer.

    Build metadata ("1.2.3+spec-1.1.0") does not make a version a prerelease.
    """
    match = SEMVER.match(text.strip())
    if not match:
        return None
    numbers = (int(match[1]), int(match[2]), int(match[3]))
    return numbers, match["pre"] is not None


def parse_partial(text: str) -> list[int]:
    """Parse "22", "22.17", "v22.17.0" or "22.x" into its given numbers."""
    core = re.split(r"[-+]", text.strip().lstrip("vV="), maxsplit=1)[0]
    numbers: list[int] = []
    for part in core.split("."):
        if part in ("", "x", "X", "*"):
            break
        numbers.append(int(part))
    return numbers[:3]


def pad(numbers: list[int]) -> Version:
    major, minor, patch = (numbers + [0, 0, 0])[:3]
    return major, minor, patch


def bump(numbers: list[int], index: int) -> Version:
    """Return the first version above every version matching numbers[:index+1]."""
    raised = numbers[: index + 1]
    raised[index] += 1
    return pad(raised)


def comparator_bounds(token: str) -> tuple[Version, Version | None]:
    """Turn one range token into an inclusive lower and exclusive upper bound."""
    match = re.match(r"^(\^|~>?|>=|<=|>|<|=)?(.*)$", token)
    operator, numbers = match[1] or "", parse_partial(match[2])
    floor = pad(numbers)
    if not numbers:
        return (0, 0, 0), None
    last = len(numbers) - 1
    if operator == ">=":
        return floor, None
    if operator == ">":
        return bump(numbers, last), None
    if operator == "<":
        return (0, 0, 0), floor
    if operator == "<=":
        return (0, 0, 0), bump(numbers, last)
    if operator == "^":
        significant = next((i for i, n in enumerate(numbers) if n), last)
        return floor, bump(numbers, significant)
    if operator.startswith("~"):
        return floor, bump(numbers, min(last, 1))
    return floor, bump(numbers, last)


def satisfies_npm(version: Version, range_text: str) -> bool | None:
    """Check a version against an npm-style range. None means unreadable."""
    try:
        for alternative in range_text.split("||"):
            text = re.sub(r"(\S+)\s+-\s+(\S+)", r">=\1 <=\2", alternative)
            text = re.sub(r"(\^|~>?|>=|<=|>|<|=)\s+", r"\1", text)
            bounds = [comparator_bounds(t) for t in re.split(r"[\s,]+", text) if t]
            if all(low <= version and (high is None or version < high) for low, high in bounds):
                return True
        return False
    except ValueError:
        return None


# --- Registries -------------------------------------------------------------


@dataclass
class Release:
    version: str
    parsed: Parsed | None  # from the registry's version format; None is skipped
    published: datetime | None = None
    runtime: str | None = None  # range of runtime versions it supports
    withdrawn: str | None = None  # reason, if deprecated or yanked
    peers: dict[str, str] = field(default_factory=dict)
    install_script: bool = False
    is_registry_default: bool = False  # what a plain install would give

    @property
    def number(self) -> Version | None:
        return self.parsed[0] if self.parsed else None

    @property
    def is_stable(self) -> bool:
        return self.parsed is not None and not self.parsed[1]


@dataclass
class Advisory:
    id: str
    summary: str
    unmaintained: bool = False


@dataclass
class Ecosystem:
    """Everything the policy needs to know about one registry."""

    runtime_name: str
    fetch: Callable[[str], list[Release]]  # package name -> every release
    advisories: Callable[[str, str], list[Advisory]]  # name, version -> known problems
    satisfies: Callable[[Version, str], bool | None] = satisfies_npm  # runtime, range


def http_json(url: str, body: object = None) -> object:
    return json.loads(http_text(url, body))


def http_text(url: str, body: object = None) -> str:
    data = None if body is None else json.dumps(body).encode()
    headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode("utf-8")


def parse_time(text: str | None) -> datetime | None:
    if not text:
        return None
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def fetch_npm(name: str) -> list[Release]:
    data = http_json("https://registry.npmjs.org/" + urllib.parse.quote(name, safe="@"))
    times = data.get("time", {})
    default = data.get("dist-tags", {}).get("latest")
    releases = []
    for version, manifest in data.get("versions", {}).items():
        engines = manifest.get("engines")
        scripts = manifest.get("scripts") or {}
        optional = manifest.get("peerDependenciesMeta") or {}
        peers = {
            peer: wanted
            for peer, wanted in (manifest.get("peerDependencies") or {}).items()
            if not (optional.get(peer) or {}).get("optional")
        }
        releases.append(
            Release(
                version=version,
                parsed=parse_semver(version),
                published=parse_time(times.get(version)),
                runtime=engines.get("node") if isinstance(engines, dict) else None,
                withdrawn=manifest.get("deprecated") or None,
                peers=peers,
                install_script=bool(
                    manifest.get("hasInstallScript")
                    or {"preinstall", "install", "postinstall"} & scripts.keys()
                ),
                is_registry_default=version == default,
            )
        )
    return releases


def advisories_npm(name: str, version: str) -> list[Advisory]:
    found = http_json(
        "https://registry.npmjs.org/-/npm/v1/security/advisories/bulk",
        {name: [version]},
    )
    return [
        Advisory(id=item.get("url", "").rsplit("/", 1)[-1], summary=item.get("title", ""))
        for item in found.get(name, [])
    ]


def fetch_cargo(name: str) -> list[Release]:
    key = name.lower()
    if len(key) <= 2:
        path = f"{len(key)}/{key}"
    elif len(key) == 3:
        path = f"3/{key[0]}/{key}"
    else:
        path = f"{key[:2]}/{key[2:4]}/{key}"
    lines = http_text("https://index.crates.io/" + urllib.parse.quote(path)).splitlines()
    releases = []
    for line in filter(None, lines):
        entry = json.loads(line)
        minimum = entry.get("rust_version")
        releases.append(
            Release(
                version=entry["vers"],
                parsed=parse_semver(entry["vers"]),
                published=parse_time(entry.get("pubtime")),
                runtime=f">={minimum}" if minimum else None,
                withdrawn="yanked" if entry.get("yanked") else None,
            )
        )
    return releases


def advisories_osv(ecosystem: str) -> Callable[[str, str], list[Advisory]]:
    """Advisories from OSV.dev, which covers most registries under one API."""

    def query(name: str, version: str) -> list[Advisory]:
        found = http_json(
            "https://api.osv.dev/v1/query",
            {"version": version, "package": {"name": name, "ecosystem": ecosystem}},
        )
        advisories = []
        for item in found.get("vulns", []):
            kinds = {
                (affected.get("database_specific") or {}).get("informational")
                for affected in item.get("affected", [])
            }
            advisories.append(
                Advisory(
                    id=item["id"],
                    summary=item.get("summary", ""),
                    unmaintained="unmaintained" in kinds,
                )
            )
        return advisories

    return query


ECOSYSTEMS: dict[str, Ecosystem] = {
    "npm": Ecosystem("Node.js", fetch_npm, advisories_npm),
    "cargo": Ecosystem("Rust", fetch_cargo, advisories_osv("crates.io")),
}


# --- Policy -----------------------------------------------------------------


@dataclass
class Result:
    name: str
    version: str | None = None
    published: str | None = None
    age_days: int | None = None
    runtime: str | None = None
    peers: dict[str, str] = field(default_factory=dict)
    advisories: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    error: str | None = None


def stable_releases(releases: list[Release], notes: list[str]) -> list[Release]:
    """Return usable stable releases, newest first."""
    stable = [r for r in releases if r.is_stable and not r.withdrawn]
    default = next((r for r in releases if r.is_registry_default), None)
    if default and default.is_stable:
        # A stable release above the default has not been promoted by its authors.
        stable = [r for r in stable if r.number <= default.number]
    elif default:
        notes.append(
            f"The registry's default is a prerelease ({default.version}): "
            "a plain install would break the version policy."
        )
    return sorted(stable, key=lambda r: r.number, reverse=True)


def resolve(
    ecosystem: Ecosystem,
    name: str,
    *,
    min_age: int,
    runtime: Version | None,
    below: Version | None,
    now: datetime,
) -> Result:
    result = Result(name)
    notes = result.notes

    releases = ecosystem.fetch(name)
    if releases and not any(r.parsed for r in releases):
        raise LookupFailed("no version has a format this script can read. Resolve it by hand.")
    stable = stable_releases(releases, notes)
    if not stable:
        reason = next((r.withdrawn for r in reversed(releases) if r.withdrawn), None)
        detail = f" Registry message: {reason}" if reason else ""
        raise LookupFailed("no usable stable release exists." + detail)

    candidates = stable
    if below:
        candidates = [r for r in candidates if r.number < below]
        if candidates and candidates[0] is not stable[0]:
            notes.append(f"Newest stable is {stable[0].version}, excluded by --below.")
    if runtime:
        blocked = [
            r for r in candidates if r.runtime and ecosystem.satisfies(runtime, r.runtime) is False
        ]
        candidates = [r for r in candidates if r not in blocked]
        if blocked and (not candidates or blocked[0].number > candidates[0].number):
            notes.append(
                f"{blocked[0].version} is newer but needs "
                f"{ecosystem.runtime_name} {blocked[0].runtime}."
            )
    if not candidates:
        raise LookupFailed("no stable release fits the given limits. " + " ".join(notes))

    cutoff = now - timedelta(days=min_age)
    aged = [r for r in candidates if r.published is None or r.published <= cutoff]
    if not aged:
        newest = candidates[0]
        raise LookupFailed(
            f"every fitting stable release is under {min_age} days old "
            f"(newest: {newest.version}, {newest.published:%Y-%m-%d})."
        )
    chosen = aged[0]

    try:
        advisories = ecosystem.advisories(name, chosen.version)
        if any(not a.unmaintained for a in advisories):
            for newer in candidates[: candidates.index(chosen)]:
                if not any(not a.unmaintained for a in ecosystem.advisories(name, newer.version)):
                    notes.append(
                        f"SECURITY: wait skipped. {chosen.version} is affected by "
                        f"{', '.join(a.id for a in advisories if not a.unmaintained)}."
                    )
                    chosen = newer
                    advisories = ecosystem.advisories(name, newer.version)
                    break
            else:
                notes.append("VULNERABLE: no newer fitting release fixes this. Tell the user.")
        if any(a.unmaintained for a in advisories):
            notes.append("UNMAINTAINED: do not add this to a project that lacks it.")
        result.advisories = [f"{a.id}: {a.summary}" for a in advisories]
    except (urllib.error.URLError, TimeoutError, ValueError):
        notes.append(ADVISORIES_UNCHECKED)

    if candidates[0].number > chosen.number:
        newest = candidates[0]
        notes.append(
            f"{newest.version} withheld: published {newest.published:%Y-%m-%d}, "
            f"under {min_age} days ago."
        )
    if chosen.published is None:
        notes.append("The registry gives no publish date, so the age was not checked.")
    if runtime and chosen.runtime and ecosystem.satisfies(runtime, chosen.runtime) is None:
        notes.append(f"Runtime range not understood: {chosen.runtime}. Check it by hand.")
    if not runtime:
        notes.append(f"{ecosystem.runtime_name} compatibility not checked (no --runtime).")
    if chosen.install_script:
        notes.append("Runs code at install time (a native build or install script).")

    result.version = chosen.version
    result.runtime = chosen.runtime
    result.peers = chosen.peers
    if chosen.published:
        result.published = f"{chosen.published:%Y-%m-%d}"
        result.age_days = (now - chosen.published).days
    return result


def resolve_safely(ecosystem: Ecosystem, name: str, **options) -> Result:
    try:
        return resolve(ecosystem, name, **options)
    except LookupFailed as error:
        return Result(name, error=str(error))
    except urllib.error.HTTPError as error:
        reason = (
            "not found on the registry" if error.code == 404 else f"registry error {error.code}"
        )
        return Result(name, error=reason)
    except (urllib.error.URLError, TimeoutError) as error:
        return Result(name, error=f"registry not reachable ({error})")


# --- Command line -----------------------------------------------------------


def format_result(result: Result, runtime_name: str) -> str:
    if result.error:
        return f"{result.name}: UNRESOLVED - {result.error}"
    lines = [f"{result.name}@{result.version}"]
    if result.published:
        lines[0] += f"  (published {result.published}, {result.age_days} days ago)"
    if result.runtime:
        lines.append(f"  {runtime_name}: {result.runtime}")
    if result.peers:
        lines.append("  peers: " + ", ".join(f"{k} {v}" for k, v in result.peers.items()))
    lines += [f"  advisory: {text}" for text in result.advisories]
    lines += [f"  note: {text}" for text in result.notes]
    return "\n".join(lines)


def version_argument(text: str) -> Version:
    try:
        numbers = parse_partial(text)
    except ValueError:
        numbers = []
    if not numbers:
        raise argparse.ArgumentTypeError(f"not a version: {text!r}")
    return pad(numbers)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Find the newest version allowed by the trusted-libraries policy."
    )
    parser.add_argument("ecosystem", choices=sorted(ECOSYSTEMS))
    parser.add_argument("packages", nargs="+", metavar="package")
    parser.add_argument("--runtime", type=version_argument, help="the project's runtime version")
    parser.add_argument("--below", type=version_argument, help="only versions lower than this")
    parser.add_argument("--min-age", type=int, default=7, metavar="DAYS", help="default: 7")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    ecosystem = ECOSYSTEMS[args.ecosystem]
    options = {
        "min_age": args.min_age,
        "runtime": args.runtime,
        "below": args.below,
        "now": datetime.now(timezone.utc),
    }
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda name: resolve_safely(ecosystem, name, **options), args.packages)
        )

    if args.json:
        print(json.dumps([vars(r) for r in results], indent=2))
    else:
        print("\n\n".join(format_result(r, ecosystem.runtime_name) for r in results))
    return 1 if any(r.error for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
