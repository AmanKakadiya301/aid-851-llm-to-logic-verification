"""Demonstrate the real verification pipeline with reviewed fixtures or live Groq."""

import argparse
from contextlib import nullcontext, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from llm import translator
from logic.verification_pipeline import process_query


CASES = {
    "entailment": {
        "input": "If the alarm sounds, the light turns on. The alarm sounds. Is the light on?",
        "logic_type": "PL",
        "propositions": {"A": "The alarm sounds", "L": "The light is on"},
        "premises": ["A -> L", "A"],
        "conclusion": "L",
        "expected_status": "ENTAILED",
    },
    "counterexample": {
        "input": "If the alarm sounds, the light turns on. The light is on. Did the alarm sound?",
        "logic_type": "PL",
        "propositions": {"A": "The alarm sounds", "L": "The light is on"},
        "premises": ["A -> L", "L"],
        "conclusion": "A",
        "expected_status": "UNKNOWN",
        "expected_model": {"A": False, "L": True},
    },
    "resolution": {
        "input": "Every human is mortal. Socrates is human. Is Socrates mortal?",
        "logic_type": "FOL",
        "predicates": {"Human": {"arity": 1}, "Mortal": {"arity": 1}},
        "constants": {"Socrates": "Socrates"},
        "variables": ["x"],
        "premises": ["forall x (Human(x) -> Mortal(x))", "Human(Socrates)"],
        "conclusion": "Mortal(Socrates)",
        "expected_status": "ENTAILED",
    },
}


def provider_fixture(case):
    payload = {
        "logic_type": case["logic_type"],
        "status": "success",
        "verification_ready": False,
        "propositions": case.get("propositions", {}),
        "predicates": case.get("predicates", {}),
        "constants": case.get("constants", {}),
        "variables": case.get("variables", []),
        "premises": case["premises"],
        "conclusion": case["conclusion"],
        "explanation": "Reviewed demonstration translation.",
        "warnings": [],
    }
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])


def review_counterexample(assignment):
    if not isinstance(assignment, dict) or set(assignment) != {"A", "L"}:
        return False
    return assignment["A"] is False and assignment["L"] is True


def run_case(name, live):
    case = CASES[name]
    transport = nullcontext() if live else patch.object(
        translator, "call_groq", return_value=provider_fixture(case)
    )
    with transport, redirect_stdout(StringIO()):
        result = process_query(case["input"], logic_type=case["logic_type"])

    verification = result.get("verification", {})
    matches = result["status"] == "success" and verification.get("status") == case["expected_status"]

    model_check = None
    if name == "counterexample" and not live:
        model_check = review_counterexample(verification.get("model"))
        matches = matches and model_check

    return {
        "case": name,
        "input": case["input"],
        "expected_verdict": case["expected_status"],
        "verdict_matches": matches,
        "reference_counterexample_verified": model_check,
        "result": result,
    }


def display(row):
    print(f"\n{row['case'].upper()}")
    print(row["input"])
    result = row["result"]
    if result["status"] != "success":
        print(f"{result['status']} ({result.get('stage', 'unknown')})")
        print(result.get("reason", "No reason provided."))
        return

    translation = result["translation"]
    for field in ("propositions", "predicates", "constants"):
        for symbol, meaning in translation[field].items():
            print(f"  {symbol} = {meaning}")
    for premise in translation["premises"]:
        print(f"  Premise: {premise}")
    print(f"  Conclusion: {translation['conclusion']}")

    verification = result["verification"]
    print(f"  Verdict: {verification['status']}")
    print(f"  Expected verdict: {row['expected_verdict']}")
    if verification.get("model") is not None:
        print("  Counterexample:", verification["model"])
    if row["reference_counterexample_verified"]:
        print("  Checked directly: both original premises are true and the query is false.")
    print(f"  {verification['reason']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=sorted(CASES), help="Run just one demonstration case.")
    parser.add_argument("--live", action="store_true", help="Use Groq instead of the reviewed fixture.")
    parser.add_argument("--evidence", type=Path, help="Save results and traces to a JSON file.")
    args = parser.parse_args()

    mode = "live_groq" if args.live else "reviewed_fixture"
    if args.live:
        print("Mode: Live Groq. Verdict agreement alone does not establish translation fidelity.")
    else:
        print("Mode: Offline demonstration. Reviewed fixtures replace Groq replies.")
        print("The production parser, validation, dispatch, and proof engines still run.")

    names = (args.case,) if args.case else CASES
    rows = [run_case(name, args.live) for name in names]
    for row in rows:
        display(row)
    print(f"\nDemonstration checks: {sum(row['verdict_matches'] for row in rows)}/{len(rows)}.")

    if args.evidence:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps({
            "created_at": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "semantic_fidelity_scored": False,
            "cases": rows,
        }, indent=2) + "\n", encoding="utf-8")
    return int(not all(row["verdict_matches"] for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
