
from logic.fol_verifier import verify_fol


def run_test(
    test_name,
    premises,
    conclusion,
    expected
):

    print("\n" + "=" * 75)
    print(test_name)
    print("=" * 75)

    print("\nPremises:")

    for premise in premises:
        print("  ", premise)

    print("\nConclusion:")
    print("  ", conclusion)

    result = verify_fol(
        premises,
        conclusion
    )

    print("\nVerification result:")
    print("  Status:", result["status"])
    print("  Reason:", result["reason"])

    if "resolution" in result:
        print("  Resolution:", result["resolution"])

    passed = result["status"] == expected

    print("\nTest:", "PASSED" if passed else "FAILED")

    return passed


def main():

    test_cases = [

        # ------------------------------------------------
        # TEST 1: Basic universal instantiation
        # ------------------------------------------------
        {
            "name": "Universal Modus Ponens",
            "premises": [
                "forall x (Human(x) -> Mortal(x))",
                "Human(Socrates)"
            ],
            "conclusion": "Mortal(Socrates)",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 2: Existential statement
        # ------------------------------------------------
        {
            "name": "Existential Witness",
            "premises": [
                "exists x (Student(x) & Intelligent(x))"
            ],
            "conclusion": "exists x Intelligent(x)",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 3: Multi-step resolution
        # ------------------------------------------------
        {
            "name": "Multi-step Resolution",
            "premises": [
                "forall x (Human(x) -> Mammal(x))",
                "forall x (Mammal(x) -> Animal(x))",
                "Human(John)"
            ],
            "conclusion": "Animal(John)",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 4: Variable unification
        # ------------------------------------------------
        {
            "name": "Variable Unification",
            "premises": [
                "forall x (Parent(x, Mary) -> Ancestor(x, Mary))",
                "Parent(John, Mary)"
            ],
            "conclusion": "Ancestor(John, Mary)",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 5: Nested function terms
        # ------------------------------------------------
        {
            "name": "Function Term Unification",
            "premises": [
                "forall x (Person(x) -> HasFather(father(x)))",
                "Person(John)"
            ],
            "conclusion": "HasFather(father(John))",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 6: Contradiction
        # ------------------------------------------------
        {
            "name": "Contradicted Conclusion",
            "premises": [
                "forall x (Human(x) -> !Mortal(x))",
                "Human(Socrates)"
            ],
            "conclusion": "Mortal(Socrates)",
            "expected": "CONTRADICTED"
        },

        # ------------------------------------------------
        # TEST 7: Unknown conclusion
        # ------------------------------------------------
        {
            "name": "Unknown Conclusion",
            "premises": [
                "forall x (Human(x) -> Mortal(x))",
                "Human(Socrates)"
            ],
            "conclusion": "Intelligent(Socrates)",
            "expected": "UNKNOWN"
        },

        # ------------------------------------------------
        # TEST 8: Inconsistent premises
        # ------------------------------------------------
        {
            "name": "Inconsistent Premises",
            "premises": [
                "forall x (Human(x) -> Mortal(x))",
                "Human(Socrates)",
                "!Mortal(Socrates)"
            ],
            "conclusion": "Intelligent(Socrates)",
            "expected": "INCONSISTENT_PREMISES"
        },

        # ------------------------------------------------
        # TEST 9: Existential and universal reasoning
        # ------------------------------------------------
        {
            "name": "Existential and Universal Reasoning",
            "premises": [
                "forall x (Doctor(x) -> Professional(x))",
                "exists x Doctor(x)"
            ],
            "conclusion": "exists x Professional(x)",
            "expected": "ENTAILED"
        },

        # ------------------------------------------------
        # TEST 10: Multiple predicates and variables
        # ------------------------------------------------
        {
            "name": "Multiple Predicate Unification",
            "premises": [
                "forall x forall y (Loves(x, y) -> Knows(x, y))",
                "forall x forall y (Knows(x, y) -> Related(x, y))",
                "Loves(Alice, Bob)"
            ],
            "conclusion": "Related(Alice, Bob)",
            "expected": "ENTAILED"
        }
    ]

    passed_count = 0

    print("\nFIRST-ORDER LOGIC RESOLUTION TEST SUITE")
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

    print("Total tests:", len(test_cases))
    print("Passed:", passed_count)
    print("Failed:", len(test_cases) - passed_count)

    print(
        "Accuracy:",
        f"{passed_count / len(test_cases) * 100:.2f}%"
    )


if __name__ == "__main__":
    main()
