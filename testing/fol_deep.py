"""Run closed FOL regressions and differential checks against unary finite models."""

import argparse
from itertools import combinations, product
import json
from pathlib import Path
import random
from unittest.mock import patch

from logic.fol_verifier import (
    ResolutionEngine,
    preprocess_formula,
    unify_terms,
    verify_fol,
)


SEED = 851042
DIFFERENTIAL_STEPS = 500
OPERATORS = {"and": "&", "or": "|", "implies": "->", "iff": "<->"}


def render(expression):
    kind, *args = expression
    if kind == "atom":
        return f"{args[0]}({args[1]})"
    if kind == "not":
        return f"!({render(args[0])})"
    if kind in ("forall", "exists"):
        return f"{kind} {args[0]} ({render(args[1])})"
    return f"({render(args[0])} {OPERATORS[kind]} {render(args[1])})"


def evaluate(expression, domain, environment):
    """Interpret test ASTs independently of the production parser or resolver."""
    kind, *args = expression
    if kind == "atom":
        return environment[args[1]][0 if args[0] == "P" else 1]
    if kind == "not":
        return not evaluate(args[0], domain, environment)
    if kind in ("forall", "exists"):
        values = (
            evaluate(args[1], domain, {**environment, args[0]: value})
            for value in domain
        )
        return (all if kind == "forall" else any)(values)
    left = evaluate(args[0], domain, environment)
    right = evaluate(args[1], domain, environment)
    return {
        "and": left and right,
        "or": left or right,
        "implies": not left or right,
        "iff": left == right,
    }[kind]


def models():
    # In this equality-free unary fragment, merging objects of the same
    # predicate type preserves truth. One representative of each realized
    # type suffices, so these enumerate every model up to that quotient.
    types = list(product((False, True), repeat=2))
    return tuple(
        (domain, constant)
        for size in range(1, len(types) + 1)
        for domain in combinations(types, size)
        for constant in domain
    )


def finite_oracle(premises, conclusion, interpretations):
    matching_models = [
        (domain, value)
        for domain, value in interpretations
        if all(evaluate(premise, domain, {"A": value}) for premise in premises)
    ]
    truth_values = {
        evaluate(conclusion, domain, {"A": value})
        for domain, value in matching_models
    }
    expected = {
        frozenset(): "INCONSISTENT_PREMISES",
        frozenset({True}): "ENTAILED",
        frozenset({False}): "CONTRADICTED",
        frozenset({False, True}): "UNKNOWN",
    }
    trues = next((model for model in matching_models
                  if evaluate(conclusion, model[0], {"A": model[1]})), None)
    falses = next((model for model in matching_models
                   if not evaluate(conclusion, model[0], {"A": model[1]})), None)
    return expected[frozenset(truth_values)], {
        "true_model": trues, "false_model": falses,
        "satisfying_type_structures": len(matching_models),
    }


def sample_formula(rng, depth, variables=("A",)):
    if depth == 0 or rng.randrange(4) == 0:
        return "atom", rng.choice("PQ"), rng.choice(variables)
    operator = rng.choice(("forall", "exists", "not", *OPERATORS))
    if operator in ("forall", "exists"):
        name = rng.choice(("x", "x", "y", "V0"))
        return operator, name, sample_formula(rng, depth - 1, (*variables, name))
    if operator == "not":
        return "not", sample_formula(rng, depth - 1, variables)
    return (
        operator,
        sample_formula(rng, depth - 1, variables),
        sample_formula(rng, depth - 1, variables),
    )


def observed_verdict(premises, conclusion, **limits):
    result = verify_fol(premises, conclusion, **limits)
    resolution = result.get("resolution", {})
    return {
        "status": result["status"],
        "entailed": result["entailed"],
        "premises_consistent": result["premises_consistent"],
        "checks": {
            key: check["outcome"]
            for key, check in resolution.get("checks", {}).items()
        },
        "reason": result["reason"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("testing/results/fol.json"))
    args = parser.parse_args()

    records = []

    def record(category, name, data, expected, operation, evidence=None):
        try:
            actual = operation()
        except Exception as error:
            actual = {"exception": type(error).__name__, "message": str(error)}

        def includes(expected_item, actual_item):
            if isinstance(expected_item, dict):
                return isinstance(actual_item, dict) and all(
                    key in actual_item and includes(value, actual_item[key])
                    for key, value in expected_item.items()
                )
            return expected_item == actual_item

        passed = includes(expected, actual)
        records.append({
            "id": f"FOL-{len(records) + 1:04}",
            "category": category,
            "name": name,
            "input": data,
            "expected": expected,
            "actual": actual,
            "status": "PASS" if passed else "FAIL",
            "failure": None if passed else "Observed result differs from independent expectation.",
            "evidence": evidence,
        })

    def verdict(name, premises, conclusion, expected, *, evidence=None, **limits):
        record("Regression", name, {
            "premises": premises, "conclusion": conclusion, **limits
        }, expected, lambda: observed_verdict(premises, conclusion, **limits), evidence)

    verdict("Independent opposite witnesses",
            ["exists x (P(x))", "exists y (!P(y))"], "Q(A)", {"status": "UNKNOWN"},
            evidence="Two objects a,b with P(a) and not P(b) satisfy the premises.")
    verdict("Premise witness vs negated query witness", ["exists x (P(x))"],
            "forall y (P(y))", {"status": "UNKNOWN"},
            evidence="P(a) and not P(b) make the premise true and conclusion false.")
    verdict("Independent positive witnesses", ["exists x (P(x))", "exists y (Q(y))"],
            "exists z (P(z) & Q(z))", {"status": "UNKNOWN"},
            evidence="Two objects, only P on the first and only Q on the second.")
    verdict("Single binder shares its witness", ["exists x (P(x) & Q(x))"],
            "exists y (Q(y) & P(y))", {"status": "ENTAILED"})
    verdict("Input function cannot alias a generated symbol",
            ["forall x (exists y (P(x,y)))", "!P(A,sk0(A))"], "Q(A)",
            {"status": "UNKNOWN"},
            evidence="sk0 maps both objects to a, and P relates each object to b only.")
    verdict("Shadowed uppercase binders preserve the outer scope",
            ["forall X ((exists X (P(X))) & Q(X))"], "Q(A)", {"status": "ENTAILED"})
    verdict("Generated variable cannot be captured by a user binder",
            ["forall x (exists V0 (R(x,V0)))"], "exists z (R(z,z))",
            {"status": "UNKNOWN"},
            evidence="On objects a,b the relation {(a,b),(b,a)} satisfies the premise only.")
    verdict("Scoped Skolem function preserves argument dependency",
            ["forall x (exists y (R(x,y)))", "!R(A,B)"], "exists z (R(A,z))",
            {"status": "ENTAILED"})
    verdict("Distinct non-equality symbols need not denote distinct individuals",
            ["P(A)"], "P(B)", {"status": "UNKNOWN"})
    verdict("Unsupported function equality", ["f(A) = B"], "P(A)",
            {"exception": "NotImplementedError"})
    verdict("Unsupported embedded equality", ["A = B -> P(A)"], "P(A)",
            {"exception": "NotImplementedError"})
    verdict("Unbound terms are rejected", ["P(x)"], "Q(A)", {"exception": "FOLParseError"})
    verdict("Invalid query is rejected even on inconsistent premises", ["P(A)", "!P(A)"],
            "P(", {"exception": "FOLParseError"})
    verdict("No-step limit is inconclusive", ["P(A)"], "Q(A)",
            {"status": "UNKNOWN", "premises_consistent": None,
             "checks": {"entailment": "STEP_LIMIT", "contradiction": "STEP_LIMIT"}},
            max_steps=0)
    verdict("Search exhaustion leaves consistency unresolved", ["P(A)"], "Q(A)",
            {"status": "UNKNOWN", "premises_consistent": None,
             "checks": dict.fromkeys(("consistency", "entailment", "contradiction"),
                                     "SEARCH_EXHAUSTED")})
    verdict("CNF distribution budget is inconclusive",
            ["(P(A)&Q(A)) | (R(A)&S(A))"], "P(A)",
            {"status": "UNKNOWN", "checks": {"consistency": "CNF_LIMIT"}}, max_clauses=2)
    verdict("Aggregate clause budget applies across formulas",
            ["P(A)", "Q(A)", "R(A)"], "S(A)",
            {"status": "UNKNOWN", "checks": {"consistency": "CNF_LIMIT"}}, max_clauses=2)
    verdict("Resolution growth budget is separate from preprocessing",
            ["forall x (P(x) | Q(x))", "!P(A)"], "Q(A)",
            {"status": "UNKNOWN", "checks": {"consistency": "CLAUSE_LIMIT",
                                             "entailment": "CNF_LIMIT"}}, max_clauses=2)
    verdict("Early premise refutation bypasses verdict searches", ["P(A)", "!P(A)"], "Q(A)",
            {"status": "INCONSISTENT_PREMISES", "premises_consistent": False,
             "checks": {"consistency": "REFUTED", "entailment": "NOT_RUN",
                        "contradiction": "NOT_RUN"}})
    verdict("Proof preserves unresolved premise consistency", ["P(A)"], "P(A)",
            {"status": "ENTAILED", "premises_consistent": None,
             "checks": {"entailment": "REFUTED"}})
    verdict("Factoring can help close two universal disjunctions",
            ["forall x forall y (P(x) | P(y))", "forall u forall v (!P(u) | !P(v))"],
            "Q(A)", {"status": "INCONSISTENT_PREMISES"})

    var = ("var", "x")
    func = ("func", "f", (var,))
    record("Unit", "Occurs check rejects x=f(x)", [var, func],
           {"unifier": None}, lambda: {"unifier": unify_terms(var, func)})

    def skolem_clause():
        clause, = preprocess_formula("forall x forall y exists z (R(x,y,z))")
        literal, = clause
        x, y, witness = literal[2]
        return {
            "function": witness[0] == "func",
            "fresh": witness[1].startswith("$sk"),
            "takes_outer_binders_in_order": witness[2] == (x, y) and x != y,
        }

    record("Unit", "Skolem function depends on each in-scope universal",
           "forall x forall y exists z (R(x,y,z))",
           {"function": True, "fresh": True, "takes_outer_binders_in_order": True},
           skolem_clause)

    interpretations = models()
    rng = random.Random(SEED)
    px = ("atom", "P", "x")
    qx = ("atom", "Q", "x")
    corpus = [
        ("atom", "P", "A"), ("atom", "Q", "A"),
        ("exists", "x", px), ("exists", "x", qx),
        ("forall", "x", px), ("forall", "x", qx),
        ("forall", "x", ("implies", px, qx)),
        ("exists", "x", ("and", px, qx)),
        ("exists", "x", ("and", px, ("not", qx))),
        ("forall", "x", ("or", px, qx)),
        ("forall", "x", ("iff", px, qx)),
    ]
    cases = [((left,), right) for left, right in product(corpus, repeat=2)]
    cases.extend(
        (
            tuple(sample_formula(rng, 2) for _ in range(rng.randint(1, 3))),
            sample_formula(rng, 3),
        )
        for _ in range(192)
    )
    for premise_asts, conclusion_ast in cases:
        premises = list(map(render, premise_asts))
        conclusion = render(conclusion_ast)
        expected, evidence = finite_oracle(premise_asts, conclusion_ast, interpretations)
        record("Differential", "Exhaustive unary-model oracle",
               {"premises": premises, "conclusion": conclusion, "max_steps": DIFFERENTIAL_STEPS},
               {"status": expected},
               lambda: observed_verdict(premises, conclusion, max_steps=DIFFERENTIAL_STEPS),
               {**evidence, "structures_checked": len(interpretations), "seed": SEED})

    verdict("Expired verification deadline cannot produce a verdict", ["P(A)"], "P(A)",
            {"status": "UNKNOWN", "premises_consistent": None,
             "checks": dict.fromkeys(("consistency", "entailment", "contradiction"),
                                     "TIME_LIMIT")}, timeout_seconds=0)
    verdict("Nested biconditionals stop at the expansion budget",
            [" <-> ".join(["P"] * 24)], "P",
            {"status": "UNKNOWN", "checks": {"consistency": "CNF_LIMIT"}})
    def expires_during_resolution():
        clauses = preprocess_formula("P(A) & !P(A)")
        with patch("logic.fol_verifier.monotonic", side_effect=[0, 0, 2], create=True):
            result = ResolutionEngine().solve(clauses, deadline=1)
        return {"outcome": result.outcome, "steps": result.steps, "limit_reached": result.limit_reached}

    record("Unit", "Deadline expires within resolution after initialization",
           "P(A) & !P(A), mocked monotonic times 0, 0, 2 and deadline 1",
           {"outcome": "TIME_LIMIT", "steps": 1, "limit_reached": True},
           expires_during_resolution)

    record("Security", "Per-formula character cap includes whitespace",
           "4096 spaces then P(A)", {"exception": "FOLParseError"},
           lambda: observed_verdict([" " * 4096 + "P(A)"], "Q(A)"))
    record("Security", "Per-formula token cap",
           "257 P atoms joined by conjunction", {"exception": "FOLParseError"},
           lambda: observed_verdict([" & ".join(["P"] * 257)], "Q(A)"))
    record("Security", "Premise count cap",
           "129 P(A) premises", {"exception": "FOLParseError"},
           lambda: observed_verdict(["P(A)"] * 129, "Q(A)"))
    record("Security", "Aggregate character cap",
           "17 premises each containing 2000 whitespace characters", {"exception": "FOLParseError"},
           lambda: observed_verdict([" " * 2000 + "P(A)"] * 17, "Q(A)"))
    record("Security", "Aggregate token cap",
           "50 premises each containing 51 P atoms joined by conjunction", {"exception": "FOLParseError"},
           lambda: observed_verdict([" & ".join(["P"] * 51)] * 50, "Q(A)"))
    record("Security", "Excessive parenthesis nesting is a parser error",
           "210 parenthesis pairs around P(A)", {"exception": "FOLParseError"},
           lambda: observed_verdict(["(" * 210 + "P(A)" + ")" * 210], "Q(A)"))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    failures = sum(case["status"] == "FAIL" for case in records)
    print(f"FOL deep tests: {len(records) - failures}/{len(records)} passed. {args.output}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
