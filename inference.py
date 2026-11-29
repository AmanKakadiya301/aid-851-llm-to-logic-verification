
import argparse

from logic.verification_pipeline import process_formulas, process_query


# ============================================================
# DISPLAY HELPERS
# ============================================================

def print_section(title):
    print("\n" + "=" * 75)
    print(title)
    print("=" * 75)


def print_list(title, items):

    print(f"\n{title}:")

    if not items:
        print("  None")
        return

    if isinstance(items, dict):
        for key, value in items.items():
            print(f"  {key}: {value}")
    else:
        for index, item in enumerate(items, start=1):
            print(f"  {index}. {item}")


def display_inference_result(result, *, show_trace=True):

    if not isinstance(result, dict):
        print("\nInvalid pipeline response.")
        return

    if result.get("status") != "success":
        print_section(result.get("status", "ERROR").replace("_", " "))
        print("Stage:", result.get("stage", "Unknown"))
        print("Reason:", result.get("reason", "No reason provided."))

        translation = result.get("translation", {})

        if isinstance(translation, dict):
            if translation.get("explanation"):
                print("Translation explanation:", translation["explanation"])
            if translation.get("warnings"):
                print_list("Warnings", translation["warnings"])

        return

    translation = result.get("translation", {})
    verification = result.get("verification", {})

    source = result.get("formula_source", "llm")
    print_section("FORMULAS USED")
    print("Logic type:", result.get("logic_type", "Unknown"))
    if source == "manual":
        print("Source: manually entered formulas (offline).")
    elif source == "llm_reviewed":
        print("Source: LLM draft accepted by the user.")
    else:
        print("Translation fidelity: requires independent review.")
    display_formulas(translation)

    # --------------------------------------------------------
    # VERIFICATION
    # --------------------------------------------------------

    print_section("FORMAL VERIFICATION RESULT")

    status = verification.get("status", "UNKNOWN")

    explanations = {
        "ENTAILED": "The conclusion logically follows from the premises.",
        "CONTRADICTED": "The premises logically entail the negation of the conclusion.",
        "UNKNOWN": "The conclusion cannot be established from the given premises.",
        "INCONSISTENT_PREMISES": "The premises are logically inconsistent."
    }

    print("Status:", status)
    print("Meaning:", explanations.get(status, "See the verification explanation."))

    print("Reason:", verification.get("reason", "No explanation available."))

    if verification.get("model") is not None:
        print_list("Counterexample (premises true, conclusion false)", verification["model"])

    if not show_trace:
        return

    print_section("FORMAL PROOF TRACE")

    proof_trace = verification.get("proof_trace")

    if not proof_trace:
        print("No proof trace was returned.")
    elif isinstance(proof_trace, list):
        for index, step in enumerate(proof_trace, start=1):
            print(f"\nStep {index}:")

            if isinstance(step, dict):
                for key, value in step.items():
                    print(f"  {key}: {value}")
            else:
                print(" ", step)
    elif isinstance(proof_trace, dict):
        for key, value in proof_trace.items():
            print(f"\n{key}:")
            print(value)
    else:
        print(proof_trace)

    # --------------------------------------------------------
    # ADDITIONAL VERIFICATION DETAILS
    # --------------------------------------------------------

    print_section("ADDITIONAL DETAILS")

    for key, value in verification.items():

        if key in ("status", "explanation", "proof_trace", "model"):
            continue

        print(f"{key}: {value}")


def display_formulas(translation):
    for label, key in (
        ("Propositions", "propositions"),
        ("Predicates", "predicates"),
        ("Constants", "constants"),
        ("Variables", "variables"),
    ):
        if translation.get(key):
            print_list(label, translation[key])
    print_list("Premises", translation.get("premises", []))
    print("Conclusion:", translation.get("conclusion", "Unavailable"))
    if translation.get("warnings"):
        print_list("Warnings", translation["warnings"])


def read_lines(instructions):
    print(instructions)
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            return lines
        if line.strip():
            lines.append(line.strip())


def manual_problem(logic_type, draft=None):
    draft = draft or {}
    print_section(f"OFFLINE {logic_type} VERIFICATION")
    if draft.get("premises"):
        print("Use the suggested formulas above as a reference and correct them as needed.")
    if logic_type == "PL":
        print("Use capital letters and the operators !, &, |, ->, and <->.")
        print("Example premises: A -> L and A. Example conclusion: L.")
    else:
        print("Example premise: forall x (Human(x) -> Mortal(x))")
        print("Example conclusion: Mortal(Socrates). Equality is unsupported.")

    premises = read_lines("Enter one premise per line, then type END.")
    conclusion = input("Enter the conclusion: ").strip()
    return process_formulas(logic_type, premises, conclusion)


def review_translation(translation):
    print_section("REVIEW THE SUGGESTED FORMULAS")
    print("Logic type:", translation["logic_type"])
    display_formulas(translation)
    return input("Do these formulas match your problem? [y/N]: ").strip().lower() in ("y", "yes")


def english_problem(logic_type, *, show_trace=False):
    conversation = "\n".join(read_lines("Enter English premises, then the question, then END."))
    result = process_query(conversation, logic_type, review=review_translation)
    if result.get("status") == "success":
        display_inference_result(result, show_trace=show_trace)
        return

    display_inference_result(result, show_trace=show_trace)
    action = input("Verify your own formulas offline? [y/N]: ").strip().lower()
    if action not in ("y", "yes"):
        return
    draft = result.get("translation")
    draft = draft if isinstance(draft, dict) else {}
    suggested = draft.get("logic_type", logic_type)
    default = suggested if suggested in ("PL", "FOL") else None
    hint = f" [default: {default}]" if default else ""
    chosen = input(f"Formula language (PL/FOL){hint}: ").strip().upper() or default
    if chosen not in ("PL", "FOL"):
        print("Choose PL or FOL.")
        return
    display_inference_result(manual_problem(chosen, draft), show_trace=show_trace)


def main():
    parser = argparse.ArgumentParser(description="Verify English or formal reasoning problems.")
    parser.add_argument("--formal", choices=("PL", "FOL"), help="Enter formulas directly without Groq.")
    parser.add_argument("--trace", action="store_true", help="Show the complete solver trace.")
    args = parser.parse_args()
    try:
        if args.formal:
            result = manual_problem(args.formal)
            display_inference_result(result, show_trace=args.trace)
            return 0 if result.get("status") == "success" else 1

        modes = {"1": "AUTO", "2": "PL", "3": "FOL", "4": "PL", "5": "FOL"}
        while True:
            print_section("LLM-TO-LOGIC VERIFIER")
            print("1. English with automatic language selection (Groq)")
            print("2. English to propositional logic (Groq)")
            print("3. English to first-order logic (Groq)")
            print("4. Enter propositional formulas directly (offline)")
            print("5. Enter first-order formulas directly (offline)")
            print("0. Exit")
            choice = input("Choose a mode [1]: ").strip() or "1"
            if choice == "0":
                return 0
            if choice not in modes:
                print("Choose one of the listed options.")
                continue
            if choice in ("4", "5"):
                display_inference_result(manual_problem(modes[choice]), show_trace=args.trace)
            else:
                english_problem(modes[choice], show_trace=args.trace)
    except EOFError:
        print("\nInput closed.")
        return 1 if args.formal else 0
    except KeyboardInterrupt:
        print("\nInput cancelled.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
