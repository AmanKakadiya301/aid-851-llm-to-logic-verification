
from logic.verification_pipeline import process_query, display_pipeline_result


TEST_CASES = [
    # ---------------------------------------------------------
    # PROPOSITIONAL LOGIC
    # ---------------------------------------------------------

    {
        "name": "PL - Multi-step Conditional Chain",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            If the security alarm is triggered, the guard wakes up.
            If the guard wakes up, the security lights turn on.
            If the security lights turn on, the intruder is detected.
            The security alarm is triggered.
            Will the intruder be detected?
        """
    },

    {
        "name": "PL - Disjunctive Syllogism",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            Either the primary server or the backup server is active.
            The primary server is not active.
            Is the backup server active?
        """
    },

    {
        "name": "PL - Biconditional and Conditional Reasoning",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            A user is authenticated if and only if their credentials are valid.
            If a user is authenticated, they can access the dashboard.
            The user's credentials are valid.
            Can the user access the dashboard?
        """
    },

    {
        "name": "PL - Affirming the Consequent",
        "logic_type": "AUTO",
        "expected": "UNKNOWN",
        "input": """
            If it rains, the roads become wet.
            The roads are wet.
            Is it necessarily true that it rained?
        """
    },

    {
        "name": "PL - Nested Conditional Reasoning",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            If the employee completes the training, they receive certification.
            If the employee receives certification and passes the background check,
            they are eligible for promotion.
            The employee completes the training.
            The employee passes the background check.
            Is the employee eligible for promotion?
        """
    },

    {
        "name": "PL - Contradictory Premises",
        "logic_type": "AUTO",
        "expected": "INCONSISTENT_PREMISES",
        "input": """
            If the machine is powered on, the indicator light is on.
            The machine is powered on.
            The indicator light is not on.
            Is the indicator light on?
        """
    },

    # ---------------------------------------------------------
    # FIRST-ORDER LOGIC
    # ---------------------------------------------------------

    {
        "name": "FOL - Multi-level Universal Inference",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            Every scientist is a researcher.
            Every researcher is knowledgeable.
            Every knowledgeable person is eligible for the award.
            Dr. Rao is a scientist.
            Is Dr. Rao eligible for the award?
        """
    },

    {
        "name": "FOL - Existential Witness Reasoning",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            Some student is intelligent.
            Every intelligent person is curious.
            Is there a student who is curious?
        """
    },

    {
        "name": "FOL - Multiple Predicates and Relations",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            Every manager supervises every employee.
            Alice is a manager.
            Bob is an employee.
            Does Alice supervise Bob?
        """
    },

    {
        "name": "FOL - Universal Instantiation with Multiple Facts",
        "logic_type": "AUTO",
        "expected": "ENTAILED",
        "input": """
            Every bird is an animal.
            Every animal needs oxygen.
            Every bird has wings.
            Tweety is a bird.
            Does Tweety need oxygen?
        """
    },

    {
        "name": "FOL - Insufficient Information",
        "logic_type": "AUTO",
        "expected": "UNKNOWN",
        "input": """
            Every doctor is educated.
            John is educated.
            Is John necessarily a doctor?
        """
    },

    {
        "name": "FOL - Contradictory Knowledge",
        "logic_type": "AUTO",
        "expected": "INCONSISTENT_PREMISES",
        "input": """
            Every human is mortal.
            Socrates is a human.
            Socrates is not mortal.
            Is Socrates mortal?
        """
    },
]


def run_complex_tests():
    passed = 0
    failed = 0
    results = []

    print("\n" + "=" * 85)
    print("COMPLEX END-TO-END LLM-TO-LOGIC VERIFICATION TEST SUITE")
    print("=" * 85)

    for index, test in enumerate(TEST_CASES, start=1):
        print("\n\n" + "=" * 85)
        print(f"TEST CASE {index}: {test['name']}")
        print("=" * 85)

        print("\nNatural Language Input:")
        print(test["input"])

        try:
            result = process_query(
                test["input"],
                logic_type=test["logic_type"]
            )

            display_pipeline_result(result)

            actual = None

            if result.get("status") == "success":
                verification = result.get("verification", {})
                actual = verification.get("status")

            expected = test["expected"]
            success = actual == expected

            if success:
                passed += 1
                print("\nTEST PASSED")
            else:
                failed += 1
                print("\nTEST FAILED")
                print(f"Expected: {expected}")
                print(f"Actual:   {actual}")

            results.append({
                "name": test["name"],
                "expected": expected,
                "actual": actual,
                "passed": success
            })

        except Exception as error:
            failed += 1

            print("\nTEST ERROR")
            print(f"Error: {error}")

            results.append({
                "name": test["name"],
                "expected": test["expected"],
                "actual": "ERROR",
                "passed": False
            })

    # ---------------------------------------------------------
    # FINAL SUMMARY
    # ---------------------------------------------------------

    print("\n\n" + "=" * 85)
    print("FINAL TEST SUMMARY")
    print("=" * 85)

    for index, result in enumerate(results, start=1):
        status = "PASS" if result["passed"] else "FAIL"

        print(
            f"{index:02d}. {result['name']:<48} "
            f"Expected: {result['expected']:<22} "
            f"Actual: {str(result['actual']):<22} "
            f"{status}"
        )

    total = len(TEST_CASES)

    print("\n" + "-" * 85)
    print(f"Total tests : {total}")
    print(f"Passed      : {passed}")
    print(f"Failed      : {failed}")
    print(f"Accuracy    : {passed / total * 100:.2f}%")
    print("=" * 85)


if __name__ == "__main__":
    run_complex_tests()
