
import json
import csv
import time
from datetime import datetime

from logic.verification_pipeline import process_query


# ============================================================
# BENCHMARK DATASET
# ============================================================

TEST_CASES = [
    # ---------------- PROPOSITIONAL LOGIC ----------------

    {
        "id": "PL01",
        "category": "PL - Basic inference",
        "input": """
        If it rains, the ground becomes wet.
        It is raining.
        Will the ground become wet?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "PL02",
        "category": "PL - Disjunctive reasoning",
        "input": """
        Either the primary server or the backup server is active.
        The primary server is not active.
        Is the backup server active?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "PL03",
        "category": "PL - Modus tollens",
        "input": """
        If the alarm is triggered, the security lights turn on.
        The security lights are not on.
        Was the alarm triggered?
        """,
        "expected": "CONTRADICTED"
    },
    {
        "id": "PL04",
        "category": "PL - Insufficient information",
        "input": """
        If a student studies, they pass the examination.
        The student passed the examination.
        Did the student study?
        """,
        "expected": "UNKNOWN"
    },
    {
        "id": "PL05",
        "category": "PL - Multi-step inference",
        "input": """
        If the security alarm is triggered, the guard wakes up.
        If the guard wakes up, the security lights turn on.
        The security alarm is triggered.
        Will the security lights turn on?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "PL06",
        "category": "PL - Contradiction",
        "input": """
        The server is running.
        The server is not running.
        Is the server running?
        """,
        "expected": "INCONSISTENT_PREMISES"
    },

    # ---------------- FIRST-ORDER LOGIC ----------------

    {
        "id": "FOL01",
        "category": "FOL - Universal inference",
        "input": """
        Every human is mortal.
        Socrates is a human.
        Is Socrates mortal?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "FOL02",
        "category": "FOL - Universal instantiation",
        "input": """
        Every bird has wings.
        Tweety is a bird.
        Does Tweety have wings?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "FOL03",
        "category": "FOL - Existential reasoning",
        "input": """
        Some student likes mathematics.
        Does there exist a student who likes mathematics?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "FOL04",
        "category": "FOL - Insufficient information",
        "input": """
        Every engineer knows programming.
        Ravi is a student.
        Does Ravi know programming?
        """,
        "expected": "UNKNOWN"
    },
    {
        "id": "FOL05",
        "category": "FOL - Relational reasoning",
        "input": """
        Every parent loves their child.
        Arun is the parent of Ravi.
        Does Arun love Ravi?
        """,
        "expected": "ENTAILED"
    },
    {
        "id": "FOL06",
        "category": "FOL - Contradictory knowledge",
        "input": """
        Socrates is mortal.
        Socrates is not mortal.
        Is Socrates mortal?
        """,
        "expected": "INCONSISTENT_PREMISES"
    }
]


# ============================================================
# RESULT EXTRACTION
# ============================================================

def extract_result_status(result):
    """
    Extract the formal verification status from the pipeline output.
    """

    if not isinstance(result, dict):
        return "PIPELINE_ERROR"

    if result.get("status") != "success":
        return "TRANSLATION_ERROR"

    verification = result.get("verification", {})

    if not isinstance(verification, dict):
        return "VERIFICATION_ERROR"

    return verification.get("status", "VERIFICATION_ERROR")


# ============================================================
# BENCHMARK EXECUTION
# ============================================================

def run_benchmark():
    results = []

    print("\n" + "=" * 85)
    print("LLM-TO-LOGIC TRANSLATION AND FORMAL VERIFICATION")
    print("PHASE 5 - BENCHMARK EVALUATION")
    print("=" * 85)

    for index, test in enumerate(TEST_CASES, start=1):

        print("\n" + "-" * 85)
        print(f"TEST {index}/{len(TEST_CASES)}: {test['id']}")
        print(f"Category : {test['category']}")
        print(f"Expected : {test['expected']}")

        start_time = time.perf_counter()

        try:
            result = process_query(
                conversation=test["input"],
                logic_type="AUTO"
            )

            execution_time = time.perf_counter() - start_time
            actual = extract_result_status(result)

            translation = result.get("translation", {}) if isinstance(result, dict) else {}
            verification = result.get("verification", {}) if isinstance(result, dict) else {}

            translation_success = (
                isinstance(result, dict)
                and result.get("status") == "success"
            )

            passed = actual == test["expected"]

            error_message = None

        except Exception as exc:
            execution_time = time.perf_counter() - start_time
            actual = "PIPELINE_ERROR"
            passed = False
            translation_success = False
            error_message = str(exc)
            translation = {}
            verification = {}

        record = {
            "id": test["id"],
            "category": test["category"],
            "expected": test["expected"],
            "actual": actual,
            "passed": passed,
            "translation_success": translation_success,
            "execution_time_seconds": round(execution_time, 4),
            "error": error_message
        }

        results.append(record)

        print(f"Actual   : {actual}")
        print(f"Time     : {execution_time:.4f} seconds")
        print(f"Result   : {'PASS' if passed else 'FAIL'}")

        if error_message:
            print(f"Error    : {error_message}")

        if isinstance(translation, dict):
            print(f"Logic type: {result.get('logic_type', 'N/A')}")

        if isinstance(verification, dict):
            explanation = verification.get("explanation")

            if explanation:
                print(f"Explanation: {explanation}")

    return results


# ============================================================
# EVALUATION METRICS
# ============================================================

def calculate_metrics(results):

    total = len(results)

    if total == 0:
        return {}

    passed = sum(item["passed"] for item in results)

    translation_successes = sum(
        item["translation_success"] for item in results
    )

    total_time = sum(
        item["execution_time_seconds"] for item in results
    )

    metrics = {
        "total_tests": total,
        "passed": passed,
        "failed": total - passed,
        "accuracy_percent": round(100 * passed / total, 2),
        "translation_successes": translation_successes,
        "translation_success_rate_percent": round(
            100 * translation_successes / total, 2
        ),
        "average_execution_time_seconds": round(total_time / total, 4)
    }

    return metrics


def category_metrics(results):

    categories = {}

    for item in results:
        category = item["category"]

        if category not in categories:
            categories[category] = {
                "total": 0,
                "passed": 0
            }

        categories[category]["total"] += 1

        if item["passed"]:
            categories[category]["passed"] += 1

    for category, values in categories.items():
        values["accuracy_percent"] = round(
            100 * values["passed"] / values["total"], 2
        )

    return categories


# ============================================================
# REPORT GENERATION
# ============================================================

def save_reports(results):

    metrics = calculate_metrics(results)
    categories = category_metrics(results)

    report = {
        "generated_at": datetime.now().isoformat(),
        "metrics": metrics,
        "category_metrics": categories,
        "test_results": results
    }

    with open("evaluation_report.json", "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    with open("evaluation_results.csv", "w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "id",
                "category",
                "expected",
                "actual",
                "passed",
                "translation_success",
                "execution_time_seconds",
                "error"
            ]
        )

        writer.writeheader()
        writer.writerows(results)

    print("\nReports generated:")
    print("  evaluation_report.json")
    print("  evaluation_results.csv")


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    results = run_benchmark()

    metrics = calculate_metrics(results)
    categories = category_metrics(results)

    print("\n" + "=" * 85)
    print("OVERALL EVALUATION SUMMARY")
    print("=" * 85)

    for key, value in metrics.items():
        print(f"{key}: {value}")

    print("\nCATEGORY-WISE ACCURACY")

    for category, values in categories.items():
        print(
            f"{category}: "
            f"{values['passed']}/{values['total']} "
            f"({values['accuracy_percent']}%)"
        )

    save_reports(results)

    print("\nEvaluation completed.")
