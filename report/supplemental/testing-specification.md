# 6A. DEEP TESTING, MATHEMATICAL VALIDATION AND ADVERSARIAL TESTING

This section is mandatory and must be treated as one of the most important parts of the project.

I do not want superficial testing in which the application is tested with only a few simple examples.

Act as an independent formal verification researcher and adversarial QA engineer. Your objective is to discover logical errors, incorrect assumptions, silent failures, inconsistent outputs, and weaknesses that ordinary testing may miss.

Do not assume the implementation is correct just because basic examples produce expected results.

## A. Exhaustive Logical Correctness Testing

Test the underlying logical engine independently of the LLM and frontend.

For formulas containing up to a practical number of propositional variables, enumerate all possible truth assignments and compare the results with the SAT solver.

For n variables, the number of assignments is 2^n.

Test all combinations of:

- Negation.
- Conjunction.
- Disjunction.
- Implication.
- Biconditional.
- Nested expressions.
- Mixed operators.
- Different parenthesizations.

For small formulas, generate a systematic set of formulas and compare:

1. Original formula evaluation.
2. CNF formula evaluation.
3. SAT solver result.

Check logical equivalence using truth tables where equivalence is expected.

For Tseitin transformations, check equisatisfiability rather than incorrectly requiring direct equivalence over the expanded variable set.

Identify every mismatch.

## B. CNF Conversion Stress Testing

Create a large collection of automatically generated logical formulas.

Include:

- Deeply nested expressions.
- Multiple implications.
- Multiple biconditionals.
- Repeated negations.
- Nested conjunctions and disjunctions.
- Mixed precedence.
- Complex distributive transformations.
- Formulas with repeated variables.
- Formulas with complementary literals.
- Large expressions likely to cause CNF expansion.

For every generated formula:

1. Parse the original expression.
2. Convert it into CNF.
3. Parse the CNF output again.
4. Verify the resulting formula.
5. Compare logical equivalence or equisatisfiability as appropriate.

Investigate exponential growth during direct CNF conversion.

Compare direct distribution with Tseitin transformation.

Record:

- Original formula size.
- Number of variables.
- Number of clauses.
- Maximum clause length.
- Conversion time.
- Memory consumption, where measurable.
- SAT solver execution time.

## C. Differential Testing

Where practical, compare the project's outputs against independent implementations.

Use:

- PySAT.
- SymPy.
- A separate truth-table evaluator.
- Another established SAT solver, if available.

Compare results for the same formulas.

The implementations must not simply call the same underlying solver and then be treated as independent validation.

Investigate disagreements instead of choosing one result without explanation.

## D. Metamorphic Testing

Test logical transformations that should preserve specific properties.

Examples:

1. A ∧ B should be equivalent to B ∧ A.
2. A ∨ B should be equivalent to B ∨ A.
3. A → B should be equivalent to ¬A ∨ B.
4. A ↔ B should be equivalent to (A → B) ∧ (B → A).
5. ¬(A ∧ B) should be equivalent to ¬A ∨ ¬B.
6. A ∧ A should be equivalent to A.
7. A ∨ A should be equivalent to A.
8. A ∧ ¬A should be UNSAT.
9. A ∨ ¬A should be a tautology.

Also test invariance under:

- Variable renaming.
- Reordering clauses.
- Reordering literals within clauses.
- Adding duplicate clauses.
- Adding tautological clauses.
- Adding redundant premises.

For entailment, verify that adding premises cannot invalidate an already valid entailment, provided the expanded premise set remains meaningful.

Check that adding irrelevant information does not change the logical result.

## E. Advanced Entailment Testing

Test entailment using multiple independent methods.

For premises P and conclusion C:

Method 1:

Check whether P ∧ ¬C is UNSAT.

Method 2:

Evaluate whether P → C is a tautology.

Compare the outcomes for small formulas using exhaustive truth tables.

Include:

- Modus Ponens.
- Modus Tollens.
- Hypothetical Syllogism.
- Disjunctive Syllogism.
- Contraposition.
- Conjunction introduction.
- Conjunction elimination.
- Affirming the consequent.
- Denying the antecedent.

The system must distinguish valid inference rules from common logical fallacies.

Test cases:

P → Q, P ⊢ Q: Valid.

P → Q, Q ⊢ P: Invalid.

P → Q, ¬Q ⊢ ¬P: Valid.

P → Q, ¬P ⊢ ¬Q: Invalid.

For every invalid entailment, produce a counterexample satisfying all premises while falsifying the conclusion.

Verify the counterexample independently.

## F. Natural Language Translation Adversarial Testing

This is especially important because the LLM is a major component of our project.

Create difficult English inputs that may confuse language models.

Test:

1. Simple declarative sentences.
2. Negative statements.
3. Double negatives.
4. Conditional statements.
5. Unless constructions.
6. Only-if constructions.
7. If-and-only-if constructions.
8. Either-or constructions.
9. Neither-nor constructions.
10. Compound conditions.
11. Nested conditions.
12. Statements with multiple possible interpretations.
13. Statements containing exceptions.
14. Statements with ambiguous pronouns.
15. Statements involving different subjects.
16. Statements containing irrelevant information.
17. Statements with contradictory premises.
18. Statements containing implicit assumptions.
19. Statements with temporal relationships.
20. Statements involving quantifiers.

Pay particular attention to the differences between:

- If A, then B.
- A only if B.
- A if B.
- A if and only if B.
- A unless B.
- Either A or B.
- Neither A nor B.

Do not force statements outside the supported propositional logic scope into an incorrect representation.

The system should explicitly reject or request clarification for unsupported or ambiguous statements.

## G. Translation Quality Evaluation

Create a manually verified benchmark of at least 50 natural-language examples, preferably 100 or more if time permits.

Each test case should contain:

- Original English statement.
- Expected propositional variables.
- Expected variable descriptions.
- Expected logical formula.
- Expected CNF.
- Expected verification result.
- Explanation of the correct interpretation.

Compare LLM outputs against these reference annotations.

Measure:

1. Exact formula match.
2. Semantic equivalence.
3. Variable mapping consistency.
4. Logical operator accuracy.
5. Unsupported-input detection.
6. Invalid translation rate.
7. Correct handling of ambiguity.

Do not rely only on exact string matching because logically equivalent formulas can have different textual representations.

Use truth-table equivalence or an appropriate SAT-based equivalence check to compare formulas.

If multiple LLM models or prompts are available, compare them using the same benchmark.

Record the model, prompt version, configuration, and date of evaluation.

Do not fabricate accuracy percentages.

## H. Hallucination and Consistency Testing

Test whether the LLM:

- Invents propositions that are not supported by the input.
- Changes variable meanings between statements.
- Reverses implications.
- Drops negations.
- Adds unsupported assumptions.
- Confuses conjunction with disjunction.
- Changes the subject of a statement.
- Produces syntactically valid but semantically incorrect formulas.
- Gives different formulas for repeated equivalent inputs.

Test whether the system detects and handles these cases appropriately.

A syntactically valid formula must never automatically be considered a correct translation.

## I. Counterexample Validation

For every non-entailed conclusion, validate the returned counterexample.

Given premises P and conclusion C, verify:

P = True

C = False

under the returned assignment.

If the counterexample does not satisfy all premises, the implementation is incorrect.

Also test:

- Multiple counterexamples.
- Unused variables.
- Repeated variables.
- Contradictory premises.
- Unconstrained variables.
- Large assignments.

Ensure that the UI does not display misleading or incomplete assignments.

## J. Unsatisfiable Core Testing

If unsatisfiable core extraction is implemented, test it separately.

Verify:

- Every returned core is itself UNSAT.
- Removing any clause from a minimal core makes it SAT.
- The complete knowledge base remains UNSAT.
- The reported original statements map correctly to their encoded clauses.

Distinguish a minimal unsatisfiable subset from a merely sufficient unsatisfiable core.

Do not claim minimality unless it has actually been established.

## K. Property-Based and Randomized Testing

Implement automated property-based tests using an appropriate testing framework.

Generate random:

- Propositional variables.
- Logical formulas.
- CNF clauses.
- Partial assignments.
- Premise sets.
- Conclusions.

Verify general mathematical properties instead of testing only predefined examples.

Use reproducible random seeds.

When a failure occurs:

- Save the failing input.
- Record the random seed.
- Minimize the failing example where possible.
- Add it as a permanent regression test.

Do not treat random test volume as proof of correctness.

## L. Mutation Testing

Intentionally introduce small logical bugs in a separate test copy to determine whether the test suite can detect them.

Examples:

- Replace implication with disjunction.
- Reverse implication direction.
- Remove negation.
- Change AND to OR.
- Skip a CNF transformation.
- Incorrectly classify UNSAT as SAT.
- Return an invalid entailment result.
- Reverse the counterexample assignment.

Verify that the tests detect these mutations.

Never introduce mutations into the final production implementation.

Report the mutation score and surviving mutations.

## M. API and Integration Stress Testing

Test the complete application under failure conditions.

Include:

- LLM API timeout.
- Invalid API key.
- API rate limiting.
- Malformed LLM JSON.
- Empty response.
- Incomplete logical representation.
- Unexpected data types.
- Invalid formula syntax.
- Missing request fields.
- Oversized input.
- Repeated requests.
- Concurrent requests.
- SAT solver timeout.
- Frontend-backend communication failure.

Check that errors are communicated clearly and do not produce false verification results.

Test the complete pipeline rather than only individual functions.

## N. Performance and Scalability Testing

Evaluate the system using formulas of increasing complexity.

Measure:

- Formula parsing time.
- CNF conversion time.
- Number of generated clauses.
- SAT solving time.
- Total backend response time.
- LLM response time separately.
- Peak memory consumption, where practical.

Test increasing numbers of variables and clauses.

Identify bottlenecks.

Do not confuse LLM API latency with SAT solver performance.

Report the experimental environment and test configuration.

## O. Security and Input Validation Testing

Check:

- API key exposure.
- Environment variable handling.
- Unsafe expression evaluation.
- Formula parser vulnerabilities.
- Malformed JSON.
- Excessively large input.
- Prompt injection attempts.
- Untrusted LLM output.
- Unexpected special characters.
- Denial-of-service risks from complex formulas.

Never use unrestricted eval() to execute generated logical expressions.

Ensure that LLM output is parsed as untrusted input and validated before reaching the solver.

## P. Regression Testing

Whenever a bug is fixed, create a permanent regression test.

Run the complete test suite again after significant changes.

Maintain a record containing:

- Bug description.
- Root cause.
- Fix implemented.
- Regression test added.
- Test execution result.

Ensure that improvements do not break previously working functionality.

---

# 6B. DEEP TESTING DELIVERABLES

At the end of deep testing, produce the following artifacts.

### 1. Test Case Repository

A structured collection of test cases with:

- Unique test ID.
- Category.
- Input.
- Expected result.
- Actual result.
- Pass/fail status.
- Failure explanation.

### 2. Automated Test Suite

Provide executable tests organized into:

- Unit tests.
- Mathematical correctness tests.
- CNF conversion tests.
- SAT solver tests.
- Entailment tests.
- Translation tests.
- Property-based tests.
- Differential tests.
- Mutation tests.
- Integration tests.
- API tests.
- Security tests.
- Performance tests.
- Regression tests.

### 3. Deep Testing Report

Prepare a separate detailed testing report containing:

- Testing methodology.
- Test environment.
- Number of test cases.
- Number of executed tests.
- Passed tests.
- Failed tests.
- Skipped tests.
- Test coverage.
- Translation accuracy.
- Semantic equivalence results.
- SAT solver correctness results.
- Mutation testing results.
- Performance measurements.
- Discovered defects.
- Fixed defects.
- Remaining limitations.

### 4. Mathematical Validation Evidence

Include worked examples demonstrating:

- Correct CNF conversion.
- SAT and UNSAT results.
- Valid entailment.
- Invalid entailment.
- Counterexample verification.
- Consistency checking.
- Logical equivalence.
- Equisatisfiability.

### 5. Final Test Summary

Provide a final table:

| Testing Category       | Executed | Passed | Failed | Skipped |
| ---------------------- | -------- | ------ | ------ | ------- |
| Unit Testing           | Actual   | Actual | Actual | Actual  |
| CNF Testing            | Actual   | Actual | Actual | Actual  |
| SAT Testing            | Actual   | Actual | Actual | Actual  |
| Entailment Testing     | Actual   | Actual | Actual | Actual  |
| Translation Testing    | Actual   | Actual | Actual | Actual  |
| Property-Based Testing | Actual   | Actual | Actual | Actual  |
| Differential Testing   | Actual   | Actual | Actual | Actual  |
| Mutation Testing       | Actual   | Actual | Actual | Actual  |
| Integration Testing    | Actual   | Actual | Actual | Actual  |
| Security Testing       | Actual   | Actual | Actual | Actual  |
| Performance Testing    | Actual   | Actual | Actual | Actual  |

Replace every placeholder with actual execution results.

Do not count skipped tests as passed tests.

---

# FINAL DEEP TESTING REQUIREMENT

After implementing all improvements, conduct a fresh independent testing pass.

Act as though you did not write the code and have been assigned to find reasons why the system might be wrong.

Try to break it.

Try logically equivalent inputs, misleading English statements, incorrect implications, contradictions, malformed formulas, large inputs, and adversarial LLM outputs.

The project should only be considered ready when:

1. Its supported logical operations behave correctly.
2. Its CNF transformations pass mathematical validation.
3. Its SAT results agree with independent checks.
4. Its entailment results are mathematically justified.
5. Its counterexamples are independently verified.
6. Its translation quality is evaluated separately from solver correctness.
7. Its integration tests demonstrate the complete workflow.
8. All remaining failures and limitations are documented.

The final goal is not to achieve an artificially perfect test report. The goal is to establish exactly what works, what does not work, why it does not work, and what evidence supports our claims.

## **My additional recommendation**

For your AID 851 evaluation, I would insist on these five particularly strong demonstrations:

**1. Truth-table vs SAT verification**

Essential

Show that your SAT solver agrees with exhaustive truth-table evaluation on small formulas.

**2. Invalid inference counterexample**

Essential

Demonstrate why A → B and B do not entail A.

**3. LLM translation failure**

Essential

Give an English statement that the LLM translates incorrectly, then demonstrate that solver correctness does not guarantee translation correctness.

**4. CNF equivalence testing**

Essential

Demonstrate direct CNF equivalence and Tseitin equisatisfiability.

**5. Mutation testing**

Advanced

Intentionally introduce a logical bug and show that your test suite catches it.

**One final point:** Don't chase 100% accuracy just to make the report look impressive. A carefully documented system that achieves measurable translation accuracy, mathematically correct SAT results, and honest limitations is much more defensible in front of your professor.
