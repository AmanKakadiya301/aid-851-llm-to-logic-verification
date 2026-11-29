# LLM-to-Logic Translation and Formal Verification

**AID 851 · Machine Reasoning course project**

MT2025058 Kakadiya Aman Jitendrabhai · MT2025063 Kashyap Samitbhai Dhameliya · MT2025068 M Vinay · MT2025090 Prasanna Kumar M

[Final project report (PDF)](report/MR_Report_Final.pdf) · [Editable LaTeX](report/MR_Report_Final.tex) · [Setup and viva demo](SUBMISSION.md) · [Deep testing report](DEEP_TESTING_REPORT.md)

**Run the offline demo:** from the repository root, run `python3 demo.py` with Python 3.10 or later. It uses bundled translations and runs the verifiers locally. To check your own formulas, run `python3 inference.py --formal PL` or `python3 inference.py --formal FOL`. For live English input, install `requirements.txt`, configure `GROQ_API_KEY` locally, and run `python3 inference.py`.

### Reading the evaluation evidence

| Workflow on the team's 50-case benchmark | Correct verdicts | Mean time per case |
| --- | ---: | ---: |
| LLM answers directly | 45/50 (90%) | 4.3 s |
| LLM translates and the verifier checks | 47/50 (94%) | 12.41 s |

These are the team's recorded aggregate measurements. The final report describes the case categories, errors and daily API limit. The [original project repository](https://github.com/Vinay-Manjunath/LLM-to-Logic-Translation-and-Formal-Verification) is the team's reference for case explanations. The bundled [evaluation CSV](evaluation_results.csv) and [JSON](evaluation_report.json) document a separate 12-case run. The current `test_evaluation.py` runs its bundled list and writes those filenames. The 50-case per-input logs are not included in this package.

The [offline summary](testing/results/summary.json), [case register](testing/results/cases.csv), and [controlled solver experiments](testing/ABLATION_REPORT.md) document the mathematical and implementation checks.

An LLM-assisted formal reasoning system that translates natural-language statements into **Propositional Logic (PL)** and **First-Order Logic (FOL)**, then independently verifies logical conclusions using automated theorem-proving techniques.

The system combines Large Language Models with classical symbolic reasoning algorithms to provide explainable, machine-verifiable inference rather than relying solely on an LLM-generated answer.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Key Features](#2-key-features)
3. [System Architecture](#3-system-architecture)
4. [Technologies Used](#4-technologies-used)
5. [Project Structure](#5-project-structure)
6. [Installation and Setup](#6-installation-and-setup)
7. [Running the Project](#7-running-the-project)
8. [Supported Logical Languages](#8-supported-logical-languages)
9. [Inference and Verification Algorithms](#9-inference-and-verification-algorithms)
10. [Examples](#10-examples)
11. [Understanding Verification Results](#11-understanding-verification-results)
12. [Proof Traces and Explainability](#12-proof-traces-and-explainability)
13. [Testing](#13-testing)
14. [Limitations](#14-limitations)
15. [Future Improvements](#15-future-improvements)

---

# 1. Overview

Natural-language reasoning is challenging because human language contains ambiguity, implicit relationships, quantifiers, conditional statements, and complex sentence structures.

Large Language Models can interpret natural language and generate logical representations, but their conclusions are not guaranteed to be logically valid.

This project addresses that problem through a hybrid architecture:

- An LLM translates natural-language statements into formal logical expressions.
- A symbolic reasoning engine independently verifies whether the requested conclusion follows from the premises.
- The verification engine produces proof traces explaining the inference process.

The system supports:

- **Propositional Logic:** Reasoning about propositions and their logical relationships.
- **First-Order Logic:** Reasoning about objects, predicates, relations, variables, quantifiers, and functions.

The central idea is:

> Use an LLM to understand natural language, but use formal logic to establish whether a conclusion is valid.

---

# 2. Key Features

### Natural Language to Logic Translation

- Converts natural-language premises into formal logical expressions.
- Automatically identifies whether the input requires Propositional Logic or First-Order Logic.
- Extracts propositions, predicates, constants, variables, premises, and conclusions.
- Supports complex conditional statements and multi-sentence reasoning.
- Uses structured JSON output for integration with the verification pipeline.

### Propositional Logic Verification

- Recursive-descent parsing.
- Direct definitional clauses for implication and biconditional.
- Tseitin transformation into CNF.
- DPLL-based SAT solving.
- Unit propagation.
- Pure literal elimination.
- Recursive branching and backtracking.
- Satisfiability checking and entailment verification.

### First-Order Logic Verification

- First-order formula parsing.
- Quantifier handling.
- Negation Normal Form conversion.
- Variable standardization apart.
- Skolemization.
- Conversion to Conjunctive Normal Form.
- First-order unification.
- Occurs check.
- Binary resolution.
- Factoring.
- Resolution-based refutation.

### Explainable Verification

- Records logical preprocessing steps.
- Captures SAT solver decisions and propagation.
- Records resolution and unification steps.
- Identifies derived clauses.
- Detects derivation of the empty clause.
- Generates human-readable explanations.

---

# 3. System Architecture

The system consists of three major stages.

```text
          Natural Language Input
                    |
                    v
          +--------------------+
          |   LLM Translator   |
          |                    |
          |  PL / FOL Detection|
          |  Logical Extraction|
          +--------------------+
                    |
                    v
          Structured Logic Output
                    |
                    v
          +--------------------+
          | Translation        |
          | Validation         |
          +--------------------+
                    |
                    v
          +--------------------+
          | Verification       |
          | Pipeline           |
          +--------------------+
                    |
             +------+------+
             |             |
             v             v
       PL Verifier    FOL Verifier
             |             |
             v             v
          DPLL SAT     Resolution
          Solver       Engine
             |             |
             +------+------+
                    |
                    v
          Verification Result
                    |
                    v
          Proof Trace and
          Explanation
```

## Stage 1: Natural Language Translation

The LLM receives the natural-language conversation containing premises and a question.

It identifies:

- Logical type.
- Propositional symbols or predicates.
- Constants and variables.
- Premises.
- Conclusion.
- Translation explanation.
- Warnings or ambiguities.

The translator produces structured output that can be consumed by the verification pipeline.

## Stage 2: Translation Validation

Before verification, the pipeline checks whether the translation contains the required fields and whether the generated expressions are structurally valid.

This stage separates translation errors from logical verification errors.

## Stage 3: Formal Verification

Based on the detected logical type, the pipeline invokes the appropriate symbolic verifier.

| Logic type | Verification engine |
|---|---|
| Propositional Logic | DPLL-based SAT solver |
| First-Order Logic | Resolution theorem prover |

The verifier does not simply trust the LLM's conclusion. It checks the conclusion against the translated premises.

---

# 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core implementation |
| Groq API | LLM inference |
| GPT-OSS 120B | Natural-language-to-logic translation |
| SAT solving | Propositional satisfiability |
| DPLL | Propositional theorem proving |
| CNF transformation | Normalization of logical formulas |
| First-order unification | Matching logical terms |
| Resolution | First-order theorem proving |

---

# 5. Project Structure

```text
llm/translator.py
logic/pl_verifier.py
logic/fol_verifier.py
logic/verification_pipeline.py
inference.py
test_pl_verifier.py
test_fol_verifier.py
test_llm.py
test_pipeline.py
test_evaluation.py
testing/
evaluation_report.json
evaluation_results.csv
requirements.txt
README.md
```

### Module Responsibilities

**`llm/translator.py`**

Handles communication with the LLM and translates natural-language statements into structured PL or FOL representations.

Main interface:

```python
translate_to_logic(
    conversation: str,
    logic_type: str = "AUTO"
)
```

**`logic/pl_verifier.py`**

Implements propositional parsing, CNF conversion, SAT solving, and entailment verification.

Main interfaces:

```python
check_satisfiability(formulas)

verify_pl(premises, conclusion)
```

**`logic/fol_verifier.py`**

Implements first-order parsing, normalization, Skolemization, unification, and resolution.

Main interface:

```python
verify_fol(
    premises,
    conclusion,
    max_steps=10000,
    max_clauses=5000,
    timeout_seconds=3
)
```

**`logic/verification_pipeline.py`**

Connects translation, validation, and verification into a unified workflow.

Main interfaces:

```python
validate_translation_result(translation)

run_verification(logic_type, premises, conclusion)

process_query(conversation, logic_type="AUTO")

display_pipeline_result(result)
```

---

# 6. Installation and Setup

## Prerequisites

- Python 3.10 or later. The deep audit used Python 3.12.
- A Groq account, API key, and internet access for live translation. The symbolic engines and offline audit can run without them.

## Step 1: Clone the repository

```bash
git clone https://github.com/Vinay-Manjunath/LLM-to-Logic-Translation-and-Formal-Verification
```

## Step 2: Create a virtual environment

Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

Linux/macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

## Step 3: Install dependencies

```bash
pip install -r requirements.txt
```


## Step 4: Configure the API key

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key
```

The default Groq model is listed below. Set `GROQ_MODEL` to select another model for a separately recorded run.

```text
openai/gpt-oss-120b
```

Never commit your API key to GitHub.

Add the following to `.gitignore`:

```gitignore
.env
venv/
__pycache__/
*.pyc
.pytest_cache/
```

---

# 7. Running the Project

Run commands from the directory containing this README. For the quickest start, see [the submission guide](SUBMISSION.md).

```bash
# Offline demo with reviewed inputs and offline verification
python demo.py
python inference.py --formal PL
python test_pl_verifier.py
python test_fol_verifier.py
python testing/run_all.py

# Natural-language translation with Groq configured
python inference.py
python -m logic.verification_pipeline
python test_llm.py
python test_pipeline.py
python testing/translation_audit.py --live --output testing/results/translation_live.json
```

`inference.py` accepts interactive input. The interactive English modes show suggested formulas for approval and offer manual verification if a draft is declined or translation fails. Run the direct PL or FOL modes to verify your own inputs without Groq. The module command runs a fixed live example. The key-free demo uses reviewed fixture replies through the production verifier and marks the transport as offline. Install the optional requirements in `testing/requirements.txt` to include SymPy, PySAT MiniSat22, and Hypothesis in the offline audit. The runner uses `testing/results/` for new evidence.

---

# 8. Supported Logical Languages

## 8.1 Propositional Logic

Propositional Logic represents statements as propositions that can be either true or false.

For example:

- P: It is raining.
- Q: The ground is wet.

The statement:

"If it rains, the ground becomes wet."

Can be represented as:

```text
P -> Q
```

### Supported operators

| Operator | Meaning | Example |
|---|---|---|
| `!` | Negation | `!P` |
| `&` | Conjunction | `P & Q` |
| `\|` | Disjunction | `P \| Q` |
| `->` | Implication | `P -> Q` |
| `<->` | Biconditional | `P <-> Q` |

Parentheses can be used to group expressions.

Example:

```text
((P & Q) -> R)
```

The verifier uses uppercase single-letter proposition symbols.

## 8.2 First-Order Logic

First-Order Logic extends propositional reasoning by introducing:

- Objects.
- Predicates.
- Relations.
- Variables.
- Constants.
- Universal quantification.
- Existential quantification.
- Function terms.

### Quantifiers

| Symbol | Meaning | Syntax |
|---|---|---|
| Universal | For every object | `forall x (...)` |
| Existential | There exists an object | `exists x (...)` |

### Example

Natural language:

"Every human is mortal."

FOL:

```text
forall x (Human(x) -> Mortal(x))
```

Natural language:

"Socrates is human."

FOL:

```text
Human(Socrates)
```

Conclusion:

```text
Mortal(Socrates)
```

The verifier establishes the conclusion using universal instantiation and resolution.

### Example with multiple predicates

```text
forall x (
    (Human(x) & Intelligent(x))
    -> Rational(x)
)
```

This expresses that every individual who is human and intelligent is rational.

### Function terms

The parser supports function terms as part of FOL expressions, subject to the verifier's supported inference operations.

---

# 9. Inference and Verification Algorithms

This section describes the formal reasoning techniques implemented in the project.

## 9.1 Propositional Logic: SAT-based Entailment

The PL verifier uses satisfiability checking to determine whether a conclusion follows from a set of premises.

A conclusion C is entailed by premises P1, P2, ..., Pn if:

\[
(P_1 \land P_2 \land \cdots \land P_n)
\land \neg C
\]

is unsatisfiable.

In other words, if there is no possible truth assignment under which all premises are true and the conclusion is false, the conclusion is logically entailed.

### Example: Modus Ponens

Premises:

```text
P -> Q
P
```

Conclusion:

```text
Q
```

Negate the conclusion:

```text
!Q
```

The verifier checks:

```text
(P -> Q) & P & !Q
```

This formula is unsatisfiable.

Therefore:

```text
ENTAILED
```

### CNF Conversion

The verifier converts formulas into Conjunctive Normal Form.

CNF is a conjunction of clauses, where each clause is a disjunction of literals.

Example:

```text
(P -> Q) & P
```

After implication elimination:

```text
(!P | Q) & P
```

The resulting clauses are:

```text
(!P | Q)
(P)
```

### Tseitin Transformation

Tseitin transformation introduces auxiliary variables and asserts the encoded root. Each original satisfying assignment extends to a satisfying CNF assignment. Projection onto the original variables recovers the original models. The native implication and biconditional gates keep clause count linear in the number of syntax-tree connectives.

### DPLL Algorithm

The solver uses the Davis-Putnam-Logemann-Loveland algorithm.

Its main operations are:

**1. Unit propagation**

If a clause contains only one unassigned literal, that literal must be true.

Example:

```text
(P)
(!P | Q)
```

Since P is true, Q must also be true.

**2. Pure literal elimination**

If a variable occurs with only one polarity in the remaining clauses, it can be assigned the corresponding truth value.

**3. Branching**

The solver chooses an unassigned variable and explores possible truth assignments.

**4. Backtracking**

If a branch produces a conflict, the solver backtracks and explores another assignment.

**5. Satisfiability determination**

If a consistent assignment satisfies all clauses, the formula is satisfiable. If all branches fail, it is unsatisfiable.

---

## 9.2 First-Order Logic: Resolution-based Theorem Proving

First-Order Logic requires additional processing because predicates can contain variables, constants, and function terms.

The verifier uses resolution-based refutation.

To establish:

\[
P_1,P_2,\ldots,P_n \models C
\]

it attempts to prove that:

\[
P_1\land P_2\land\cdots\land P_n\land\neg C
\]

is unsatisfiable.

If resolution derives the empty clause, the original conclusion is entailed.

### FOL preprocessing pipeline

The verifier applies the following transformations:

**1. Implication elimination**

Removes implications and biconditionals.

\[
P\rightarrow Q
\]

becomes:

\[
\neg P\lor Q
\]

**2. Negation Normal Form**

Moves negations inward until they apply directly to predicates.

Example:

\[
\neg\forall x\,P(x)
\]

becomes:

\[
\exists x\,\neg P(x)
\]

**3. Standardization apart**

Renames bound variables to avoid accidental variable collisions between formulas.

**4. Skolemization**

Eliminates existential quantifiers using Skolem constants or Skolem functions.

Example:

\[
\exists x\,Human(x)
\]

becomes:

\[
Human(c)
\]

where \(c\) is a new Skolem constant.

For an existential variable depending on a universally quantified variable, a Skolem function is introduced.

**5. CNF conversion**

Transforms the formulas into a conjunction of clauses.

**6. Resolution**

Finds complementary literals and derives new clauses.

### First-Order Unification

Unification finds substitutions that make two logical expressions identical.

Example:

```text
Human(x)
Human(Socrates)
```

The unifier is:

```text
x = Socrates
```

Another example:

```text
Knows(x, y)
Knows(John, Mary)
```

The resulting substitution is:

```text
x = John
y = Mary
```

The verifier uses an occurs check to prevent invalid cyclic substitutions.

### Binary Resolution

Consider:

```text
!Human(x) | Mortal(x)
Human(Socrates)
```

The complementary literals are:

```text
!Human(x)
Human(Socrates)
```

Using the substitution:

```text
x = Socrates
```

The resulting resolvent is:

```text
Mortal(Socrates)
```

Resolution continues until the empty clause is derived or the configured search limits are reached.

### Empty Clause

The empty clause is represented as:

```text
□
```

It represents a contradiction.

If the verifier derives it after adding the negated conclusion to the premises, the original conclusion is proven.

---

# 10. Examples

The following examples demonstrate end-to-end natural-language inference.

## Example 1: Propositional Logic — Modus Ponens

**Input**

```text
If it rains, the ground becomes wet.

It is raining.

Will the ground become wet?
```

**Expected translation**

Propositions:

```text
P = It rains
Q = The ground is wet
```

Premises:

```text
P -> Q
P
```

Conclusion:

```text
Q
```

**Expected verification result**

```text
Status: ENTAILED
```

Explanation:

Since P implies Q and P is true, Q necessarily follows.

---

## Example 2: Propositional Logic — Disjunctive Syllogism

**Input**

```text
Either the primary server or the backup server is active.

The primary server is not active.

Is the backup server active?
```

**Expected translation**

```text
P = The primary server is active
B = The backup server is active
```

Premises:

```text
P | B
!P
```

Conclusion:

```text
B
```

**Expected verification result**

```text
Status: ENTAILED
```

Explanation:

If at least one server is active and the primary server is not active, the backup server must be active.

---

## Example 3: Propositional Logic — Affirming the Consequent

**Input**

```text
If the alarm is triggered, the security lights turn on.

The security lights are on.

Was the alarm necessarily triggered?
```

**Expected translation**

```text
A = Alarm is triggered
L = Security lights are on
```

Premises:

```text
A -> L
L
```

Conclusion:

```text
A
```

**Expected verification result**

```text
Status: UNKNOWN
```

Explanation:

The lights may have been activated for another reason. The premises do not establish that the alarm was triggered.

---

## Example 4: First-Order Logic — Universal Modus Ponens

**Input**

```text
Every human is mortal.

Socrates is human.

Is Socrates mortal?
```

**Expected translation**

Premises:

```text
forall x (Human(x) -> Mortal(x))
Human(Socrates)
```

Conclusion:

```text
Mortal(Socrates)
```

**Expected verification result**

```text
Status: ENTAILED
```

Explanation:

The universal rule applies to Socrates because Socrates is human.

---

## Example 5: First-Order Logic — Existential Witness

**Input**

```text
Every student who studies diligently passes the examination.

Alice is a student and studies diligently.

Does there exist a student who passes the examination?
```

**Expected translation**

Premises:

```text
forall x (
    (Student(x) & StudiesDiligently(x))
    -> PassesExam(x)
)

Student(Alice)

StudiesDiligently(Alice)
```

Conclusion:

```text
exists x (Student(x) & PassesExam(x))
```

**Expected verification result**

```text
Status: ENTAILED
```

Explanation:

Alice satisfies both the student and diligent-study conditions. Therefore, Alice is a witness for the existential conclusion.

---

## Example 6: First-Order Logic — Multiple Predicates and Relations

**Input**

```text
Every teacher who mentors a student helps that student.

Every student who receives help improves.

Dr Smith mentors John.

John is a student.

Does John improve?
```

**Expected translation**

Premises:

```text
forall x forall y (
    (Teacher(x) & Student(y) & Mentors(x,y))
    -> Helps(x,y)
)

forall x forall y (
    (Student(y) & Helps(x,y))
    -> Improves(y)
)

Teacher(Smith)

Student(John)

Mentors(Smith,John)
```

Conclusion:

```text
Improves(John)
```

**Expected verification result**

```text
Status: ENTAILED
```

Explanation:

Dr Smith is a teacher who mentors John, so John receives help. Since John is a student who receives help, John improves.

---

## Example 7: First-Order Logic — Insufficient Information

**Input**

```text
Every bird can fly.

Tweety is an animal.

Can Tweety fly?
```

**Expected translation**

Premises:

```text
forall x (Bird(x) -> CanFly(x))
Animal(Tweety)
```

Conclusion:

```text
CanFly(Tweety)
```

**Expected verification result**

```text
Status: UNKNOWN
```

Explanation:

The premises do not establish that Tweety is a bird. Being an animal alone is insufficient to infer that Tweety can fly.

---

## Example 8: Complex FOL — Multi-Level Conditional Inference

**Input**

```text
Whosoever, being possessed of the faculty of reason, apprehends the distinction between truth and falsehood, and does not wilfully forsake the dictates of sound judgement, shall be among those rational beings whose conduct is governed by reason.

Socrates is rational, apprehends the distinction between truth and falsehood, and does not wilfully forsake sound judgement.

May it be concluded that Socrates' conduct is governed by reason?
```

**Expected translation**

```text
forall x (
    (Rational(x) &
     DistinguishesTruth(x) &
     ObservesJudgement(x))
    -> ConductGovernedByReason(x)
)

Rational(Socrates)

DistinguishesTruth(Socrates)

ObservesJudgement(Socrates)
```

Conclusion:

```text
ConductGovernedByReason(Socrates)
```

**Expected verification result**

```text
Status: ENTAILED
```

This example demonstrates inference from multiple predicates in a universal conditional rule.

---

## Example 9: Complex FOL — Nested Relations and Existential Conclusions

**Input**

```text
Every sovereign who entrusts the administration of justice to a magistrate who is both impartial and learned shall ensure that every subject whose cause is heard by that magistrate receives a judgement founded upon the principles of justice.

Every magistrate who is learned and impartial is one whom at least one subject trusts.

King Arthur entrusts the administration of justice to Sir Galahad, who is both learned and impartial.

Sir Galahad hears the cause of a subject named Percival.

Does it follow that Percival receives a just judgement and that at least one subject trusts Sir Galahad?
```

**Expected translation**

Representative premises:

```text
forall x forall y forall z (
    (Sovereign(x) &
     EntrustsJustice(x,y) &
     Magistrate(y) &
     Learned(y) &
     Impartial(y) &
     Subject(z) &
     HearsCause(y,z))
    -> ReceivesJustJudgement(z)
)

forall x (
    (Magistrate(x) &
     Learned(x) &
     Impartial(x))
    -> exists y (
        Subject(y) & Trusts(y,x)
    )
)

Sovereign(Arthur)

EntrustsJustice(Arthur,Galahad)

Magistrate(Galahad)

Learned(Galahad)

Impartial(Galahad)

Subject(Percival)

HearsCause(Galahad,Percival)
```

Conclusions:

```text
ReceivesJustJudgement(Percival)

exists x (Subject(x) & Trusts(x,Galahad))
```

**Expected verification result**

```text
Status: ENTAILED
```

Both conclusions follow from the premises.

---

# 11. Understanding Verification Results

The system uses verification statuses to communicate the outcome of reasoning.

| Status | Meaning |
|---|---|
| `ENTAILED` | The conclusion logically follows from the premises. |
| `CONTRADICTED` | The implementation identifies the conclusion as contradicted. |
| `UNKNOWN` | PL found models for both query polarities. FOL found no decisive refutation within its search. |
| `INCONSISTENT_PREMISES` | The premises themselves are inconsistent. |

### Important distinction

For First-Order Logic, failure to derive the empty clause does not prove that the conclusion is false.

First-order resolution is a semi-decision procedure: it can establish entailment when a refutation is found, but it may not terminate when a conclusion is not entailed.

Therefore, `UNKNOWN` must not be interpreted as `CONTRADICTED`.

FOL reports each premise, entailment, and contradiction check under `resolution.checks`. Outcomes identify refutation, exhausted search, or the specific resource limit. `premises_consistent` is null when the engine has no certificate of consistency. The pipeline also reports `CLARIFICATION_REQUIRED`, `UNSUPPORTED_INPUT`, and `VERIFICATION_INCONCLUSIVE` when applicable. A translation marked structurally valid still requires semantic review.

Inconsistent premises have their own verdict because classical logic permits arbitrary conclusions from a contradiction.

---

# 12. Proof Traces and Explainability

A major feature of this project is the ability to inspect how the verification engine reaches its result.

Instead of returning only a final Boolean result, the verifiers record important internal reasoning steps.

## 12.1 Propositional Logic Trace

The DPLL solver records events such as:

```text
dpll_call
unit_propagation
pure_literal
branch_decision
conflict
backtrack
branch_exhausted
satisfiable_branch
satisfiable
unsatisfiable
```

Example:

```text
Formula:
(P -> Q) & P & !Q

CNF:
(!P | Q)
(P)
(!Q)

Trace:

1. DPLL called.
2. Unit propagation assigns P = True.
3. Unit propagation assigns Q = True.
4. Clause (!Q) produces a conflict.
5. The branch is exhausted.
6. No satisfying assignment exists.

Result:
UNSATISFIABLE
```

## 12.2 First-Order Logic Trace

The FOL verifier records preprocessing and resolution operations, including:

- Parsing.
- Implication elimination.
- NNF conversion.
- Variable standardization.
- Skolemization.
- CNF conversion.
- Initial clauses.
- Complementary literal selection.
- Unification substitutions.
- Derived resolvents.
- Factoring.
- Empty-clause derivation.

Example:

```text
Premises:

forall x (Human(x) -> Mortal(x))
Human(Socrates)

Conclusion:

Mortal(Socrates)
```

After adding the negated conclusion:

```text
!Mortal(Socrates)
```

Clauses:

```text
1. !Human(x) | Mortal(x)
2. Human(Socrates)
3. !Mortal(Socrates)
```

Resolution:

```text
Resolve clauses 1 and 2:

Substitution:
x = Socrates

Derived clause:
Mortal(Socrates)
```

Next:

```text
Resolve:

Mortal(Socrates)
!Mortal(Socrates)

Derived clause:
□
```

Final result:

```text
ENTAILED
```

The empty clause establishes that the premises together with the negated conclusion are inconsistent.

---

# 13. Testing

Run `python testing/run_all.py` for the offline case repository, mathematical and differential tests, isolated mutation testing, and mocked provider integration. The optional packages are pinned in `testing/requirements.txt`. The runner exits unsuccessfully if a case fails. It records skipped cases separately. The current run passes all executed checks. The revised FOL search matches all 800 reference verdicts at the original 500-step budget. The report records the earlier mismatches and two independently seeded follow-up comparisons.

See [the deep testing report](DEEP_TESTING_REPORT.md), [the case repository](testing/results/cases.json), and [the worked mathematical evidence](testing/MATHEMATICAL_VALIDATION.md). The uploaded historical `evaluation_report.json` and `evaluation_results.csv` contain verdict agreement from November 22, 2026. The annotated translation benchmark is in `testing/translation_benchmark.json`.

---

# 14. Limitations

The system is a prototype combining LLM-based translation with symbolic theorem proving. Its results depend on the correctness of the translated logical representation and the capabilities of the underlying verifier.

Current limitations include:

1. **Translation ambiguity:** Natural-language statements may have multiple valid logical interpretations. The translator must identify and handle such ambiguity.

2. **Translation correctness:** A formal verifier proves conclusions from the supplied formulas, not directly from the original English statements. An incorrect translation can produce an incorrect interpretation of the original question.

3. **First-order termination:** Resolution may fail to terminate for some non-entailed queries. Step and clause limits are used to constrain the search.

4. **Equality reasoning:** Identity and equality are unsupported in both the translator and first-order verifier.

5. **Domain assumptions:** The logical representation must explicitly encode relevant facts and assumptions. The verifier does not automatically introduce real-world knowledge.

6. **LLM API dependency:** Natural-language translation requires access to the configured LLM API. The symbolic verification engines can operate independently when given valid logical formulas.

7. **Supported syntax:** The parser accepts a defined subset of PL and FOL syntax. Arbitrary mathematical or natural-language notation is not guaranteed to be supported.

---

# 15. Future Improvements

Potential extensions include:

- Improved translation validation and automatic schema repair.
- Better detection and resolution of natural-language ambiguity.
- Clause deduplication and subsumption in FOL resolution.
- Set-of-support resolution strategy.
- Resolution indexing to reduce unnecessary clause comparisons.
- Proof trace minimization.
- Support for equality reasoning through paramodulation.
- Interactive proof visualization.
- More comprehensive benchmark datasets.
- Evaluation of translation accuracy independently from verification accuracy.
- Support for additional logical formalisms.

---

# Conclusion

This project demonstrates a hybrid approach to natural-language reasoning by combining the language understanding capabilities of Large Language Models with the mathematical guarantees of symbolic logic.

The LLM is responsible for translating natural language into formal representations, while independent PL and FOL verification engines determine whether the requested conclusions follow from the premises.

By combining translation, SAT solving, first-order resolution, unification, and proof traces, the system provides a foundation for building more explainable and verifiable AI reasoning applications.

**Core principle: Natural-language understanding through LLMs; logical correctness through formal verification.**
