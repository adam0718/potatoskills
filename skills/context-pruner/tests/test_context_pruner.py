"""End-to-end tests for context-pruner helper scripts."""

from __future__ import annotations

import json
from pathlib import Path
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_and_blind import audit_transcript, build_blinded_packets, strip_identifiers  # noqa: E402
from inventory_docs import scan_repository  # noqa: E402
from score_prune_rule import evaluate_prune_rule  # noqa: E402
from setup_ablation import setup_ablation  # noqa: E402


def test_inventory_discovers_agent_docs_and_ignores_node_modules(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# Root\nUse pytest.\n", encoding="utf-8")
    skill = tmp_path / ".agents" / "skills" / "demo" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: demo\n---\nBody\n", encoding="utf-8")
    ignored = tmp_path / "node_modules" / "pkg" / "README.md"
    ignored.parent.mkdir(parents=True)
    ignored.write_text("ignored", encoding="utf-8")

    entries = scan_repository(tmp_path)
    paths = {e.path: e.category for e in entries}
    assert paths == {
        ".agents/skills/demo/SKILL.md": "skill",
        "AGENTS.md": "root_rule",
    }


def test_setup_ablation_and_blinded_packets(tmp_path: Path) -> None:
    base = tmp_path / "base"
    a = tmp_path / "a"
    b = tmp_path / "b"
    c = tmp_path / "c"
    for d in (base, a, b, c):
        d.mkdir()
    (base / "app.py").write_text("x = 1\n", encoding="utf-8")
    (a / "SKILL.md").write_text("full instructions " * 50, encoding="utf-8")
    (b / "SKILL.md").write_text("domain only", encoding="utf-8")
    (c / "AGENTS.md").write_text("run pytest", encoding="utf-8")

    manifest = setup_ablation(base, a, b, c, tmp_path / "eval_out", replicates=2)
    assert len(manifest["replicates"]) == 6
    assert manifest["condition_bytes"]["A"] > manifest["condition_bytes"]["B"] > manifest["condition_bytes"]["C"]

    wt_map = {rep: Path(p) for rep, p in manifest["replicates"].items()}
    for rep, wt in wt_map.items():
        (wt / "output.txt").write_text(f"built in run_{rep} on cond-{rep[0]}", encoding="utf-8")

    packets_dir = tmp_path / "packets"
    blind_map = build_blinded_packets(wt_map, ["output.txt"], packets_dir, seed=7)
    assert len(blind_map) == 6
    for cand_id in blind_map:
        body = (packets_dir / f"{cand_id}.txt").read_text(encoding="utf-8")
        assert "run_A1" not in body and "cond-A" not in body
        assert "<REDACTED>" in body


def test_transcript_audit_detects_clean_vs_leaked(tmp_path: Path) -> None:
    clean = tmp_path / "clean.jsonl"
    clean.write_text(
        json.dumps({"tool": "read_file", "args": {"Path": r"C:\eval\worktrees\run_B1\app.py"}}) + "\n",
        encoding="utf-8",
    )
    res_clean = audit_transcript(clean, "run_B1")
    assert res_clean["leaks"] == []
    assert len(res_clean["opened_files"]) == 1

    leaked = tmp_path / "leaked.jsonl"
    leaked.write_text(
        json.dumps({"tool": "read_file", "args": {"Path": r"C:\other\repo\SKILL.md"}}) + "\n",
        encoding="utf-8",
    )
    res_leaked = audit_transcript(leaked, "run_B1")
    assert len(res_leaked["leaks"]) == 1


def test_score_prune_rule_prunes_zero_gain_and_keeps_real_gain() -> None:
    res = evaluate_prune_rule(
        scores_by_condition={"A": [20, 20, 20], "B": [20, 20, 20], "C": [12, 12, 12]},
        bytes_by_condition={"A": 9356, "B": 1371, "C": 313},
        min_delta=2.0,
    )
    assert res["selected_condition"] == "B"
    by_pair = {(d["larger"], d["smaller"]): d["decision"] for d in res["decisions"]}
    assert by_pair[("B", "C")] == "KEEP_LARGER"
    assert by_pair[("A", "B")] == "PRUNE_LARGER"


def test_strip_identifiers_redacts_sha_and_branch() -> None:
    raw = "commit " + "a" * 40 + " on cond-A in /tmp/run_A2/file.py"
    cleaned = strip_identifiers(raw)
    assert "<SHA>" in cleaned
    assert "<REDACTED>" in cleaned
    assert "<WORKTREE>" in cleaned
