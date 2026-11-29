"""Small independent oracle run in a separate process for each source mutation."""
from itertools import product

from pl_verifier import DPLLSolver, PLParser, TseitinEncoder, check_satisfiability, verify_pl

GATES = [
    ("!A", lambda a, b: not a),
    ("A & B", lambda a, b: a and b),
    ("A | B", lambda a, b: a or b),
    ("A -> B", lambda a, b: not a or b),
    ("A <-> B", lambda a, b: a == b),
]


def evaluate_cnf(clauses, assignment):
    return all(any(assignment[abs(literal)] == (literal > 0) for literal in clause) for clause in clauses)


def check_gate_projection():
    for formula, truth in GATES + [("!(A <-> B)", lambda a, b: a != b)]:
        encoder = TseitinEncoder()
        encoder.add_formula(PLParser(formula).parse())
        for a, b in product((False, True), repeat=2):
            fixed = {index: {"A": a, "B": b}[name] for name, index in encoder.proposition_ids.items()}
            auxiliaries = sorted(set(range(1, encoder.next_id)) - fixed.keys())
            accepts = any(
                evaluate_cnf(encoder.get_clauses(), {**fixed, **dict(zip(auxiliaries, values))})
                for values in product((False, True), repeat=len(auxiliaries))
            )
            assert accepts == truth(a, b), ("gate projection", formula, a, b)


def check_solver_and_entailment():
    assert DPLLSolver([(1,), (-1,)]).solve() == (False, None), "opposite units"
    assert check_satisfiability(["A & !A"])["satisfiable"] is False, "contradiction"
    assert verify_pl(["A -> B", "A"], "B")["status"] == "ENTAILED", "modus ponens"
    query = verify_pl(["A -> B", "B"], "A")
    assert query["status"] == "UNKNOWN", "affirming the consequent"
    model = query["model"]
    assert (not model["A"] or model["B"]) and model["B"] and not model["A"], "counterexample"


if __name__ == "__main__":
    check_gate_projection()
    check_solver_and_entailment()
