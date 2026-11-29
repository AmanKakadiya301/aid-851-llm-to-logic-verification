# Mathematical validation evidence

AID 851 · LLM-to-Logic Translation and Formal Verification · November 23, 2026

## What was checked

The propositional suite ran independently of Groq and the display. It used a Boolean evaluator over generated syntax trees, signed-clause evaluation, exhaustive valuation enumeration, and independent DIMACS serialization and parsing. The production parser received the serialized formulas. The expected values came from the generated trees. The DIMACS round-trip exercises the clause representation and independent test serializer because the project has no public DIMACS parser.

The systematic set contains all **1,239 ordered trees of up to five nodes** over `A`, `B`, and `C`, including repeated variables. Negation is unary and conjunction, disjunction, implication, and biconditional are binary. The enumerator visited **5,262 assignments** across the trees. For each assignment it compared the original truth value, parsed tree, implication elimination, direct CNF, and the existential projection of Tseitin CNF. It checked DPLL against satisfiability and checked the returned assignments against both representations. Seven additional parser cases exercised unparenthesized precedence and associativity.

The differential pool contains 72 unique CNFs, including 46 satisfiable and 26 unsatisfiable instances. Each project verdict matched the truth-table oracle and the verdicts from Davis–Putnam variable elimination, SymPy's `dpll2`, and MiniSat22 through PySAT. Hypothesis exercised 120 partial-assignment CNF examples in one test row. The standard-library property runner exercised another 400 individually recorded generated cases. The JSON evidence records dependency versions, seed, execution date, inputs, and outcomes.

## Direct CNF and consistency

For `(A & B) -> C`, eliminate the implication and apply De Morgan's law.

```text
(A & B) -> C
= !(A & B) | C
= !A | !B | C
```

Both forms are false only when `A=True`, `B=True`, and `C=False`. They are equivalent over all eight assignments. A different example, `(A & B) | C`, distributes into `(A | C) & (B | C)`. A true `C` satisfies both clauses. When `C=False`, both clauses require `A=True` and `B=True`.

The set `[A -> B, A]` is **SAT**. The assignment `A=True, B=True` satisfies it. The set `[A -> B, A, !B]` is **UNSAT** because `A` and `!A | B` force `B`, which conflicts with `!B`. When this latter set is used as the knowledge base, the verifier returns `INCONSISTENT_PREMISES` for an arbitrary query. Any classical entailment from inconsistent premises is vacuous and admits no counterexample.

## Tseitin projection for a gate network

Encode `(A & B) | C` with fresh auxiliaries `T` for `A & B` and `U` for `T | C`. The following clauses encode the two equivalences and assert the root.

```text
(!T | A) & (!T | B) & (T | !A | !B)
& (U | !T) & (U | !C) & (!U | T | C)
& U
```

| Original assignment | Original truth value | Satisfying extension |
| --- | --- | --- |
| `A=True, B=False, C=True` | True | `T=False, U=True` |
| `A=True, B=False, C=False` | False | None |
| `A=True, B=True, C=False` | True | `T=True, U=True` |

For any fixed original assignment, the gates force their own truth values. A satisfying extension exists exactly when the original formula is true. The existential projection `exists T,U CNF` is equivalent to the original formula. The unprojected CNF imposes additional gate constraints. For example, the first assignment makes the original formula true even if one arbitrarily sets `U=False`, while the CNF correctly rejects that auxiliary setting.

The production encoder now emits a direct equivalence gate for `R <-> (A <-> B)`. Its four clauses forbid the four inconsistent triples of input and gate value. The suite enumerates each original input assignment and checks whether the emitted gate clauses admit an extension. It repeats the projection check for nested biconditionals.

## Entailment and checked counterexamples

| Premises | Query | Refutation test | Result |
| --- | --- | --- | --- |
| `A -> B, A` | `B` | `(!A | B) & A & !B` is UNSAT | `ENTAILED` |
| `A -> B, B` | `A` | `(!A | B) & B & !A` is SAT | `UNKNOWN` |
| `A -> B, !B` | `!A` | `(!A | B) & !B & A` is UNSAT | `ENTAILED` |
| `A -> B, !A` | `!B` | `(!A | B) & !A & B` is SAT | `UNKNOWN` |

The two fallacies have countermodels. With `A=False, B=True`, `A -> B` is true. That assignment therefore satisfies both premises and falsifies the corresponding query in each fallacy. The test runner separately checks `P -> C` for tautology over all valuations. Its observed truth table agrees with the SAT refutation verdict for every small entailment trial.

For premises `A | !A` and query `B`, both `A=False, B=False` and `A=True, B=False` are counterexamples. The suite obtained one assignment, added a blocker for its value of `A`, and obtained the second assignment. The case repository also retains a complete Boolean assignment for a case using all 26 proposition names. Every captured counterexample includes the independently evaluated premise and query values.

## Growth and hard UNSAT cases

For the disjunction of *k* conjunctions on 2*k* distinct variables, the direct conversion selects one variable from each pair in every resulting clause. This gives 2^*k* width-*k* clauses. Tseitin uses one auxiliary per binary gate, three clauses per AND or OR gate, and one root assertion.

| Pairs | Original variables | Direct clauses | Tseitin clauses | Maximum clause length, direct / Tseitin |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 4 | 4 | 10 | 2 / 3 |
| 4 | 8 | 16 | 22 | 4 / 3 |
| 6 | 12 | 64 | 34 | 6 / 3 |
| 8 | 16 | 256 | 46 | 8 / 3 |
| 10 | 20 | 1,024 | 58 | 10 / 3 |
| 12 | 24 | 4,096 | 70 | 12 / 3 |

The 24-variable example used sampled assignments for equivalence and projection, direct and Tseitin solver comparisons, and verification of satisfying models. Four- and eight-variable examples used every original assignment. At the largest size, Python allocations during conversion were about 614 KB for direct CNF and 5 KB for Tseitin. The exact sample timings and conversion allocations are in `math_results.json`. Timings measure individual operations with DPLL tracing active. Allocation figures come from `tracemalloc` around a separate conversion of the same input and exclude native and whole-process memory. The parsing, conversion, and solver measurements exclude LLM time. These single-process samples characterize the tested inputs and are sensitive to machine load.

| Left-skew biconditional gates | Original ZIP clauses | Repaired clauses |
| ---: | ---: | ---: |
| 4 | 136 | 17 |
| 8 | 2,296 | 33 |
| 12 | 36,856 | 49 |
| 24 | — | 97 |
| 40 | — | 161 |

The original encoder traversed duplicated subtrees created by rewriting biconditionals. The 12-gate original measurement includes conversion only. The repaired path encodes one gate per connective and asserts the root, producing 4*k* + 1 clauses in this family. The five scaling regressions checked the repaired clause counts and checked all 32 truth assignments to the five original atoms.

The native CNF cases also encode the pigeonhole principle for two through six objects, each with one fewer position than objects. Every object must occupy a position and no position can contain two distinct objects. Counting establishes UNSAT independently of the implementation. At six objects, DPLL explored 239 calls on the 81-clause instance, compared with one call on the three-clause two-object instance.

## Supplementary FOL checks for binary relations

The supplementary audit runs 147 cases against an independent model evaluator over every interpretation of one binary predicate and two constants on domains of size one and two. Each case visits 66 interpretations. A satisfying premise interpretation rules out `INCONSISTENT_PREMISES`. An interpretation where the query is false rules out `ENTAILED`. An interpretation where the query is true rules out `CONTRADICTED`. The finite search can falsify proofs. Its lack of a countermodel leaves unrestricted first-order validity open.

The original verifier returned three false entailments, one false contradiction, and eight quantifier-shadowing parser exceptions in this audit. For example, it classified `exists x (exists y (R(x,y)))` as entailing `forall x (exists y (R(x,y)))`. In a domain with objects 0 and 1 and relation `{(1,1)}`, the premise is true and object 0 has no outgoing edge. The repaired verifier produced no verdicts incompatible with the tested interpretations.

Run `python testing/math_fol_relations.py` to reproduce this supplementary pass. Its records include model witnesses and verifier verdicts in `results/fol_binary.json`. The original failures and the archive identity are in `math_fol_binary_baseline_summary.json`.

## Reproduction

From the project root, install the testing dependencies listed in the harness instructions and run `python testing/math_suite.py`. The suite writes `testing/math_results.json` and exits nonzero on a failed check. The optional dependency tests are reported as skipped if the corresponding package is unavailable. The original baseline used `--source` to point to a clean extraction of the submitted ZIP. Its archive hash, measurements, and expected failed scaling checks are in `math_baseline_summary.json`.

The finite exhaustive bounds and the seeded tests provide reproducible evidence for these inputs. General PL correctness still depends on the inference rules, encoding invariants, and sound solver implementation.
