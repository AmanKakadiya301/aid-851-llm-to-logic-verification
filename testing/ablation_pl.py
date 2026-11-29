"""Compare native implication and biconditional gates with rewrite-first Tseitin."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from statistics import median
from time import perf_counter_ns

from logic.pl_verifier import DPLLSolver, PLParser, TseitinEncoder, eliminate_implications
from testing.math_suite import assignments, evaluate, projected_value, render, variables


VARIANTS = ("rewrite_first", "native_gates")
WORKLOADS = [
    ("biconditional", 4),
    ("biconditional", 8),
    ("biconditional", 12),
    ("implication_control", 4),
    ("implication_control", 8),
    ("implication_control", 12),
    ("inconsistent_claims", 1),
]


def workload(family, depth):
    if family == "inconsistent_claims":
        return ("iff", "A", "B"), "A", ("not", "B")
    operator = "iff" if family == "biconditional" else "implies"
    tree = "A"
    for index in range(depth):
        tree = (operator, tree, "BCDE"[index % 4])
    return (tree,)


def encode(parsed, variant):
    encoder = TseitinEncoder()
    for tree in parsed:
        if variant == "rewrite_first":
            tree = eliminate_implications(tree)
        encoder.add_formula(tree)
    return encoder


def elapsed_ms(action):
    start = perf_counter_ns()
    result = action()
    return result, (perf_counter_ns() - start) / 1_000_000


def measure(family, depth, repeats):
    trees = workload(family, depth)
    formulas = [render(tree) for tree in trees]
    parsed = [PLParser(formula).parse() for formula in formulas]
    source_variables = set().union(*(variables(tree) for tree in trees))
    original = [(values, all(evaluate(tree, values) for tree in trees))
                for values in assignments(source_variables)]
    expected_sat = any(expected for _, expected in original)
    solve = not (family == "biconditional" and depth == 12)
    records = {
        variant: {"encoding_ms": [], "dpll_ms": [], "dpll_calls": []}
        for variant in VARIANTS
    }
    for repeat in range(repeats):
        order = VARIANTS if repeat % 2 == 0 else VARIANTS[::-1]
        for variant in order:
            encoder, encoding_ms = elapsed_ms(lambda: encode(parsed, variant))
            record = records[variant]
            record["encoding_ms"].append(encoding_ms)
            clauses = encoder.get_clauses()
            if repeat == 0:
                record["clauses"] = len(clauses)
                record["auxiliary_variables"] = encoder.next_id - 1 - len(source_variables)
                record["projection_violations"] = 0
                for assignment, expected in original:
                    pinned = {encoder.proposition_ids[name]: value for name, value in assignment.items()}
                    actual = projected_value(clauses, pinned, encoder.next_id - 1)
                    record["projection_violations"] += actual != expected
            if solve:
                solver = DPLLSolver(clauses, timeout_seconds=3)
                (sat, _), dpll_ms = elapsed_ms(solver.solve)
                if sat != expected_sat:
                    raise AssertionError(f"{family} {depth}: {variant} disagreed with the truth table.")
                record["dpll_ms"].append(dpll_ms)
                record["dpll_calls"].append(solver.steps)

    for record in records.values():
        record["encoding_median_ms"] = median(record["encoding_ms"])
        record["dpll_median_ms"] = median(record["dpll_ms"]) if solve else None
        record["dpll_median_calls"] = median(record["dpll_calls"]) if solve else None
        if record["projection_violations"]:
            raise AssertionError(f"{family} {depth}: existential projection disagreed with the truth table.")
    return {
        "family": family,
        "depth": depth,
        "formulas": formulas,
        "source_variables": sorted(source_variables),
        "original_assignments": len(original),
        "expected_satisfiable": expected_sat,
        "dpll_omission": "Encoding and correctness only for both variants at depth 12." if not solve else None,
        "variants": records,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--repeats", type=int, default=7)
    cli.add_argument("--output", type=Path, default=Path("testing/results/ablation_pl.json"))
    args = cli.parse_args()
    if args.repeats < 1:
        cli.error("--repeats must be positive.")

    rows = [measure(family, depth, args.repeats) for family, depth in WORKLOADS]
    result = {
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "protocol": {
            "repeats": args.repeats,
            "encoding": "The same parsed AST enters each variant. Rewrite time is included.",
            "solver": "Same production DPLL with traces and a three-second limit per run. Solver construction and correctness checks are untimed.",
            "order": "Variant order alternates per repeat.",
            "correctness": "Independent truth-table values compared with existential CNF projections over every original assignment for both variants.",
        },
        "results": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Passed projection and SAT-oracle checks for {len(rows)} workloads.")
    for row in rows:
        old, new = (row["variants"][variant] for variant in VARIANTS)
        print(f"{row['family']:<20s} {row['depth']:2d}: {old['clauses']:5d} -> {new['clauses']:3d} clauses"
              f" | encoding {old['encoding_median_ms']:.5f} -> {new['encoding_median_ms']:.5f} ms"
              f" | DPLL {old['dpll_median_ms']} -> {new['dpll_median_ms']} ms")


if __name__ == "__main__":
    main()
