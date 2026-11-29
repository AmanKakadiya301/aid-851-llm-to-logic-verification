# AID 851 deep testing report

**Project** · LLM-to-Logic Translation and Formal Verification  
**Review date** · November 23, 2026, India Standard Time  
**Team** · MT2025058 Kakadiya Aman Jitendrabhai · MT2025063 Kashyap Samitbhai Dhameliya · MT2025068 M Vinay · MT2025090 Prasanna Kumar M

## Release assessment

The revised propositional engine passed the tested CNF, SAT, entailment, metamorphic, and counterexample checks. The original FOL witness-collision defects were reproduced and corrected. The first audit exposed verdict gaps under bounded search. Prioritizing short clauses and skipping clauses that contain an already known clause resolved the observed gaps while preserving the search limits. Live semantic translation accuracy remains unmeasured. The PL engine and the offline pipeline with captured fixtures are ready to demonstrate. The final project report and viva should describe FOL as a bounded, equality-free refutation engine and show the LLM translation separately from the solver verdict.

The starting archive SHA-256 was `888bca17459055617f3afaeac9810096e2fca5b37853a85bd6067bae89460ae9`. The original ZIP and its November 22 evaluation files were preserved. The historical evaluation measured 12/12 expected end-to-end verdicts and a 4.57 s mean pipeline time. The historical rows lack translation references and separate provider timing.

## Final execution summary

The [case repository](testing/results/cases.json) records unique IDs, inputs, expected and actual results, explanations for failures and skips, and available counterexamples. The [CSV export](testing/results/cases.csv) contains the same core fields. Executed counts include passes and failures. Property runs and concurrency scenarios each count as test rows even when they evaluate many inputs internally.

| Testing category | Executed | Passed | Failed | Skipped |
|---|---:|---:|---:|---:|
| API Testing | 16 | 16 | 0 | 1 |
| CNF Testing | 1,239 | 1,239 | 0 | 0 |
| Counterexample Testing | 2 | 2 | 0 | 0 |
| Differential Testing | 1,476 | 1,476 | 0 | 0 |
| Entailment Testing | 14 | 14 | 0 | 0 |
| Integration Testing | 15 | 15 | 0 | 1 |
| Mathematical Correctness | 26 | 26 | 0 | 0 |
| Mutation Testing | 9 | 9 | 0 | 0 |
| Performance Testing | 57 | 57 | 0 | 0 |
| Property-Based Testing | 401 | 401 | 0 | 0 |
| Regression Testing | 28 | 28 | 0 | 0 |
| SAT Testing | 7 | 7 | 0 | 0 |
| Security Testing | 19 | 19 | 0 | 1 |
| Translation Testing | 127 | 127 | 0 | 102 |
| Unit Testing | 45 | 45 | 0 | 0 |
| Unsatisfiable Core Testing | 0 | 0 | 0 | 1 |
| **Total** | 3,481 | 3,481 | 0 | 106 |

The case repository contains **3,587** rows.

## Mathematical and differential validation

- **Systematic PL.** Generated all 1,239 ordered syntax trees over three atoms with one through five nodes, including `!`, `&`, `|`, `->`, and `<->`. Independently evaluated each formula on all assignments to its occurring atoms, totaling 5,262 original valuations. Compared parsed PL with the generated AST, independently distributed CNF with the source truth table, and projected production Tseitin CNF onto the original variables. Solver SAT outcomes agreed on the systematic set.
- **Tseitin projection.** For each small test assignment, fixed original variables and checked whether an extension to auxiliary variables satisfies the asserted clauses. Direct distribution was checked for ordinary equivalence. Stress CNFs were serialized and reparsed as DIMACS before repeated solving. Larger distribution cases used structural checks and concrete true and false assignments within the configured test limits.
- **Differential SAT.** Compared the same set of 72 formulas with independent Davis–Putnam elimination, SymPy `dpll2`, and PySAT MiniSat22. Each implementation agreed with the separate truth-table outcome on **46 SAT and 26 UNSAT** cases. These 216 comparisons are reported separately from the systematic corpus.
- **Metamorphic and property tests.** Covered commutativity, idempotence, De Morgan's laws, implication and biconditional rewrites, contradictions and tautologies, renaming, clause and literal order, duplicate and tautological clauses, redundant and irrelevant premises, and entailment monotonicity with satisfiable expanded premises. Ran 400 reproducible seeded formula, CNF, partial-assignment, and query rows plus a Hypothesis property with 120 generated examples. Seed `8516026` and failing inputs, when applicable, are written with the results.
- **Entailment and counterexamples.** Compared refutation of `P & !C` with the truth-table test of `P -> C`. Exercised standard valid inferences and the fallacies of affirming the consequent and denying the antecedent. The mathematical suite retained and independently checked **88 counterexamples**, including a 26-variable assignment and distinct countermodels obtained by blocking an initial assignment. Contradictory premises have a separate status and cannot supply a counterexample.
- **Restricted FOL.** Used an independent finite-structure evaluator over equality-free formulas with unary predicates `P`, `Q` and a constant `A`. It enumerates 32 structures using one representative for every realized unary type and all interpretations of `A` among those types. This enumeration suffices for the generated unary fragment without equality or counting. It does not establish completeness of the implementation for arbitrary FOL. The fixed engine passed the 345-case regression suite. Of those, 313 were differential cases in this restricted language. A separate binary-relation pass checked 147 cases against all 66 interpretations of one binary relation and two constants on one- and two-element domains. No definitive result conflicted with a witnessed model after the fixes. On the original ZIP, this pass exposed four false verdicts and eight parser crashes. Lack of a small countermodel is inconclusive in the binary fragment.

Worked derivations, including CNF, UNSAT refutation, valid and invalid entailment, a concrete countermodel, and consistency checking, are in [Mathematical validation evidence](testing/MATHEMATICAL_VALIDATION.md).

## First-order search comparison

The first repaired implementation matched 784 of 800 expected verdicts with a 500-step budget. Fifteen of the disagreements were inconclusive searches. The remaining case proved the negation of the query without finding that the premises were themselves inconsistent. A recheck at the standard budget recovered 11 of the 16 disagreements.

The submission version processes shorter clauses earlier and skips a new clause when its set of literals contains an already known clause. It uses the same resolution rules and unchanged search limits. Replaying the original 800 cases now matches every expected verdict. Replaying the original 16 differences at the standard budget also matches every expected verdict.

| Corpus seed | Earlier exact verdicts | Submission exact verdicts | Resolution steps allowed |
|---|---:|---:|---:|
| 20261123 | 784/800 | 800/800 | 500 |
| 20261124 | 791/800 | 800/800 | 500 |
| 20261125 | 784/800 | 800/800 | 500 |

The first row is part of the aggregate. The other 1,600 cases are separate follow-up measurements with independent seeds. The results apply only to the tested fragment and cases. First-order resolution remains bounded and can still report an inconclusive result.

See the [comparison evidence](testing/fol_search_evidence/summary.json) and [current aggregate corpus](testing/results/fol_heldout.json). To reproduce a new corpus, run `python -m testing.fol_heldout --seed 20261124 --output /tmp/fol-seed-20261124.json`.

## Translation fidelity and adversarial English

The [annotated benchmark](testing/translation_benchmark.json) covers **100 English cases**. It contains 78 PL formalizations, 14 unsupported scenarios, and eight requiring clarification. The supported records contain propositions and meanings, reference premises and query, direct CNF, expected verdict, and rationale. The remaining cases carry an expected abstention and rationale. Coverage includes negation and double negatives, conditionals, unless, only if, biconditionals, inclusive and exclusive disjunction, neither/nor, nested conditions, pronouns, distinct subjects, exceptions, contradictory premises, implicit assumptions, temporal language, and quantifiers outside the benchmark's PL mode.

All 78 reference formula sets agreed with the independent truth-table evaluator and the production PL verifier. The other offline tests exercise the grader and supplied fixture responses. Four defective translations still produced the expected verdict. The semantic scorer identified a changed constraint, an omitted premise, a flipped irrelevant fact, or duplicated atom meaning. The benchmark scorer checks exact formula strings, truth-table equivalence after aligning reviewed symbols, operator inventory, invalid syntax, requested abstention, and clarification behavior. Semantically equivalent formulas may have different operator inventories. Synonymous descriptions can require reviewed symbol alignment.

**Live evaluation:** No Groq request was sent. The installed SDK passed preflight far enough to identify that `GROQ_API_KEY` was absent. All 100 model calls and two live paraphrase judgments are skipped. Live structural validity, semantic equivalence, exact-match rate, variable mapping, operator performance, unsupported-input and ambiguity performance, invalid-output rate, repeatability, and latency are **unmeasured**. The configured default model is `openai/gpt-oss-120b` at temperature 0, and the report captures both prompt hashes. The [translation guide](testing/translation_guide.md) explains live evaluation, repeated calls, saved payloads, and manual alignment. A structural success from the pipeline explicitly carries `fidelity_verified=False`.

## Integration, API, and input validation

The mock provider exercised the actual JSON parser, declaration checks, pipeline dispatch, PL and FOL engines, and CLI display. Tests covered authentication failure, timeout, rate limits and bounded retry, transport failure, malformed or empty JSON, missing and wrong-typed fields, formula errors, oversized requests and replies, repeated calls, 32 calls across eight workers, and a real zero-budget SAT timeout. Formula text is tokenized rather than executed. Parser limits, duplicate-key rejection, role separation, and sanitized provider errors were checked with offline fixtures. Unsupported and ambiguous outputs were blocked before verification.

The archive has a CLI and no web front end or HTTP server, so browser-to-backend failure is inapplicable. A mocked model can still emit a syntactically valid mistranslation. The prompt boundary test shows where the input is sent. Provider behavior under an embedded instruction requires a live evaluation, and the application lacks a runtime semantic verifier for English. The audit tested a local copy with synthetic inputs and did not measure production traffic, remote availability, or distributed resource limits.

## Defects and regression record

| Defect in the uploaded project | Root cause and implemented fix | Evidence |
|---|---|---|
| False FOL inconsistency and false entailment | Every formula restarted Skolem numbering, which merged independent witnesses and could collide with user function names. Share a Skolemizer across a refutation and reserve internal symbols outside the input grammar. | Permanent cross-premise, premise-query, user-name collision, and scoped dependency tests pass. |
| FOL parser crash and variable capture | A set lost the outer binding when an inner quantifier used the same name. Generated standardized names could also be captured. Use lexical bindings and reserve generated variables. | Shadowing and capture regressions pass. The original suite also reproduces a false inference of reflexivity from `forall x exists y R(x,y)` under its capture bug. |
| FOL mislabeled premise consistency and resource limits | A failed refutation was presented as consistent. Track each check, report refutation or specific limit, leave consistency unconfirmed without an appropriate certificate, and expose the shared deadline. | Targeted status, CNF, step, clause, and timeout regressions pass. The recorded search comparison preserves the earlier mismatches. |
| Equality accepted by translation and rejected during proof | The prompts and validation allowed a feature outside the proof engine. The prompts request abstention and equality syntax yields an unsupported result. | Standalone and nested equality tests pass. Equality reasoning is still unavailable. |
| Exponential PL biconditional expansion | Encoding revisited both copies of each rewritten operand. Emit native implication and biconditional gates directly into Tseitin CNF. | Two original scaling checks failed. All five revised chain regressions pass. See the measured clause counts below. |
| Translation startup and validation failures | Import-time key requirement prevented offline access. Broad JSON salvage, unmanaged input lengths, and metadata loss obscured failures and semantic review. Load Groq only for live requests, validate complete responses, bound sizes, retain symbol maps, and surface typed statuses. | Offline API, integration, security, and CLI cases pass. Live authentication and fidelity remain unmeasured. |
| Ambiguous README commands and incomplete countermodel display | The documented entry points included files absent from the archive. Update run instructions, display symbol maps and the original-variable countermodel, and label fidelity as pending independent review. | CLI smoke tests and display fixtures pass. |

Of the original 336 FOL test rows that could be replayed unchanged against the ZIP, **46 failed** before repair and all 336 passed afterward. Nine new bounds-related rows brought the revised targeted FOL suite to 345.

## Mutation and scalability

Nine targeted PL source mutations ran in temporary copies in isolated Python processes. They changed an implication connective, reversed implication, removed negation, broke conjunction, dropped the root assertion, flipped UNSAT, changed entailment classification, inverted counterexample bits, or removed one biconditional clause. **9/9 killed, none survived in the final run.** The missing biconditional clause survived the first test probe because that probe only asserted a positive top-level equivalence. Adding a negated equivalence exposed the defect. The score applies to these nine mutations and does not estimate all possible faults.

| Workload | Encoding | Chars | Input atoms | Clauses | Max width | Parse ms | CNF ms | Peak KiB | SAT ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 AND pairs | Tseitin | 115 | 20 | 58 | 3 | 0.021 | 0.006 | 3.41 | 0.255 |
| 10 AND pairs | Direct distribution | 115 | 20 | 1,024 | 10 | 0.021 | 0.118 | 132.78 | 0.908 |
| 12 AND pairs | Tseitin | 139 | 24 | 70 | 3 | 0.025 | 0.007 | 4.85 | 0.352 |
| 12 AND pairs | Direct distribution | 139 | 24 | 4,096 | 12 | 0.025 | 10.629 | 704.58 | 4.024 |
| 40 chained biconditionals | Tseitin | 321 | 5 | 161 | 3 | 0.071 | 0.010 | 7.56 | 0.619 |

The original left-skew biconditional chain produced **136**, **2,296**, and **36,856** clauses at 4, 8, and 12 gates. The revised encoder produced **17**, **33**, and **49**. The 12-gate original measurement covers conversion only.

The benchmark records formula characters, original and encoded variable counts, clauses and maximum width, parse and conversion timings, traced Python conversion allocations, solver timing with tracing, and the sum of these stages. Memory numbers are peaks within Python allocation tracing during conversion and exclude process RSS and native solver memory. Timings are local microbenchmarks and exclude Groq. The 24-variable distributive family illustrates exponential **direct CNF** growth. Tseitin avoids that clause expansion, while DPLL search can still scale exponentially in the worst case. FOL also remains sensitive to resolution search limits.

## Environment, reproduction, and remaining gates

- Run from the project root with Python 3.10 or later. The recorded run used Python **3.12.14** on macOS **27.0.1**, arm64, with PySAT **1.9.dev24**, SymPy **1.14.0**, and Hypothesis **6.170.17**. The offline provider fixtures required no credentials.
- Install the optional pinned packages with `python -m pip install -r testing/requirements.txt`. Run `python testing/run_all.py`. The runner uses subprocess hash seed **137**, rewrites the audit results, and exits with status 1 when strict cases fail. Run the targeted FOL suite by itself with `python -m testing.fol_deep`; rerun the strict held-out test with `python -m testing.fol_heldout`.
- Install `requirements.txt`, configure the Groq credential in the environment or a local ignored `.env`, and run `python testing/translation_audit.py --live --output testing/results/translation_live.json` to evaluate real model outputs. The historical reports are outside that output path.
- An UNSAT core or minimal unsatisfiable subset interface is absent. This audit makes no core or minimality claim. General FOL countermodels, equality, and arbitrary temporal or modal reasoning are also outside the verified scope.
- Live English-to-logic fidelity remains unmeasured. Report first-order results within the stated language and resource limits.
