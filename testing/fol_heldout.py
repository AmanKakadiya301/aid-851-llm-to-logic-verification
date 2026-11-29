"""Reproduce the held-out first-order differential stress pass."""

import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random
from time import perf_counter

from testing.fol_deep import finite_oracle, models, observed_verdict, render, sample_formula


SEED = 20261123
CASE_COUNT = 800


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-steps", type=int, default=500)
    parser.add_argument("--seed", type=int, default=SEED, help="Seed for an independent corpus.")
    parser.add_argument("--output", type=Path, default=Path("testing/results/fol_heldout.json"))
    parser.add_argument("--only-failed-in", type=Path, help="Rerun failed IDs from an earlier result file.")
    args = parser.parse_args()

    failed_ids = None
    if args.only_failed_in:
        prior_cases = json.loads(args.only_failed_in.read_text())
        failed_ids = {case["id"] for case in prior_cases if case["status"] == "FAIL"}

    rng = Random(args.seed)
    interpretations = models()
    cases = []
    case_prefix = "FOL-HELD" if args.seed == SEED else f"FOL-HELD-{args.seed}"
    for index in range(CASE_COUNT):
        premise_asts = tuple(sample_formula(rng, 3) for _ in range(rng.randint(1, 3)))
        conclusion_ast = sample_formula(rng, 4)
        case_id = f"{case_prefix}-{index + 1:04}"
        if failed_ids is not None and case_id not in failed_ids:
            continue
        expected, evidence = finite_oracle(premise_asts, conclusion_ast, interpretations)
        premises, conclusion = list(map(render, premise_asts)), render(conclusion_ast)
        start = perf_counter()
        try:
            actual = observed_verdict(premises, conclusion, max_steps=args.max_steps)
            actual_status = actual["status"]
        except Exception as error:
            actual = {"exception": type(error).__name__, "message": str(error)}
            actual_status = "ERROR"
        duration = perf_counter() - start

        failure = None
        if actual_status != expected:
            if actual_status == "UNKNOWN" and any(
                stop.endswith("_LIMIT") for stop in actual["checks"].values()
            ):
                failure = "The finite-model oracle decides the case; the bounded search ran out of resources."
            elif expected == "INCONSISTENT_PREMISES" and actual_status in ("ENTAILED", "CONTRADICTED"):
                failure = (
                    "The bounded premise search missed inconsistency. The query refutation "
                    "establishes classical entailment in that direction but misses the stronger diagnosis."
                )
            else:
                failure = "Observed result differs from the independent finite-model oracle."

        cases.append({
            "id": case_id,
            "category": "Differential",
            "name": "Held-out deeper quantified unary formulas",
            "input": {"premises": premises, "conclusion": conclusion, "max_steps": args.max_steps},
            "expected": {"status": expected},
            "actual": actual,
            "status": "PASS" if failure is None else "FAIL",
            "failure": failure,
            "evidence": {
                **evidence, "seed": args.seed, "structures_checked": len(interpretations)
            },
            **({"elapsed_seconds": duration} if failed_ids is not None else {})
        })

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(cases, indent=2, ensure_ascii=False) + "\n")
    counts = Counter(case["status"] for case in cases)
    print(f"FOL held-out: {counts['PASS']}/{len(cases)} exact verdicts. {args.output}")
    return bool(counts["FAIL"])


if __name__ == "__main__":
    raise SystemExit(main())
