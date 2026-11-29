"""Run the offline AID 851 audit and assemble a structured case repository."""
import csv
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from unittest.mock import patch
from zoneinfo import ZoneInfo

TESTING = Path(__file__).resolve().parent
ROOT = TESTING.parent
RESULTS = TESTING / "results"
sys.path.insert(0, str(ROOT))


def legacy_cases():
    import test_pl_verifier
    import test_fol_verifier

    cases = []
    for name, module, verify in [
        ("PL", test_pl_verifier, test_pl_verifier.verify_pl),
        ("FOL", test_fol_verifier, test_fol_verifier.verify_fol),
    ]:
        counter = 0

        def run_case(title, premises, conclusion, expected):
            nonlocal counter
            counter += 1
            try:
                actual = verify(premises, conclusion)["status"]
            except Exception as error:
                actual = {"exception_type": type(error).__name__, "message": str(error)}
            passed = actual == expected
            cases.append({"id": f"LEGACY-{name}-{counter:02d}", "category": "Unit Testing",
                          "input": {"name": title, "premises": premises, "conclusion": conclusion},
                          "expected": expected, "actual": actual, "status": "PASS" if passed else "FAIL",
                          "failure_explanation": "" if passed else "Unexpected verifier outcome."})
            return passed

        with patch.object(module, "run_test", side_effect=run_case), redirect_stdout(StringIO()):
            module.main()
    return cases


def command(*args):
    result = subprocess.run([sys.executable, "-B", *args], cwd=ROOT,
                            env={**os.environ, "PYTHONHASHSEED": "137"})
    return result.returncode


def load_cases(path):
    data = json.loads(path.read_text())
    if isinstance(data, list):
        return data
    return data["cases"] if "cases" in data else data["rows"]


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    runs = [
        (("testing/math_suite.py",), TESTING / "math_results.json"),
        (("-m", "testing.fol_deep"), RESULTS / "fol.json"),
        (("-m", "testing.fol_heldout"), RESULTS / "fol_heldout.json"),
        (("testing/math_fol_relations.py",), RESULTS / "fol_binary.json"),
        (("testing/translation_audit.py",), RESULTS / "translation.json"),
        (("testing/integration_suite.py",), RESULTS / "integration.json"),
        (("testing/mutation_suite.py",), RESULTS / "mutation.json"),
    ]
    failure = False
    rows = legacy_cases()
    for args, file in runs:
        if file.exists():
            file.unlink()
        if command(*args):
            failure = True
        if not file.exists():
            raise RuntimeError(f"{args[0]} exited without writing its case results.")
        rows.extend(load_cases(file))

    statuses = {"PASSED": "PASS", "FAILED": "FAIL", "SKIPPED": "SKIP"}
    categories = {"Unit": "Unit Testing", "Regression": "Regression Testing",
                  "Differential": "Differential Testing", "Security": "Security Testing"}
    for item in rows:
        status = item["status"].upper()
        item["status"] = statuses.get(status, status)
        item["category"] = categories.get(item["category"], item["category"])
        item["failure_explanation"] = item.get("failure_explanation") or (
            item.get("failure") or item.get("explanation") or ""
        ) if item["status"] != "PASS" else ""
    ids = [item["id"] for item in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate test IDs: {[item for item, n in Counter(ids).items() if n > 1]}")

    counts = defaultdict(Counter)
    for item in rows:
        counts[item["category"]][item["status"]] += 1

    def totals(count):
        return {"executed": count["PASS"] + count["FAIL"], "passed": count["PASS"],
                "failed": count["FAIL"], "skipped": count["SKIP"]}

    summary = {
        "generated_at": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "subprocess_python_hash_seed": 137,
        "categories": {category: totals(counts[category]) for category in sorted(counts)},
        "total": totals(sum(counts.values(), Counter())),
    }
    repository = {"summary": summary, "cases": rows}
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (RESULTS / "cases.json").write_text(json.dumps(repository, indent=2, ensure_ascii=False) + "\n")
    fields = ("id", "category", "input", "expected", "actual", "status", "failure_explanation")
    with (RESULTS / "cases.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row[key], ensure_ascii=False) if key in ("input", "expected", "actual")
                             else row[key] for key in fields})

    print(json.dumps(summary, indent=2))
    return failure or bool(summary["total"]["failed"])


if __name__ == "__main__":
    sys.exit(main())
