"""Independent PL checks and evidence. From project root: python testing/math_suite.py."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from functools import lru_cache
from importlib.metadata import version
from itertools import product
import json
from pathlib import Path
import platform
from random import Random
import sys
from time import perf_counter
import tracemalloc
import unittest

SEED = 8516026
PROJECT = Path(__file__).resolve().parents[1]
OPERATORS = {"and": "&", "or": "|", "implies": "->", "iff": "<->"}


def variables(tree):
    if isinstance(tree, str):
        return {tree}
    return set().union(*(variables(child) for child in tree[1:]))


def render(tree):
    if isinstance(tree, str):
        return tree
    op, left, *rest = tree
    if op == "not":
        return "!(" + render(left) + ")"
    return "(" + render(left) + " " + OPERATORS[op] + " " + render(rest[0]) + ")"


def evaluate(tree, assignment):
    if isinstance(tree, str):
        return assignment[tree]
    op, left, *rest = tree
    a = evaluate(left, assignment)
    if op == "not":
        return not a
    b = evaluate(rest[0], assignment)
    return {
        "and": a and b,
        "or": a or b,
        "implies": not a or b,
        "iff": a == b,
    }[op]


def from_parser(tree):
    if tree[0] == "var":
        return tree[1]
    return (tree[0], *(from_parser(child) for child in tree[1:]))


def assignments(keys):
    keys = tuple(sorted(keys))
    for values in product((False, True), repeat=len(keys)):
        yield dict(zip(keys, values))


def cnf_value(clauses, model):
    return all(any(model[abs(i)] == (i > 0) for i in clause) for clause in clauses)


def distributed_cnf(tree, ids, negative=False):
    """Distribute signed formulas over original variables, with no simplifications."""
    if isinstance(tree, str):
        return [(ids[tree] * (-1 if negative else 1),)]
    op, left, *rest = tree
    if op == "not":
        return distributed_cnf(left, ids, not negative)
    right = rest[0]
    if op == "implies":
        return distributed_cnf(("or", ("not", left), right), ids, negative)
    if op == "iff":
        equivalent = ("and", ("implies", left, right), ("implies", right, left))
        return distributed_cnf(equivalent, ids, negative)
    a = distributed_cnf(left, ids, negative)
    b = distributed_cnf(right, ids, negative)
    if (op == "and") != negative:
        return a + b
    return [x + y for x in a for y in b]


def dimacs(clauses, variable_count):
    lines = [f"p cnf {variable_count} {len(clauses)}"]
    lines.extend(" ".join(map(str, (*clause, 0))) for clause in clauses)
    return "\n".join(lines)


def parse_dimacs(text):
    first, *lines = text.splitlines()
    format_marker, kind, variable_count, clause_count = first.split()
    count = int(variable_count)
    if format_marker != "p" or kind != "cnf" or len(lines) != int(clause_count):
        raise ValueError("Invalid DIMACS header or clause count")
    clauses = []
    for line in lines:
        *literals, terminator = map(int, line.split())
        if terminator != 0 or any(abs(value) > count or not value for value in literals):
            raise ValueError("Invalid DIMACS literal or terminator")
        clauses.append(tuple(literals))
    return clauses


def projected_value(clauses, original, variable_count):
    """Check existential projection by enumerating free IDs or propagating fixed gates."""
    free = set(range(1, variable_count + 1)) - original.keys()
    if len(free) <= 6:
        return any(cnf_value(clauses, original | extension) for extension in assignments(free))

    model = dict(original)
    residual = clauses
    while residual:
        next_pass = []
        forced = {}
        for clause in residual:
            if any(model.get(abs(i)) == (i > 0) for i in clause):
                continue
            unknown = {i for i in clause if abs(i) not in model}
            if not unknown:
                return False
            if len(unknown) == 1:
                literal = next(iter(unknown))
                key, value = abs(literal), literal > 0
                if key in forced and forced[key] != value:
                    return False
                forced[key] = value
            next_pass.append(tuple(unknown))
        if next_pass and not forced:
            raise AssertionError("Pinned Tseitin clauses did not resolve by propagation")
        model.update(forced)
        residual = next_pass
    return True


@lru_cache(maxsize=None)
def systematic(size):
    """All ordered trees with exactly size nodes, three atoms and five connectives."""
    if size == 1:
        return tuple("ABC")
    unary = [("not", child) for child in systematic(size - 1)]
    binary = [
        (op, left, right)
        for op in OPERATORS
        for split in range(1, size - 1)
        for left in systematic(split)
        for right in systematic(size - 1 - split)
    ]
    return tuple(unary + binary)


def random_tree(rng, atoms, depth):
    if not depth or rng.random() < 0.23:
        return rng.choice(atoms)
    if rng.random() < 0.23:
        return ("not", random_tree(rng, atoms, depth - 1))
    return (
        rng.choice(tuple(OPERATORS)),
        random_tree(rng, atoms, depth - 1),
        random_tree(rng, atoms, depth - 1),
    )


def metrics(function):
    start = perf_counter()
    result = function()
    return result, round((perf_counter() - start) * 1000, 5)


def measured_conversion(function):
    result, elapsed = metrics(function)
    tracemalloc.start()
    try:
        function()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, elapsed, peak


def minimize_truth_mismatch(tree, fails):
    """Greedily try strict subtrees, then smaller nodes with one child replaced."""
    def reductions(node):
        if isinstance(node, str):
            return []
        op, *children = node
        candidates = children.copy()
        for index, child in enumerate(children):
            for replacement in reductions(child):
                new_children = children.copy()
                new_children[index] = replacement
                candidates.append((op, *new_children))
        return candidates

    for candidate in reductions(tree):
        if fails(candidate):
            return minimize_truth_mismatch(candidate, fails)
    return tree


class Evidence(unittest.TestCase):
    def __init__(self, result, identifier, category, source, expected, probe, reason=None):
        super().__init__()
        self.row = {
            "id": identifier,
            "category": category,
            "input": source,
            "expected": expected,
            "actual": None,
            "status": "PASS",
            "explanation": "",
        }
        self.result = result
        self.probe = probe
        self.reason = reason

    def runTest(self):
        if self.reason:
            self.skipTest(self.reason)
        self.row["actual"] = self.probe()
        self.assertEqual(self.row["actual"], self.row["expected"])

    def execute(self):
        outcome = self.run()
        if outcome.skipped:
            self.row.update(status="SKIP", explanation=outcome.skipped[0][1])
        elif outcome.errors or outcome.failures:
            traceback_text = (outcome.errors or outcome.failures)[0][1]
            assertion_start = traceback_text.rfind("\nAssertionError:")
            explanation = (
                traceback_text[assertion_start + 1:].strip()
                if assertion_start != -1
                else traceback_text.strip().splitlines()[-1]
            )
            self.row.update(status="FAIL", explanation=explanation)
        self.result.append(self.row)


class MathSuite:
    def __init__(self, pl):
        self.pl = pl
        self.rows = []
        self.performance = []
        self.counterexamples = []
        encoder = pl.TseitinEncoder()
        try:
            encoder.add_formula(pl.PLParser("A <-> B").parse())
        except ValueError:
            self.native_connectives = False
        else:
            self.native_connectives = True

    def check(self, identifier, category, source, expected, probe=lambda: True, skip=None):
        self.active_id = identifier
        Evidence(self.rows, identifier, category, source, expected, probe, skip).execute()

    def encode(self, parsed):
        encoder = self.pl.TseitinEncoder()
        if not self.native_connectives:
            parsed = self.pl.eliminate_implications(parsed)
        encoder.add_formula(parsed)
        return encoder

    def check_formula(self, tree, formula=None, sample=None, check_direct=True, check_rewrite=True):
        text = formula or render(tree)
        parsed = self.pl.PLParser(text).parse()
        simplified = from_parser(self.pl.eliminate_implications(parsed)) if check_rewrite else None
        encoder = self.encode(parsed)
        n = encoder.next_id - 1
        encoded = parse_dimacs(dimacs(encoder.get_clauses(), n))
        ids = {v: i for i, v in enumerate(sorted(variables(tree)), 1)}
        hist = Counter()
        if check_direct:
            direct = parse_dimacs(dimacs(distributed_cnf(tree, ids), len(ids)))
        for valuation in sample if sample is not None else assignments(ids):
            expected = evaluate(tree, valuation)
            hist[expected] += 1
            pl_check = evaluate(from_parser(parsed), valuation)
            eliminated = evaluate(simplified, valuation) if check_rewrite else expected
            projected = projected_value(
                encoded, {encoder.proposition_ids[v]: val for v, val in valuation.items()}, n
            )
            if expected != pl_check or expected != eliminated or expected != projected:
                raise AssertionError(
                    f"Assignment {valuation}: original={expected}, parsed={pl_check}, "
                    f"implication-eliminated={eliminated}, Tseitin projection={projected}"
                )
            if check_direct:
                direct_value = cnf_value(direct, {ids[v]: val for v, val in valuation.items()})
                if expected != direct_value:
                    raise AssertionError(f"Assignment {valuation}: direct CNF={direct_value}, original={expected}")
        sat, model = self.pl.DPLLSolver(encoded).solve()
        if (hist[True] and not sat) or (sample is None and sat != bool(hist[True])):
            raise AssertionError(f"Observed truth-table SAT={bool(hist[True])}; DPLL SAT={sat}")
        if sat:
            total = {i: model.get(i, False) for i in range(1, n + 1)}
            original = {name: total[i] for name, i in encoder.proposition_ids.items()}
            if not cnf_value(encoded, total) or not evaluate(tree, original):
                raise AssertionError(f"Invalid SAT assignment {total}; original projection {original}")
        if check_direct:
            direct_sat, _ = self.pl.DPLLSolver(direct).solve()
            if direct_sat != sat:
                raise AssertionError(f"Direct CNF SAT={direct_sat}; Tseitin SAT={sat}")
        return True

    def systematic_checks(self):
        candidates = [tree for size in range(1, 6) for tree in systematic(size)]
        for index, tree in enumerate(candidates, 1):
            self.check(f"CNF-SYS-{index:04d}", "CNF Testing", render(tree), True,
                       lambda: self.check_formula(tree))
        precedence = [
            ("!A & B | C", ("or", ("and", ("not", "A"), "B"), "C")),
            ("A -> B -> C", ("implies", "A", ("implies", "B", "C"))),
            ("A | B & C", ("or", "A", ("and", "B", "C"))),
            ("A -> B & C <-> !A", ("iff", ("implies", "A", ("and", "B", "C")), ("not", "A"))),
            ("A & (B | C)", ("and", "A", ("or", "B", "C"))),
            ("((A))", "A"),
            ("A <-> B <-> C", ("iff", ("iff", "A", "B"), "C")),
        ]
        for index, (formula, ast) in enumerate(precedence, 1):
            self.check(f"PL-PARSER-{index:02d}", "Unit Testing", formula, True,
                       lambda: self.check_formula(ast, formula))

        for index, formula in enumerate(("", "A B", "a", "A &", "(A", "A && B",
                                        "A -> -> B", "A ∨ B", "! ", "A\x00", "A$",
                                        "A # B", "A - > B"), 1):
            def rejected():
                try:
                    self.pl.PLParser(formula).parse()
                except self.pl.PLParseError:
                    return True
                return False
            self.check(f"PL-INVALID-{index:02d}", "Unit Testing", formula, True, rejected)

    def assert_cnf_solver(self, clauses, n, partial=None):
        partial = partial or {}
        expected = any(cnf_value(clauses, partial | m)
                       for m in assignments(set(range(1, n + 1)) - partial.keys()))
        augmented = clauses + [(i if value else -i,) for i, value in partial.items()]
        actual, raw = self.pl.DPLLSolver(augmented).solve()
        if expected != actual:
            raise AssertionError(f"Truth table SAT={expected}; DPLL SAT={actual}")
        if actual:
            model = {i: raw.get(i, False) for i in range(1, n + 1)}
            if not cnf_value(augmented, model):
                raise AssertionError(f"Invalid returned CNF assignment {model}")
        return actual

    def raw_sat(self):
        examples = [
            ([], 0, True), ([()], 0, False), ([(1,), (-1,)], 1, False),
            ([(1, 1), (1, -1), (1,)], 1, True),
            ([(1, 2), (-1, 2), (1, -2), (-1, -2)], 2, False),
            ([(1, 2), (-1, 2), (-2, -1)], 2, True),
            ([(1, 2), ()], 2, False),
        ]
        for index, (clauses, count, expected) in enumerate(examples, 1):
            self.check(f"SAT-{index:03d}", "SAT Testing", clauses, expected,
                       lambda: self.assert_cnf_solver(clauses, count))

    def check_entailment(self, premises, conclusion, rule=None):
        names = set().union(*(variables(x) for x in [*premises, conclusion]))
        truth_table = [(all(evaluate(t, m) for t in premises), evaluate(conclusion, m))
                       for m in assignments(names)]
        consistency = any(p for p, c in truth_table)
        refutation_possible = not any(p and not c for p, c in truth_table)
        tautology = all((not p) or c for p, c in truth_table)
        if refutation_possible != tautology:
            raise AssertionError("Independent truth-table entailment criteria disagree")
        if rule is not None and consistency and tautology != rule:
            raise AssertionError(f"Hand-derived validity {rule} disagrees with truth table {tautology}")
        expected = (
            "INCONSISTENT_PREMISES" if not consistency else "ENTAILED" if tautology
            else "CONTRADICTED" if not any(p and c for p, c in truth_table) else "UNKNOWN"
        )
        formulas = [render(t) for t in premises]
        query = render(conclusion)
        refutation_sat = self.pl.check_satisfiability(formulas + [f"!({query})"])["satisfiable"]
        if refutation_sat == tautology:
            raise AssertionError("Production SAT refutation disagrees with truth-table tautology")
        result = self.pl.verify_pl(formulas, query)
        if result["status"] != expected or result["premises_consistent"] != consistency:
            raise AssertionError(f"Expected {expected}; got {result['status']}")
        if refutation_possible:
            if result["model"] is not None:
                raise AssertionError("Counterexample returned for classical entailment")
        else:
            model = result["model"]
            if set(model) != names or any(type(v) is not bool for v in model.values()):
                raise AssertionError(f"Expected total Boolean assignment over {sorted(names)}; got {model}")
            if not all(evaluate(premise, model) for premise in premises) or evaluate(conclusion, model):
                raise AssertionError(f"Invalid counterexample {model}")
            self.counterexamples.append({
                "test_id": self.active_id,
                "premises": formulas,
                "conclusion": query,
                "status": result["status"],
                "model": model,
                "premises_evaluate_to": [evaluate(premise, model) for premise in premises],
                "conclusion_evaluates_to": evaluate(conclusion, model),
                "counterexamples_in_truth_table": sum(p and not c for p, c in truth_table),
            })
        return expected

    def entailment(self):
        a, b, c = "A", "B", "C"
        implies = ("implies", a, b)
        conj = ("and", a, b)
        cases = [
            ("modus ponens", [implies, a], b, True, "ENTAILED"),
            ("modus tollens", [implies, ("not", b)], ("not", a), True, "ENTAILED"),
            ("hypothetical syllogism", [implies, ("implies", b, c)], ("implies", a, c), True, "ENTAILED"),
            ("disjunctive syllogism", [("or", a, b), ("not", a)], b, True, "ENTAILED"),
            ("contraposition", [implies], ("implies", ("not", b), ("not", a)), True, "ENTAILED"),
            ("conjunction introduction", [a, b], conj, True, "ENTAILED"),
            ("conjunction elimination", [conj], a, True, "ENTAILED"),
            ("affirming the consequent", [implies, b], a, False, "UNKNOWN"),
            ("denying the antecedent", [implies, ("not", a)], ("not", b), False, "UNKNOWN"),
            ("irrelevant conclusion symbol", [a], c, False, "UNKNOWN"),
            ("contradicted conclusion", [("not", a)], a, False, "CONTRADICTED"),
            ("multiple models / tautological premise", [("or", a, ("not", a))], b, False, "UNKNOWN"),
            ("repeated symbols", [("and", a, a)], b, False, "UNKNOWN"),
            ("inconsistent premise set", [a, ("not", a)], b, True, "INCONSISTENT_PREMISES"),
        ]
        for index, (name, premises, conclusion, valid, expected) in enumerate(cases, 1):
            self.check(f"ENT-{index:02d}", "Entailment Testing",
                       {"rule": name, "premises": list(map(render, premises)), "query": render(conclusion)},
                       expected, lambda: self.check_entailment(premises, conclusion, valid))

        names = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        premise = ["A", *(f"({x} | !{x})" for x in names[1:])]
        def large():
            result = self.pl.verify_pl(premise, "Z")
            model = result["model"]
            valid = set(model) == set(names) and model["A"] and not model["Z"] and all(
                type(v) is bool for v in model.values()
            )
            if valid:
                self.counterexamples.append({
                    "test_id": self.active_id,
                    "premises": premise,
                    "conclusion": "Z",
                    "status": result["status"],
                    "model": model,
                    "premises_evaluate_to": [model["A"], *[model[x] or not model[x] for x in names[1:]]],
                    "conclusion_evaluates_to": model["Z"],
                })
            return valid
        self.check("COUNTER-26", "Counterexample Testing",
                   {"premises": premise, "query": "Z"}, True, large)

        free_tautology = "A | !A"

        def distinct_countermodels():
            first = self.pl.verify_pl([free_tautology], "B")["model"]
            blocker = "!" + "A" if first["A"] else "A"
            second = self.pl.verify_pl([free_tautology, blocker], "B")["model"]
            self.counterexamples.extend({
                "test_id": self.active_id,
                "premises": [free_tautology],
                "conclusion": "B",
                "model": model,
                "premises_evaluate_to": [model["A"] or not model["A"]],
                "conclusion_evaluates_to": model["B"],
                "counterexamples_in_truth_table": 2,
            } for model in (first, second))
            return first["A"] != second["A"] and first["B"] is False and second["B"] is False

        self.check("COUNTER-DISTINCT", "Counterexample Testing",
                   {"premises": [free_tautology], "query": "B", "block": "first assignment on A"},
                   True, distinct_countermodels)

    def metamorphic(self):
        a, b = "A", "B"
        conj = ("and", a, b)
        disj = ("or", a, b)
        cases = [
            (conj, ("and", b, a)),
            (disj, ("or", b, a)),
            (("implies", a, b), ("or", ("not", a), b)),
            (("iff", a, b), ("and", ("implies", a, b), ("implies", b, a))),
            (("not", conj), ("or", ("not", a), ("not", b))),
            (("not", disj), ("and", ("not", a), ("not", b))),
            (("and", a, a), a),
            (("or", a, a), a),
            (("and", a, ("not", a)), ("and", b, ("not", b))),
            (("or", a, ("not", a)), ("or", b, ("not", b))),
        ]
        for index, (left, right) in enumerate(cases, 1):
            def equivalent():
                assert self.check_formula(left) and self.check_formula(right)
                names = variables(left) | variables(right)
                for model in assignments(names):
                    assert evaluate(left, model) == evaluate(right, model), model
                disagreement = f"!({render(('iff', left, right))})"
                return not self.pl.check_satisfiability([disagreement])["satisfiable"]
            self.check(f"META-EQ-{index:02d}", "Mathematical Correctness",
                       {"left": render(left), "right": render(right)}, True, equivalent)

        for index, clauses in enumerate([[(1, -2), (1,), (-1, 2)],
                                         [(1, 2), (-1, 2), (1, -2), (-1, -2)]], 1):
            variants = [
                ("order clauses", list(reversed(clauses))),
                ("order literals", [tuple(reversed(c)) for c in clauses]),
                ("duplicate a clause", clauses + clauses[:1]),
                ("append tautology", clauses + [(3, -3)]),
                ("rename variables", [tuple((4 - abs(i)) * (1 if i > 0 else -1) for i in c)
                                       for c in clauses]),
            ]
            for variant, changed in variants:
                self.check(f"META-CNF-{index}-{variant.replace(' ', '-')}", "Mathematical Correctness",
                           {"transform": variant, "original": clauses, "transformed": changed}, True,
                           lambda: self.assert_cnf_solver(clauses, 3) == self.assert_cnf_solver(changed, 3))
        examples = [
            (["A", "A -> B"], "B", ["A | B"]),
            (["A", "A -> B"], "B", ["C"]),
            (["A", "A -> B"], "B", ["B -> C", "C"]),
            (["A"], "B", ["C"]),
            (["!A"], "A", ["C | !C"]),
        ]
        for index, (premises, query, extra) in enumerate(examples, 1):
            def verify_invariance():
                first = self.pl.verify_pl(premises, query)
                expanded = self.pl.verify_pl(premises + extra, query)
                return expanded["premises_consistent"] and first["status"] == expanded["status"]
            self.check(f"META-ENT-{index:02d}", "Mathematical Correctness",
                       {"premises": premises, "query": query, "additional": extra}, True, verify_invariance)
        self.check("META-RENAME-MODEL", "Mathematical Correctness", ["A -> B", "X -> Y"], True,
                   lambda: self.pl.verify_pl(["A -> B", "B"], "A")["model"] == {
                       {"X": "A", "Y": "B"}[k]: v for k, v in
                       self.pl.verify_pl(["X -> Y", "Y"], "X")["model"].items()
                   })

    def randomized(self):
        rng = Random(SEED)
        for i in range(125):
            tree = random_tree(rng, "ABCDE", 4)
            def probe():
                try:
                    return self.check_formula(tree)
                except AssertionError as issue:
                    def fails(candidate):
                        try:
                            self.check_formula(candidate)
                        except AssertionError:
                            return True
                        return False
                    minimum = minimize_truth_mismatch(tree, fails)
                    raise AssertionError(f"{issue}. Reduced input: {render(minimum)}") from issue
            self.check(f"PROP-FORM-{i:03d}", "Property-Based Testing",
                       {"seed": SEED, "formula": render(tree)}, True, probe)

        for i in range(150):
            n = rng.randint(1, 8)
            clauses = [tuple(rng.randint(1, n) * rng.choice((-1, 1))
                             for _ in range(rng.randint(0 if i % 9 == 0 else 1, 5)))
                       for _ in range(rng.randint(0, 15))]
            partial = {j: rng.choice((False, True)) for j in range(1, n + 1) if rng.random() < 0.35}
            def probe():
                self.assert_cnf_solver(clauses, n, partial)
                return True
            self.check(f"PROP-CNF-{i:03d}", "Property-Based Testing",
                       {"seed": SEED, "clauses": clauses, "variable_count": n, "partial": partial},
                       True, probe)

        for i in range(125):
            premises = [random_tree(rng, "ABCDEF", 3) for _ in range(rng.randint(1, 5))]
            query = random_tree(rng, "ABCDEF", 3)
            def probe():
                self.check_entailment(premises, query)
                return True
            self.check(f"PROP-ENT-{i:03d}", "Property-Based Testing",
                       {"seed": SEED, "premises": list(map(render, premises)), "query": render(query)},
                       True, probe)

    def hypothesis(self):
        try:
            from hypothesis import given, seed, settings, strategies as st
        except ImportError:
            self.check("PROP-HYPOTHESIS-CNF", "Property-Based Testing", {"seed": SEED}, 120,
                       skip="Optional Hypothesis dependency unavailable; 400 stdlib generated cases ran.")
            return

        @st.composite
        def cnf_examples(draw):
            n = draw(st.integers(min_value=1, max_value=8))
            literals = st.integers(min_value=1, max_value=n)
            signed = st.tuples(literals, st.booleans()).map(lambda p: p[0] if p[1] else -p[0])
            clauses = draw(st.lists(st.lists(signed, max_size=5).map(tuple), max_size=18))
            partial = draw(st.dictionaries(literals, st.booleans()))
            return clauses, n, partial

        def probe():
            count = 0
            @seed(SEED)
            @settings(max_examples=120, database=None, deadline=None)
            @given(cnf_examples())
            def property_check(example):
                nonlocal count
                clauses, n, partial = example
                try:
                    self.assert_cnf_solver(clauses, n, partial)
                except AssertionError as error:
                    raise AssertionError(f"Failing hypothesis example: {example!r}. {error}") from error
                count += 1

            property_check()
            return count

        self.check("PROP-HYPOTHESIS-CNF", "Property-Based Testing", {"seed": SEED}, 120, probe)

    def differential(self):
        try:
            import sympy
            from sympy.logic.inference import satisfiable
        except ImportError:
            sympy = None
        try:
            from pysat.solvers import Minisat22
        except ImportError:
            Minisat22 = None
        rng = Random(SEED + 1)
        for i in range(72):
            n = rng.randint(1, 8)
            clauses = [tuple(rng.randint(1, n) * rng.choice((-1, 1))
                             for _ in range(rng.randint(1, 5)))
                       for _ in range(rng.randint(1, 19))]
            expected = any(cnf_value(clauses, m) for m in assignments(range(1, n + 1)))
            source = {"seed": SEED + 1, "clauses": clauses}
            def dp_probe():
                reference = davis_putnam(clauses)
                actual = self.pl.DPLLSolver(clauses).solve()[0]
                if reference != actual:
                    raise AssertionError(f"Davis–Putnam={reference}; project DPLL={actual}")
                return actual
            self.check(f"DIFF-DP-{i:03d}", "Differential Testing", source, expected, dp_probe)

            def pysat_probe():
                with Minisat22(bootstrap_with=clauses) as solver:
                    reference = solver.solve()
                actual = self.pl.DPLLSolver(clauses).solve()[0]
                if reference != actual:
                    raise AssertionError(f"MiniSat={reference}; project DPLL={actual}")
                return actual
            self.check(f"DIFF-MINISAT-{i:03d}", "Differential Testing", source, expected,
                       pysat_probe, None if Minisat22 else "Optional python-sat dependency unavailable.")

            def sympy_probe():
                symbols = {j: sympy.Symbol(f"x{j}") for j in range(1, n + 1)}
                expression = sympy.And(*(sympy.Or(*(symbols[j] if j > 0 else ~symbols[-j]
                                                     for j in clause)) for clause in clauses))
                reference = satisfiable(expression, algorithm="dpll2") is not False
                actual = self.pl.DPLLSolver(clauses).solve()[0]
                if reference != actual:
                    raise AssertionError(f"SymPy={reference}; project DPLL={actual}")
                return actual
            self.check(f"DIFF-SYMPY-{i:03d}", "Differential Testing", source, expected,
                       sympy_probe, None if sympy else "Optional SymPy dependency unavailable.")

    def record_performance(self, family, level, text, encoder_factory, oracle_tree=None):
        parsed, parse_ms = metrics(lambda: self.pl.PLParser(text).parse())
        if oracle_tree is None:
            oracle_tree = from_parser(parsed)
        original = sorted(variables(oracle_tree))
        enc, conversion_ms, peak = measured_conversion(lambda: encoder_factory(parsed))
        var_count, clauses = enc.next_id - 1, enc.get_clauses()
        roundtrip = parse_dimacs(dimacs(clauses, var_count))
        (sat, model), solver_ms = metrics(lambda: self.pl.DPLLSolver(roundtrip).solve())
        projected = {name: model.get(i, False) for name, i in enc.proposition_ids.items()} if sat else None
        if sat and not evaluate(oracle_tree, projected):
            raise AssertionError(f"Invalid model of {family}/{level}: {projected}")
        self.performance.append({
            "family": family,
            "level": level,
            "encoding": "tseitin",
            "formula_characters": len(text),
            "original_variables": len(original),
            "encoded_variables": var_count,
            "clauses": len(clauses),
            "maximum_clause_length": max(map(len, clauses), default=0),
            "parsing_ms": parse_ms,
            "conversion_ms": conversion_ms,
            "conversion_peak_python_bytes": peak,
            "sat_solver_ms_with_trace": solver_ms,
            "parse_conversion_solve_ms": round(parse_ms + conversion_ms + solver_ms, 5),
            "sat": sat,
        })
        return original, clauses, sat, parse_ms

    def stress(self):
        rng = Random(SEED + 2)
        descriptions = []
        neg = "A"
        for level in (1, 8, 19, 40):
            descriptions.append(("repeated_negation", level, "!" * level + neg))
        for level in (2, 6, 12, 24):
            atoms = "ABCDE" * level
            descriptions.append(("implication_chain", level, " -> ".join(atoms[:level])))
        for family, gate in [("conjunction_chain", " & "), ("disjunction_chain", " | ")]:
            for level in (4, 8, 16, 26):
                descriptions.append((family, level, gate.join("ABCDEFGHIJKLMNOPQRSTUVWXYZ"[:level])))
        for index in range(30):
            ast = random_tree(rng, "ABCDEFGH", 4)
            descriptions.append(("seeded_mixed", index, render(ast)))
        for family, level, text in descriptions:
            def probe():
                tree = from_parser(self.pl.PLParser(text).parse())
                original = variables(tree)
                sample = None if len(original) <= 6 else list(sample_assignments(original, rng, 16))
                self.check_formula(tree, text, sample=sample, check_direct=False)
                _, _, sat, _ = self.record_performance(family, level, text, self.encode)
                if family == "repeated_negation":
                    return sat
                return True
            self.check(f"PERF-{family}-{level}", "Performance Testing",
                       {"formula": text, "seed": SEED + 2}, True, probe)

        for level in (2, 4, 6, 8, 10, 12):
            atoms = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            pair_terms = [("and", atoms[j], atoms[j + 1]) for j in range(0, 2 * level, 2)]
            tree = pair_terms[0]
            for pair in pair_terms[1:]:
                tree = ("or", tree, pair)
            text = render(tree)
            def probe():
                original, _, encoded_sat, parse_ms = self.record_performance(
                    "or_of_and_pairs", level, text, self.encode, tree
                )
                ids = {name: i for i, name in enumerate(original, 1)}
                direct, conversion_ms, peak = measured_conversion(lambda: distributed_cnf(tree, ids))
                direct = parse_dimacs(dimacs(direct, len(ids)))
                (direct_sat, direct_model), sat_ms = metrics(lambda: self.pl.DPLLSolver(direct).solve())
                if direct_sat:
                    assert cnf_value(direct, {i: direct_model.get(i, False) for i in ids.values()})
                self.performance.append({
                    "family": "or_of_and_pairs",
                    "level": level,
                    "encoding": "direct_distribution",
                    "formula_characters": len(text),
                    "original_variables": len(original),
                    "encoded_variables": len(original),
                    "clauses": len(direct),
                    "maximum_clause_length": max(map(len, direct), default=0),
                    "parsing_ms": parse_ms,
                    "conversion_ms": conversion_ms,
                    "conversion_peak_python_bytes": peak,
                    "sat_solver_ms_with_trace": sat_ms,
                    "parse_conversion_solve_ms": round(parse_ms + conversion_ms + sat_ms, 5),
                    "sat": direct_sat,
                })
                sample = None if len(original) <= 8 else list(sample_assignments(original, rng, 12))
                self.check_formula(tree, sample=sample)
                return direct_sat == encoded_sat and len(direct) == 2 ** level
            self.check(f"PERF-DIST-{level:02d}", "Performance Testing", text, True, probe)

        # Pigeonhole CNF is independently UNSAT because distinct rows need distinct columns.
        for level in (2, 3, 4, 5, 6):
            rows = [list(range(j * (level - 1) + 1, (j + 1) * (level - 1) + 1))
                    for j in range(level)]
            clauses = [tuple(row) for row in rows] + [
                (-rows[left][column], -rows[right][column])
                for column in range(level - 1)
                for left in range(level)
                for right in range(left + 1, level)
            ]
            def pigeonhole():
                roundtrip, parse_ms = metrics(lambda: parse_dimacs(
                    dimacs(clauses, level * (level - 1))
                ))
                solver = self.pl.DPLLSolver(roundtrip)
                (sat, _), solver_ms = metrics(solver.solve)
                self.performance.append({
                    "family": "pigeonhole_unsat",
                    "level": level,
                    "encoding": "native_cnf",
                    "formula_characters": len(dimacs(clauses, level * (level - 1))),
                    "original_variables": level * (level - 1),
                    "encoded_variables": level * (level - 1),
                    "clauses": len(clauses),
                    "maximum_clause_length": max(map(len, clauses)),
                    "dimacs_serialization_and_parsing_ms": parse_ms,
                    "sat_solver_ms_with_trace": solver_ms,
                    "dpll_calls": solver.steps,
                    "sat": sat,
                })
                return sat
            self.check(f"PERF-PIGEONHOLE-{level:02d}", "Performance Testing", clauses, False, pigeonhole)

        for level in (4, 8, 12, 24, 40):
            tree = "A"
            for index in range(level):
                tree = ("iff", tree, "BCDE"[index % 4])
            formula = render(tree)
            if not self.native_connectives and level > 8:
                if level == 12:
                    encoder, time_ms, peak = measured_conversion(
                        lambda: self.encode(self.pl.PLParser(formula).parse())
                    )
                    self.performance.append({
                        "family": "biconditional_left_chain",
                        "level": level,
                        "encoding": "legacy_tseitin_conversion_only",
                        "formula_characters": len(formula),
                        "original_variables": len(variables(tree)),
                        "encoded_variables": encoder.next_id - 1,
                        "clauses": len(encoder.get_clauses()),
                        "maximum_clause_length": max(map(len, encoder.get_clauses())),
                        "parsing_and_conversion_ms": time_ms,
                        "parsing_and_conversion_peak_python_bytes": peak,
                    })
                self.check(f"REG-IFF-SCALING-{level:02d}", "Regression Testing", formula,
                           {"linear_gate_budget": True, "clauses": 4 * level + 1},
                           skip="Legacy encoding was bounded after the eight-gate measurement.")
                continue

            def probe():
                _, clauses, _, _ = self.record_performance("biconditional_left_chain", level, formula,
                                                            self.encode, tree)
                self.check_formula(tree, check_direct=False, check_rewrite=False)
                return {"linear_gate_budget": len(clauses) <= 4 * level + 1, "clauses": len(clauses)}
            self.check(f"REG-IFF-SCALING-{level:02d}", "Regression Testing", formula,
                       {"linear_gate_budget": True, "clauses": 4 * level + 1}, probe)


def sample_assignments(names, rng, count):
    names = sorted(names)
    yield dict.fromkeys(names, False)
    yield dict.fromkeys(names, True)
    for _ in range(count):
        yield {name: rng.choice((False, True)) for name in names}


def davis_putnam(clauses):
    """Independent SAT oracle using variable elimination by resolution, without branching."""
    clauses = {frozenset(c) for c in clauses if not any(-literal in c for literal in c)}
    for variable in sorted({abs(x) for c in clauses for x in c}):
        if frozenset() in clauses:
            return False
        positive = [c for c in clauses if variable in c]
        negative = [c for c in clauses if -variable in c]
        clauses.difference_update(positive + negative)
        for first, second in product(positive, negative):
            reduced = (first | second) - {variable, -variable}
            if not any(-literal in reduced for literal in reduced):
                clauses.add(reduced)
    return frozenset() not in clauses


def package_version(package):
    try:
        return version(package)
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT, help="source tree or isolated mutation copy")
    parser.add_argument("--results", type=Path, default=PROJECT / "testing" / "math_results.json")
    parser.add_argument("--quick", action="store_true", help="skip long stress, used by mutation tests")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from logic import pl_verifier

    suite = MathSuite(pl_verifier)
    suite.systematic_checks()
    suite.raw_sat()
    suite.entailment()
    suite.metamorphic()
    suite.randomized()
    suite.differential()
    suite.hypothesis()
    if not args.quick:
        suite.stress()
    counts = {}
    for row in suite.rows:
        counter = counts.setdefault(row["category"], {"pass": 0, "fail": 0, "skip": 0})
        counter[row["status"].lower()] += 1
    artifact = {
        "seed": SEED,
        "executed_at": datetime.now().astimezone().isoformat(),
        "environment": {
            "python": platform.python_version(),
            "os": platform.platform(),
            "machine": platform.machine(),
            "sympy": package_version("sympy"),
            "python-sat": package_version("python-sat"),
            "hypothesis": package_version("hypothesis"),
        },
        "source_directory_name": args.source.resolve().name,
        "native_connective_encoder": suite.native_connectives,
        "summary": counts,
        "performance": suite.performance,
        "counterexamples": suite.counterexamples,
        "cases": suite.rows,
    }
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    for category, counter in counts.items():
        print(f"{category:25} {counter['pass']:4} passed  {counter['fail']:4} failed  {counter['skip']:4} skipped")
    for row in suite.rows:
        if row["status"] == "FAIL":
            print(f"{row['id']}: {row['explanation']}")
    return int(any(row["status"] == "FAIL" for row in suite.rows))


if __name__ == "__main__":
    raise SystemExit(main())
