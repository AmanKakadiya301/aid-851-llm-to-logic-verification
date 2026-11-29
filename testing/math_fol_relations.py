"""Look for countermodels to definitive FOL results on one- and two-element domains."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from itertools import product
import json
from pathlib import Path
from random import Random
import sys
from zoneinfo import ZoneInfo

PROJECT = Path(__file__).resolve().parents[1]
SEED = 8512026
CONNECTIVES = {"and": "&", "or": "|", "implies": "->", "iff": "<->"}
STATUSES = ("UNKNOWN", "ENTAILED", "CONTRADICTED", "INCONSISTENT_PREMISES")


def evaluate(tree, domain, environment, edges):
    kind, *args = tree
    if kind == "relation":
        return (environment[args[0]], environment[args[1]]) in edges
    if kind in ("forall", "exists"):
        name, body = args
        cases = (evaluate(body, domain, environment | {name: i}, edges) for i in domain)
        return (all if kind == "forall" else any)(cases)
    if kind == "not":
        return not evaluate(args[0], domain, environment, edges)
    a, b = (evaluate(value, domain, environment, edges) for value in args)
    return {"and": a and b, "or": a or b, "implies": not a or b, "iff": a == b}[kind]


def render(tree):
    kind, *args = tree
    if kind == "relation":
        return f"R({args[0]},{args[1]})"
    if kind in ("forall", "exists"):
        return f"{kind} {args[0]} ({render(args[1])})"
    if kind == "not":
        return f"!({render(args[0])})"
    return f"({render(args[0])} {CONNECTIVES[kind]} {render(args[1])})"


def relation_models():
    for n in (1, 2):
        domain = tuple(range(n))
        universe = tuple(product(domain, repeat=2))
        for bits in product((False, True), repeat=len(universe)):
            edges = frozenset(edge for edge, included in zip(universe, bits) if included)
            for a, b in product(domain, repeat=2):
                yield domain, {"A": a, "B": b}, edges


def oracle(premises, query, models):
    witness = {}
    for domain, env, edges in models:
        if all(evaluate(premise, domain, env, edges) for premise in premises):
            value = evaluate(query, domain, env, edges)
            witness.setdefault(value, {"domain": domain, "constants": env, "R": sorted(edges)})
    allowed = list(STATUSES)
    if witness:
        allowed.remove("INCONSISTENT_PREMISES")
    if True in witness:
        allowed.remove("CONTRADICTED")
    if False in witness:
        allowed.remove("ENTAILED")
    return allowed, witness


def sample(rng, depth, terms=("A", "B")):
    if depth <= 0 or rng.random() < 0.30:
        return "relation", rng.choice(terms), rng.choice(terms)
    kind = rng.choice(("forall", "exists", "not", *CONNECTIVES))
    if kind in ("forall", "exists"):
        name = rng.choice(("x", "y", "V0"))
        return kind, name, sample(rng, depth - 1, (*terms, name))
    if kind == "not":
        return kind, sample(rng, depth - 1, terms)
    return kind, sample(rng, depth - 1, terms), sample(rng, depth - 1, terms)


def run(verify):
    models = tuple(relation_models())
    rng = Random(SEED)
    rab = "relation", "A", "B"
    rba = "relation", "B", "A"
    rxy = "relation", "x", "y"
    ryx = "relation", "y", "x"
    each_has = "forall", "x", ("exists", "y", rxy)
    shared = "exists", "y", ("forall", "x", rxy)
    symmetric = "forall", "x", ("forall", "y", ("implies", rxy, ryx))
    no_diagonal = "forall", "x", ("not", ("relation", "x", "x"))
    corpus = [rab, rba, ("not", rab), each_has, shared, symmetric, no_diagonal,
              ("forall", "x", ("forall", "y", rxy)), ("exists", "x", ("exists", "y", rxy))]
    examples = [((p,), q) for p, q in product(corpus, repeat=2)]
    examples.extend([((symmetric, rab), rba), ((no_diagonal, each_has), shared)])
    examples.extend(
        (tuple(sample(rng, 3) for _ in range(rng.randint(1, 3))), sample(rng, 3))
        for _ in range(64)
    )
    rows = []
    for index, (premises, query) in enumerate(examples, 1):
        allowed, witness = oracle(premises, query, models)
        formulas, conclusion = list(map(render, premises)), render(query)
        try:
            result = verify(formulas, conclusion, max_steps=350, max_clauses=250)
            actual = result["status"]
        except Exception as error:
            actual = f"{type(error).__name__} {error}"
        passed = actual in allowed
        rows.append({
            "id": f"FOL-BINARY-{index:03d}",
            "category": "Differential Testing",
            "input": {"premises": formulas, "conclusion": conclusion},
            "expected": {"verdicts_consistent_with_finite_models": allowed},
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
            "failure_explanation": "" if passed else "A definitive result conflicts with a finite interpretation or the verifier raised.",
            "witnesses_by_query_value": witness,
        })
    return {
        "executed_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(),
        "summary": dict(Counter(row["status"] for row in rows)),
        "verifier_verdicts": dict(Counter(row["actual"] for row in rows)),
        "seed": SEED,
        "interpretations_per_case": len(models),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT)
    parser.add_argument("--results", type=Path, default=PROJECT / "testing" / "results" / "fol_binary.json")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source))
    from logic.fol_verifier import verify_fol

    result = run(verify_fol)
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("FOL binary finite model audit", result["summary"], result["verifier_verdicts"])
    if result["summary"].get("FAIL"):
        for row in result["cases"]:
            if row["status"] == "FAIL":
                print(row["id"], row["input"], row["actual"], row["witnesses_by_query_value"])
    return bool(result["summary"].get("FAIL"))


if __name__ == "__main__":
    raise SystemExit(main())
