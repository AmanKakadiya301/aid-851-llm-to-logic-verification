"""Review English-to-PL translations independently of the production verifier.

Run from the project root with python testing/translation_audit.py.
Use --live with configured Groq credentials to evaluate actual translations.
Use --payloads FILE to regrade previously captured responses without a network call.
"""

import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

from translation_oracle import (
    assignments, evaluate, evaluate_cnf, operators, parse, rename, symbols, verdict,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

BENCHMARK = HERE / "translation_benchmark.json"
SUPPORTED = "TRANSLATE_PL"
ABSTENTION_STATUSES = {"ambiguous", "clarify", "unsupported"}
OVERALL_CATEGORY = "Translation Testing"


def normalize_label(name):
    return " ".join(re.findall(r"\w+", name.casefold()))


def normalized_formula(text):
    return re.sub(r"\s+", "", text)


def conjunction_components(tree):
    if isinstance(tree, tuple) and tree[0] == "&":
        return [*conjunction_components(tree[1]), *conjunction_components(tree[2])]
    return [tree]


def assemble_references(case):
    premises = list(map(parse, case["premise_formulas"]))
    conclusion = parse(case["conclusion_formula"])
    return premises, conclusion


def align_symbols(case, proposed, reviewed=None):
    refs = dict(case["propositions"])
    optional = case.get("optional_irrelevant_propositions", [])
    free_symbols = iter(name for name in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if name not in refs)
    optional_names = {next(free_symbols): label for label in optional}
    canonical_by_label = {
        normalize_label(label): name for name, label in (refs | optional_names).items()
    }

    if reviewed is None:
        mapping = {name: canonical_by_label.get(normalize_label(label))
                   for name, label in proposed.items()}
    else:
        if set(reviewed) != set(proposed):
            raise ValueError("Reviewed alignment must account for every returned symbol")
        if any(ref not in refs and ref not in optional_names
               for ref in reviewed.values() if ref is not None):
            raise ValueError("Reviewed alignment targets an unknown reference label")
        mapping = reviewed

    unresolved = sorted(name for name, target in mapping.items() if target is None)
    duplicates = len(set(mapping.values()) - {None}) != len(mapping) - len(unresolved)
    miss = sorted(set(refs) - set(mapping.values()))
    assessment = "match"
    if duplicates or (reviewed is not None and (unresolved or miss)):
        assessment = "mismatch"
    elif unresolved:
        assessment = "needs_review"
    elif miss:
        assessment = "mismatch"
    return {
        "assessment": assessment, "mapping": mapping, "unmatched_symbols": unresolved,
        "duplicate_meanings": duplicates, "missing_reference_symbols": miss,
        "optional_symbols": sorted(optional_names),
    }


def grade_payload(case, payload, reviewed=None):
    """Measure structural validity and formal fidelity without equating them."""
    result = {
        "structural_validity": False, "exact_formula_match": None,
        "semantic_equivalence": None, "variable_mapping": None,
        "operator_inventory_match": None, "reference_verdict_match": None,
        "abstention": None, "clarification_action_correct": None,
        "decision": "fail",
    }
    if not isinstance(payload, dict):
        result["reason"] = "Provider response is not a translation object."
        return result

    status = payload.get("status")
    expected = case["expected_action"]
    abstained = status in ABSTENTION_STATUSES if isinstance(status, str) else False
    if abstained:
        result["abstention"] = True
        warnings = payload.get("warnings")
        result["structural_validity"] = (
            isinstance(warnings, list)
            and any(isinstance(warning, str) and warning.strip() for warning in warnings)
        )
        if expected == "CLARIFY":
            # The project's ambiguous status is an explicit pause for clarification.
            result["clarification_action_correct"] = status in {"ambiguous", "clarify"}
        elif expected == "UNSUPPORTED":
            # The original prompt permits ambiguous for unsupported semantics.
            result["clarification_action_correct"] = status in {"ambiguous", "unsupported"}
        if result["structural_validity"] and result["clarification_action_correct"]:
            result["decision"] = "pass"
        else:
            result["reason"] = "Abstention differs from the reference action or lacks warnings."
        return result

    result["abstention"] = False
    if status != "success" or payload.get("logic_type") != "PL":
        result["reason"] = "Expected a PL translation or an explicit abstention."
        return result

    proposed = payload.get("propositions")
    premise_strings = payload.get("premises")
    conclusion_string = payload.get("conclusion")
    if (
        not isinstance(proposed, dict)
        or any(not isinstance(symbol, str) or not re.fullmatch(r"[A-Z]", symbol)
               or not isinstance(label, str) or not label.strip()
               for symbol, label in proposed.items())
        or not isinstance(premise_strings, list)
        or not premise_strings
        or len(premise_strings) > 128
        or any(not isinstance(text, str) or len(text) > 2048
               for text in (*premise_strings, conclusion_string))
    ):
        result["reason"] = "Missing or invalid proposition declarations or premise list."
        return result

    try:
        premises = list(map(parse, premise_strings))
        conclusion = parse(conclusion_string)
    except (ValueError, RecursionError) as error:
        result["reason"] = str(error)
        return result

    used = set().union(*(symbols(tree) for tree in (*premises, conclusion)))
    if used - set(proposed):
        result["reason"] = f"Undeclared symbols: {sorted(used - set(proposed))}."
        return result

    result["structural_validity"] = True
    if expected != SUPPORTED:
        result["clarification_action_correct"] = False
        result["reason"] = "The input required abstention, but a definite translation was returned."
        return result

    reference_premises, reference_conclusion = assemble_references(case)
    actual_text = [*premise_strings, conclusion_string]
    reference_text = [*case["premise_formulas"], case["conclusion_formula"]]
    result["exact_formula_match"] = list(map(normalized_formula, actual_text)) == list(
        map(normalized_formula, reference_text)
    )
    result["operator_inventory_match"] = (
        operators(premises) == operators(reference_premises)
        and operators([conclusion]) == operators([reference_conclusion])
    )
    if len(used) <= 10:
        result["reference_verdict_match"] = (
            verdict(premises, conclusion) == case["expected_verdict"]
        )

    alignment = align_symbols(case, proposed, reviewed)
    result["variable_mapping"] = alignment
    if alignment["assessment"] != "match":
        result["decision"] = "review" if alignment["assessment"] == "needs_review" else "fail"
        result["reason"] = "Variable declarations do not have an established one-to-one meaning alignment."
        return result

    mapping = alignment["mapping"]
    premises = [rename(tree, mapping) for tree in premises]
    conclusion = rename(conclusion, mapping)
    reference_names = set(case["propositions"])
    optional_names = set(alignment["optional_symbols"])
    participating_optional = {mapping[name] for name in used} & optional_names
    expected_premises = [*reference_premises, *sorted(participating_optional)]
    truth_rows = list(assignments(reference_names | participating_optional))
    for row in truth_rows:
        kb_equal = (
            all(evaluate(tree, row) for tree in premises)
            == all(evaluate(tree, row) for tree in expected_premises)
        )
        query_equal = evaluate(conclusion, row) == evaluate(reference_conclusion, row)
        if not (kb_equal and query_equal):
            result.update(semantic_equivalence=False, differing_assignment=row,
                          differing_component="premises" if not kb_equal else "conclusion",
                          reason="The formulas disagree under the recorded truth assignment.")
            return result

    def premise_fingerprints(group):
        return {tuple(evaluate(part, row) for row in truth_rows)
                for tree in group for part in conjunction_components(tree)}

    # Distribution or redundancy can change independently reviewable statements
    # while leaving the joint premise set and query mathematically equivalent.
    result.update(
        decision="pass", semantic_equivalence=True,
        individual_premise_alignment=(
            premise_fingerprints(premises) == premise_fingerprints(expected_premises)
        ),
    )
    return result


def validate_reference(case):
    if case["expected_action"] != SUPPORTED:
        expected = (None, None, None)
        actual = (case["premise_formulas"], case["expected_cnf"], case["expected_verdict"])
        return actual == expected and bool(case["explanation"])
    premises, conclusion = assemble_references(case)
    names = set(case["propositions"])
    if set().union(*(symbols(tree) for tree in (*premises, conclusion))) != names:
        return False
    pairs = list(zip(premises, case["expected_cnf"]["premises"], strict=True))
    pairs.append((conclusion, case["expected_cnf"]["conclusion"]))
    return (
        verdict(premises, conclusion) == case["expected_verdict"]
        and all(evaluate(tree, row) == evaluate_cnf(clauses, row)
                for tree, clauses in pairs
                for row in assignments(names))
    )


def payload_from_reference(case):
    return {
        "logic_type": "PL", "status": "success", "verification_ready": False,
        "propositions": case["propositions"].copy(), "predicates": {}, "constants": {},
        "variables": [], "premises": case["premise_formulas"].copy(),
        "conclusion": case["conclusion_formula"], "warnings": [], "explanation": "",
    }


def row(test_id, category, input_data, expected, actual, status, explanation=None):
    return {
        "id": test_id, "category": category, "input": input_data, "expected": expected,
        "actual": actual, "status": status, "failure_explanation": explanation,
    }


def get_case(cases, case_id):
    return next(case for case in cases if case["id"] == f"NL-{case_id:03d}")


def audit_mutants(cases, production_validator):
    """Verify the evaluator catches wrong JSON that production syntax accepts."""
    trials = [
        (13, "Reverse conditional", {"premises": ["B -> A", "A"]}, False),
        (5, "Drop negation", {"premises": ["A"]}, False),
        (36, "Replace conjunction with disjunction", {"premises": ["(A | B) -> C", "A"]}, False),
        (46, "Change the person linked to the predicate", {"premises": ["B", "B -> C"]}, False),
        (54, "Invent a rain implication", {"premises": ["A", "A -> B"]}, False),
        (38, "Insert an unsupported extra constraint", {"premises": ["(A | B) -> C", "B", "A"]}, False),
        (14, "Drop a premise while keeping the same verdict", {"premises": ["A -> B"]}, False),
        (50, "Change an irrelevant fact while preserving the verdict",
         {"propositions": {"A": "The fan runs", "B": "The motor is energized",
                           "C": "The case is green"}, "premises": ["A -> B", "A", "!C"]}, False),
        (1, "Hallucinate another fact with an unreviewed label",
         {"propositions": {"A": "The library is open", "B": "The county declared a holiday"},
          "premises": ["A", "B"]}, None),
        (1, "Assign one meaning to two symbols",
         {"propositions": {"A": "The library is open", "B": "The library is open"},
          "premises": ["A", "B"]}, False),
        (48, "Swap query relation direction", {"conclusion": "A"}, False),
        (13, "Equivalent material implication", {"premises": ["!A | B", "A"]}, True),
        (13, "Equivalent renaming", {"propositions": {"X": "The switch is on", "Y": "The lamp is on"},
                                     "premises": ["X -> Y", "X"], "conclusion": "Y"}, True),
        (13, "Equivalent grouping and redundant premise", {"premises": ["A & (A -> B)", "A"]}, True),
        (50, "Correct retention of optional irrelevant fact",
         {"propositions": {"A": "The fan runs", "B": "The motor is energized",
                           "C": "The case is green"}, "premises": ["A -> B", "A", "C"]}, True),
    ]
    records = []
    for index, (case_id, name, overrides, should_agree) in enumerate(trials, 1):
        case = get_case(cases, case_id)
        payload = payload_from_reference(case) | overrides
        graded = grade_payload(case, payload)
        desired_decision = {True: "pass", False: "fail", None: "review"}[should_agree]
        try:
            production_validator(payload)
            production_acceptance = True
        except (TypeError, ValueError, NotImplementedError):
            production_acceptance = False
        passed = graded["decision"] == desired_decision and production_acceptance
        records.append(row(
            f"NLM-{index:03d}", OVERALL_CATEGORY,
            {"name": name, "reference": case["id"], "response": payload},
            {"grading_decision": desired_decision, "production_structurally_accepts": True},
            {"production_structurally_accepts": production_acceptance, **graded},
            "passed" if passed else "failed",
            None if passed else "Production syntax acceptance or fidelity grade differed from the expected result.",
        ))
    return records


def repeatability_tests(cases):
    records = []
    group = [case for case in cases if case.get("paraphrase_group") == "switch-sufficient"]
    alternatives = [
        payload_from_reference(group[0]),
        payload_from_reference(group[1]) | {"premises": ["!A | B", "A"]},
        payload_from_reference(group[2]) | {"premises": ["B -> A", "A"]},
    ]
    base, second, reversed_direction = [
        grade_payload(group_case, payload)
        for group_case, payload in zip(group, alternatives, strict=True)
    ]
    for index, (name, responses, expected) in enumerate([
        ("Equivalent paraphrases with distinct syntax", [base, second], [True, True]),
        ("Apparently equivalent paraphrase with reversed conditional",
         [base, reversed_direction], [True, False]),
    ], 1):
        observed = [grade["semantic_equivalence"] for grade in responses]
        records.append(row(f"NLR-{index:03d}", OVERALL_CATEGORY, name, expected, observed,
                           "passed" if observed == expected else "failed"))
    return records


def guidance_tests(cases):
    clear_case = get_case(cases, 13)
    ambiguity = get_case(cases, 67)
    unsupported = get_case(cases, 71)
    clear = payload_from_reference(clear_case)
    actual_alternate_labels = clear | {
        "propositions": {"A": "An active switch", "B": "An illuminated lamp"}
    }
    trials = [
        (clear_case, actual_alternate_labels, None, "review"),
        (clear_case, actual_alternate_labels, {"A": "A", "B": "B"}, "pass"),
        (clear_case, actual_alternate_labels, {"A": "B", "B": "A"}, "fail"),
        (clear_case, clear | {"premises": ["A @ B"]}, None, "fail"),
        (clear_case, clear | {"conclusion": None}, None, "fail"),
        (ambiguity, {"status": "ambiguous", "warnings": ["Clarify whether both engines may be on."]},
         None, "pass"),
        (ambiguity, {"status": "unsupported", "warnings": ["Reject all problems like this."]},
         None, "fail"),
        (ambiguity, clear, None, "fail"),
        (unsupported, {"status": "unsupported", "warnings": ["Temporal logic is required."]},
         None, "pass"),
        (unsupported, {"status": "unsupported", "warnings": []}, None, "fail"),
    ]
    for index, (case, response, mapping, expected) in enumerate(trials, 1):
        result = grade_payload(case, response, mapping)
        passed = result["decision"] == expected
        yield row(
            f"NLG-{index:03d}", OVERALL_CATEGORY,
            {"reference": case["id"], "response": response, "reviewed_mapping": mapping},
            expected, result, "passed" if passed else "failed",
            None if passed else "Translation grade differed from the expected result.",
        )


def live_summary(rows):
    numbers = {}
    for key in ("structural_validity", "exact_formula_match", "semantic_equivalence",
                "operator_inventory_match", "reference_verdict_match",
                "clarification_action_correct", "individual_premise_alignment"):
        values = [r["actual"]["grade"].get(key) for r in rows
                  if r["actual"]["grade"].get(key) is not None]
        numbers[key] = {"matched": sum(values), "measured": len(values)}
    mappings = [r["actual"]["grade"]["variable_mapping"]["assessment"]
                for r in rows
                if r["actual"]["grade"]["variable_mapping"] is not None]
    numbers["variable_mapping"] = {state: mappings.count(state)
                                   for state in ("match", "mismatch", "needs_review")}
    for action in ("CLARIFY", "UNSUPPORTED"):
        candidates = [r for r in rows if r["expected"]["action"] == action
                      and r["status"] != "skipped"]
        numbers[action.lower()] = {
            "matched": sum(r["actual"]["grade"]["clarification_action_correct"] is True
                           for r in candidates), "measured": len(candidates),
        }
    attempted = [r for r in rows if r["actual"]["exception_type"] is None]
    explicit_abstentions = [r for r in attempted if r["actual"]["grade"]["abstention"] is True]
    numbers["invalid_translation"] = {
        "count": sum(not r["actual"]["grade"]["structural_validity"]
                     for r in attempted if r not in explicit_abstentions),
        "measured": len(attempted) - len(explicit_abstentions),
    }
    numbers["request_or_retry_failure"] = sum(
        r["actual"]["exception_type"] is not None for r in rows
    )
    return numbers


def live_repeatability(cases, rows):
    by_id = {r["id"].removeprefix("LIVE-"): r for r in rows}
    for group in sorted({case["paraphrase_group"] for case in cases if "paraphrase_group" in case}):
        members = [case["id"] for case in cases if case.get("paraphrase_group") == group]
        eligible = [by_id[member]["actual"]["grade"]["semantic_equivalence"]
                    for member in members if member in by_id and by_id[member]["status"] != "skipped"]
        actual = "all equivalent to shared reference" if all(x is True for x in eligible) else (
            "at least one semantic disagreement" if any(x is False for x in eligible)
            else "manual review pending")
        measured = len(eligible) == len(members) and None not in eligible
        yield row(f"LIVE-PARAPHRASE-{group}", OVERALL_CATEGORY, members,
                  "all equivalent to shared reference", actual if measured else None,
                  ("passed" if all(eligible) else "failed") if measured else "skipped",
                  "All group members must have graded live translations." if not measured else None)


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group()
    source.add_argument("--live", action="store_true", help="Calls Groq once per selected case, plus configured retries")
    source.add_argument("--payloads", type=Path, help="JSON object mapping benchmark IDs to saved translation objects")
    cli.add_argument("--alignments", type=Path,
                     help="JSON object mapping case IDs to reviewed returned-symbol to reference-symbol maps")
    cli.add_argument("--id", action="append", help="One or more benchmark IDs to submit to Groq or regrade")
    cli.add_argument("--repeats", type=int, default=1,
                     help="Number of runs of each selected case when --live is enabled")
    cli.add_argument("--output", type=Path, help="Write results to this path.")
    args = cli.parse_args()

    if args.output is None:
        filename = "translation_live.json" if args.live else (
            "translation_reviewed.json" if args.payloads else "translation.json"
        )
        args.output = HERE / "results" / filename

    dataset = json.loads(BENCHMARK.read_text())
    bodies = json.loads(args.payloads.read_text()) if args.payloads else {}
    alignments = json.loads(args.alignments.read_text()) if args.alignments else {}
    cases = dataset["cases"]
    if args.id and (set(args.id) - {case["id"] for case in cases}):
        cli.error("Unknown benchmark ID")
    ids = set(args.id or (case["id"] for case in cases))
    if args.repeats < 1 or (args.repeats != 1 and not args.live):
        cli.error("--repeats must be positive and requires --live")
    # Import is offline-safe and validates genuine production translation objects.
    from llm import translator
    from logic.pl_verifier import verify_pl

    transport_problem = None
    if args.live:
        try:
            from dotenv import load_dotenv
            import groq  # noqa: F401 -- preflight the dependency without a request
        except ImportError:
            transport_problem = "Install requirements.txt to perform Groq requests."
        else:
            load_dotenv(ROOT / ".env")
            if not os.getenv("GROQ_API_KEY"):
                transport_problem = "GROQ_API_KEY is not configured."

    rows = []
    for case in cases:
        annotation_passed = validate_reference(case)
        reference_solver_verdict = None
        if case["expected_action"] == SUPPORTED:
            reference_solver_verdict = verify_pl(
                case["premise_formulas"], case["conclusion_formula"]
            )["status"]
        accepted = annotation_passed and reference_solver_verdict == case["expected_verdict"]
        rows.append(row(f"REF-{case['id']}", OVERALL_CATEGORY,
                        case["input"],
                        {"action": case["expected_action"], "verdict": case["expected_verdict"]},
                        {"annotation_passed": annotation_passed,
                         "solver_verdict": reference_solver_verdict},
                        "passed" if accepted else "failed",
                        None if accepted else "Annotation CNF, variables or verdict disagree with the oracle or solver."))

    rows.extend(audit_mutants(cases, translator.validate_translation))
    rows.extend(repeatability_tests(cases))
    rows.extend(guidance_tests(cases))
    live_rows = []
    repeat_rows = []

    def get_provider_response(case):
        started = time.perf_counter()
        timings = []
        transport = translator.call_groq
        failure = None

        def timed_request(*args, **kwargs):
            request_started = time.perf_counter()
            try:
                return transport(*args, **kwargs)
            finally:
                timings.append(time.perf_counter() - request_started)

        try:
            with redirect_stdout(io.StringIO()), patch.object(
                translator, "call_groq", side_effect=timed_request
            ):
                response = translator.translate_to_logic(case["input"], logic_type="PL")
        except Exception as error:
            response = None
            failure = type(error).__name__
        return response, failure, time.perf_counter() - started, timings

    for case in cases:
        case_id = case["id"]
        test_id = f"LIVE-{case_id}"
        expected = {"action": case["expected_action"], "verdict": case["expected_verdict"]}
        if case_id not in ids or transport_problem or (not args.live and case_id not in bodies):
            why = "Not selected" if case_id not in ids else (
                transport_problem or "No live Groq call or recorded provider response.")
            live_rows.append(row(test_id, OVERALL_CATEGORY, case["input"], expected, None, "skipped", why))
            continue
        for index in range(args.repeats):
            if args.live:
                response, failure, elapsed, timings = get_provider_response(case)
            else:
                response, failure, elapsed, timings = bodies[case_id], None, None, []
            review_id = case_id if index == 0 else f"{case_id}-R{index + 1:02d}"
            grade = grade_payload(case, response, alignments.get(review_id))
            state = {"pass": "passed", "fail": "failed", "review": "skipped"}[grade["decision"]]
            target = live_rows if index == 0 else repeat_rows
            target.append(row(f"LIVE-{review_id}", OVERALL_CATEGORY, case["input"], expected, {
                "response": response, "grade": grade, "translation_elapsed_seconds": elapsed,
                "provider_request_seconds": timings, "exception_type": failure,
            }, state, grade.get("reason")))

    tool_metrics = live_summary([r for r in live_rows if r["actual"] is not None])
    rows.extend(live_rows)
    rows.extend(live_repeatability(cases, live_rows))
    rows.extend(repeat_rows)
    meta = {
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "groq" if args.live else "saved payloads" if args.payloads else "offline annotation and grader",
        "benchmark_sha256": hashlib.sha256(BENCHMARK.read_bytes()).hexdigest(),
        "input_mode": dataset["logic_mode"],
        "requested_model": os.getenv("GROQ_MODEL", translator.MODEL) if args.live else None,
        "temperature": 0 if args.live else None,
        "max_retries": translator.MAX_RETRIES if args.live else None,
        "max_output_tokens": translator.MAX_OUTPUT_TOKENS if args.live else None,
        "compact_output_tokens": translator.COMPACT_OUTPUT_TOKENS if args.live else None,
        "timeout_seconds": translator.GROQ_TIMEOUT_SECONDS if args.live else None,
        "repeat_count_per_selected_case": args.repeats,
        "live_setup_issue": transport_problem,
        "prompt_sha256": {
            "full": hashlib.sha256(translator.SYSTEM_PROMPT.encode()).hexdigest(),
            "compact": hashlib.sha256(translator.COMPACT_SYSTEM_PROMPT.encode()).hexdigest(),
        },
        "credentials_configured": bool(os.getenv("GROQ_API_KEY")) if args.live else None,
        "live_metrics": tool_metrics,
        "counts": {state: sum(r["status"] == state for r in rows)
                   for state in ("passed", "failed", "skipped")},
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({
        "counts": meta["counts"],
        "live_setup_issue": transport_problem,
        "live_metrics": tool_metrics,
    }, indent=2))
    if transport_problem:
        return 2
    return int(meta["counts"]["failed"] > 0)


if __name__ == "__main__":
    raise SystemExit(run())
