# AID 851 ablation results

## First-order search

The experiment varied two search heuristics independently. Clause scheduling preferred short clauses or used arrival order. Redundancy checking skipped an exact literal-set superset of a known clause or removed only exact duplicates. All other logic and resource limits stayed fixed. Each variant was run on the same 2,400 quantified unary cases with the same finite-model reference and 500 resolution steps per check.

| Configuration | Seed 20261123 | Seed 20261124 | Seed 20261125 | Total matches | Mismatches |
|---|---:|---:|---:|---:|---:|
| Neither | 784/800 | 791/800 | 784/800 | 2,359 | 41 |
| Shorter clauses only | 797/800 | 800/800 | 795/800 | 2,392 | 8 |
| Exact literal-set subsumption only | 796/800 | 798/800 | 793/800 | 2,387 | 13 |
| Both | 800/800 | 800/800 | 800/800 | 2,400 | 0 |

Each change helped on its own. Together they recovered all 41 baseline mismatches in this corpus.

## Propositional encoding

Both encodings used the same parser and DPLL solver and passed all 196 original-assignment projection checks per variant. The ablation changed whether implications and biconditionals were rewritten before encoding or encoded directly.

| Chained biconditionals | Rewrite-first clauses | Direct-gate clauses |
|---|---:|---:|
| 4 | 136 | 17 |
| 8 | 2,296 | 33 |
| 12 | 36,856 | 49 |

For eight biconditionals, median DPLL time was 125.34 ms with rewriting and 0.082 ms with direct gates across seven local repetitions. No DPLL timing was collected for the 12-gate case. The implication-only controls gave the same clause counts in both variants.

## Reproduce

    python -m testing.ablation_fol
    python -m testing.ablation_pl

The ablations were run separately from the 3,481-test offline audit. These experiments address the symbolic backends. They do not measure live Groq translation or compare an LLM-only answerer with the full system.
