
from logic.pl_verifier import verify_pl


def run_test(name, premises, conclusion, expected):

    print("\n" + "=" * 75)
    print(name)
    print("=" * 75)

    print("\nPremises:")

    for premise in premises:
        print(" ", premise)

    print("\nConclusion:")
    print(" ", conclusion)

    result = verify_pl(
        premises,
        conclusion
    )

    print("\nVerification result:")
    print("  Status:", result["status"])
    print("  Reason:", result["reason"])
    print("  Model:", result["model"])
    print("  SAT steps:", result["sat_steps"])

    passed = result["status"] == expected

    print("\nTest:", "PASSED" if passed else "FAILED")

    return passed


def main():

    test_cases = [

        {
            "name": "Universal Modus Ponens",
            "premises": [
                "R -> W",
                "R"
            ],
            "conclusion": "W",
            "expected": "ENTAILED"
        },

        {
            "name": "Modus Tollens",
            "premises": [
                "R -> W",
                "!W"
            ],
            "conclusion": "!R",
            "expected": "ENTAILED"
        },

        {
            "name": "Hypothetical Syllogism",
            "premises": [
                "P -> Q",
                "Q -> R"
            ],
            "conclusion": "P -> R",
            "expected": "ENTAILED"
        },

        {
            "name": "Disjunctive Syllogism",
            "premises": [
                "P | Q",
                "!P"
            ],
            "conclusion": "Q",
            "expected": "ENTAILED"
        },

        {
            "name": "Biconditional Reasoning",
            "premises": [
                "P <-> Q",
                "P"
            ],
            "conclusion": "Q",
            "expected": "ENTAILED"
        },

        {
            "name": "Contradicted Conclusion",
            "premises": [
                "P -> !Q",
                "P"
            ],
            "conclusion": "Q",
            "expected": "CONTRADICTED"
        },

        {
            "name": "Unknown Conclusion",
            "premises": [
                "P -> Q"
            ],
            "conclusion": "R",
            "expected": "UNKNOWN"
        },

        {
            "name": "Inconsistent Premises",
            "premises": [
                "P",
                "!P"
            ],
            "conclusion": "Q",
            "expected": "INCONSISTENT_PREMISES"
        },

        {
            "name": "Nested Logical Expressions",
            "premises": [
                "(P & Q) -> R",
                "P",
                "Q"
            ],
            "conclusion": "R",
            "expected": "ENTAILED"
        },

        {
            "name": "De Morgan's Law",
            "premises": [
                "!(P & Q)"
            ],
            "conclusion": "!P | !Q",
            "expected": "ENTAILED"
        },

        {
            "name": "Complex Multi-step Reasoning",
            "premises": [
                "P -> Q",
                "Q -> R",
                "R -> S",
                "P"
            ],
            "conclusion": "S",
            "expected": "ENTAILED"
        },

        {
            "name": "Biconditional Contradiction",
            "premises": [
                "P <-> Q",
                "P"
            ],
            "conclusion": "!Q",
            "expected": "CONTRADICTED"
        }
    ]

    passed_count = 0

    print("\nPROPOSITIONAL LOGIC DPLL TEST SUITE")
    print("=" * 75)

    for index, test in enumerate(test_cases, 1):

        passed = run_test(
            f"TEST CASE {index}: {test['name']}",
            test["premises"],
            test["conclusion"],
            test["expected"]
        )

        if passed:
            passed_count += 1

    print("\n" + "=" * 75)
    print("FINAL SUMMARY")
    print("=" * 75)

    total = len(test_cases)

    print("Total tests:", total)
    print("Passed:", passed_count)
    print("Failed:", total - passed_count)

    print(
        "Accuracy:",
        f"{passed_count / total * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
