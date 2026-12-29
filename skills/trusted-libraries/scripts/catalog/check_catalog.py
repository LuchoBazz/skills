"""Check the language catalogs of the trusted-libraries skill.

Run from scripts/:
    uv run python -m catalog.check_catalog            structure, links and registration in SKILL.md
    uv run python -m catalog.check_catalog --online   also look up every catalog package

Read-only. Errors make the exit status 1. Warnings need a human decision.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

from utils.registry import ADVISORIES_UNCHECKED, ECOSYSTEMS, Limits, resolve_safely

ROOT: Final = Path(__file__).resolve().parents[2]  # the skill folder
HEADER_KEYS: Final = ("language", "registry", "verified")
SECTIONS: Final = (
    "Project facts",
    "Standard library first",
    "Catalog",
    "Contested choices",
    "Commands",
    "Known traps",
)
QUIET_DAYS: Final = 548  # about 18 months
PLACEHOLDER: Final = re.compile(
    r"<(?:need|package(?:-[ab])?|[Tt]opic|condition|command|YYYY-MM-DD|Language name)>"
)


def read_header(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    pairs = (line.split(":", 1) for line in match[1].splitlines() if ":" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def section(text: str, title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text, re.DOTALL | re.MULTILINE)
    return match[1] if match else ""


def table_cells(text: str, column: int) -> list[str]:
    """Return one column of every table in the text, without header rows."""
    cells: list[str] = []
    in_body = False
    for line in text.splitlines():
        if not line.startswith("|"):
            in_body = False
        elif re.match(r"^\|[\s|:-]+\|$", line):
            in_body = True
        elif in_body:
            cells.append(line.strip("|").split("|")[column].strip())
    return cells


def code_names(cells: list[str]) -> list[str]:
    names = [name for cell in cells for name in re.findall(r"`([^`]+)`", cell)]
    return list(dict.fromkeys(names))


def anchors(text: str) -> set[str]:
    headings = re.findall(r"^#+ (.+)$", text, re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in headings}


def check_structure(path: Path, text: str, skill: str) -> list[str]:
    errors: list[str] = []
    header = read_header(text)
    errors += [f"header has no '{key}'" for key in HEADER_KEYS if not header.get(key)]
    registry = header.get("registry")
    if registry and registry != "none" and registry not in ECOSYSTEMS:
        errors.append(f"registry '{registry}' is not in ECOSYSTEMS in utils/registry.py")
    try:
        date.fromisoformat(header.get("verified", ""))
    except ValueError:
        errors.append("'verified' is not a YYYY-MM-DD date")
    errors += [f"section '## {title}' is missing" for title in SECTIONS if not section(text, title)]
    if f"(references/languages/{path.name})" not in skill:
        errors.append("not registered in the Languages table of SKILL.md")
    description = read_header(skill).get("description", "")
    for name in re.split(r"\s*/\s*", header.get("language", "")):
        if name and name not in description:
            errors.append(f"'{name}' is not in the description in SKILL.md")
    errors += [
        f"template placeholder left: {found}" for found in sorted(set(PLACEHOLDER.findall(text)))
    ]
    known = anchors(text)
    errors += [
        f"broken link #{target}"
        for target in sorted(set(re.findall(r"\]\(#([^)]+)\)", text)))
        if target not in known
    ]
    catalog = set(code_names(table_cells(section(text, "Catalog"), 1)))
    if not catalog:
        errors.append("the Catalog table names no packages")
    for row in section(text, "Catalog").splitlines():
        if not row.startswith("|"):
            continue
        use = row.strip("|").split("|")[1]
        if "` / `" in use and "Contested:" not in row:
            errors.append(f"alternatives not marked 'Contested:' ->{use}")
        if "Contested:" in row:
            options = set(code_names([use]))
            compared = set(code_names(table_cells(section(text, "Contested choices"), 0)))
            errors += [f"'{name}' is contested but not compared" for name in options - compared]
    return errors


def check_online(text: str) -> tuple[list[str], list[str]]:
    registry = read_header(text).get("registry", "none")
    if registry not in ECOSYSTEMS:
        return [], ["no registry connected, so packages were not looked up"]
    errors: list[str] = []
    warnings: list[str] = []
    unchecked: list[str] = []
    limits = Limits(min_age=0, runtime=None, below=None, now=datetime.now(UTC))
    for name in code_names(table_cells(section(text, "Catalog"), 1)):
        result = resolve_safely(ECOSYSTEMS[registry], name, limits)
        if result.error:
            errors.append(f"{name}: {result.error}")
            continue
        if result.age_days is not None and result.age_days > QUIET_DAYS:
            warnings.append(f"{name}: last stable release was {result.published}")
        warnings += [
            f"{name}: {note}"
            for note in result.notes
            if note.startswith(("UNMAINTAINED", "VULNERABLE", "The registry's"))
        ]
        if ADVISORIES_UNCHECKED in result.notes:
            unchecked.append(name)
    if unchecked:
        warnings.append(f"advisory service not reachable for {len(unchecked)} packages")
    return errors, warnings


@dataclass(frozen=True, slots=True)
class Options:
    online: bool


def parse_options(argv: Sequence[str]) -> Options:
    parser = argparse.ArgumentParser(description="Check the language catalogs.")
    parser.add_argument("--online", action="store_true", help="look up every catalog package")
    return Options(online=bool(parser.parse_args(argv).online))


def main(argv: Sequence[str] | None = None) -> int:
    opts = parse_options(sys.argv[1:] if argv is None else argv)

    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    failed = False
    files = sorted((ROOT / "references" / "languages").glob("*.md"))
    for target in re.findall(r"\(references/languages/([^)]+)\)", skill):
        if not (ROOT / "references" / "languages" / target).exists():
            print(f"SKILL.md\n  ERROR   links to a missing file: {target}")
            failed = True
    for path in files:
        text = path.read_text(encoding="utf-8")
        errors = check_structure(path, text, skill)
        warnings: list[str] = []
        if opts.online:
            online_errors, warnings = check_online(text)
            errors += online_errors
        print(path.name)
        for message in errors:
            print(f"  ERROR   {message}")
        for message in warnings:
            print(f"  WARNING {message}")
        if not errors and not warnings:
            print("  OK")
        failed = failed or bool(errors)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
