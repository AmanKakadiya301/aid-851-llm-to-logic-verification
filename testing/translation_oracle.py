"""Independent propositional grammar and truth-table oracle for English annotations."""

from collections import Counter
from itertools import product
import re

TOKEN = re.compile(r"\s*(<->|->|[A-Z!~&|()])")
PRECEDENCE = {"<->": 1, "->": 2, "|": 3, "&": 4}


def parse(text):
    if not isinstance(text, str):
        raise ValueError("Formula must be a string")
    text = text.strip()
    tokens = []
    offset = 0
    while offset < len(text):
        match = TOKEN.match(text, offset)
        if match is None:
            raise ValueError(f"Unexpected character at index {offset}")
        tokens.append(match[1])
        offset = match.end()

    index = 0

    def expression(minimum):
        nonlocal index
        if index >= len(tokens):
            raise ValueError("Missing expression")
        token = tokens[index]
        index += 1
        if token in ("!", "~"):
            left = ("!", expression(5))
        elif token == "(":
            left = expression(1)
            if index >= len(tokens) or tokens[index] != ")":
                raise ValueError("Missing closing parenthesis")
            index += 1
        elif token.isalpha():
            left = token
        else:
            raise ValueError(f"Expected operand, got {token}")
        while index < len(tokens):
            op = tokens[index]
            precedence = PRECEDENCE.get(op, 0)
            if precedence < minimum:
                break
            index += 1
            right = expression(precedence if op == "->" else precedence + 1)
            left = (op, left, right)
        return left

    tree = expression(1)
    if index != len(tokens):
        raise ValueError(f"Unexpected trailing token {tokens[index]}")
    return tree


def evaluate(tree, assignment):
    if isinstance(tree, str):
        return assignment[tree]
    op = tree[0]
    left = evaluate(tree[1], assignment)
    if op == "!":
        return not left
    right = evaluate(tree[2], assignment)
    if op == "&":
        return left and right
    if op == "|":
        return left or right
    if op == "->":
        return not left or right
    return left == right


def symbols(tree):
    if isinstance(tree, str):
        return {tree}
    return set().union(*(symbols(arg) for arg in tree[1:]))


def assignments(names):
    names = sorted(set(names))
    if len(names) > 10:
        raise ValueError("Translation equivalence is bounded to 10 variables")
    for values in product((False, True), repeat=len(names)):
        yield dict(zip(names, values))


def canonical_cnf(tree):
    """Each false assignment contributes the clause that excludes it."""
    return [[f"!{name}" if value else name for name, value in row.items()]
            for row in assignments(symbols(tree)) if not evaluate(tree, row)]


def evaluate_cnf(clauses, row):
    return all(any(not row[lit[1:]] if lit.startswith("!") else row[lit]
                   for lit in clause) for clause in clauses)


def rename(tree, mapping):
    if isinstance(tree, str):
        return mapping[tree]
    return (tree[0], *(rename(arg, mapping) for arg in tree[1:]))


def operators(trees):
    count = Counter()
    for tree in trees:
        if isinstance(tree, tuple):
            count[tree[0]] += 1
            count.update(operators(tree[1:]))
    return dict(sorted(count.items()))


def verdict(premises, conclusion):
    names = set().union(*(symbols(tree) for tree in (*premises, conclusion)))
    outcomes = {evaluate(conclusion, row) for row in assignments(names)
                if all(evaluate(premise, row) for premise in premises)}
    return {
        frozenset(): "INCONSISTENT_PREMISES",
        frozenset({True}): "ENTAILED",
        frozenset({False}): "CONTRADICTED",
        frozenset({False, True}): "UNKNOWN",
    }[frozenset(outcomes)]
