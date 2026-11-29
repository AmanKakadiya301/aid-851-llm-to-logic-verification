# English-to-logic evaluation

The benchmark contains 100 manually authored reference cases. There are 78 cases with an expected PL translation, 14 unsupported cases, and 8 cases requiring clarification. Every supported case has a symbol map, explicit premises and query, a truth-functional CNF for each formula, an expected verdict, and an interpretation note. The CNFs use full truth-table blocking clauses, so they may be larger than a simplified equivalent CNF. The checker verifies each annotation with an independent truth-table evaluator and replays the supported reference formulas through the project's PL verifier.

## Run the checks

From the project root, run the reproducible offline suite.

```bash
python testing/translation_audit.py
```

To collect actual Groq translations, install the dependencies and configure the project's usual key. Run a few case IDs first to check configuration, then run the whole benchmark. An unmeasured case is recorded as skipped. This command can make 100 provider calls plus any configured retries.

```bash
python testing/translation_audit.py --live --id NL-013 --id NL-018 --output testing/results/translation_smoke.json
python testing/translation_audit.py --live --output testing/results/translation_live.json
```

For exact repeated inputs, add `--repeats 3` to a selected live run. Group comparisons across paraphrases are present for the switch condition and the alarm exception. Repeated trials have separate result IDs. The run records the requested model, temperature, execution date, token and retry settings, benchmark hash, prompt hashes, and call timings. Translation time includes validation and retry overhead. Each provider call is timed separately.

## Review symbol meanings before reporting fidelity

The evaluator automatically aligns symbols when their descriptions match after case, whitespace, and punctuation normalization. Synonyms such as “the lamp is lit” and “the lamp is on” may need review. Unresolved meanings have their own count. They do not enter the semantic-equivalence denominator.

A reviewed mapping uses benchmark case IDs as keys. Within a case, each key is a symbol returned by the model and each value is the corresponding benchmark symbol. Use JSON `null` if a reviewer confirms that a returned atom has no grounded meaning in the case. For example, if the two descriptions refer to the benchmark's A and B, a mapping file can contain `{"NL-013":{"X":"A","Y":"B"}}`.

For offline regrading, save a JSON object mapping benchmark IDs to the returned translation objects. The command below uses those captured objects and the reviewed mappings.

```bash
python testing/translation_audit.py --payloads responses.json --alignments mappings.json --output testing/results/translation_reviewed.json
```

## Interpret the metrics

- **Exact formula match** compares the literal formula sequence after removing whitespace. Harmless symbol renaming, parenthesization differences, and reordered premises can reduce this figure.
- **Semantic equivalence** compares the joint premises and the conclusion separately across all assignments after grounding the symbol meanings. Failure records an assignment and the component that disagreed. An individual premise-alignment diagnostic helps identify redundant or inconsistent premise sets where joint equivalence can conceal a local change.
- **Operator inventory** compares the syntactic count of each operator in premises and the conclusion. An equivalent rewriting can legitimately change this inventory. Use the equivalence metric to evaluate the resulting meaning.
- **Reference verdict agreement** tests whether the translation gives the annotated verdict using the independent evaluator. It can hold even when the translation changes the meaning.
- **Unsupported and clarify** measure whether the translator abstains as expected. The current contract allows the status `ambiguous` for some unsupported interpretations. The evaluator requires a warning and records the actual returned status.
- **Invalid translations and request failures** are tracked separately when the available response lets the evaluator distinguish them. A provider or retry exception prevents grading the returned logic. Raw failed attempts are not exposed by the production translator.
- **Offline adversarial checks** exercise captured-style JSON using semantic changes, invented declarations, wrong subjects, malformed formulas, unsupported inputs, and repeated paraphrases. These fixtures do not establish how often a live model exhibits those behaviors.

The checked-in results include offline measurements only. The actual Groq accuracy and repeatability figures remain unmeasured.
