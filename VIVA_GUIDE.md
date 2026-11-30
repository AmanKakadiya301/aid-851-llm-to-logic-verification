# AID 851 viva guide: from zero to the project

This guide follows the code and saved results in this repository. Start with the offline demo, then explain one result at each stage. The final report is `MR_Report.pdf` and the 50-case evidence is in `benchmark_results/`.

For structured practice, open `viva/MR_Viva_Prep.html` in a browser. It contains 120 questions across 15 sections with examiner follow-ups, common mistakes, search and local study progress. Its source questions are in `viva/questions.json`.

## 1. The problem and the idea

A language model can turn English into a logical formula, but a fluent answer can still contain a wrong inference. Our approach asks the model to propose a formalization and lets a separate program check the consequence. The user can review the proposed formulas. The formal verifier proves statements about those formulas. Translation fidelity is a separate concern.

Example: “If the alarm sounds, the light is on. The light is on. Did the alarm sound?” Let `A` mean alarm and `L` mean light. The premises are `A -> L` and `L`. The query is `A`. The assignment `A=False, L=True` makes both premises true and the query false. So the answer is `UNKNOWN`. The light could have another cause.

## 2. Where the data and ideas came from

- The project was motivated by the AID 851 Machine Reasoning coursework and the need to test natural-language conclusions with explicit logic.
- The 50 English evaluation cases are the team's authored benchmark in `test_evaluation.py`. The archived responses, labels, timings, and model configuration are in `benchmark_results/`.
- The offline audit uses hand-written examples, generated formulas, fixed random seeds, independent truth-table checks, and other solver comparisons. Read `testing/results/summary.json` and `testing/results/cases.csv` for exact counts and cases.
- The report cites Logic-LM, Faithful Chain-of-Thought, and PAL as related work on combining language models with executable reasoning. DPLL and resolution are established symbolic methods, not inventions of this team.

Do not describe `GOLD_REFERENCE` as a model result. It is the authored answer key. Do not call generated offline cases independent English examples.

## 3. Logic basics

- A proposition is a statement that is either true or false, such as `A`.
- `!A` means not A. `A & B` means both. `A | B` means at least one. `A -> B` means if A then B. `A <-> B` means both directions.
- `A -> B` is false only when A is true and B is false. It is equivalent to `!A | B`.
- A set of formulas is satisfiable if at least one assignment makes all of them true. A contradiction is unsatisfiable.
- Premises `P` entail conclusion `C` when **no** assignment can satisfy `P & !C`. This is the mathematical basis of the verifier.
- A counterexample to entailment is an assignment making every premise true and the conclusion false. It is evidence against the inference, not necessarily against the premises.

Useful fallacies: `A -> B, B` does not prove `A` (affirming the consequent). `A -> B, !A` does not prove `!B` (denying the antecedent). The tests in `testing/practical_workflow.py` cover both.

## 4. What CNF and SAT do

CNF is an AND of clauses, where each clause is an OR of literals. For example, `(A | !B) & (!A | C)` is CNF. A SAT solver searches for an assignment satisfying all clauses. The PL engine parses a formula, encodes it in CNF, then runs DPLL. DPLL propagates forced literals, notices conflicts, and branches when necessary.

Tseitin encoding introduces helper variables for subformulas. It keeps the number of clauses manageable. The correct property is **equisatisfiability**: the original formula is satisfiable exactly when the encoded clauses are satisfiable. Helper variables make direct truth-table equality over all variables the wrong test. The audit checks whether each assignment to original variables extends to a satisfying helper assignment exactly when the original formula is true.

For entailment, run SAT on `P & !C`. UNSAT proves `C` follows from `P`, provided the premises are consistent. If SAT, the model is a counterexample. The implementation checks consistency separately so contradictory premises receive `INCONSISTENT_PREMISES` rather than a misleading ordinary entailment verdict.

## 5. First-order logic basics

Propositional symbols represent whole statements. First-order logic can represent objects and relations. `Human(Socrates)` names a property of one object. `forall x (Human(x) -> Mortal(x))` says every human is mortal. `exists x Human(x)` says at least one human exists.

The FOL engine parses, removes implications, pushes negation inward, standardizes bound variables, Skolemizes existential quantifiers, converts to clauses, unifies compatible terms, and applies resolution. To prove `Mortal(Socrates)` from the universal rule and `Human(Socrates)`, it adds `!Mortal(Socrates)` and derives the empty clause.

Separate existential statements require separate fresh witnesses. `exists x P(x)` and `exists y !P(y)` can both be true when they describe different objects. Reusing a shared witness would create a false contradiction. Equality reasoning is outside this solver. Resolution has search limits, so lack of a refutation may be inconclusive.

## 6. Architecture and normal execution

1. `inference.py` accepts English or user-entered formulas. `demo.py` replays reviewed examples without an API key.
2. `llm/translator.py` calls Groq for English input and validates the returned JSON, formula syntax, declared symbols, limits, and unsupported cases.
3. The interactive path displays the model's proposed formulas for human review. The manual path skips the provider.
4. `logic/verification_pipeline.py` selects PL or FOL and handles invalid input, provider failures, and an inconclusive search.
5. `logic/pl_verifier.py` supplies parsing, Tseitin CNF, DPLL, verdicts, traces, and PL counterexample assignments. `logic/fol_verifier.py` supplies quantified parsing, Skolemization, unification, and resolution.

The top-level result describes the pipeline. The nested `verification.status` is the logical verdict. `translation.fidelity_verified=False` means syntax validation does not prove the model preserved the English meaning.

## 7. What the verdicts mean

| Verdict | Practical meaning |
| --- | --- |
| `ENTAILED` | The premises force the query. |
| `CONTRADICTED` | The premises force the negation of the query. |
| `INCONSISTENT_PREMISES` | The premises cannot all hold together. |
| `UNKNOWN` | PL has a model for each side, or FOL search has not established either side. Inspect the reason and limits. |

An invalid formula or failed translation should stop before the verifier returns a logical verdict.

## 8. Results you can defend

The archived 50-case Groq benchmark used `openai/gpt-oss-120b`. Direct LLM answers and the full pipeline both matched 47/50 labels, or 94%. Direct calls averaged 2.34 seconds, and the complete pipeline averaged 12.41 seconds. This run does not demonstrate an overall accuracy gain. The extra value is inspectable formulas and checkable solver evidence. Case-by-case, the full pipeline fixed one direct-LLM miss and lost one case when translation failed.

The offline audit reports 3,481 executed checks passed, zero failed, and 106 skipped. It tests the logic and simulated integration paths. It is not 3,481 live Groq translations. Some live translation tests were skipped without credentials. The 12-case root evaluation JSON/CSV belongs to a separate run.

The FOL ablation compares four search settings on the same 2,400 generated unary cases at the same 500-step limit. Baseline matched 2,359; shorter-clause scheduling matched 2,392; redundancy checking matched 2,387; both matched 2,400. The PL ablation shows 36,856 clauses with rewrite-first encoding versus 49 with direct-gate encoding for 12 chained biconditionals. These are controlled symbolic-engine experiments, not an LLM-only versus verifier ablation.

## 9. Limitations and honest answers

- English can be ambiguous. A correct proof about an incorrect translation does not answer the original question.
- The archived benchmark has 50 selected cases. Equal overall verdict accuracy and higher pipeline latency limit claims of empirical superiority.
- The benchmark's automated reasoning judge covers only a subset of explanations, so its partial scores are not a 50-case human audit.
- FOL search can stop at resource limits. Equality and some temporal or other unsupported language need clarification or rejection.
- A proof trace is about the formalized input. The user should inspect symbol meanings, especially for `if`, `only if`, quantifier scope, and pronouns.

## 10. Three-minute demonstration

Run `python3 demo.py`. Explain the entailment example with `P & !C` being UNSAT. Explain the alarm counterexample by checking `A=False, L=True` yourself. Explain the Socrates example using universal instantiation and refutation. Then point to `benchmark_results/benchmark_summary.json` and say the two workflows tied on verdict accuracy, while verification produced inspectable evidence at a latency cost.

If Groq is rate-limited or unavailable, run `python3 inference.py --formal PL`. Enter premises `A -> L` and `L`, type `END`, then enter conclusion `A`. Show the returned model. For FOL, use `python3 inference.py --formal FOL` and the Socrates formulas. See `SUBMISSION.md` for the exact commands.

## 11. Questions to practice aloud

1. Why use SAT rather than ask the LLM for the final answer? Explain checkable logical consequence and the separate translation risk.
2. Why add the negation of the conclusion? Explain proof by contradiction through unsatisfiability.
3. What is the difference between CNF equivalence and Tseitin equisatisfiability? Explain the helper variables.
4. What does a counterexample prove? Check every premise and falsify the conclusion under one assignment.
5. Why is `A -> B, B therefore A` invalid? Give `A=False, B=True`.
6. What are Skolemization and unification? Give one fresh existential witness and one ground substitution.
7. Why might FOL return `UNKNOWN`? Explain bounded search and the absence of a refutation.
8. Did your verifier beat direct LLM accuracy? Answer no for the archived 50 cases; both were 47/50.
9. Why is the project still useful? Show reviewable formulas, checked inferences, and counterexamples.
10. What was independently tested? Explain truth tables, SAT comparisons, metamorphic properties, regression tests, and the finite-model FOL reference within its tested scope.

Practice each answer in two sentences, then expand only if the examiner asks for detail.
