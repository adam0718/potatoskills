---
name: context-pruner
description: >-
  Audit unstructured agent-facing text in a repository (AGENTS.md, CLAUDE.md,
  Cursor rules, skills, architecture/spec markdown), convert mechanically
  enforceable rules into code/types/lints/tests, and run a blinded A/B/C
  ablation eval with a pre-registered prune rule to delete every doc/skill that
  fails to earn its context window.
---

# Context Pruner — Code-First Enforcement & Blinded Ablation SOP

Use this workflow whenever auditing, shrinking, or empirically validating agent instructions, rules, or skills in a repository.

## Workflow

### 1. Inventory & Classify
Run `scripts/inventory_docs.py --root <repo>` to list every agent-facing doc, rule, and skill with byte sizes. Classify every claim into exactly one bucket:
- **Restates code or types** → mark for deletion.
- **Mechanically enforceable** → convert into a linter, type check, runtime guard, or automated test first, then mark the prose for deletion.
- **Irreducible judgment call** (external UI steps, human-in-the-loop safety stops, compliance/ops preferences) → candidate to keep only if concise and empirically validated.

### 2. Enforce First, Then Prepare Candidates
Implement all mechanically enforceable rules as executable code/lints/tests and verify the test suite passes **before** running the ablation eval. Do not delete original docs in the live repo until Step 4 passes.

### 3. Blinded A/B/C Ablation Evaluation
- **Task & Rubric**: Pick 1–2 representative real repo tasks with an objective rubric combining **automated probe tests** and a **separate blinded judge model**.
- **Pre-register the prune rule before running**: e.g. drop the larger text set unless `median(larger) >= median(smaller) + 2.0`.
- **3 clean commits × 3 fresh isolated replicates (9 runs)**:
  - **A**: full current instructions/skills.
  - **B**: pruned domain-only instructions (irreducible judgment calls only).
  - **C**: minimal root instructions only (0 skills/extra docs).
  Use `scripts/setup_ablation.py` to build the 3 commits and 9 isolated git worktrees so replicates differ **only** in the text under test.
- **Strict isolation & leak audit**: Instruct each fresh worker to read/edit strictly inside its assigned worktree. After runs finish, run `scripts/audit_and_blind.py` to:
  1. Audit JSONL transcripts for any cross-worktree/workspace file leaks and record which docs were actually opened vs ignored.
  2. Strip branch names, SHAs, worktree paths, and condition labels, then emit randomized blinded packets (`CANDIDATE_01`..`CANDIDATE_09`).
- **Blinded grading**: Grade blinded packets with a **separate, stronger judge model** + automated probe tests.

### 4. Apply Prune Rule & Report
Run `scripts/score_prune_rule.py` to compute per-condition medians and apply the pre-registered threshold:
- Delete every doc/section/skill that fails the prune rule from the real repository.
- Report the full scorecard, opened-vs-unopened docs, and where extra text helped or hurt.
- Turn any recurring failure modes discovered during eval into **tests or lints**, never new prose.
