# potatoskills

Agent skills built around one rule: **replace unstructured prose with executable code, types, lints, and tests — and prove empirically what text actually earns its context window.**

## Included Skills

### `context-pruner` ([skills/context-pruner/SKILL.md](skills/context-pruner/SKILL.md))

Audits all unstructured agent-facing text in any repository (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.cursor/rules/*`, `.agents/skills/*`, `README.md`, architecture/spec docs), converts mechanically enforceable claims into code/lints/tests, and runs a **blinded 3-condition × 3-replicate A/B/C ablation evaluation** with a pre-registered prune rule before keeping any remaining prose.

Includes 4 zero-dependency Python helper scripts under `skills/context-pruner/scripts/`:
- `inventory_docs.py` — discovers agent-facing docs/rules/skills and reports byte/token estimates
- `setup_ablation.py` — creates clean git commits for Conditions A / B / C and 9 isolated git worktrees
- `audit_and_blind.py` — audits subagent JSONL transcripts for cross-condition leaks & opened files, strips identifiers, and emits shuffled blinded judge packets
- `score_prune_rule.py` — computes condition medians, evaluates the pre-registered prune threshold, and renders a Markdown scorecard

## Installation

### Via Skills CLI
```bash
npx skills add adam0718/potatoskills
```

### Manual Installation
Clone and copy `skills/context-pruner` into your agent's skills directory (e.g. `.agents/skills/context-pruner` or `~/.agents/skills/context-pruner`):
```bash
git clone https://github.com/adam0718/potatoskills.git
```

## Running Tests

```bash
python -m pytest skills/context-pruner/tests -v
```
