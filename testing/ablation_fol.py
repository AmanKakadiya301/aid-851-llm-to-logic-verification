"""Run a 2×2 ablation of the FOL search heuristics in isolated source copies."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (20261123, 20261124, 20261125)
LIMIT = 500


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Expected exactly one source anchor: {before}")
    return source.replace(before, after, 1)


def variant_source(source, shorter_first, prune):
    if not shorter_first:
        source = replace_once(source, "key=lambda clause: (len(clause), tuple(sorted(clause)))",
                              "key=lambda clause: tuple(sorted(clause))")
        source = replace_once(source, "pending = [(len(clause), index, clause)",
                              "pending = [(0, index, clause)")
        source = replace_once(source, "heappush(pending, (len(clause), next(sequence), clause))",
                              "heappush(pending, (0, next(sequence), clause))")
    if not prune:
        source = replace_once(source, "if any(existing.issubset(clause) for existing in clauses):",
                              "if clause in clauses:")
    return source


def run_variant(source, seeds):
    results = []
    with TemporaryDirectory(prefix="aid851-fol-ablation-") as folder:
        workspace = Path(folder)
        for name in ("logic", "testing"):
            (workspace / name).mkdir()
        (workspace / "logic/fol_verifier.py").write_text(source)
        for name in ("fol_heldout.py", "fol_deep.py"):
            shutil.copyfile(ROOT / "testing" / name, workspace / "testing" / name)
        for seed in seeds:
            output = workspace / f"seed-{seed}.json"
            run = subprocess.run(
                [sys.executable, "-B", "-m", "testing.fol_heldout", "--seed", str(seed),
                 "--max-steps", str(LIMIT), "--output", str(output)],
                cwd=workspace, env={**os.environ, "PYTHONHASHSEED": "137"},
                text=True, capture_output=True, timeout=120,
            )
            if run.returncode not in (0, 1) or not output.is_file():
                raise RuntimeError(run.stderr or run.stdout)
            rows = json.loads(output.read_text())
            data = [(row["id"], row["input"], row["expected"]) for row in rows]
            disagreement = [row for row in rows if row["status"] != "PASS"]
            results.append({
                "seed": seed, "cases": len(rows), "matches": len(rows) - len(disagreement),
                "dataset_sha256": hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest(),
                "mismatches": disagreement,
            })
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--output", type=Path, default=ROOT / "testing/results/ablation_fol.json")
    args = parser.parse_args()
    seeds = args.seed or SEEDS
    source = (ROOT / "logic/fol_verifier.py").read_text()
    variants = []
    reference = None
    for label, shorter, prune in [
        ("neither", False, False),
        ("shorter_clauses_only", True, False),
        ("subsumption_only", False, True),
        ("both", True, True),
    ]:
        results = run_variant(variant_source(source, shorter, prune), seeds)
        datasets = [(result["seed"], result["dataset_sha256"]) for result in results]
        if reference is None:
            reference = datasets
        if reference != datasets:
            raise RuntimeError("The variants did not see identical inputs and expected verdicts.")
        matches = sum(result["matches"] for result in results)
        cases = sum(result["cases"] for result in results)
        variants.append({"label": label, "shorter_clauses_first": shorter,
                         "exact_literal_set_subsumption": prune, "matches": matches,
                         "cases": cases, "seeds": results})
        print(f"{label}: {matches}/{cases}", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({
        "max_resolution_steps_per_check": LIMIT,
        "corpus": "Quantified unary formulas scored against the independent finite-model oracle.",
        "baseline": "FIFO and exact duplicate detection. The other verifier logic and limits are common.",
        "variants": variants,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
