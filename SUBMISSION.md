# AID 851 submission guide

Start in this directory. Use python3 in the commands if your system uses that name. Open the [final report](report/MR_Report_Final.pdf) or its [editable source](report/MR_Report_Final.tex). To rebuild the PDF with Tectonic, run `tectonic report/MR_Report_Final.tex`.

## Run the working solution

With Python 3.10 or later, run the no-key demonstration:

    python demo.py

This covers a valid implication, an independently checked counterexample, and a first-order proof. Bundled example replies supply the formulas. The same parser, JSON validation, dispatch, and verification engines used for live input run in this demonstration. Save machine-readable evidence with:

    python demo.py --evidence demo-results.json

## Verify a new problem without the API

Run the application and select one of the offline modes, or start directly with:

    python inference.py --formal PL

For the alarm counterexample, enter these lines:

    A -> L
    L
    END
    A

The verifier returns UNKNOWN and shows A=False and L=True. Use --formal FOL for first-order formulas. Add --trace to inspect the full derivation. These commands accept your own formulas and need no key or third-party Python packages.

## Try live translation

Install the project dependencies and set an authorized Groq API key in the environment or an ignored local .env file:

    python -m pip install -r requirements.txt
    python demo.py --live --case entailment
    python inference.py

The interactive English modes show the suggested formulas and ask you to confirm them before running the solver. If you decline a draft or the API fails, choose offline verification and enter your own formulas.

A demonstration compares returned verdicts with expected verdicts. Use the annotated benchmark to test translation fidelity separately. Start with four representative cases:

    python testing/translation_audit.py --live --id NL-013 --id NL-018 --id NL-068 --id NL-071 --output testing/results/translation_smoke.json

These cover an ordinary conditional, an “only if” trap, an ambiguous pronoun, and unsupported temporal reasoning. Run the full annotated benchmark with:

    python testing/translation_audit.py --live --output testing/results/translation_live.json

Review unaligned proposition descriptions before reporting a semantic match rate. See testing/translation_guide.md. An unconfigured live run exits with status 2 and writes skip evidence separately from the offline archive.

## Reproduce the offline audit

    python -m pip install -r testing/requirements.txt
    python testing/run_all.py

The recorded summary and detailed case register are in testing/results/. In the viva, show the input, formulas, and verdict together. Explain the counterexample and distinguish a failed first-order search from a proof that the conclusion is false.

## Three-minute viva sequence

1. Play the entailment case. Explain that if the premises and the negation of the conclusion cannot be satisfied together, the conclusion follows.
2. Play the counterexample case. Show that the light can be on while the alarm is off. That assignment satisfies both premises and disproves the claim that the alarm must have sounded.
3. Play the Socrates case. Explain that matching the general rule to Socrates allows resolution to derive a contradiction from the negated query.
4. Show the verdict table and the before-and-after FOL comparison. The first-order engine uses the same search limits as before. Passing the measured cases does not guarantee that every new first-order query can be decided.
5. If the live benchmark ran, show one actual provider response with its formula mapping and reference verdict. Otherwise label the demonstration as a replay of reviewed inputs and explain why model fidelity remains unmeasured.

