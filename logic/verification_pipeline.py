
from typing import Any, Callable, Dict, Optional

from llm.translator import MAX_CONVERSATION_LENGTH, TranslationRequestError, translate_to_logic
from logic.pl_verifier import PLParseError, SATLimitError, verify_pl
from logic.fol_verifier import FOLParseError, verify_fol


# ============================================================
# 1. TRANSLATION VALIDATION
# ============================================================

def validate_translation_result(
    translation: Dict[str, Any]
) -> None:

    if not isinstance(translation, dict):
        raise ValueError("Translator did not return a dictionary.")

    if translation.get("status") != "success":
        raise ValueError(
            "Translation was not successful: "
            + str(translation.get("status"))
        )

    if not translation.get("verification_ready", False):
        raise ValueError(
            "Translation did not pass structural validation."
        )

    logic_type = translation.get("logic_type")

    if logic_type not in ("PL", "FOL"):
        raise ValueError(
            f"Unsupported logic type: {logic_type}"
        )

    premises = translation.get("premises")
    conclusion = translation.get("conclusion")

    if not isinstance(premises, list) or not premises:
        raise ValueError(
            "Translation must contain at least one premise."
        )

    if not isinstance(conclusion, str) or not conclusion.strip():
        raise ValueError(
            "Translation must contain a valid conclusion."
        )


# ============================================================
# 2. SELECT VERIFICATION ENGINE
# ============================================================

def run_verification(
    logic_type: str,
    premises: list,
    conclusion: str
) -> Dict[str, Any]:

    if logic_type == "PL":

        result = verify_pl(
            premises,
            conclusion
        )

    elif logic_type == "FOL":

        result = verify_fol(
            premises,
            conclusion
        )

    else:

        raise ValueError(
            f"Unsupported logic type: {logic_type}"
        )

    return result


# ============================================================
# 3. UNIFIED NATURAL LANGUAGE TO VERIFICATION PIPELINE
# ============================================================

def process_query(
    conversation: str,
    logic_type: str = "AUTO",
    *,
    review: Optional[Callable[[dict], bool]] = None
) -> Dict[str, Any]:

    """
    Complete pipeline:

        Natural Language
              |
              v
        LLM Translation
              |
              v
        Structural Validation
              |
              v
        PL / FOL Detection
              |
              v
        Appropriate Verifier
              |
              v
        Unified Result

    Returns a dictionary containing translation
    and formal verification results.
    """

    if not isinstance(conversation, str) or not conversation.strip():
        return {
            "status": "ERROR",
            "stage": "INPUT",
            "reason": "Input conversation cannot be empty."
        }

    if len(conversation) > MAX_CONVERSATION_LENGTH:
        return {
            "status": "ERROR",
            "stage": "INPUT",
            "reason": "Conversation exceeds the 16000-character limit."
        }

    if not isinstance(logic_type, str) or logic_type.upper() not in ("AUTO", "PL", "FOL"):
        return {"status": "ERROR", "stage": "INPUT", "reason": "Choose AUTO, PL, or FOL."}

    # ----------------------------------------------------
    # STEP 1: Translate natural language into logic
    # ----------------------------------------------------

    try:

        translation = translate_to_logic(
            conversation,
            logic_type=logic_type
        )

    except TranslationRequestError as error:

        return {
            "status": "ERROR",
            "stage": "TRANSLATION",
            "reason": str(error)
        }
    except Exception:
        return {
            "status": "ERROR",
            "stage": "TRANSLATION",
            "reason": "Translation could not be completed."
        }

    # ----------------------------------------------------
    # STEP 2: Validate translator output
    # ----------------------------------------------------

    try:

        validate_translation_result(
            translation
        )

    except ValueError as error:

        status = "TRANSLATION_FAILED"
        if isinstance(translation, dict):
            if translation.get("status") == "ambiguous":
                status = "CLARIFICATION_REQUIRED"
            elif translation.get("status") == "unsupported":
                status = "UNSUPPORTED_INPUT"
        return {
            "status": status,
            "stage": "VALIDATION",
            "reason": str(error),
            "translation": translation
        }

    if review is not None and not review(translation):
        return {
            "status": "REVIEW_CANCELLED",
            "stage": "REVIEW",
            "reason": "The suggested translation was not approved.",
            "translation": translation,
        }

    return _verify_input(translation, "llm_reviewed" if review is not None else "llm")


def process_formulas(logic_type, premises, conclusion):
    """Verify user-supplied formulas without calling a translation provider."""
    if logic_type not in ("PL", "FOL"):
        return {"status": "ERROR", "stage": "INPUT", "reason": "Choose PL or FOL."}
    return _verify_input(
        {"logic_type": logic_type, "premises": premises, "conclusion": conclusion},
        "manual",
    )


def _verify_input(translation, formula_source):
    detected_logic = translation["logic_type"]
    premises = translation["premises"]
    conclusion = translation["conclusion"]

    try:

        verification = run_verification(
            detected_logic,
            premises,
            conclusion
        )

    except SATLimitError as error:
        return {
            "status": "VERIFICATION_INCONCLUSIVE",
            "stage": "FORMAL_VERIFICATION",
            "logic_type": detected_logic,
            "reason": str(error),
            "translation": translation
        }
    except (PLParseError, FOLParseError, TypeError, ValueError, NotImplementedError) as error:
        return {
            "status": "INVALID_FORMULAS" if formula_source == "manual" else "VERIFICATION_ERROR",
            "stage": "FORMAL_VERIFICATION",
            "logic_type": detected_logic,
            "reason": str(error) if formula_source == "manual" else "The verifier could not process the translated formulas.",
            "translation": translation,
        }
    except Exception:

        return {
            "status": "VERIFICATION_ERROR",
            "stage": "FORMAL_VERIFICATION",
            "logic_type": detected_logic,
            "reason": "The verifier could not process the formulas.",
            "translation": translation
        }

    # ----------------------------------------------------
    # STEP 5: Construct unified result
    # ----------------------------------------------------

    return {
        "status": "success",

        "logic_type": detected_logic,
        "formula_source": formula_source,

        "translation": {
            "premises": premises,
            "conclusion": conclusion,
            "propositions": translation.get("propositions", {}),
            "predicates": translation.get("predicates", {}),
            "constants": translation.get("constants", {}),
            "variables": translation.get("variables", []),
            "structurally_valid": True,
            "fidelity_verified": False,
            "explanation": translation.get("explanation"),
            "warnings": translation.get("warnings", [])
        },

        "verification": verification
    }


# ============================================================
# 4. DISPLAY PIPELINE RESULT
# ============================================================

def display_pipeline_result(result: Dict[str, Any]):

    print("\n" + "=" * 75)
    print("LLM-TO-LOGIC TRANSLATION AND FORMAL VERIFICATION")
    print("=" * 75)

    print("\nPipeline Status:", result.get("status"))

    if result.get("status") != "success":

        print("Stage:", result.get("stage"))
        print("Reason:", result.get("reason"))

        if "translation" in result:
            print("\nTranslation:")
            print(result["translation"])

        return

    print("\nLogic Type:", result["logic_type"])

    translation = result["translation"]

    print("\nTRANSLATED PREMISES")
    print("-" * 50)

    for index, premise in enumerate(
        translation["premises"],
        1
    ):
        print(f"P{index}: {premise}")

    print("\nCONCLUSION")
    print("-" * 50)
    print(translation["conclusion"])

    if translation.get("explanation"):
        print("\nTRANSLATION EXPLANATION")
        print("-" * 50)
        print(translation["explanation"])

    if translation.get("warnings"):
        print("\nWARNINGS")
        for warning in translation["warnings"]:
            print("-", warning)

    verification = result["verification"]

    print("\nFORMAL VERIFICATION")
    print("-" * 50)

    print("Status:", verification["status"])
    print("Entailed:", verification.get("entailed"))
    print("Reason:", verification["reason"])

    if verification.get("model") is not None:
        print("Counterexample / Model:", verification["model"])

    if verification.get("resolution") is not None:
        print("Resolution:", verification["resolution"])

    if verification.get("sat_steps") is not None:
        print("SAT Steps:", verification["sat_steps"])

    print("\n" + "=" * 75)


# ============================================================
# 5. MANUAL EXECUTION
# ============================================================

if __name__ == "__main__":

    question = """
    If it rains, the ground becomes wet.
    It is raining.
    Will the ground become wet?
    """

    result = process_query(
        question,
        logic_type="AUTO"
    )

    display_pipeline_result(result)
    raise SystemExit(0 if result.get("status") == "success" else 1)
