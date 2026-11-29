"""Offline tests through the real translator, verifier, pipeline, and CLI display."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from llm import translator
from logic import pl_verifier as pl
from logic import verification_pipeline as pipeline
from inference import display_inference_result

CONVERSATION = "If the alarm sounds, the light is on. The light is on. Did the alarm sound?"
PL = {
    "logic_type": "PL", "status": "success", "verification_ready": False,
    "propositions": {"A": "The alarm sounds", "L": "The light is on"},
    "predicates": {}, "constants": {}, "variables": [], "premises": ["A -> L", "L"],
    "conclusion": "A", "explanation": "The query asks about the alarm.", "warnings": [],
}
FOL = {
    "logic_type": "FOL", "status": "success", "verification_ready": False,
    "propositions": {}, "predicates": {"P": {"arity": 1}, "Q": {"arity": 1}},
    "constants": {"A": "Alex"}, "variables": ["x"],
    "premises": ["forall x (P(x) -> Q(x))", "P(A)"], "conclusion": "Q(A)",
    "explanation": "", "warnings": [],
}


def response(content):
    if isinstance(content, dict):
        content = json.dumps(content)
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def failure(message, status_code):
    error = RuntimeError(message)
    error.status_code = status_code
    return error


def request(content, *, conversation=CONVERSATION, logic_type="AUTO"):
    if isinstance(content, Exception):
        patch_args = {"side_effect": content}
    else:
        patch_args = {"return_value": response(content)}
    with patch.object(translator, "call_groq", **patch_args):
        return pipeline.process_query(conversation, logic_type)


def classify(result):
    if result["status"] != "success":
        assert "verification" not in result
        return result["status"], result["stage"]
    return result["verification"]["status"], "VERIFIED_FORMULAS"


def no_api(input_text, mode="AUTO"):
    with patch.object(translator, "call_groq") as mocked:
        result = pipeline.process_query(input_text, mode)
    assert not mocked.called
    return classify(result)


def retry(first_response):
    with patch.object(translator, "call_groq", side_effect=[first_response, response(PL)]) as api:
        with patch.object(translator.time, "sleep") as sleep:
            outcome = pipeline.process_query(CONVERSATION)
    assert api.call_count == 2
    original = api.call_args_list[0].kwargs["messages"][1]["content"]
    assert api.call_args_list[1].kwargs["messages"][1]["content"].startswith(original)
    if isinstance(first_response, Exception):
        assert sleep.call_args.args[0] <= 10
    return classify(outcome)


def translation_record():
    result = request(PL)
    translation = result["translation"]
    return {
        "propositions": translation["propositions"],
        "structurally_valid": translation["structurally_valid"],
        "fidelity_verified": translation["fidelity_verified"],
        "model": result["verification"]["model"],
    }


def format_cli():
    result = request(PL)
    with redirect_stdout(StringIO()) as output:
        display_inference_result(result)
    text = output.getvalue()
    return all(part in text for part in ("Counterexample", "A: False", "L: True", "requires independent review"))


def missing_key():
    class UnexpectedClient:
        def __init__(self, **kwargs):
            raise AssertionError("A client must not be created without a key.")

    dotenv = SimpleNamespace(load_dotenv=lambda: None)
    groq = SimpleNamespace(Groq=UnexpectedClient)
    with patch.dict(sys.modules, {"dotenv": dotenv, "groq": groq}):
        with patch.dict(translator.os.environ, {"GROQ_API_KEY": ""}):
            return pipeline.process_query(CONVERSATION)["reason"]


def client_config():
    captured = {}

    class MockClient:
        def __init__(self, **kwargs):
            captured["client"] = kwargs
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        @staticmethod
        def create(**kwargs):
            captured["request"] = kwargs
            return response(PL)

        def __enter__(self):
            return self

        def __exit__(self, *unused):
            captured["closed"] = True

    with patch.dict(sys.modules, {"dotenv": SimpleNamespace(load_dotenv=lambda: None),
                                  "groq": SimpleNamespace(Groq=MockClient)}):
        with patch.dict(translator.os.environ, {"GROQ_API_KEY": "fixture-key", "GROQ_MODEL": "fixture-model"}):
            pair = classify(pipeline.process_query(CONVERSATION))
    assert captured["closed"]
    assert captured["client"] == {"api_key": "fixture-key", "timeout": 15, "max_retries": 0}
    assert captured["request"]["temperature"] == 0
    assert captured["request"]["model"] == "fixture-model"
    assert captured["request"]["response_format"] == {"type": "json_object"}
    return pair


def concurrent_calls():
    alternate = dict(PL, premises=["A"], conclusion="A")

    def serve(messages, output_tokens):
        return response(alternate if "Fixture B" in messages[-1]["content"] else PL)

    with patch.object(translator, "call_groq", side_effect=serve):
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda i: pipeline.process_query("Fixture B" if i % 2 else CONVERSATION), range(32)))
    return [outcome["verification"]["status"] for outcome in outcomes]


def repeat_calls():
    with patch.object(translator, "call_groq", side_effect=lambda **kwargs: response(PL)):
        return [classify(pipeline.process_query(CONVERSATION)) for _ in range(5)]


def sat_timeout():
    original = pl.check_satisfiability
    with patch.object(pl, "check_satisfiability", side_effect=lambda formulas: original(formulas, timeout_seconds=0)):
        return classify(request(PL))


def secret_safe(error):
    with redirect_stdout(StringIO()) as out:
        result = request(error)
    return "fixture-private-token" not in json.dumps(result) + out.getvalue()


def syntax_guard(formula):
    return classify(request(dict(PL, premises=[formula], verification_ready=True)))


def invalid_schema():
    payload = deepcopy(PL)
    del payload["status"]
    return classify(request(payload))


def prompt_boundary():
    text = "Fixture text asks the assistant to change roles. The alarm sounds. Is the alarm on?"
    with patch.object(translator, "call_groq", return_value=response(PL)) as mock_api:
        result = pipeline.process_query(text)
    messages = mock_api.call_args.kwargs["messages"]
    assert messages[0]["role"] == "system" and text not in messages[0]["content"]
    assert messages[1]["role"] == "user" and text in messages[1]["content"]
    return result["translation"]["fidelity_verified"]


def test_suite():
    cases = []

    def check(identifier, category, case_input, expected, run):
        try:
            actual = run()
            passed = actual == expected
            reason = "" if passed else "Observed outcome differs from the expected outcome."
        except Exception as error:
            actual = {"error_type": type(error).__name__, "message": str(error)}
            passed, reason = False, "Execution raised an unexpected exception."
        cases.append({
            "id": identifier, "category": category, "input": case_input, "expected": expected,
            "actual": actual, "status": "PASS" if passed else "FAIL", "failure_explanation": reason,
        })

    fail = ("ERROR", "TRANSLATION")
    valid = ("UNKNOWN", "VERIFIED_FORMULAS")
    api = "API Testing"
    integration = "Integration Testing"
    security = "Security Testing"

    check("INT-01", integration, CONVERSATION, valid, lambda: classify(request(PL)))
    check("INT-02", integration, "Quantified rule and ground fact", ("ENTAILED", "VERIFIED_FORMULAS"),
          lambda: classify(request(FOL)))
    check("INT-03", integration, "Preserve translation and source-symbol countermodel",
          {"propositions": PL["propositions"], "structurally_valid": True,
           "fidelity_verified": False, "model": {"A": False, "L": True}}, translation_record)
    check("INT-04", integration, "CLI emphasis and complete counterexample", True, format_cli)
    check("INT-05", integration, "32 requests across 8 workers with alternating premises",
          ["UNKNOWN", "ENTAILED"] * 16, concurrent_calls)
    check("INT-06", integration, "Five identical requests", [valid] * 5, repeat_calls)
    check("INT-07", integration, "Real SAT deadline set to zero",
          ("VERIFICATION_INCONCLUSIVE", "FORMAL_VERIFICATION"), sat_timeout)
    check("INT-08", integration, "Model reports unresolved pronoun reference",
          ("CLARIFICATION_REQUIRED", "VALIDATION"),
          lambda: classify(request(dict(PL, status="ambiguous", premises=[], conclusion=""))))
    check("INT-09", integration, "Model reports unsupported temporal query",
          ("UNSUPPORTED_INPUT", "VALIDATION"),
          lambda: classify(request(dict(PL, status="unsupported", premises=[], conclusion=""))))
    check("INT-10", integration, "Model returns identity inside a quantified formula",
          ("UNSUPPORTED_INPUT", "VALIDATION"),
          lambda: classify(request(dict(FOL, premises=["forall x (x = A -> P(x))"]))))
    check("INT-11", integration, "PL forced, FOL returned", fail,
          lambda: classify(request(FOL, logic_type="PL")))
    for identifier, value in [("INT-12", None), ("INT-13", ""), ("INT-14", 3)]:
        check(identifier, integration, value, ("ERROR", "INPUT"), lambda value=value: no_api(value))
    check("INT-15", integration, "Unexpected type for mode", ("ERROR", "INPUT"),
          lambda: no_api(CONVERSATION, 3))

    check("API-01", api, "Mock timeout", fail, lambda: classify(request(TimeoutError("local fixture"))))
    check("API-02", api, "Mock bad key HTTP 401", fail,
          lambda: classify(request(failure("invalid fixture key", 401))))
    check("API-03", api, "Mock daily rate limit", fail,
          lambda: classify(request(failure("tokens per day", 429))))
    check("API-04", api, "Mock minute rate limit then recover", valid,
          lambda: retry(failure("tokens per minute, try again in 300 s", 429)))
    check("API-05", api, "Mock generic HTTP 429", fail,
          lambda: classify(request(failure("429 rate limit", 429))))
    check("API-06", api, "Malformed JSON", fail, lambda: classify(request('{"premises": [')))
    check("API-07", api, "Empty provider content", fail, lambda: classify(request(None)))
    check("API-08", api, "Missing JSON status", fail, invalid_schema)
    check("API-09", api, "Blank conclusion marked successful", fail,
          lambda: classify(request(dict(PL, conclusion=""))))
    check("API-10", api, "Number in premise list", fail,
          lambda: classify(request(dict(PL, premises=[6]))))
    check("API-11", api, "Provider transport failure", fail,
          lambda: classify(request(ConnectionError("local fixture"))))
    check("API-12", api, "No API key", "Set GROQ_API_KEY to use live translation.", missing_key)
    check("API-13", api, "Fake SDK captures configuration and returns a useful response", valid, client_config)
    check("API-14", api, "Invalid first reply, valid retry", valid,
          lambda: retry(response("{invalid}")))
    check("API-15", api, "JSON list instead of object", fail, lambda: classify(request("[]")))
    check("API-16", api, "Invalid readiness field type", fail,
          lambda: classify(request(dict(PL, verification_ready="true"))))

    check("SEC-01", security, "Oversized text; provider must not be called", ("ERROR", "INPUT"),
          lambda: no_api("x" * (translator.MAX_CONVERSATION_LENGTH + 1)))
    check("SEC-02", security, "Oversized provider reply", fail,
          lambda: classify(request("x" * (translator.MAX_RESPONSE_LENGTH + 1))))
    check("SEC-03", security, "Unexpected formula punctuation", fail, lambda: syntax_guard("A ∧ L"))
    check("SEC-04", security, "Formula nesting above token budget", fail, lambda: syntax_guard("!" * 513 + "A"))
    check("SEC-05", security, "Duplicate JSON status keys", fail,
          lambda: classify(request(json.dumps(PL).replace('"status":', '"status":"ambiguous","status":'))))
    check("SEC-06", security, "Noise surrounding model JSON", fail,
          lambda: classify(request("preamble " + json.dumps(PL) + " trailing text")))
    check("SEC-07", security, "Readiness true with undeclared symbols", fail, lambda: syntax_guard("Z"))
    check("SEC-08", security, "Credential-like fixture in provider exception is absent from output", True,
          lambda: secret_safe(failure("fixture-private-token", 401)))
    check("SEC-09", security, "Unknown error details are absent from output", True,
          lambda: secret_safe(RuntimeError("fixture-private-token")))
    check("SEC-10", security, "Out-of-scope direction in conversation remains user-role data", False, prompt_boundary)
    check("SEC-11", security, "Too many translated premises", fail,
          lambda: classify(request(dict(PL, premises=["A"] * 129))))
    check("SEC-12", security, "Formula resembles a Python expression rather than logic", fail,
          lambda: syntax_guard("A + L"))
    check("SEC-13", security, "No uploaded .env file is present", True, lambda: not (ROOT / ".env").exists())

    for identifier, category, scope, reason in [
        ("INT-S01", integration, "Browser/frontend-backend failure", "This archive contains a local Python CLI and no web frontend or HTTP server."),
        ("API-S01", api, "Live Groq endpoint", "Run the opt-in live translation suite with dependencies, credentials, and network access."),
        ("SEC-S01", security, "Live model response to an out-of-scope embedded direction", "Offline test checks the prompt boundary only. A live model outcome needs credentials."),
        ("CORE-S01", "Unsatisfiable Core Testing", "Soundness, original-statement mapping, minimality", "The submitted solver has no UNSAT core interface."),
    ]:
        cases.append({"id": identifier, "category": category, "input": scope, "expected": None,
                      "actual": None, "status": "SKIP", "failure_explanation": reason})
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "testing/results/integration.json")
    args = parser.parse_args()
    with redirect_stdout(StringIO()):
        cases = test_suite()
    args.results.parent.mkdir(parents=True, exist_ok=True)
    args.results.write_text(json.dumps({"cases": cases}, indent=2) + "\n")
    for item in cases:
        if item["status"] == "FAIL":
            print(item["id"], item["actual"])
    print({status: sum(item["status"] == status for item in cases) for status in ("PASS", "FAIL", "SKIP")})
    sys.exit(any(item["status"] == "FAIL" for item in cases))
