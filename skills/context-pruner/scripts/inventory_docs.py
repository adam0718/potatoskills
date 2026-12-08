"""Discover and size all agent-facing docs, rules, and skills in a repository."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path

IGNORE_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        "dist",
        "build",
        ".next",
    }
)

AGENT_RULE_NAMES = frozenset(
    {
        "agents.md",
        "claude.md",
        "gemini.md",
        "copilot-instructions.md",
        ".cursorrules",
        ".windsurfrules",
        "skill.md",
        "readme.md",
        "architecture.md",
        "spec.md",
        "contributing.md",
    }
)

AGENT_PATH_SEGMENTS = frozenset(
    {
        ".agents",
        ".cursor",
        ".claude",
        ".github",
        "skills",
        "rules",
        "docs",
    }
)

DOC_EXTENSIONS = frozenset({".md", ".mdc", ".rules", ".cursorrules", ".windsurfrules"})


@dataclass(frozen=True)
class DocEntry:
    path: str
    category: str
    bytes: int
    lines: int
    est_tokens: int


def classify_file(rel_path: Path) -> str | None:
    lower_name = rel_path.name.lower()
    lower_parts = {p.lower() for p in rel_path.parts[:-1]}

    if lower_name == "skill.md" or (".agents" in lower_parts and "skills" in lower_parts):
        return "skill"
    if lower_name in {"agents.md", "claude.md", "gemini.md", "copilot-instructions.md", ".cursorrules", ".windsurfrules"}:
        return "root_rule"
    if ".cursor" in lower_parts or ".claude" in lower_parts or "rules" in lower_parts:
        if rel_path.suffix.lower() in DOC_EXTENSIONS:
            return "rule"
    if lower_name in AGENT_RULE_NAMES or (rel_path.suffix.lower() in DOC_EXTENSIONS and (lower_parts & AGENT_PATH_SEGMENTS)):
        return "doc"
    if rel_path.suffix.lower() in {".md", ".mdc"}:
        return "other_md"
    return None


def scan_repository(root: Path, include_other_md: bool = False) -> list[DocEntry]:
    entries: list[DocEntry] = []
    root = root.resolve()

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in IGNORE_DIRS for part in rel.parts[:-1]):
            continue
        cat = classify_file(rel)
        if cat is None or (cat == "other_md" and not include_other_md):
            continue
        raw = path.read_bytes()
        line_count = raw.count(b"\n") + (1 if raw and not raw.endswith(b"\n") else 0)
        entries.append(
            DocEntry(
                path=rel.as_posix(),
                category=cat,
                bytes=len(raw),
                lines=line_count,
                est_tokens=max(1, len(raw) // 4) if raw else 0,
            )
        )
    return entries


def format_markdown(entries: list[DocEntry]) -> str:
    total_bytes = sum(e.bytes for e in entries)
    total_tokens = sum(e.est_tokens for e in entries)
    lines = [
        "| File | Category | Bytes | Lines | Est. Tokens |",
        "| :--- | :--- | ---: | ---: | ---: |",
    ]
    for e in entries:
        lines.append(f"| `{e.path}` | {e.category} | {e.bytes:,} | {e.lines:,} | ~{e.est_tokens:,} |")
    lines.append(f"| **TOTAL ({len(entries)} files)** | | **{total_bytes:,}** | | **~{total_tokens:,}** |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inventory agent-facing docs, rules, and skills")
    parser.add_argument("--root", type=Path, default=Path("."), help="Repository root to scan")
    parser.add_argument("--include-other-md", action="store_true", help="Include all other .md files")
    parser.add_argument("--json", action="store_true", help="Output JSON instead of Markdown table")
    args = parser.parse_args()

    entries = scan_repository(args.root, include_other_md=args.include_other_md)
    if args.json:
        print(json.dumps([asdict(e) for e in entries], ensure_ascii=False, indent=2))
    else:
        print(format_markdown(entries))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
