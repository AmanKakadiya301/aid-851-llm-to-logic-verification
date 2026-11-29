"""Evaluate targeted source mutations in disposable copies of the PL module."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
ORACLE = Path(__file__).with_name("mutation_oracle.py")

MUTATIONS = [
    ("MUT-01", "Treat implication as disjunction",
     'elif kind == "or":', 'elif kind in ("or", "implies"):'),
    ("MUT-02", "Reverse implication direction",
     "(result, left),\n                (result, -right),\n                (-result, -left, right)",
     "(result, right),\n                (result, -left),\n                (-result, -right, left)"),
    ("MUT-03", "Drop negation", "return -self.encode(node[1])", "return self.encode(node[1])"),
    ("MUT-04", "Treat conjunction as disjunction",
     "(-result, left),\n                (-result, right),\n                (result, -left, -right)",
     "(result, -left),\n                (result, -right),\n                (-result, left, right)"),
    ("MUT-05", "Skip assertion of the encoded root",
     "self.clauses.append((root,))", "pass  # root assertion removed"),
    ("MUT-06", "Treat contradictory DPLL branches as satisfiable",
     'explanation="All DPLL branches resulted in conflicts"\n            )\n            return False, None',
     'explanation="All DPLL branches resulted in conflicts"\n            )\n            return True, {}'),
    ("MUT-07", "Misclassify a refuted negated conclusion",
     '"status": "ENTAILED",', '"status": "UNKNOWN",'),
    ("MUT-08", "Negate every reported counterexample bit",
     "proposition_model[name] = model.get(", "proposition_model[name] = not model.get("),
    ("MUT-09", "Drop one direction of the biconditional encoding",
     "                (result, left, right),\n", ""),
]


def run_oracle(source):
    with TemporaryDirectory(prefix="aid851-mutant-") as temporary:
        directory = Path(temporary)
        (directory / "pl_verifier.py").write_text(source)
        script = directory / ORACLE.name
        script.write_bytes(ORACLE.read_bytes())
        return subprocess.run([sys.executable, "-B", str(script)], capture_output=True,
                              text=True, timeout=10, env=os.environ.copy())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "testing/results/mutation.json")
    args = parser.parse_args()
    source = (ROOT / "logic/pl_verifier.py").read_text()
    control = run_oracle(source)
    assert control.returncode == 0, control.stderr
    cases = []
    for identifier, name, before, after in MUTATIONS:
        if source.count(before) != 1:
            raise ValueError(f"{identifier} no longer identifies one source location.")
        outcome = run_oracle(source.replace(before, after, 1))
        # Only assertion failures count as kills. Load errors are a separate failure.
        if outcome.returncode == 0:
            actual = "SURVIVED"
        elif "AssertionError:" in outcome.stderr:
            actual = "KILLED"
        else:
            actual = "INVALID_MUTANT"
        cases.append({"id": identifier, "category": "Mutation Testing", "input": name,
                      "expected": "KILLED", "actual": actual,
                      "status": "PASS" if actual == "KILLED" else "FAIL",
                      "failure_explanation": "" if actual == "KILLED" else "Mutation was not rejected by a mathematical assertion.",
                      "assertion": outcome.stderr.rstrip().splitlines()[-1] if outcome.stderr else None})
    killed = sum(case["actual"] == "KILLED" for case in cases)
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps({"control": "PASS", "killed": killed, "total": len(cases), "cases": cases},
                                       indent=2) + "\n")
    print(f"Mutation score: {killed}/{len(cases)}")
    for case in cases:
        if case["status"] != "PASS":
            print(case)
    return killed != len(cases)


if __name__ == "__main__":
    sys.exit(main())
