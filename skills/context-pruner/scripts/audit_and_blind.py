"""Audit JSONL transcripts for leaks/opened files and build blinded judge packets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import re
import subprocess


def _walk_json(obj, found: list[tuple[str, str]]) -> None:
    if isinstance(obj, dict):
        for key in ("Path", "path", "file_path", "CommandLine", "command"):
            val = obj.get(key)
            if isinstance(val, str):
                kind = "cmd" if key in {"CommandLine", "command"} else "path"
                found.append((kind, val))
        for v in obj.values():
            _walk_json(v, found)
    elif isinstance(obj, list):
        for item in obj:
            _walk_json(item, found)
    elif isinstance(obj, str) and obj.startswith("{") and any(k in obj for k in ("Path", "CommandLine", "file_path")):
        try:
            _walk_json(json.loads(obj), found)
        except Exception:
            pass


def audit_transcript(
    transcript_path: Path,
    allowed_worktree_marker: str,
    forbidden_patterns: tuple[str, ...] = (),
) -> dict:
    """Return opened files and any cross-worktree or forbidden-path leaks."""
    if not transcript_path.exists():
        return {"exists": False, "opened_files": [], "leaks": ["transcript_missing"]}

    opened: set[str] = set()
    leaks: set[str] = set()
    for line in transcript_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except Exception:
            continue
        found: list[tuple[str, str]] = []
        _walk_json(rec, found)
        for kind, val in found:
            if kind == "path":
                opened.add(val)
                if allowed_worktree_marker not in val:
                    leaks.add(f"path_outside_worktree: {val}")
            else:
                for pat in forbidden_patterns:
                    if pat and pat in val:
                        leaks.add(f"cmd_referenced_forbidden({pat}): {val[:120]}")

    return {
        "exists": True,
        "opened_files": sorted(opened),
        "leaks": sorted(leaks),
    }


def strip_identifiers(text: str) -> str:
    """Strip branch names, git SHAs, worktree folders, and condition IDs."""
    text = re.sub(r"[A-Za-z]:\\[^\s\"']*run_[A-Z]\d+[^\s\"']*", "<WORKTREE>", text)
    text = re.sub(r"/[^\s\"']*run_[A-Z]\d+[^\s\"']*", "<WORKTREE>", text)
    text = re.sub(r"\b(run_[A-Z]\d+|cond-[A-Z])\b", "<REDACTED>", text)
    text = re.sub(r"\b[0-9a-f]{40}\b", "<SHA>", text)
    return text


def build_blinded_packets(
    worktrees: dict[str, Path],
    artifact_relpaths: list[str],
    out_dir: Path,
    seed: int = 42,
) -> dict[str, str]:
    """Emit shuffled CANDIDATE_XX.txt files with git diff + specified built artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    reps = sorted(worktrees.keys())
    rng = random.Random(seed)
    rng.shuffle(reps)
    blind_map = {f"CANDIDATE_{idx:02d}": rep for idx, rep in enumerate(reps, start=1)}

    for cand_id, rep in blind_map.items():
        wt = worktrees[rep]
        parts = [f"# {cand_id}\n"]

        diff = subprocess.run(["git", "diff", "HEAD"], cwd=wt, capture_output=True, text=True)
        if diff.returncode == 0 and diff.stdout.strip():
            parts.append("## GIT DIFF\n```diff\n" + strip_identifiers(diff.stdout) + "\n```\n")

        for rel in artifact_relpaths:
            fp = wt / rel
            parts.append(f"\n## FILE: {rel}\n")
            if fp.exists():
                parts.append(strip_identifiers(fp.read_text(encoding="utf-8", errors="replace")))
            else:
                parts.append("<MISSING>")

        (out_dir / f"{cand_id}.txt").write_text("\n".join(parts), encoding="utf-8")

    (out_dir / "blind_map.json").write_text(
        json.dumps(blind_map, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return blind_map


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit transcripts and build blinded judge packets")
    parser.add_argument("--config", type=Path, required=True, help="JSON config with worktrees, transcripts, artifacts")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for blinded packets and audit.json")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for candidate shuffling")
    args = parser.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    worktrees = {k: Path(v) for k, v in cfg["worktrees"].items()}
    transcripts = {k: Path(v) for k, v in cfg.get("transcripts", {}).items()}
    artifacts = cfg.get("artifacts", [])
    forbidden = tuple(cfg.get("forbidden_patterns", []))

    blind_map = build_blinded_packets(worktrees, artifacts, args.out / "packets", seed=args.seed)
    audits = {
        rep: audit_transcript(transcripts[rep], f"run_{rep}", forbidden)
        for rep in sorted(transcripts.keys())
    }
    report = {"blind_map": blind_map, "audits": audits}
    (args.out / "audit_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
