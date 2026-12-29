"""Find the version of a package that the trusted-libraries policy allows.

Run from scripts/:
    uv run python -m versions.latest_stable npm zod pino --runtime 22.17.0
    uv run python -m versions.latest_stable cargo serde --runtime 1.88.0
    uv run python -m versions.latest_stable npm typescript --below 6.1.0

Policy: newest stable release, at least --min-age days old, compatible with
--runtime. If that release has a known vulnerability and a newer stable release
does not, the newer one is chosen without waiting.

Read-only: it only queries public registries. To support another registry, add
an entry to ECOSYSTEMS in utils/registry.py; references/adding-a-language.md
lists what it needs.

Exit status: 0 if every package resolved, 1 if any did not.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from utils.registry import ECOSYSTEMS, Limits, Result, Version, pad, parse_partial, resolve_safely


@dataclass(frozen=True, slots=True)
class Options:
    ecosystem: str
    packages: list[str]
    runtime: Version | None
    below: Version | None
    min_age: int
    as_json: bool


def version_argument(text: str) -> Version:
    try:
        numbers = parse_partial(text)
    except ValueError:
        numbers = []
    if not numbers:
        raise argparse.ArgumentTypeError(f"not a version: {text!r}")
    return pad(numbers)


def as_version(value: object) -> Version | None:
    """Narrow an argparse value (already parsed by version_argument)."""
    if isinstance(value, tuple) and all(isinstance(n, int) for n in value):
        return tuple(n for n in value if isinstance(n, int))
    return None


def parse_options(argv: Sequence[str]) -> Options:
    parser = argparse.ArgumentParser(
        description="Find the newest version allowed by the trusted-libraries policy."
    )
    parser.add_argument("ecosystem", choices=sorted(ECOSYSTEMS))
    parser.add_argument("packages", nargs="+", metavar="package")
    parser.add_argument("--runtime", type=version_argument, help="the project's runtime version")
    parser.add_argument("--below", type=version_argument, help="only versions lower than this")
    parser.add_argument("--min-age", type=int, default=7, metavar="DAYS", help="default: 7")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    ns = parser.parse_args(argv)
    return Options(
        ecosystem=str(ns.ecosystem),
        packages=[str(name) for name in ns.packages],
        runtime=as_version(ns.runtime),
        below=as_version(ns.below),
        min_age=int(ns.min_age),
        as_json=bool(ns.json),
    )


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


def main(argv: Sequence[str] | None = None) -> int:
    opts = parse_options(sys.argv[1:] if argv is None else argv)
    ecosystem = ECOSYSTEMS[opts.ecosystem]
    limits = Limits(
        min_age=opts.min_age, runtime=opts.runtime, below=opts.below, now=datetime.now(UTC)
    )
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(lambda name: resolve_safely(ecosystem, name, limits), opts.packages)
        )

    if opts.as_json:
        print(json.dumps([asdict(r) for r in results], indent=2))
    else:
        print("\n\n".join(format_result(r, ecosystem.runtime_name) for r in results))
    return 1 if any(r.error for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
