"""Registry lookups and the version policy of the trusted-libraries skill.

Shared by versions.latest_stable and catalog.check_catalog. Only the Python
standard library is used. To support another registry, add an entry to
ECOSYSTEMS; references/adding-a-language.md lists what it needs.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Final

from utils.jsonx import as_dict, as_list, as_str

TIMEOUT_SECONDS: Final = 30
USER_AGENT: Final = "trusted-libraries-skill (version lookup)"
ADVISORIES_UNCHECKED: Final = (
    "Advisories NOT checked: service not reachable. Run the package manager's audit."
)


class LookupFailed(Exception):
    """A package could not be resolved. The message is shown to the user."""


# --- Versions ---------------------------------------------------------------

SEMVER: Final = re.compile(
    r"^(\d+)\.(\d+)\.(\d+)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?"
    r"(?:\+[0-9A-Za-z.-]+)?$"
)

type Version = tuple[int, ...]
type Parsed = tuple[Version, bool]  # (release numbers, is_prerelease)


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
    if match is None:  # the pattern matches every string; this satisfies the type checker
        raise ValueError(token)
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


@dataclass(frozen=True, slots=True)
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
    def number(self) -> Version:
        """Release numbers; empty for an unreadable version, which is never compared."""
        return self.parsed[0] if self.parsed else ()

    @property
    def is_stable(self) -> bool:
        return self.parsed is not None and not self.parsed[1]


@dataclass(frozen=True, slots=True)
class Advisory:
    id: str
    summary: str
    unmaintained: bool = False


type FetchReleases = Callable[[str], list[Release]]  # package name -> every release
type FetchAdvisories = Callable[[str, str], list[Advisory]]  # name, version -> known problems
type Satisfies = Callable[[Version, str], bool | None]  # runtime, range


@dataclass(frozen=True, slots=True)
class Ecosystem:
    """Everything the policy needs to know about one registry."""

    runtime_name: str
    fetch: FetchReleases
    advisories: FetchAdvisories
    satisfies: Satisfies = satisfies_npm


def http_text(url: str, body: object = None) -> str:
    data = None if body is None else json.dumps(body).encode()
    headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return str(response.read().decode("utf-8"))


def http_json(url: str, body: object = None) -> object:
    parsed: object = json.loads(http_text(url, body))
    return parsed


def parse_time(text: str | None) -> datetime | None:
    if not text:
        return None
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def fetch_npm(name: str) -> list[Release]:
    data = as_dict(http_json("https://registry.npmjs.org/" + urllib.parse.quote(name, safe="@")))
    times = as_dict(data.get("time"))
    default = as_str(as_dict(data.get("dist-tags")).get("latest"))
    releases: list[Release] = []
    for version, raw in as_dict(data.get("versions")).items():
        manifest = as_dict(raw)
        scripts = as_dict(manifest.get("scripts"))
        optional = as_dict(manifest.get("peerDependenciesMeta"))
        peers = {
            peer: str(wanted)
            for peer, wanted in as_dict(manifest.get("peerDependencies")).items()
            if not as_dict(optional.get(peer)).get("optional")
        }
        deprecated = manifest.get("deprecated")
        releases.append(
            Release(
                version=version,
                parsed=parse_semver(version),
                published=parse_time(as_str(times.get(version))),
                runtime=as_str(as_dict(manifest.get("engines")).get("node")),
                withdrawn=as_str(deprecated) or ("deprecated" if deprecated else None),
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
    found = as_dict(
        http_json(
            "https://registry.npmjs.org/-/npm/v1/security/advisories/bulk",
            {name: [version]},
        )
    )
    advisories: list[Advisory] = []
    for raw in as_list(found.get(name)):
        item = as_dict(raw)
        advisories.append(
            Advisory(
                id=(as_str(item.get("url")) or "").rsplit("/", 1)[-1],
                summary=as_str(item.get("title")) or "",
            )
        )
    return advisories


def fetch_cargo(name: str) -> list[Release]:
    key = name.lower()
    if len(key) <= 2:
        path = f"{len(key)}/{key}"
    elif len(key) == 3:
        path = f"3/{key[0]}/{key}"
    else:
        path = f"{key[:2]}/{key[2:4]}/{key}"
    lines = http_text("https://index.crates.io/" + urllib.parse.quote(path)).splitlines()
    releases: list[Release] = []
    for line in filter(None, lines):
        entry = as_dict(json.loads(line))
        version = as_str(entry.get("vers"))
        if version is None:
            continue
        minimum = as_str(entry.get("rust_version"))
        releases.append(
            Release(
                version=version,
                parsed=parse_semver(version),
                published=parse_time(as_str(entry.get("pubtime"))),
                runtime=f">={minimum}" if minimum else None,
                withdrawn="yanked" if entry.get("yanked") else None,
            )
        )
    return releases


def advisories_osv(ecosystem: str) -> FetchAdvisories:
    """Advisories from OSV.dev, which covers most registries under one API."""

    def query(name: str, version: str) -> list[Advisory]:
        found = as_dict(
            http_json(
                "https://api.osv.dev/v1/query",
                {"version": version, "package": {"name": name, "ecosystem": ecosystem}},
            )
        )
        advisories: list[Advisory] = []
        for raw in as_list(found.get("vulns")):
            item = as_dict(raw)
            kinds = {
                as_dict(as_dict(affected).get("database_specific")).get("informational")
                for affected in as_list(item.get("affected"))
            }
            advisories.append(
                Advisory(
                    id=as_str(item.get("id")) or "",
                    summary=as_str(item.get("summary")) or "",
                    unmaintained="unmaintained" in kinds,
                )
            )
        return advisories

    return query


ECOSYSTEMS: Final[dict[str, Ecosystem]] = {
    "npm": Ecosystem("Node.js", fetch_npm, advisories_npm),
    "cargo": Ecosystem("Rust", fetch_cargo, advisories_osv("crates.io")),
}


# --- Policy -----------------------------------------------------------------


@dataclass(slots=True)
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


@dataclass(frozen=True, slots=True)
class Limits:
    """What the caller allows: minimum age, runtime and major caps, and the clock."""

    min_age: int
    runtime: Version | None
    below: Version | None
    now: datetime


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


def resolve(ecosystem: Ecosystem, name: str, limits: Limits) -> Result:
    min_age, runtime, below, now = limits.min_age, limits.runtime, limits.below, limits.now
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


def resolve_safely(ecosystem: Ecosystem, name: str, limits: Limits) -> Result:
    """Like resolve, but a failure becomes a Result with `error` set."""
    try:
        return resolve(ecosystem, name, limits)
    except LookupFailed as error:
        return Result(name, error=str(error))
    except urllib.error.HTTPError as error:
        reason = (
            "not found on the registry" if error.code == 404 else f"registry error {error.code}"
        )
        return Result(name, error=reason)
    except (urllib.error.URLError, TimeoutError) as error:
        return Result(name, error=f"registry not reachable ({error})")
