
import time

from llm.translator import (
    translate_to_logic,
    display_translation
)


# ============================================================
# TEST CASES
# ============================================================

TEST_CASES = [

    # --------------------------------------------------------
    # PROPOSITIONAL LOGIC
    # --------------------------------------------------------

    {
        "id": 1,
        "category": "Propositional",
        "question": """
        If it rains, the ground becomes wet.
        It is raining.
        Will the ground become wet?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 2,
        "category": "Propositional",
        "question": """
        I will not go outside because it is raining.
        Am I going outside?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 3,
        "category": "Propositional",
        "question": """
        Either I will order food or cook dinner.
        I will not order food.
        Will I cook dinner?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 4,
        "category": "Propositional",
        "question": """
        I will attend college only if I finish my assignment.
        I have finished my assignment.
        Will I attend college?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 5,
        "category": "Propositional",
        "question": """
        I will go for a walk unless it rains.
        It is not raining.
        Will I go for a walk?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 6,
        "category": "Propositional",
        "question": """
        If I finish my work and have free time,
        I will watch a movie.
        I finished my work but I do not have free time.
        Will I watch a movie?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 7,
        "category": "Propositional",
        "question": """
        If Rahul does not come, I will not attend the meeting.
        Rahul is not coming.
        Will I attend the meeting?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 8,
        "category": "Propositional",
        "question": """
        If my friends visit, I will order pizza.
        If I order pizza, I will buy drinks.
        My friends are visiting.
        Will I buy drinks?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 9,
        "category": "Propositional",
        "question": """
        I will buy a new phone if I receive my salary
        or get a bonus.
        I have not received my salary and I have not
        received a bonus.
        Will I buy a phone?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 10,
        "category": "Propositional",
        "question": """
        If I get selected for the job, I will move to Bangalore.
        I got selected.
        However, I will not move if my college does not approve.
        Will I move to Bangalore?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 11,
        "category": "Propositional",
        "question": """
        I will join the trip if and only if Rahul and Aman
        both join the trip.
        Rahul and Aman have both agreed to join.
        Will I join the trip?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 12,
        "category": "Propositional",
        "question": """
        I can attend the conference only if I complete
        my project.
        I have not completed my project.
        Can I attend the conference?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 13,
        "category": "Propositional",
        "question": """
        If I miss the bus, I will take a cab.
        If I take a cab, I will reach college on time.
        I missed the bus.
        Will I reach college on time?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 14,
        "category": "Propositional",
        "question": """
        If my friends are free, I will probably go to a movie.
        My friends are free.
        Will I definitely go to a movie?
        """,
        "expected_logic": "propositional",
        "expect_ambiguity": True,
    },

    {
        "id": 15,
        "category": "Propositional",
        "question": """
        I am planning to play cricket tomorrow.
        It is raining today.
        If it rains, I usually stay at home.
        I guess I will stay at home.
        Will I stay at home?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 16,
        "category": "Propositional",
        "question": """
        I will attend the event if Rahul invites me.
        Rahul invited me.
        Will I attend the event?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 17,
        "category": "Propositional",
        "question": """
        Neither Rahul nor Aman will attend the meeting.
        Is Rahul attending the meeting?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 18,
        "category": "Propositional",
        "question": """
        I cannot choose both tea and coffee.
        I have chosen tea.
        Have I chosen coffee?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 19,
        "category": "Propositional",
        "question": """
        If I study hard, then if I practice enough,
        I will pass the examination.
        I studied hard and practiced enough.
        Will I pass?
        """,
        "expected_logic": "propositional",
    },

    {
        "id": 20,
        "category": "Propositional",
        "question": """
        If it rains, the roads become wet.
        The roads are wet.
        Is it necessarily raining?
        """,
        "expected_logic": "propositional",
    },

    # --------------------------------------------------------
    # FIRST-ORDER / PREDICATE LOGIC
    # --------------------------------------------------------

    {
        "id": 21,
        "category": "First Order",
        "question": """
        All humans are mortal.
        Socrates is human.
        Is Socrates mortal?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 22,
        "category": "First Order",
        "question": """
        Every student is intelligent.
        Aman is a student.
        Is Aman intelligent?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 23,
        "category": "First Order",
        "question": """
        Some students are athletes.
        Rahul is a student.
        Is Rahul an athlete?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 24,
        "category": "First Order",
        "question": """
        No cats are dogs.
        Tommy is a cat.
        Is Tommy a dog?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 25,
        "category": "First Order",
        "question": """
        Every employee manages at least one project.
        Vinay is an employee.
        Does Vinay manage a project?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 26,
        "category": "First Order",
        "question": """
        Everyone likes someone.
        Is there a person who likes someone?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 27,
        "category": "First Order",
        "question": """
        Someone likes everyone.
        Does there exist a person who likes Rahul?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 28,
        "category": "First Order",
        "question": """
        Every student likes at least one teacher.
        Aman is a student.
        Does Aman like at least one teacher?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 29,
        "category": "First Order",
        "question": """
        Not every student passed the examination.
        Does at least one student fail the examination?
        """,
        "expected_logic": "first_order",
    },

    {
        "id": 30,
        "category": "First Order",
        "question": """
        Every parent loves their children.
        Rahul is a parent of Aman.
        Does Rahul love Aman?
        """,
        "expected_logic": "first_order",
    },

]


# ============================================================
# LOGIC TYPE NORMALIZATION
# ============================================================

LOGIC_TYPE_MAP = {
    "PL": "propositional",
    "FOL": "first_order",
    "propositional": "propositional",
    "first_order": "first_order",
}


# ============================================================
# RUN SINGLE TEST
# ============================================================

def run_single_test(test):

    print("\n" + "=" * 85)
    print(f"TEST CASE {test['id']} | {test['category']}")
    print("=" * 85)

    print("\nNATURAL LANGUAGE INPUT:")
    print(test["question"].strip())

    try:

        result = translate_to_logic(test["question"])

        display_translation(result)

        # Check expected logic type.
        actual_logic = LOGIC_TYPE_MAP.get(
            result["logic_type"],
            result["logic_type"]
        )

        expected_logic = test["expected_logic"]

        logic_correct = actual_logic == expected_logic

        # Check ambiguity expectation.
        ambiguity_correct = True

        if test.get("expect_ambiguity", False):
            ambiguity_correct = (
                result["status"] == "ambiguous"
            )

        # Check local structural validation.
        validation_correct = (
            result["verification_ready"]
            or result["status"] == "ambiguous"
        )

        passed = (
            logic_correct
            and ambiguity_correct
            and validation_correct
        )

        print("\nTEST EVALUATION")
        print("-" * 50)

        print(
            f"Expected logic type : {expected_logic}"
        )

        print(
            f"Actual logic type   : {actual_logic}"
        )

        print(
            f"Logic type correct  : "
            f"{'YES' if logic_correct else 'NO'}"
        )

        print(
            f"Ambiguity check     : "
            f"{'YES' if ambiguity_correct else 'NO'}"
        )

        print(
            f"Validation check    : "
            f"{'YES' if validation_correct else 'NO'}"
        )

        print(
            f"OVERALL RESULT      : "
            f"{'PASS' if passed else 'FAIL'}"
        )

        return {
            "id": test["id"],
            "category": test["category"],
            "expected": expected_logic,
            "actual": actual_logic,
            "status": result["status"],
            "passed": passed,
            "error": None
        }

    except Exception as error:

        print("\nTEST FAILED")
        print("ERROR:", str(error))

        return {
            "id": test["id"],
            "category": test["category"],
            "expected": test["expected_logic"],
            "actual": None,
            "status": "error",
            "passed": False,
            "error": str(error)
        }


# ============================================================
# SUMMARY
# ============================================================

def print_summary(results):

    print("\n\n")
    print("=" * 85)
    print("UNIFIED TRANSLATOR TEST SUMMARY")
    print("=" * 85)

    total = len(results)
    passed = sum(r["passed"] for r in results)
    failed = total - passed

    print(f"\nTotal test cases : {total}")
    print(f"Passed           : {passed}")
    print(f"Failed           : {failed}")

    print("\nRESULTS BY LOGIC TYPE")
    print("-" * 50)

    for category in ("Propositional", "First Order"):

        subset = [
            r for r in results
            if r["category"] == category
        ]

        category_passed = sum(
            r["passed"] for r in subset
        )

        print(
            f"{category:20s}: "
            f"{category_passed}/{len(subset)} passed"
        )

    print("\nDETAILED RESULTS")
    print("-" * 75)

    print(
        f"{'ID':<6}"
        f"{'Category':<20}"
        f"{'Expected':<18}"
        f"{'Actual':<18}"
        f"{'Result':<10}"
    )

    for r in results:

        print(
            f"{r['id']:<6}"
            f"{r['category']:<20}"
            f"{r['expected']:<18}"
            f"{str(r['actual']):<18}"
            f"{'PASS' if r['passed'] else 'FAIL':<10}"
        )

    print("\n" + "=" * 85)

    if failed == 0:
        print("ALL TESTS PASSED")
    else:
        print(f"{failed} TEST CASE(S) NEED ATTENTION")

    print("=" * 85)


# ============================================================
# MAIN
# ============================================================

def main():

    results = []

    print("=" * 85)
    print("UNIFIED NL-TO-LOGIC TRANSLATOR")
    print("PROPOSITIONAL LOGIC + FIRST-ORDER LOGIC")
    print("=" * 85)

    print(f"\nTotal test cases: {len(TEST_CASES)}")

    for index, test in enumerate(TEST_CASES):

        result = run_single_test(test)
        results.append(result)

        # Avoid sending requests too quickly.
        if index < len(TEST_CASES) - 1:
            time.sleep(1)

    print_summary(results)


if __name__ == "__main__":
    main()
