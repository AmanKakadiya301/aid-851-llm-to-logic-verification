import os
import json
import csv
import time
import re
import statistics
from datetime import datetime
from collections import defaultdict

from dotenv import load_dotenv
from openai import OpenAI

from logic.verification_pipeline import process_query


# ============================================================
# CONFIGURATION
# ============================================================

load_dotenv()

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
API_KEY = os.getenv("GROQ_API_KEY")
BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")

client = OpenAI(
    api_key=API_KEY,
    base_url=BASE_URL
) if API_KEY else None

LABELS = [
    "ENTAILED",
    "CONTRADICTED",
    "UNKNOWN",
    "INCONSISTENT_PREMISES"
]

CONFIGURATIONS = [
    "LLM_DIRECT",
    "LLM_JUSTIFICATION",
    "LLM_TO_LOGIC",
    "FULL_PIPELINE",
    "GOLD_REFERENCE"
]

RUN_REASONING_JUDGE = True


# ============================================================
# BENCHMARK DATASET (50 CASES)
# ============================================================

# Format:
# ID, Category, Input, Expected, Reference rationale

DATA = [

# ---------------- PROPOSITIONAL LOGIC (25) ----------------

("PL01","PL - Basic inference",
"If it rains, the ground becomes wet. It is raining. Will the ground become wet?",
"ENTAILED","Rain implies wet ground and rain is asserted."),

("PL02","PL - Disjunctive reasoning",
"Either the primary server or the backup server is active. The primary server is not active. Is the backup server active?",
"ENTAILED","The disjunction and negation of the primary establish the backup."),

("PL03","PL - Modus tollens",
"If the alarm is triggered, the security lights turn on. The security lights are not on. Was the alarm triggered?",
"CONTRADICTED","The implication and absence of lights rule out a triggered alarm."),

("PL04","PL - Insufficient information",
"If a student studies, they pass the examination. The student passed the examination. Did the student study?",
"UNKNOWN","Passing does not logically establish studying."),

("PL05","PL - Multi-step inference",
"If the security alarm is triggered, the guard wakes up. If the guard wakes up, the security lights turn on. The alarm is triggered. Will the security lights turn on?",
"ENTAILED","The two implications form a chain."),

("PL06","PL - Contradiction",
"The server is running. The server is not running. Is the server running?",
"INCONSISTENT_PREMISES","The premises assert a proposition and its negation."),

("PL07","PL - Modus ponens",
"If a file is encrypted, it requires a key to read. The file is encrypted. Does it require a key to read?",
"ENTAILED","The conditional applies to the encrypted file."),

("PL08","PL - Disjunction",
"Either the meeting is online or it is in person. The meeting is not online. Is it in person?",
"ENTAILED","The disjunction and negation of one disjunct establish the other."),

("PL09","PL - Affirming consequent",
"If the battery is charged, the device powers on. The device powers on. Is the battery charged?",
"UNKNOWN","Powering on does not prove charging."),

("PL10","PL - Denying antecedent",
"If the sensor detects motion, the camera records. The sensor did not detect motion. Did the camera record?",
"UNKNOWN","Recording might occur for another reason."),

("PL11","PL - Modus tollens",
"If the API is reachable, the health check succeeds. The health check failed. Is the API reachable?",
"CONTRADICTED","Reachability implies success; success is negated."),

("PL12","PL - Multi-step",
"If a ticket is approved, it is assigned. If it is assigned, the engineer is notified. The ticket is approved. Is the engineer notified?",
"ENTAILED","Approval leads to assignment and then notification."),

("PL13","PL - Negation query",
"The database is available. Is the database unavailable?",
"CONTRADICTED","Availability is asserted, contradicting unavailability."),

("PL14","PL - Unknown",
"The database is available if the network is working. Is the database available?",
"UNKNOWN","The condition that the network works is not given."),

("PL15","PL - Conjunction",
"The build passed tests and the package was published. Did the build pass tests?",
"ENTAILED","The conjunction explicitly states that the build passed."),

("PL16","PL - Negation",
"The build passed tests and the package was published. Was the package not published?",
"CONTRADICTED","Publication is explicitly stated."),

("PL17","PL - Modus tollens",
"If the key is valid, access is granted. Access is not granted. Is the key valid?",
"CONTRADICTED","A valid key implies access, which is denied."),

("PL18","PL - Exclusive disjunction",
"Exactly one of X or Y is true. X is true. Is Y false?",
"ENTAILED","Exactly one being true excludes the other."),

("PL19","PL - Contradiction",
"If the service is down, alerts are sent. The service is down. No alerts are sent. Are alerts sent?",
"INCONSISTENT_PREMISES","The premises derive alerts and explicitly deny alerts."),

("PL20","PL - Insufficient information",
"If the deployment succeeds, the release tag is created. The release tag was not created. Did the deployment fail?",
"UNKNOWN","Failure does not logically follow from the absence of success."),

("PL21","PL - Multi-step inference",
"If A then B. If B then C. If C then D. A is true. Is D true?",
"ENTAILED","The implications form a chain from A to D."),

("PL22","PL - Affirming consequent",
"If a user is an administrator, they can access the console. The user can access the console. Is the user an administrator?",
"UNKNOWN","Access does not prove administrator status."),

("PL23","PL - Denying antecedent",
"If a request is authenticated, it is accepted. The request is not authenticated. Is it rejected?",
"UNKNOWN","Unauthenticated does not logically establish rejection."),

("PL24","PL - Negation",
"The cache is not stale. Is the cache stale?",
"CONTRADICTED","The premise explicitly negates staleness."),

("PL25","PL - Disjunction",
"Either the job completed or it timed out. The job did not complete. Did it time out?",
"ENTAILED","The disjunction and negation of completion establish timeout."),

# ---------------- FIRST-ORDER LOGIC (22) ----------------

("FOL01","FOL - Universal inference",
"Every human is mortal. Socrates is a human. Is Socrates mortal?",
"ENTAILED","The universal rule applies to Socrates."),

("FOL02","FOL - Universal instantiation",
"Every bird has wings. Tweety is a bird. Does Tweety have wings?",
"ENTAILED","The bird rule applies to Tweety."),

("FOL03","FOL - Existential reasoning",
"Some student likes mathematics. Does there exist a student who likes mathematics?",
"ENTAILED","The existential premise directly establishes existence."),

("FOL04","FOL - Insufficient information",
"Every engineer knows programming. Ravi is a student. Does Ravi know programming?",
"UNKNOWN","Student status does not establish engineer status."),

("FOL05","FOL - Relational reasoning",
"Every parent loves their child. Arun is the parent of Ravi. Does Arun love Ravi?",
"ENTAILED","The parent-child rule applies to Arun and Ravi."),

("FOL06","FOL - Contradictory knowledge",
"Socrates is mortal. Socrates is not mortal. Is Socrates mortal?",
"INCONSISTENT_PREMISES","The premises contradict each other."),

("FOL07","FOL - Universal inference",
"All mammals are warm-blooded. A whale is a mammal. Is a whale warm-blooded?",
"ENTAILED","The universal rule applies to the whale."),

("FOL08","FOL - Universal inference",
"Every registered user has an account. Neha is a registered user. Does Neha have an account?",
"ENTAILED","Neha satisfies the rule's condition."),

("FOL09","FOL - Existential",
"Some employee works remotely. Is there an employee who works remotely?",
"ENTAILED","The existential statement is explicitly asserted."),

("FOL10","FOL - Existential scope",
"Every student submitted some assignment. Did every student submit assignment 1?",
"UNKNOWN","The premise does not specify assignment 1."),

("FOL11","FOL - Universal negative",
"No reptiles are warm-blooded. A snake is a reptile. Is a snake warm-blooded?",
"CONTRADICTED","The rule excludes reptiles from being warm-blooded."),

("FOL12","FOL - Relational reasoning",
"Alice knows Bob. Bob knows Carol. Does Alice know Carol?",
"UNKNOWN","Knowing is not logically transitive."),

("FOL13","FOL - Universal existential",
"Every manager supervises an employee. Priya is a manager. Does Priya supervise at least one employee?",
"ENTAILED","The rule establishes an employee supervised by Priya."),

("FOL14","FOL - Insufficient information",
"All doctors are educated. Sam is educated. Is Sam a doctor?",
"UNKNOWN","Education does not establish doctor status."),

("FOL15","FOL - Quantifier reasoning",
"Every cat is an animal. Some animal is black. Is some cat black?",
"UNKNOWN","The black animal may not be a cat."),

("FOL16","FOL - Universal inference",
"All squares are rectangles. Shape S is a square. Is Shape S a rectangle?",
"ENTAILED","The universal rule applies to Shape S."),

("FOL17","FOL - Existential",
"No employee is both on leave and on duty. Some employee is on leave. Is there an employee on leave?",
"ENTAILED","The existential leave statement establishes that such an employee exists."),

("FOL18","FOL - Quantifier negation",
"Not every customer received a refund. Did every customer receive a refund?",
"CONTRADICTED","The premise denies the universal statement."),

("FOL19","FOL - Quantifier ambiguity",
"Every student read a book. Did all students read the same book?",
"UNKNOWN","The premise does not establish a common book."),

("FOL20","FOL - Relational reasoning",
"Every sibling of Maya is younger than Maya. Nikhil is Maya's sibling. Is Nikhil younger than Maya?",
"ENTAILED","The sibling rule applies to Nikhil."),

("FOL21","FOL - Universal negative",
"No birds are mammals. Some bird exists. Does any bird qualify as a mammal?",
"CONTRADICTED","The universal exclusion rules out birds being mammals."),

("FOL22","FOL - Insufficient information",
"All artists are creative. Jordan is a musician. Is Jordan creative?",
"UNKNOWN","Being a musician does not establish being an artist."),

# ---------------- AMBIGUITY (3) ----------------

("AMB01","Ambiguity - Pronoun",
"Alex told Jordan that they should submit the report. Who should submit the report?",
"UNKNOWN","The pronoun reference is ambiguous."),

("AMB02","Ambiguity - Scope",
"If the manager or the auditor approves, the report is released. The manager approves. Is the report released?",
"UNKNOWN","The natural-language scope/connective interpretation is not sufficiently explicit for a unique representation."),

("AMB03","Ambiguity - Context",
"The system is ready. Is it ready for production?",
"UNKNOWN","General readiness does not establish production readiness.")
]

assert len(DATA) == 50, f"Dataset must contain 50 cases, got {len(DATA)}"


# ============================================================
# COMMON UTILITIES
# ============================================================

def parse_json(text):
    if not text:
        return None

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.I
    )

    try:
        return json.loads(text)
    except Exception:
        match = re.search(r"\{.*\}", text, flags=re.S)

        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass

    return None


def normalize_label(answer):

    answer = str(answer or "").upper().strip()

    answer = answer.replace(" ", "_")

    aliases = {
        "YES": "ENTAILED",
        "TRUE": "ENTAILED",
        "SUPPORTED": "ENTAILED",

        "NO": "CONTRADICTED",
        "FALSE": "CONTRADICTED",

        "NEITHER": "UNKNOWN",
        "NOT_ENTAILED": "UNKNOWN",

        "INCONSISTENT": "INCONSISTENT_PREMISES",
    }

    answer = aliases.get(answer, answer)

    if answer in LABELS:
        return answer

    return "UNPARSEABLE"


def call_llm(prompt):

    if client is None:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Configure it in .env."
        )

    start = time.perf_counter()

    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful formal reasoning assistant. "
                    "Follow output instructions exactly. "
                    "Do not invent facts. "
                    "Provide concise explanations rather than private chain-of-thought."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    elapsed = time.perf_counter() - start

    message = response.choices[0].message.content or ""

    usage = getattr(response, "usage", None)

    tokens = {
        "input": getattr(usage, "prompt_tokens", None),
        "output": getattr(usage, "completion_tokens", None)
    } if usage else {}

    return message, tokens, elapsed


# ============================================================
# PROMPTS
# ============================================================

def build_prompt(case, configuration):

    case_id, category, problem, expected, gold_reasoning = case

    if configuration == "LLM_DIRECT":

        instruction = """
Answer the logical question directly.

Return JSON only:
{
  "answer": "ENTAILED | CONTRADICTED | UNKNOWN | INCONSISTENT_PREMISES",
  "reasoning": "Brief explanation"
}

Use:
- ENTAILED: the queried statement logically follows.
- CONTRADICTED: its negation follows from the premises.
- UNKNOWN: neither follows.
- INCONSISTENT_PREMISES: the premises themselves are inconsistent.

Do not assume facts not given.
"""

    elif configuration == "LLM_JUSTIFICATION":

        instruction = """
Solve the logical question.

Give a concise justification citing the premises and the inference
rule used, but do not provide private chain-of-thought.

Return JSON only:
{
  "answer": "ENTAILED | CONTRADICTED | UNKNOWN | INCONSISTENT_PREMISES",
  "reasoning": "Brief auditable justification"
}
"""

    elif configuration == "LLM_TO_LOGIC":

        instruction = """
Translate the problem into formal propositional logic or first-order
logic as appropriate.

Return JSON only:
{
  "logic_type": "PL | FOL | AMBIGUOUS",
  "premises": ["formal formula strings"],
  "query": "formal query string",
  "answer": "ENTAILED | CONTRADICTED | UNKNOWN | INCONSISTENT_PREMISES",
  "reasoning": "Brief justification"
}

The answer is your own reasoning from the formal representation,
not the output of an external solver.

Do not introduce unsupported assumptions.
If the input is ambiguous, identify the ambiguity.
"""

    else:
        instruction = ""

    return f"""
{instruction}

Allowed answer labels:
{LABELS}

Problem:
{problem}
"""


# ============================================================
# RUN CONFIGURATIONS
# ============================================================

def run_direct(case, configuration):

    prompt = build_prompt(case, configuration)

    raw, tokens, latency = call_llm(prompt)

    parsed = parse_json(raw)

    record = {
        "raw_response": raw,
        "token_usage": tokens,
        "execution_time_seconds": latency,
        "error": None
    }

    if not isinstance(parsed, dict):

        record["answer"] = "UNPARSEABLE"
        record["reasoning"] = "Model JSON could not be parsed."

    else:

        record["answer"] = normalize_label(
            parsed.get("answer")
        )

        record["reasoning"] = str(
            parsed.get("reasoning", parsed.get("explanation", ""))
        )

        if configuration == "LLM_TO_LOGIC":

            record["logic_type"] = parsed.get("logic_type")

            record["formal_premises"] = parsed.get("premises")

            record["formal_query"] = parsed.get("query")

    return record


def run_full_pipeline(case):

    start = time.perf_counter()

    result = process_query(
        conversation=case[2],
        logic_type="AUTO"
    )

    latency = time.perf_counter() - start

    if not isinstance(result, dict):

        return {
            "answer": "PIPELINE_ERROR",
            "reasoning": "",
            "execution_time_seconds": latency,
            "error": "Pipeline returned non-dictionary result."
        }

    verification = result.get("verification", {})

    if not isinstance(verification, dict):
        verification = {}

    translation = result.get("translation", {})

    return {
        "answer": normalize_label(
            verification.get("status")
        ),
        "reasoning": str(
            verification.get("explanation", "")
        ),
        "execution_time_seconds": latency,
        "error": None,
        "translation": translation,
        "logic_type": result.get("logic_type"),
        "pipeline_raw": result
    }


def run_gold_reference(case):

    # This is NOT an operational model or solver.
    # It records the authored expected answer as a reference.

    return {
        "answer": case[3],
        "reasoning": case[4],
        "execution_time_seconds": 0.0,
        "token_usage": {},
        "error": None,
        "reference_only": True
    }


# ============================================================
# REASONING JUDGE
# ============================================================

def judge_reasoning(case, candidate):

    prompt = f"""
You are an independent evaluator of logical reasoning explanations.

Do not simply reward the correct answer.
Evaluate the explanation independently.

Score the reasoning from 0 to 4:

4 = Correct logical argument, premise-grounded, no unsupported assumptions.
3 = Correct and sound, but a minor omission or imprecision.
2 = Partially correct but contains a substantial gap or incomplete argument.
1 = Invalid reasoning or unsupported inference, even if the answer is correct.
0 = Irrelevant, absent or fundamentally incorrect reasoning.

Also assess:
- Whether reasoning is grounded in premises.
- Whether unsupported assumptions were introduced.
- Whether the logical inference is valid.

Gold answer:
{case[3]}

Gold reference explanation:
{case[4]}

Problem:
{case[2]}

Candidate answer:
{candidate.get("answer")}

Candidate explanation:
{candidate.get("reasoning")}

Return JSON only:
{{
    "score": 0,
    "premise_grounded": true,
    "unsupported_assumptions": false,
    "feedback": "Brief evaluation"
}}
"""

    raw, tokens, latency = call_llm(prompt)

    parsed = parse_json(raw)

    if not isinstance(parsed, dict):

        return {
            "reasoning_score": None,
            "premise_grounded": None,
            "unsupported_assumptions": None,
            "judge_feedback": "Judge JSON parsing failed.",
            "judge_latency": latency,
            "judge_tokens": tokens
        }

    score = parsed.get("score")

    if not isinstance(score, int) or score < 0 or score > 4:
        score = None

    return {
        "reasoning_score": score,
        "premise_grounded": parsed.get("premise_grounded"),
        "unsupported_assumptions": parsed.get("unsupported_assumptions"),
        "judge_feedback": parsed.get("feedback", ""),
        "judge_latency": latency,
        "judge_tokens": tokens
    }


# ============================================================
# BENCHMARK EXECUTION
# ============================================================

def run_benchmark():

    records = []

    print("=" * 100)
    print("COMPARATIVE LLM-TO-LOGIC BENCHMARK")
    print(f"Model: {MODEL}")
    print(f"Cases: {len(DATA)}")
    print(f"Configurations: {CONFIGURATIONS}")
    print("=" * 100)

    for case_index, case in enumerate(DATA, 1):

        case_id, category, problem, expected, gold_reasoning = case

        print("\n" + "-" * 100)
        print(f"{case_index}/{len(DATA)} | {case_id}")
        print(f"Category : {category}")
        print(f"Expected : {expected}")

        for configuration in CONFIGURATIONS:

            print(f"\nRunning {configuration}...")

            start = time.perf_counter()

            try:

                if configuration == "GOLD_REFERENCE":

                    result = run_gold_reference(case)

                elif configuration == "FULL_PIPELINE":

                    result = run_full_pipeline(case)

                else:

                    result = run_direct(case, configuration)

                error = result.get("error")

            except Exception as exc:

                result = {
                    "answer": "PIPELINE_ERROR",
                    "reasoning": "",
                    "execution_time_seconds": time.perf_counter() - start,
                    "token_usage": {},
                    "error": str(exc)
                }

                error = str(exc)

            actual = result.get("answer", "UNPARSEABLE")

            passed = actual == expected

            record = {
                "test_id": case_id,
                "category": category,
                "configuration": configuration,
                "expected": expected,
                "actual": actual,
                "correct": passed,
                "reasoning": result.get("reasoning", ""),
                "execution_time_seconds": round(
                    result.get("execution_time_seconds", 0), 4
                ),
                "token_usage": result.get("token_usage", {}),
                "error": error,
                "reasoning_score": None,
                "premise_grounded": None,
                "unsupported_assumptions": None,
                "judge_feedback": "",
                "gold_reasoning": gold_reasoning
            }

            # Preserve additional diagnostic fields.
            for field in [
                "raw_response",
                "translation",
                "formal_premises",
                "formal_query",
                "logic_type",
                "pipeline_raw",
                "reference_only"
            ]:

                if field in result:
                    record[field] = result[field]

            records.append(record)

            print(f"Actual   : {actual}")
            print(f"Correct  : {'YES' if passed else 'NO'}")
            print(f"Latency  : {record['execution_time_seconds']:.4f}s")

            if error:
                print(f"Error    : {error}")

    return records


# ============================================================
# REASONING EVALUATION
# ============================================================

def run_reasoning_evaluation(records):

    print("\n" + "=" * 100)
    print("REASONING QUALITY EVALUATION")
    print("=" * 100)

    if not RUN_REASONING_JUDGE:
        return records

    for index, record in enumerate(records, 1):

        # Gold reference is not a real model-generated explanation.
        # Do not include it in reasoning judge comparisons.
        if record["configuration"] == "GOLD_REFERENCE":

            record["reasoning_score"] = None
            record["premise_grounded"] = None
            record["unsupported_assumptions"] = None
            record["judge_feedback"] = "Oracle/reference arm excluded from judging."

            continue

        if record.get("error"):

            record["judge_feedback"] = "Skipped due to execution error."

            continue

        if record["actual"] == "UNPARSEABLE":

            record["judge_feedback"] = "Skipped due to unparseable output."

            continue

        case = next(
            item for item in DATA
            if item[0] == record["test_id"]
        )

        print(
            f"[{index}/{len(records)}] "
            f"{record['test_id']} | {record['configuration']}"
        )

        try:

            assessment = judge_reasoning(case, record)

            record.update(assessment)

        except Exception as exc:

            record["judge_feedback"] = f"Judge error: {exc}"

    return records


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(records):

    metrics = {}

    for configuration in CONFIGURATIONS:

        subset = [
            item for item in records
            if item["configuration"] == configuration
        ]

        if not subset:
            continue

        total = len(subset)

        correct = sum(
            item["correct"]
            for item in subset
        )

        judged = [
            item for item in subset
            if isinstance(item.get("reasoning_score"), int)
        ]

        latencies = [
            item["execution_time_seconds"]
            for item in subset
        ]

        metrics[configuration] = {

            "total": total,

            "correct": correct,

            "failed": total - correct,

            "accuracy_percent": round(
                100 * correct / total, 2
            ),

            "average_latency_seconds": round(
                statistics.mean(latencies), 4
            ) if latencies else 0,

            "mean_reasoning_score": round(
                statistics.mean(
                    item["reasoning_score"]
                    for item in judged
                ), 3
            ) if judged else None,

            "reasoning_judge_coverage": len(judged),

            "premise_grounding_percent": round(
                100 * sum(
                    item.get("premise_grounded") is True
                    for item in judged
                ) / len(judged), 2
            ) if judged else None,

            "unsupported_assumption_rate_percent": round(
                100 * sum(
                    item.get("unsupported_assumptions") is True
                    for item in judged
                ) / len(judged), 2
            ) if judged else None,

            "errors": sum(
                item.get("error") is not None
                for item in subset
            )
        }

    return metrics


def category_metrics(records):

    output = defaultdict(dict)

    categories = sorted(
        set(item["category"] for item in records)
    )

    for category in categories:

        for configuration in CONFIGURATIONS:

            subset = [
                item for item in records
                if item["category"] == category
                and item["configuration"] == configuration
            ]

            if not subset:
                continue

            total = len(subset)

            correct = sum(
                item["correct"]
                for item in subset
            )

            output[category][configuration] = {

                "total": total,

                "correct": correct,

                "accuracy_percent": round(
                    100 * correct / total, 2
                )
            }

    return dict(output)


# ============================================================
# REPORTS
# ============================================================

def save_reports(records):

    output_dir = "benchmark_runs"

    os.makedirs(output_dir, exist_ok=True)

    metrics = calculate_metrics(records)

    categories = category_metrics(records)

    report = {

        "metadata": {

            "generated_at": datetime.now().isoformat(),

            "model": MODEL,

            "dataset_size": len(DATA),

            "configurations": CONFIGURATIONS,

            "reasoning_judge_enabled": RUN_REASONING_JUDGE,

            "note": (
                "GOLD_REFERENCE is an authored reference arm, "
                "not an operational solver. Exclude it from "
                "model comparison charts."
            )
        },

        "overall_metrics": metrics,

        "category_metrics": categories,

        "results": records
    }

    # JSON report
    with open(
        os.path.join(output_dir, "benchmark_report.json"),
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    # CSV results
    fields = [

        "test_id",
        "category",
        "configuration",
        "expected",
        "actual",
        "correct",
        "execution_time_seconds",
        "reasoning_score",
        "premise_grounded",
        "unsupported_assumptions",
        "reasoning",
        "judge_feedback",
        "error"
    ]

    with open(
        os.path.join(output_dir, "benchmark_results.csv"),
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()

        for record in records:

            row = {
                field: record.get(field)
                for field in fields
            }

            writer.writerow(row)

    # Summary JSON
    summary = {

        "metadata": report["metadata"],

        "overall_metrics": metrics,

        "category_metrics": categories
    }

    with open(
        os.path.join(output_dir, "benchmark_summary.json"),
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nReports generated:")

    print(
        os.path.join(
            output_dir,
            "benchmark_report.json"
        )
    )

    print(
        os.path.join(
            output_dir,
            "benchmark_results.csv"
        )
    )

    print(
        os.path.join(
            output_dir,
            "benchmark_summary.json"
        )
    )


# ============================================================
# SUMMARY
# ============================================================

def print_summary(records):

    metrics = calculate_metrics(records)

    categories = category_metrics(records)

    print("\n" + "=" * 100)

    print("OVERALL COMPARATIVE EVALUATION")

    print("=" * 100)

    for configuration, values in metrics.items():

        print(f"\n{configuration}")

        for key, value in values.items():

            print(f"  {key}: {value}")

    print("\n" + "=" * 100)

    print("CATEGORY-WISE ACCURACY")

    print("=" * 100)

    for category, values in categories.items():

        print(f"\n{category}")

        for configuration, stats in values.items():

            print(
                f"  {configuration}: "
                f"{stats['correct']}/{stats['total']} "
                f"({stats['accuracy_percent']}%)"
            )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    if not API_KEY:

        raise RuntimeError(
            "GROQ_API_KEY not found in environment/.env."
        )

    records = run_benchmark()

    records = run_reasoning_evaluation(records)

    print_summary(records)

    save_reports(records)

    print("\nBenchmark completed.")
