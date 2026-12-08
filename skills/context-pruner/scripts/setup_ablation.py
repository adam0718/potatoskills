"""Create 3 clean git commits (A, B, C) differing ONLY in agent-facing text, plus N isolated worktrees."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def copy_tree_contents(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    for item in src.rglob("*"):
        if item.is_dir():
            continue
        rel = item.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)


def setup_ablation(
    base_dir: Path,
    cond_a_dir: Path,
    cond_b_dir: Path,
    cond_c_dir: Path,
    out_dir: Path,
    replicates: int = 3,
) -> dict:
    """Initialize an isolated git repo with commits cond-A/B/C and detached worktrees."""
    repo = out_dir / "repo"
    worktrees = out_dir / "worktrees"

    if out_dir.exists():
        shutil.rmtree(out_dir)
    repo.mkdir(parents=True)
    worktrees.mkdir(parents=True)

    git(repo, "init", "-b", "base")
    git(repo, "config", "user.name", "Ablation Harness")
    git(repo, "config", "user.email", "ablation@local")

    copy_tree_contents(base_dir, repo)
    git(repo, "add", ".")
    git(repo, "commit", "--allow-empty", "-m", "base: executable code and tests only")

    sizes: dict[str, int] = {}
    for label, overlay in (("A", cond_a_dir), ("B", cond_b_dir), ("C", cond_c_dir)):
        git(repo, "checkout", "-b", f"cond-{label}", "base")
        copy_tree_contents(overlay, repo)
        git(repo, "add", ".")
        git(repo, "commit", "--allow-empty", "-m", f"cond-{label}: text under test")
        sizes[label] = sum(p.stat().st_size for p in overlay.rglob("*") if p.is_file())

    created: dict[str, str] = {}
    for label in ("A", "B", "C"):
        for rep in range(1, replicates + 1):
            rep_id = f"{label}{rep}"
            wt = worktrees / f"run_{rep_id}"
            git(repo, "worktree", "add", "--detach", str(wt), f"cond-{label}")
            created[rep_id] = str(wt)

    manifest = {
        "repo": str(repo),
        "condition_bytes": sizes,
        "replicates": created,
    }
    (out_dir / "ablation_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Create clean A/B/C ablation commits and isolated worktrees")
    parser.add_argument("--base", type=Path, required=True, help="Directory with base code/tests (no docs under test)")
    parser.add_argument("--cond-a", type=Path, required=True, help="Overlay directory for Condition A (full text)")
    parser.add_argument("--cond-b", type=Path, required=True, help="Overlay directory for Condition B (domain-only)")
    parser.add_argument("--cond-c", type=Path, required=True, help="Overlay directory for Condition C (minimal root)")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for repo and worktrees")
    parser.add_argument("--replicates", type=int, default=3, help="Replicates per condition (default: 3)")
    args = parser.parse_args()

    manifest = setup_ablation(
        base_dir=args.base,
        cond_a_dir=args.cond_a,
        cond_b_dir=args.cond_b,
        cond_c_dir=args.cond_c,
        out_dir=args.out,
        replicates=args.replicates,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
