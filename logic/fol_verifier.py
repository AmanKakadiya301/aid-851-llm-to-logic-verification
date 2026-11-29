
import re
from heapq import heappop, heappush
from itertools import combinations, count
from dataclasses import dataclass, field
from math import isfinite
from time import monotonic

MAX_FORMULA_LENGTH = 4096
MAX_FORMULA_TOKENS = 512
MAX_PREMISES = 128
MAX_TOTAL_FORMULA_LENGTH = 32768
MAX_TOTAL_FORMULA_TOKENS = 4096
MAX_EXPANDED_NODES = 8192
FOL_TIMEOUT_SECONDS = 3


# ============================================================
# 1. TOKENIZER AND FIRST-ORDER LOGIC PARSER
# ============================================================

TOKEN_PATTERN = re.compile(
    r"<->|->|[(),&|!~.=]|[A-Za-z_][A-Za-z0-9_]*"
)


class FOLParseError(Exception):
    pass


class FOLParser:
    """
    Supported syntax:

        forall x (Human(x) -> Mortal(x))
        exists x (Student(x) & Intelligent(x))
        forall x (P(x) | Q(x))
        Loves(John, Mary)
        forall x (Parent(father(x), x))

    Operators:
        ! or ~ : NOT
        &      : AND
        |      : OR
        ->     : IMPLIES
        <->    : BICONDITIONAL

    Variables must be explicitly bound by a quantifier.
    Unbound term names use the constant naming convention (initial
    uppercase letter or underscore). Equality is unsupported.
    """

    def __init__(self, formula):
        if not isinstance(formula, str) or len(formula) > MAX_FORMULA_LENGTH:
            raise FOLParseError("Formula must be a string of at most 4096 characters.")
        self.formula = formula
        self.tokens = TOKEN_PATTERN.findall(formula)
        if len(self.tokens) > MAX_FORMULA_TOKENS:
            raise FOLParseError("Formula exceeds the 512-token limit.")
        self.pos = 0
        self.bound_variables = []

        # Ensure no unsupported characters were silently ignored.
        reconstructed = "".join(self.tokens)
        original = re.sub(r"\s+", "", formula)

        if reconstructed != original:
            raise FOLParseError(
                f"Invalid or unsupported syntax in: {formula}"
            )

        if "=" in self.tokens:
            raise NotImplementedError(
                "Equality is not supported by the FOL resolution implementation."
            )

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def consume(self, expected=None):
        token = self.peek()

        if token is None:
            raise FOLParseError("Unexpected end of formula")

        if expected is not None and token != expected:
            raise FOLParseError(
                f"Expected '{expected}', found '{token}'"
            )

        self.pos += 1
        return token

    def parse(self):
        try:
            result = self.parse_iff()
        except RecursionError as error:
            raise FOLParseError("Formula nesting exceeds the parser limit.") from error

        if self.peek() is not None:
            raise FOLParseError(
                f"Unexpected token: {self.peek()}"
            )

        return result

    # Precedence:
    # <->, ->, |, &, unary

    def parse_iff(self):
        left = self.parse_implies()

        while self.peek() == "<->":
            self.consume("<->")
            right = self.parse_implies()
            left = ("iff", left, right)

        return left

    def parse_implies(self):
        left = self.parse_or()

        if self.peek() == "->":
            self.consume("->")
            right = self.parse_implies()
            return ("implies", left, right)

        return left

    def parse_or(self):
        left = self.parse_and()

        while self.peek() == "|":
            self.consume("|")
            right = self.parse_and()
            left = ("or", left, right)

        return left

    def parse_and(self):
        left = self.parse_unary()

        while self.peek() == "&":
            self.consume("&")
            right = self.parse_unary()
            left = ("and", left, right)

        return left

    def parse_unary(self):

        token = self.peek()

        if token in ("!", "~"):
            self.consume()
            return ("not", self.parse_unary())

        if token in ("forall", "exists"):
            quantifier = self.consume()
            variable = self.consume()

            if not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_]*", variable
            ):
                raise FOLParseError(
                    "Invalid quantified variable"
                )

            self.bound_variables.append(variable)
            try:
                body = self.parse_unary()
            finally:
                self.bound_variables.pop()

            return (
                quantifier,
                variable,
                body
            )

        if token == "(":
            self.consume("(")
            expression = self.parse_iff()
            self.consume(")")
            return expression

        return self.parse_atom()

    def parse_term(self):

        name = self.consume()

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*", name
        ):
            raise FOLParseError(
                f"Invalid term: {name}"
            )

        if self.peek() == "(":
            self.consume("(")

            arguments = []

            if self.peek() != ")":
                arguments.append(self.parse_term())

                while self.peek() == ",":
                    self.consume(",")
                    arguments.append(self.parse_term())

            self.consume(")")

            return (
                "func",
                name,
                tuple(arguments)
            )

        if name in self.bound_variables:
            return ("var", name)

        if name[0].islower():
            raise FOLParseError(f"Unbound variable: {name}")

        return ("const", name)

    def parse_atom(self):

        first = self.consume()

        if not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*", first
        ):
            raise FOLParseError(
                f"Invalid predicate: {first}"
            )

        # Predicate with arguments.
        if self.peek() == "(":

            self.consume("(")
            arguments = []

            if self.peek() != ")":
                arguments.append(self.parse_term())

                while self.peek() == ",":
                    self.consume(",")
                    arguments.append(self.parse_term())

            self.consume(")")

            return (
                "pred",
                first,
                tuple(arguments)
            )

        # Zero-arity predicate.
        return ("pred", first, tuple())


# ============================================================
# 2. ELIMINATE IMPLICATIONS AND BICONDITIONALS
# ============================================================

def eliminate_implications(node):

    kind = node[0]

    if kind == "implies":
        left = eliminate_implications(node[1])
        right = eliminate_implications(node[2])

        return (
            "or",
            ("not", left),
            right
        )

    if kind == "iff":
        left = eliminate_implications(node[1])
        right = eliminate_implications(node[2])

        return (
            "and",
            (
                "or",
                ("not", left),
                right
            ),
            (
                "or",
                ("not", right),
                left
            )
        )

    if kind in ("and", "or"):
        return (
            kind,
            eliminate_implications(node[1]),
            eliminate_implications(node[2])
        )

    if kind == "not":
        return (
            "not",
            eliminate_implications(node[1])
        )

    if kind in ("forall", "exists"):
        return (
            kind,
            node[1],
            eliminate_implications(node[2])
        )

    return node


# ============================================================
# 3. NEGATION NORMAL FORM
# ============================================================

def to_nnf(node, negate=False):

    kind = node[0]

    if kind == "not":
        return to_nnf(node[1], not negate)

    if kind == "and":
        operator = "or" if negate else "and"

        return (
            operator,
            to_nnf(node[1], negate),
            to_nnf(node[2], negate)
        )

    if kind == "or":
        operator = "and" if negate else "or"

        return (
            operator,
            to_nnf(node[1], negate),
            to_nnf(node[2], negate)
        )

    if kind == "forall":
        quantifier = "exists" if negate else "forall"

        return (
            quantifier,
            node[1],
            to_nnf(node[2], negate)
        )

    if kind == "exists":
        quantifier = "forall" if negate else "exists"

        return (
            quantifier,
            node[1],
            to_nnf(node[2], negate)
        )

    if kind in ("pred", "eq"):
        return (
            "not",
            node
        ) if negate else node

    raise ValueError(
        f"Unexpected node during NNF conversion: {kind}"
    )


# ============================================================
# 4. STANDARDIZE VARIABLES APART
# ============================================================

def rename_term_variables(term, environment):

    kind = term[0]

    if kind == "var":
        return (
            "var",
            environment.get(term[1], term[1])
        )

    if kind == "func":
        return (
            "func",
            term[1],
            tuple(
                rename_term_variables(arg, environment)
                for arg in term[2]
            )
        )

    return term


def standardize_apart(node, counter, environment=None):

    if environment is None:
        environment = {}

    kind = node[0]

    if kind == "pred":
        return (
            kind,
            node[1],
            tuple(rename_term_variables(arg, environment) for arg in node[2])
        )

    if kind in ("and", "or"):
        return (
            kind,
            standardize_apart(node[1], counter, environment),
            standardize_apart(node[2], counter, environment)
        )

    if kind == "not":
        return kind, standardize_apart(node[1], counter, environment)

    if kind in ("forall", "exists"):
        new_variable = f"$V{next(counter)}"
        local_environment = {**environment, node[1]: new_variable}
        return kind, new_variable, standardize_apart(
            node[2], counter, local_environment
        )

    return node


# ============================================================
# 5. SUBSTITUTION
# ============================================================

def substitute_term(term, variable, replacement):

    if term[0] == "var" and term[1] == variable:
        return replacement

    if term[0] == "func":
        return (
            "func",
            term[1],
            tuple(
                substitute_term(arg, variable, replacement)
                for arg in term[2]
            )
        )

    return term


def substitute_formula(node, variable, replacement):

    kind = node[0]

    if kind == "pred":
        return (
            "pred",
            node[1],
            tuple(
                substitute_term(arg, variable, replacement)
                for arg in node[2]
            )
        )

    if kind == "eq":
        return (
            "eq",
            substitute_term(node[1], variable, replacement),
            substitute_term(node[2], variable, replacement)
        )

    if kind in ("and", "or"):
        return (
            kind,
            substitute_formula(node[1], variable, replacement),
            substitute_formula(node[2], variable, replacement)
        )

    if kind == "not":
        return (
            "not",
            substitute_formula(node[1], variable, replacement)
        )

    if kind in ("forall", "exists"):

        if node[1] == variable:
            return node

        return (
            kind,
            node[1],
            substitute_formula(node[2], variable, replacement)
        )

    return node


# ============================================================
# 6. SKOLEMIZATION
# ============================================================

class Skolemizer:

    def __init__(self):
        self.counter = 0

    def new_symbol(self):
        # The input grammar excludes '$', so user symbols cannot collide.
        symbol = f"$sk{self.counter}"
        self.counter += 1
        return symbol

    def convert(self, node, universal_variables=None):

        if universal_variables is None:
            universal_variables = []

        kind = node[0]

        if kind == "forall":

            return self.convert(
                node[2],
                universal_variables + [node[1]]
            )

        if kind == "exists":

            variable = node[1]
            symbol = self.new_symbol()

            if universal_variables:
                replacement = (
                    "func",
                    symbol,
                    tuple(
                        ("var", v)
                        for v in universal_variables
                    )
                )
            else:
                replacement = ("const", symbol)

            body = substitute_formula(
                node[2],
                variable,
                replacement
            )

            return self.convert(
                body,
                universal_variables
            )

        if kind in ("and", "or"):

            return (
                kind,
                self.convert(node[1], universal_variables),
                self.convert(node[2], universal_variables)
            )

        if kind == "not":
            return (
                "not",
                self.convert(node[1], universal_variables)
            )

        return node


# ============================================================
# 7. CONVERT NNF FORMULA TO CLAUSES
# ============================================================

# Literal representation:
# (is_negative, predicate_name, arguments)
#
# Example:
# Human(x)  -> (False, "Human", (("var", "x"),))
# !Human(x) -> (True,  "Human", (("var", "x"),))
#
# Clause:
# frozenset of literals
#
# CNF:
# list of clauses


class CNFConversionError(Exception):
    pass


class FOLTimeLimitError(Exception):
    pass


def check_deadline(deadline):
    if deadline is not None and monotonic() >= deadline:
        raise FOLTimeLimitError("First-order verification time limit reached.")


def implication_free_size(node):
    """Count expanded logical nodes without constructing repeated subtrees."""
    kind = node[0]
    if kind == "iff":
        return 5 + 2 * (implication_free_size(node[1]) + implication_free_size(node[2]))
    if kind in ("and", "or", "implies"):
        return (2 if kind == "implies" else 1) + (
            implication_free_size(node[1]) + implication_free_size(node[2])
        )
    if kind == "not":
        return 1 + implication_free_size(node[1])
    if kind in ("forall", "exists"):
        return 1 + implication_free_size(node[2])
    return 1


def is_tautology(clause):
    return any(
        (not negative, predicate, arguments) in clause
        for negative, predicate, arguments in clause
    )


def formula_to_cnf(node, max_clauses=5000, *, deadline=None):

    check_deadline(deadline)
    kind = node[0]

    if kind == "forall":
        return formula_to_cnf(node[2], max_clauses, deadline=deadline)

    if kind == "pred":
        return [
            frozenset([
                (False, node[1], node[2])
            ])
        ]

    if kind == "not":

        atom = node[1]

        if atom[0] != "pred":
            raise NotImplementedError(
                "Equality literals are not supported by this resolver."
            )

        return [
            frozenset([
                (True, atom[1], atom[2])
            ])
        ]

    if kind == "and":

        left = formula_to_cnf(node[1], max_clauses, deadline=deadline)
        right = formula_to_cnf(node[2], max_clauses, deadline=deadline)

        result = left + right

        if len(result) > max_clauses:
            raise CNFConversionError(
                "CNF clause limit exceeded."
            )

        return result

    if kind == "or":

        left = formula_to_cnf(node[1], max_clauses, deadline=deadline)
        right = formula_to_cnf(node[2], max_clauses, deadline=deadline)

        if len(left) * len(right) > max_clauses:
            raise CNFConversionError(
                "CNF conversion would generate too many clauses."
            )

        result = []

        for clause1 in left:
            for clause2 in right:
                check_deadline(deadline)
                combined = frozenset(
                    clause1.union(clause2)
                )

                if not is_tautology(combined):
                    result.append(combined)

        return result

    raise ValueError(
        f"Unexpected node during CNF conversion: {kind}"
    )


# ============================================================
# 8. FIRST-ORDER UNIFICATION
# ============================================================

def apply_substitution(term, substitution):

    if term[0] == "var":

        variable = term[1]

        if variable in substitution:
            return apply_substitution(
                substitution[variable],
                substitution
            )

        return term

    if term[0] == "func":

        return (
            "func",
            term[1],
            tuple(
                apply_substitution(arg, substitution)
                for arg in term[2]
            )
        )

    return term


def occurs_check(variable, term, substitution):

    term = apply_substitution(term, substitution)

    if term[0] == "var":
        return term[1] == variable

    if term[0] == "func":
        return any(
            occurs_check(variable, arg, substitution)
            for arg in term[2]
        )

    return False


def unify_terms(term1, term2, substitution=None):

    if substitution is None:
        substitution = {}

    term1 = apply_substitution(term1, substitution)
    term2 = apply_substitution(term2, substitution)

    if term1 == term2:
        return substitution

    if term1[0] == "var":

        variable = term1[1]

        if occurs_check(variable, term2, substitution):
            return None

        substitution[variable] = term2
        return substitution

    if term2[0] == "var":

        variable = term2[1]

        if occurs_check(variable, term1, substitution):
            return None

        substitution[variable] = term1
        return substitution

    if term1[0] != term2[0]:
        return None

    if term1[0] == "const":
        return None

    if term1[1] != term2[1]:
        return None

    if len(term1[2]) != len(term2[2]):
        return None

    for arg1, arg2 in zip(term1[2], term2[2]):

        substitution = unify_terms(
            arg1,
            arg2,
            substitution
        )

        if substitution is None:
            return None

    return substitution


def unify_literals(literal1, literal2):

    if literal1[1] != literal2[1]:
        return None

    if literal1[0] == literal2[0]:
        return None

    if len(literal1[2]) != len(literal2[2]):
        return None

    substitution = {}

    for arg1, arg2 in zip(
        literal1[2],
        literal2[2]
    ):

        substitution = unify_terms(
            arg1,
            arg2,
            substitution
        )

        if substitution is None:
            return None

    return substitution


# ============================================================
# 9. APPLY SUBSTITUTION TO CLAUSES
# ============================================================

def substitute_literal(literal, substitution):

    return (
        literal[0],
        literal[1],
        tuple(
            apply_substitution(arg, substitution)
            for arg in literal[2]
        )
    )


def substitute_clause(clause, substitution):

    return frozenset(
        substitute_literal(literal, substitution)
        for literal in clause
    )


# ============================================================
# 10. STANDARDIZE CLAUSES APART
# ============================================================

class VariableRenamer:

    def __init__(self):
        self.counter = 0

    def fresh_name(self):
        result = f"R{self.counter}"
        self.counter += 1
        return result


def freshen_clause(clause, renamer):

    mapping = {}

    def freshen_term(term):

        if term[0] == "var":

            old_name = term[1]

            if old_name not in mapping:
                mapping[old_name] = renamer.fresh_name()

            return ("var", mapping[old_name])

        if term[0] == "func":
            return (
                "func",
                term[1],
                tuple(
                    freshen_term(arg)
                    for arg in term[2]
                )
            )

        return term

    result = set()

    for negative, predicate, arguments in sorted(clause):

        result.add((
            negative,
            predicate,
            tuple(
                freshen_term(arg)
                for arg in arguments
            )
        ))

    return frozenset(result)


# ============================================================
# 11. CLAUSE NORMALIZATION
# ============================================================

def term_shape(term):

    if term[0] == "var":
        return ("var",)

    if term[0] == "const":
        return ("const", term[1])

    return (
        "func",
        term[1],
        tuple(term_shape(arg) for arg in term[2])
    )


def normalize_clause(clause):

    ordered = sorted(
        clause,
        key=lambda literal: (
            literal[1],
            literal[0],
            tuple(term_shape(arg) for arg in literal[2]),
            literal[2]
        )
    )

    mapping = {}

    def normalize_term(term):

        if term[0] == "var":

            name = term[1]

            if name not in mapping:
                mapping[name] = f"X{len(mapping)}"

            return ("var", mapping[name])

        if term[0] == "func":
            return (
                "func",
                term[1],
                tuple(
                    normalize_term(arg)
                    for arg in term[2]
                )
            )

        return term

    normalized = []

    for negative, predicate, arguments in ordered:

        normalized.append((
            negative,
            predicate,
            tuple(
                normalize_term(arg)
                for arg in arguments
            )
        ))

    return frozenset(normalized)


# ============================================================
# 12. BINARY RESOLUTION
# ============================================================

def resolve_clauses(
    clause1,
    clause2,
    renamer,
    proof_trace=None,
    *,
    deadline=None
):

    clause1 = freshen_clause(clause1, renamer)
    clause2 = freshen_clause(clause2, renamer)

    resolvents = []
    ordered_literals2 = sorted(clause2)

    for literal1 in sorted(clause1):

        for literal2 in ordered_literals2:
            check_deadline(deadline)
            substitution = unify_literals(
                literal1,
                literal2
            )

            if substitution is None:
                continue

            if proof_trace is not None:
                proof_trace.append({
                    "stage": "unification",
                    "literal_pair": [format_literal(literal1), format_literal(literal2)],
                    "substitution": format_substitution(substitution),
                    "detail": "Unified complementary literals before constructing the resolvent."
                })

            remaining = (
                (clause1 - {literal1})
                |
                (clause2 - {literal2})
            )

            resolvent = substitute_clause(
                remaining,
                substitution
            )

            if is_tautology(resolvent):
                continue

            resolvents.append(
                normalize_clause(resolvent)
            )

    return resolvents


# ============================================================
# 13. FACTORING
# ============================================================

def factor_clause(clause, *, deadline=None):

    factors = []

    literals = sorted(clause)

    for literal1, literal2 in combinations(literals, 2):
        check_deadline(deadline)
        if literal1[0] != literal2[0]:
            continue

        if literal1[1] != literal2[1]:
            continue

        substitution = {}

        if len(literal1[2]) != len(literal2[2]):
            continue

        for arg1, arg2 in zip(
            literal1[2],
            literal2[2]
        ):

            substitution = unify_terms(
                arg1,
                arg2,
                substitution
            )

            if substitution is None:
                break

        if substitution is None:
            continue

        remaining = clause - {literal2}

        factor = substitute_clause(
            remaining,
            substitution
        )

        if not is_tautology(factor):
            factors.append(
                normalize_clause(factor)
            )

    return factors


# ============================================================
# 14. FIRST-ORDER RESOLUTION ENGINE
# ============================================================

@dataclass
class ResolutionResult:
    unsatisfiable: bool
    steps: int
    clauses_generated: int
    limit_reached: bool
    reason: str
    proof_trace: list = field(default_factory=list)
    outcome: str = "SEARCH_EXHAUSTED"


class ResolutionEngine:

    def __init__(
        self,
        max_steps=10000,
        max_clauses=5000
    ):
        self.max_steps = max_steps
        self.max_clauses = max_clauses
        self.renamer = VariableRenamer()
        self.proof_trace = []

    def solve(self, initial_clauses, proof_trace=None, *, deadline=None):
        if proof_trace:
            self.proof_trace.extend(proof_trace)

        clauses = set()
        steps = 0

        def finish(outcome, reason, clause_count):
            if outcome == "REFUTED":
                self.proof_trace.append({
                    "stage": "empty_clause", "clause": "□", "detail": reason
                })
            else:
                self.proof_trace.append({
                    "stage": "resolution_end", "detail": reason
                })
            return ResolutionResult(
                outcome == "REFUTED", steps, clause_count,
                outcome in ("STEP_LIMIT", "CLAUSE_LIMIT", "TIME_LIMIT"),
                reason, self.proof_trace, outcome
            )

        try:
            for clause in initial_clauses:
                check_deadline(deadline)
                if not is_tautology(clause):
                    clauses.add(normalize_clause(clause))
        except FOLTimeLimitError as error:
            return finish("TIME_LIMIT", str(error), len(clauses))

        ordered_clauses = sorted(clauses, key=lambda clause: (len(clause), tuple(sorted(clause))))
        self.proof_trace.append({
            "stage": "resolution_start",
            "clauses": [format_clause(clause) for clause in ordered_clauses],
            "detail": "Started first-order resolution with the generated clauses."
        })

        if frozenset() in clauses:
            return finish("REFUTED", "An empty clause was present initially.", len(clauses))

        if len(clauses) > self.max_clauses:
            return finish("CLAUSE_LIMIT", "Initial clause limit exceeded.", len(clauses))

        # Prefer shorter clauses so unit resolutions simplify the search.
        # Pair a selected clause with each earlier clause and its own fresh
        # variant when non-unit; the priority changes order, not the rule.
        pending = [(len(clause), index, clause) for index, clause in enumerate(ordered_clauses)]
        sequence = count(len(ordered_clauses))
        active = []

        def enqueue(clause):
            # A clause containing an already known clause cannot strengthen it.
            # This is exact literal-set subsumption, not matching modulo inference.
            if any(existing.issubset(clause) for existing in clauses):
                return True
            if len(clauses) == self.max_clauses:
                return False
            clauses.add(clause)
            heappush(pending, (len(clause), next(sequence), clause))
            return True

        while pending:
            _, _, clause = heappop(pending)
            active.append(clause)
            partner_count = len(active) - 1 + (len(clause) > 1)
            for partner_index in range(partner_count):
                if steps >= self.max_steps:
                    return finish("STEP_LIMIT", "Resolution step limit reached.", len(clauses))

                steps += 1
                partner = active[partner_index]
                try:
                    resolvents = resolve_clauses(
                        clause, partner, self.renamer, self.proof_trace, deadline=deadline
                    )
                except FOLTimeLimitError as error:
                    return finish("TIME_LIMIT", str(error), len(clauses))
                for resolvent in resolvents:
                    self.proof_trace.append({
                        "stage": "resolution",
                        "parents": [format_clause(clause), format_clause(partner)],
                        "resolvent": format_clause(resolvent),
                        "detail": "Derived a resolvent by unifying complementary literals."
                    })
                    if not resolvent:
                        return finish("REFUTED", "Empty clause derived by resolution.", len(clauses) + 1)
                    if not enqueue(resolvent):
                        return finish("CLAUSE_LIMIT", "Maximum clause limit reached.", len(clauses))

            if len(clause) <= 1:
                continue

            if steps >= self.max_steps:
                return finish("STEP_LIMIT", "Resolution step limit reached.", len(clauses))

            steps += 1
            try:
                factors = factor_clause(clause, deadline=deadline)
            except FOLTimeLimitError as error:
                return finish("TIME_LIMIT", str(error), len(clauses))
            for factor in factors:
                self.proof_trace.append({
                    "stage": "factoring",
                    "parent": format_clause(clause),
                    "result": format_clause(factor),
                    "detail": "Removed a unifiable duplicate literal by factoring."
                })
                if not enqueue(factor):
                    return finish("CLAUSE_LIMIT", "Maximum clause limit reached.", len(clauses))

        if deadline is not None and monotonic() >= deadline:
            return finish("TIME_LIMIT", "First-order verification time limit reached.", len(clauses))
        return finish("SEARCH_EXHAUSTED", "No additional clauses were generated.", len(clauses))


# ============================================================
# EXPLAINABILITY HELPERS
# ============================================================

def format_term(term):
    kind = term[0]
    if kind == "var":
        return term[1]
    if kind == "const":
        return term[1]
    if kind == "func":
        return f"{term[1]}({', '.join(format_term(x) for x in term[2])})"
    return str(term)


def format_ast(node):
    kind = node[0]
    if kind == "pred":
        return f"{node[1]}({', '.join(format_term(x) for x in node[2])})"
    if kind == "eq":
        return f"{format_term(node[1])} = {format_term(node[2])}"
    if kind == "not":
        return f"!({format_ast(node[1])})"
    if kind in ("and", "or", "implies", "iff"):
        op = {"and": "&", "or": "|", "implies": "->", "iff": "<->"}[kind]
        return f"({format_ast(node[1])} {op} {format_ast(node[2])})"
    if kind in ("forall", "exists"):
        return f"{kind} {node[1]} ({format_ast(node[2])})"
    return str(node)


def format_literal(literal):
    negative, predicate, arguments = literal
    atom = predicate if not arguments else (
        f"{predicate}({', '.join(format_term(x) for x in arguments)})"
    )
    return f"!{atom}" if negative else atom


def format_clause(clause):
    if not clause:
        return "□"
    return " | ".join(sorted(format_literal(x) for x in clause))


def format_substitution(substitution):
    if not substitution:
        return "{}"
    return "{" + ", ".join(
        f"{key} = {format_term(value)}"
        for key, value in sorted(substitution.items())
    ) + "}"


# ============================================================
# 15. COMPLETE FOL PREPROCESSING PIPELINE
# ============================================================

def preprocess_formula(
    formula,
    max_clauses=5000,
    variable_counter=None,
    proof_trace=None,
    skolemizer=None,
    *,
    ast=None,
    deadline=None
):

    if proof_trace is None:
        proof_trace = []

    check_deadline(deadline)
    if ast is None:
        ast = FOLParser(formula).parse()
    if implication_free_size(ast) > MAX_EXPANDED_NODES:
        raise CNFConversionError("Implication and biconditional expansion limit exceeded.")
    proof_trace.append({"stage": "parse", "formula": formula,
                        "detail": f"Parsed formula as: {format_ast(ast)}"})

    # Step 1: Eliminate -> and <->
    ast = eliminate_implications(ast)
    proof_trace.append({"stage": "implication_elimination",
                        "formula": format_ast(ast),
                        "detail": "Removed implication and biconditional operators."})

    # Step 2: Convert to NNF
    ast = to_nnf(ast)
    proof_trace.append({"stage": "nnf", "formula": format_ast(ast),
                        "detail": "Moved negations inward using De Morgan's laws and quantifier duality."})

    # Step 3: Standardize variables apart
    if variable_counter is None:
        variable_counter = count()

    ast = standardize_apart(
        ast,
        variable_counter
    )
    proof_trace.append({"stage": "standardization", "formula": format_ast(ast),
                        "detail": "Renamed quantified variables apart to prevent variable capture."})

    # Step 4: Skolemization
    if skolemizer is None:
        skolemizer = Skolemizer()
    ast = skolemizer.convert(ast)
    proof_trace.append({"stage": "skolemization", "formula": format_ast(ast),
                        "detail": "Replaced existential variables with fresh Skolem constants/functions."})

    # Step 5: Convert to CNF
    clauses = formula_to_cnf(
        ast,
        max_clauses=max_clauses,
        deadline=deadline
    )
    proof_trace.append({"stage": "cnf", "clauses": [format_clause(c) for c in clauses],
                        "detail": "Converted the formula to conjunctive normal form."})

    return clauses



def generate_fol_explanation(status, proof_trace):
    """Create a concise human-readable summary from the recorded trace."""
    stage_names = {
        "parse": "Parse the formula",
        "implication_elimination": "Eliminate implications",
        "nnf": "Convert to negation normal form",
        "standardization": "Standardize variables apart",
        "skolemization": "Skolemize existential variables",
        "cnf": "Convert to CNF",
        "resolution_start": "Start resolution",
        "unification": "Unify complementary literals",
        "resolution": "Apply binary resolution",
        "factoring": "Apply factoring",
        "empty_clause": "Derive the empty clause",
    }
    lines = [f"Verification status: {status}"]
    for index, item in enumerate(proof_trace, 1):
        stage = stage_names.get(item.get("stage"), item.get("stage", "Step"))
        detail = item.get("detail", "")
        if item.get("formula"):
            detail += f" Result: {item['formula']}"
        if item.get("clauses"):
            detail += " Clauses: " + "; ".join(item["clauses"])
        if item.get("parents"):
            detail += " Parents: " + " and ".join(item["parents"])
        if item.get("resolvent"):
            detail += f" Resolvent: {item['resolvent']}"
        if item.get("parent"):
            detail += f" Parent: {item['parent']}"
        if item.get("result"):
            detail += f" Result: {item['result']}"
        if item.get("clause"):
            detail += f" Clause: {item['clause']}"
        if item.get("literal_pair"):
            detail += " Literals: " + " and ".join(item["literal_pair"])
        if item.get("substitution"):
            detail += f" Substitution: {item['substitution']}"
        lines.append(f"{index}. {stage}: {detail}".rstrip())
    return "\n".join(lines)


# ============================================================
# 16. FOL VERIFICATION
# ============================================================

def _check_unsatisfiable(formulas, max_steps, max_clauses, deadline):
    variable_counter = count()
    skolemizer = Skolemizer()
    all_clauses = []
    preprocessing_trace = []

    try:
        for formula, ast in formulas:
            clauses = preprocess_formula(
                formula,
                max_clauses=max_clauses,
                variable_counter=variable_counter,
                proof_trace=preprocessing_trace,
                skolemizer=skolemizer,
                ast=ast,
                deadline=deadline
            )
            if len(all_clauses) + len(clauses) > max_clauses:
                raise CNFConversionError("Aggregate CNF clause limit exceeded.")
            all_clauses.extend(clauses)
        check_deadline(deadline)
        engine = ResolutionEngine(max_steps=max_steps, max_clauses=max_clauses)
        return engine.solve(all_clauses, preprocessing_trace, deadline=deadline)
    except CNFConversionError as error:
        reason = str(error)
        preprocessing_trace.append({"stage": "cnf_limit", "detail": reason})
        return ResolutionResult(
            False, 0, len(all_clauses), True, reason, preprocessing_trace, "CNF_LIMIT"
        )
    except FOLTimeLimitError as error:
        reason = str(error)
        preprocessing_trace.append({"stage": "time_limit", "detail": reason})
        return ResolutionResult(
            False, 0, len(all_clauses), True, reason, preprocessing_trace, "TIME_LIMIT"
        )


def verify_fol(
    premises,
    conclusion,
    max_steps=10000,
    max_clauses=5000,
    *,
    timeout_seconds=FOL_TIMEOUT_SECONDS
):
    """Check a closed, equality-free first-order query by bounded refutation.

    A premise refutation establishes inconsistency. A query refutation
    establishes entailment or its negation in classical logic. A search
    without a proof leaves the corresponding result unknown.
    """
    if not isinstance(premises, (list, tuple)):
        raise TypeError("premises must be a list or tuple of formulas")
    if not premises:
        raise ValueError("At least one premise is required.")
    if not isinstance(conclusion, str):
        raise TypeError("conclusion must be a string")
    if not all(isinstance(premise, str) for premise in premises):
        raise TypeError("premise formulas must be strings")
    if len(premises) > MAX_PREMISES:
        raise FOLParseError("Expected at most 128 premises.")
    if not isinstance(max_steps, int) or max_steps < 0:
        raise ValueError("max_steps must be a non-negative integer")
    if not isinstance(max_clauses, int) or max_clauses < 0:
        raise ValueError("max_clauses must be a non-negative integer")
    if (not isinstance(timeout_seconds, (int, float))
            or not isfinite(timeout_seconds) or timeout_seconds < 0):
        raise ValueError("timeout_seconds must be a finite non-negative number")

    # Validate all inputs even when the first refutation short-circuits.
    formulas = [*premises, conclusion]
    if sum(map(len, formulas)) > MAX_TOTAL_FORMULA_LENGTH:
        raise FOLParseError("Input exceeds the 32768-character aggregate limit.")
    parsers = [FOLParser(formula) for formula in formulas]
    if sum(len(parser.tokens) for parser in parsers) > MAX_TOTAL_FORMULA_TOKENS:
        raise FOLParseError("Input exceeds the 4096-token aggregate limit.")
    annotated = [(parser.formula.strip(), parser.parse()) for parser in parsers]
    premise_formulas, (conclusion_text, conclusion_ast) = annotated[:-1], annotated[-1]
    deadline = monotonic() + timeout_seconds
    negated_query = f"!({conclusion_text})", ("not", conclusion_ast)

    consistency = _check_unsatisfiable(premise_formulas, max_steps, max_clauses, deadline)
    checks = dict.fromkeys(("consistency", "entailment", "contradiction"))
    checks["consistency"] = consistency
    proof = consistency
    if consistency.unsatisfiable:
        status, entailed = "INCONSISTENT_PREMISES", False
        reason = (
            "The premises themselves are inconsistent. Classical logic "
            "allows every conclusion to follow from inconsistent premises."
        )
    else:
        entailment = _check_unsatisfiable(
            premise_formulas + [negated_query], max_steps, max_clauses, deadline
        )
        checks["entailment"] = entailment
        proof = entailment
        if entailment.unsatisfiable:
            status, entailed = "ENTAILED", True
            reason = (
                "The premises and the negated conclusion yield the empty clause. "
                "The conclusion follows in classical logic. Premise consistency is undetermined."
            )
        else:
            contradiction = _check_unsatisfiable(
                annotated, max_steps, max_clauses, deadline
            )
            checks["contradiction"] = contradiction
            proof = contradiction
            if contradiction.unsatisfiable:
                status, entailed = "CONTRADICTED", False
                reason = (
                    "The premises and the conclusion yield the empty clause. "
                    "Its negation follows in classical logic. Premise consistency is undetermined."
                )
            else:
                status, entailed = "UNKNOWN", None
                reason = (
                    "No refutation was found. "
                    f"Premise check: {consistency.reason} "
                    f"Entailment check: {entailment.reason} "
                    f"Contradiction check: {contradiction.reason}"
                )

    resolution = {
        "checks": {
            name: (
                {
                    "outcome": result.outcome,
                    "steps": result.steps,
                    "clauses_generated": result.clauses_generated,
                    "limit_reached": result.limit_reached,
                    "reason": result.reason
                }
                if result is not None
                else {"outcome": "NOT_RUN"}
            )
            for name, result in checks.items()
        }
    }
    if status == "UNKNOWN":
        resolution.update({
            "entailment_steps": entailment.steps,
            "contradiction_steps": contradiction.steps,
            "entailment_limit_reached": entailment.limit_reached,
            "contradiction_limit_reached": contradiction.limit_reached
        })
        proof_trace = {
            "consistency": consistency.proof_trace,
            "entailment_test": entailment.proof_trace,
            "contradiction_test": contradiction.proof_trace
        }
        explanation = "\n\n".join(
            generate_fol_explanation(name.upper(), result.proof_trace)
            for name, result in checks.items()
        )
    else:
        resolution.update({"steps": proof.steps, "clauses_generated": proof.clauses_generated})
        proof_trace = proof.proof_trace
        explanation = generate_fol_explanation(status, proof_trace)

    return {
        "status": status,
        "entailed": entailed,
        "reason": reason,
        "premises_consistent": False if consistency.unsatisfiable else None,
        "resolution": resolution,
        "proof_trace": proof_trace,
        "explanation": explanation
    }


# ============================================================
# 17. MANUAL EXECUTION
# ============================================================

if __name__ == "__main__":

    premises = [
        "forall x (Human(x) -> Mortal(x))",
        "Human(Socrates)"
    ]

    conclusion = "Mortal(Socrates)"

    result = verify_fol(
        premises,
        conclusion
    )

    print("\nFOL VERIFICATION")
    print("=" * 60)
    print("Premises:")

    for premise in premises:
        print(" ", premise)

    print("\nConclusion:")
    print(" ", conclusion)

    print("\nResult:")
    for key, value in result.items():
        print(f"{key}: {value}")
