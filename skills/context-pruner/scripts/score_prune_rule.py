"""Unblind scores, compute condition medians, and apply the pre-registered prune rule."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median


def evaluate_prune_rule(
    scores_by_condition: dict[str, list[float]],
    bytes_by_condition: dict[str, int],
    min_delta: float = 2.0,
) -> dict:
    """Compare conditions ordered from largest text to smallest using median >= +min_delta."""
    medians = {c: float(median(vals)) for c, vals in scores_by_condition.items()}
    ordered = sorted(bytes_by_condition.keys(), key=lambda c: bytes_by_condition[c], reverse=True)

    decisions: list[dict] = []
    winner = ordered[-1]
    # Walk from smallest to largest: upgrade winner only if larger beats current winner by >= min_delta
    for cond in reversed(ordered[:-1]):
        delta = medians[cond] - medians[winner]
        passed = delta >= min_delta
        decisions.append(
            {
                "larger": cond,
                "smaller": winner,
                "larger_bytes": bytes_by_condition[cond],
                "smaller_bytes": bytes_by_condition[winner],
                "larger_median": medians[cond],
                "smaller_median": medians[winner],
                "delta": round(delta, 3),
                "threshold": min_delta,
                "decision": "KEEP_LARGER" if passed else "PRUNE_LARGER",
            }
        )
        if passed:
            winner = cond

    return {
        "medians": medians,
        "decisions": decisions,
        "selected_condition": winner,
    }


def format_scorecard(
    scores_by_condition: dict[str, list[float]],
    bytes_by_condition: dict[str, int],
    result: dict,
) -> str:
    lines = [
        "| Condition | Bytes | Replicates | Median |",
        "| :--- | ---: | :--- | ---: |",
    ]
    for cond in sorted(scores_by_condition.keys()):
        reps_str = ", ".join(f"{v:g}" for v in scores_by_condition[cond])
        lines.append(
            f"| **{cond}** | {bytes_by_condition.get(cond, 0):,} | {reps_str} | **{result['medians'][cond]:.1f}** |"
        )
    lines.append("")
    for d in result["decisions"]:
        lines.append(
            f"- **{d['larger']} vs {d['smaller']}**: Δ = {d['delta']:+.1f} "
            f"(threshold +{d['threshold']:g}) → **{d['decision']}**"
        )
    lines.append(f"\n**Selected condition**: `{result['selected_condition']}`")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply pre-registered prune rule to ablation scores")
    parser.add_argument("--input", type=Path, required=True, help="JSON with scores_by_condition and bytes_by_condition")
    parser.add_argument("--min-delta", type=float, default=2.0, help="Required median margin to keep larger text")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of Markdown")
    args = parser.parse_args()

    payload = json.loads(args.input.read_text(encoding="utf-8"))
    scores = payload["scores_by_condition"]
    sizes = payload["bytes_by_condition"]
    result = evaluate_prune_rule(scores, sizes, min_delta=args.min_delta)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_scorecard(scores, sizes, result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
