
import re
from time import monotonic

MAX_FORMULA_LENGTH = 4096
MAX_FORMULA_TOKENS = 512
MAX_PREMISES = 128
SAT_TIMEOUT_SECONDS = 3


# ============================================================
# 1. PROPOSITIONAL LOGIC PARSER
# ============================================================

TOKEN_PATTERN = re.compile(r"<->|->|[()!&|]|[A-Z]")


class PLParseError(Exception):
    pass


class SATLimitError(Exception):
    pass


class PLParser:

    def __init__(self, formula):
        if not isinstance(formula, str) or len(formula) > MAX_FORMULA_LENGTH:
            raise PLParseError("Formula must be a string of at most 4096 characters.")
        self.formula = formula
        self.tokens = TOKEN_PATTERN.findall(formula)
        if len(self.tokens) > MAX_FORMULA_TOKENS:
            raise PLParseError("Formula exceeds the 512-token limit.")
        self.pos = 0

        reconstructed = "".join(self.tokens)
        original = re.sub(r"\s+", "", formula)

        if reconstructed != original:
            raise PLParseError(
                f"Invalid or unsupported syntax: {formula}"
            )

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def consume(self, expected=None):
        token = self.peek()

        if token is None:
            raise PLParseError("Unexpected end of formula")

        if expected is not None and token != expected:
            raise PLParseError(
                f"Expected '{expected}', found '{token}'"
            )

        self.pos += 1
        return token

    def parse(self):
        try:
            result = self.parse_iff()
        except RecursionError as error:
            raise PLParseError("Formula nesting exceeds the parser limit.") from error

        if self.peek() is not None:
            raise PLParseError(
                f"Unexpected token: {self.peek()}"
            )

        return result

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

        if token == "!":
            self.consume("!")
            return ("not", self.parse_unary())

        if token == "(":
            self.consume("(")
            expression = self.parse_iff()
            self.consume(")")
            return expression

        if token is not None and re.fullmatch(r"[A-Z]", token):
            self.consume()
            return ("var", token)

        raise PLParseError(
            f"Unexpected token: {token}"
        )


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

    return node


# ============================================================
# 3. TSEITIN CNF TRANSFORMATION
# ============================================================

class TseitinEncoder:

    def __init__(self):
        self.clauses = []
        self.proposition_ids = {}
        self.id_to_proposition = {}
        self.next_id = 1

    def new_variable(self):
        variable = self.next_id
        self.next_id += 1
        return variable

    def proposition_variable(self, name):
        if name not in self.proposition_ids:
            variable = self.new_variable()
            self.proposition_ids[name] = variable
            self.id_to_proposition[variable] = name

        return self.proposition_ids[name]

    def encode(self, node):
        kind = node[0]

        if kind == "var":
            return self.proposition_variable(node[1])

        if kind == "not":
            return -self.encode(node[1])

        left = self.encode(node[1])
        right = self.encode(node[2])

        result = self.new_variable()

        if kind == "and":
            self.clauses.extend([
                (-result, left),
                (-result, right),
                (result, -left, -right)
            ])

        elif kind == "or":
            self.clauses.extend([
                (result, -left),
                (result, -right),
                (-result, left, right)
            ])

        elif kind == "implies":
            self.clauses.extend([
                (result, left),
                (result, -right),
                (-result, -left, right)
            ])

        elif kind == "iff":
            self.clauses.extend([
                (-result, -left, right),
                (-result, left, -right),
                (result, left, right),
                (result, -left, -right)
            ])

        else:
            raise ValueError(
                f"Unsupported AST node: {kind}"
            )

        return result

    def add_formula(self, formula):
        root = self.encode(formula)
        self.clauses.append((root,))

    def get_clauses(self):
        return self.clauses


# ============================================================
# 4. DPLL SAT SOLVER WITH EXECUTION TRACE
# ============================================================

class DPLLSolver:

    def __init__(self, clauses, *, timeout_seconds=None):
        self.clauses = [
            tuple(clause)
            for clause in clauses
        ]

        self.steps = 0
        self.trace = []
        self.timeout_seconds = timeout_seconds
        self.deadline = None

    def check_deadline(self):
        if self.deadline is not None and monotonic() >= self.deadline:
            raise SATLimitError("Propositional SAT search exceeded its time limit.")

    def record(self, event, depth, **details):
        self.trace.append({
            "step": len(self.trace) + 1,
            "event": event,
            "depth": depth,
            **details
        })

    def simplify(self, clauses, literal):
        simplified = []

        for clause in clauses:

            # Clause is satisfied by this literal.
            if literal in clause:
                continue

            # Remove the opposite literal.
            new_clause = tuple(
                item for item in clause
                if item != -literal
            )

            # An empty clause indicates a conflict.
            if not new_clause:
                return None

            simplified.append(new_clause)

        return simplified

    # --------------------------------------------------------
    # UNIT PROPAGATION
    # --------------------------------------------------------

    def unit_propagation(
        self,
        clauses,
        assignment,
        depth=0
    ):

        while True:
            self.check_deadline()

            unit_literal = None

            for clause in clauses:
                if len(clause) == 1:
                    unit_literal = clause[0]
                    break

            if unit_literal is None:
                return clauses, assignment

            variable = abs(unit_literal)
            value = unit_literal > 0

            if variable in assignment:

                if assignment[variable] != value:
                    self.record(
                        "conflict",
                        depth,
                        reason="Contradictory unit assignment",
                        literal=unit_literal
                    )
                    return None, None

                clauses = self.simplify(
                    clauses,
                    unit_literal
                )

                if clauses is None:
                    self.record(
                        "conflict",
                        depth,
                        reason="Unit propagation produced an empty clause",
                        literal=unit_literal
                    )
                    return None, None

                continue

            assignment = dict(assignment)
            assignment[variable] = value

            self.record(
                "unit_propagation",
                depth,
                variable=variable,
                value=value,
                literal=unit_literal,
                explanation=(
                    f"Unit clause forces variable {variable} "
                    f"to {value}"
                )
            )

            clauses = self.simplify(
                clauses,
                unit_literal
            )

            if clauses is None:
                self.record(
                    "conflict",
                    depth,
                    reason="Unit propagation produced an empty clause",
                    literal=unit_literal
                )
                return None, None

    # --------------------------------------------------------
    # PURE LITERAL ELIMINATION
    # --------------------------------------------------------

    def pure_literal_elimination(
        self,
        clauses,
        assignment,
        depth=0
    ):

        while True:
            self.check_deadline()

            occurrences = {}

            for clause in clauses:
                for literal in clause:

                    variable = abs(literal)

                    if variable in assignment:
                        continue

                    occurrences.setdefault(
                        variable,
                        set()
                    ).add(literal > 0)

            pure_literal = None

            for variable, polarities in occurrences.items():

                if len(polarities) == 1:
                    value = next(iter(polarities))

                    pure_literal = (
                        variable if value else -variable
                    )
                    break

            if pure_literal is None:
                return clauses, assignment

            variable = abs(pure_literal)
            value = pure_literal > 0

            assignment = dict(assignment)
            assignment[variable] = value

            self.record(
                "pure_literal",
                depth,
                variable=variable,
                value=value,
                literal=pure_literal,
                explanation=(
                    f"Variable {variable} occurs with only "
                    f"one polarity; assigning {value}"
                )
            )

            clauses = self.simplify(
                clauses,
                pure_literal
            )

            if clauses is None:
                self.record(
                    "conflict",
                    depth,
                    reason="Pure literal elimination produced an empty clause"
                )
                return None, None

    # --------------------------------------------------------
    # VARIABLE SELECTION
    # --------------------------------------------------------

    def choose_variable(self, clauses, assignment):

        frequencies = {}

        for clause in clauses:
            for literal in clause:

                variable = abs(literal)

                if variable not in assignment:
                    frequencies[variable] = (
                        frequencies.get(variable, 0) + 1
                    )

        if not frequencies:
            return None

        return max(
            frequencies,
            key=frequencies.get
        )

    # --------------------------------------------------------
    # DPLL RECURSION
    # --------------------------------------------------------

    def dpll(self, clauses, assignment, depth=0):

        self.check_deadline()
        self.steps += 1

        self.record(
            "dpll_call",
            depth,
            clause_count=len(clauses),
            assignment=dict(assignment)
        )

        if not clauses:
            self.record(
                "satisfiable_branch",
                depth,
                explanation="All clauses have been satisfied"
            )
            return assignment

        if any(len(clause) == 0 for clause in clauses):
            self.record(
                "conflict",
                depth,
                reason="An empty clause was found"
            )
            return None

        # Unit propagation.
        clauses, assignment = self.unit_propagation(
            clauses,
            assignment,
            depth
        )

        if clauses is None:
            return None

        if not clauses:
            return assignment

        # Pure literal elimination.
        clauses, assignment = self.pure_literal_elimination(
            clauses,
            assignment,
            depth
        )

        if clauses is None:
            return None

        if not clauses:
            return assignment

        variable = self.choose_variable(
            clauses,
            assignment
        )

        if variable is None:
            return assignment

        # Try TRUE first, then FALSE.
        for value in (True, False):

            literal = variable if value else -variable

            self.record(
                "branch_decision",
                depth,
                variable=variable,
                value=value,
                explanation=(
                    f"Branching on variable {variable} = {value}"
                )
            )

            new_assignment = dict(assignment)
            new_assignment[variable] = value

            new_clauses = self.simplify(
                clauses,
                literal
            )

            if new_clauses is None:

                self.record(
                    "conflict",
                    depth,
                    reason="Branch decision produced an empty clause",
                    variable=variable,
                    value=value
                )

                self.record(
                    "backtrack",
                    depth,
                    variable=variable,
                    failed_value=value
                )

                continue

            result = self.dpll(
                new_clauses,
                new_assignment,
                depth + 1
            )

            if result is not None:
                return result

            self.record(
                "backtrack",
                depth,
                variable=variable,
                failed_value=value,
                explanation=(
                    f"Branch variable {variable} = {value} "
                    f"failed; trying the alternative"
                )
            )

        self.record(
            "branch_exhausted",
            depth,
            variable=variable,
            explanation="Both truth assignments failed"
        )

        return None

    # --------------------------------------------------------
    # SOLVE
    # --------------------------------------------------------

    def solve(self):

        if self.timeout_seconds is not None:
            self.deadline = monotonic() + self.timeout_seconds
        self.check_deadline()
        if any(len(clause) == 0 for clause in self.clauses):
            self.record(
                "conflict",
                0,
                reason="Initial CNF contains an empty clause"
            )
            return False, None

        if not self.clauses:
            self.record(
                "satisfiable",
                0,
                explanation="No clauses remain"
            )
            return True, {}

        try:
            model = self.dpll(self.clauses, {}, 0)
        except RecursionError as error:
            raise SATLimitError("SAT search exceeded the recursion limit.") from error

        if model is None:
            self.record(
                "unsatisfiable",
                0,
                explanation="All DPLL branches resulted in conflicts"
            )
            return False, None

        self.record(
            "satisfiable",
            0,
            explanation="A satisfying assignment was found"
        )

        return True, model


# ============================================================
# 5. SAT CHECK FOR MULTIPLE FORMULAS
# ============================================================

def check_satisfiability(formulas, *, timeout_seconds=SAT_TIMEOUT_SECONDS):

    encoder = TseitinEncoder()

    for index, formula in enumerate(formulas):

        if index > MAX_PREMISES:
            raise PLParseError("Too many formulas for one SAT check.")
        ast = PLParser(formula).parse()

        encoder.add_formula(ast)

    solver = DPLLSolver(
        encoder.get_clauses(), timeout_seconds=timeout_seconds
    )

    satisfiable, model = solver.solve()

    if not satisfiable:
        return {
            "satisfiable": False,
            "model": None,
            "steps": solver.steps,
            "proof_trace": solver.trace
        }

    proposition_model = {}

    for variable, name in encoder.id_to_proposition.items():

        # Tseitin auxiliary variables are not exposed.
        # Unassigned proposition variables are don't-care variables.
        proposition_model[name] = model.get(
            variable,
            False
        )

    return {
        "satisfiable": True,
        "model": proposition_model,
        "steps": solver.steps,
        "proof_trace": solver.trace
    }


# ============================================================
# 6. HUMAN-READABLE TRACE GENERATION
# ============================================================

def generate_trace_explanation(trace):

    explanations = []

    for event in trace:

        event_type = event["event"]
        depth = event.get("depth", 0)
        prefix = "  " * depth

        if event_type == "unit_propagation":
            explanations.append(
                prefix
                + f"Unit propagation: variable "
                f"{event['variable']} = {event['value']}"
            )

        elif event_type == "pure_literal":
            explanations.append(
                prefix
                + f"Pure literal elimination: variable "
                f"{event['variable']} = {event['value']}"
            )

        elif event_type == "branch_decision":
            explanations.append(
                prefix
                + f"Decision: variable "
                f"{event['variable']} = {event['value']}"
            )

        elif event_type == "conflict":
            explanations.append(
                prefix
                + f"Conflict: {event.get('reason', 'Conflict detected')}"
            )

        elif event_type == "backtrack":
            explanations.append(
                prefix
                + f"Backtracking: variable "
                f"{event['variable']} = {event['failed_value']} failed"
            )

        elif event_type == "satisfiable_branch":
            explanations.append(
                prefix + "Branch satisfied: all clauses are true"
            )

        elif event_type == "branch_exhausted":
            explanations.append(
                prefix
                + f"Both branches exhausted for variable "
                f"{event['variable']}"
            )

        elif event_type == "unsatisfiable":
            explanations.append(
                "UNSAT: all DPLL branches resulted in conflicts"
            )

        elif event_type == "satisfiable":
            explanations.append(
                "SAT: a satisfying assignment was found"
            )

    return explanations


# ============================================================
# 7. PROPOSITIONAL LOGIC VERIFIER
# ============================================================

def verify_pl(premises, conclusion):

    """
    Verifies whether a propositional conclusion follows
    from a collection of propositional premises.

    Results:
        ENTAILED
        CONTRADICTED
        UNKNOWN
        INCONSISTENT_PREMISES

    The proof_trace field contains the DPLL execution trace
    for each SAT check.
    """

    if not isinstance(premises, (list, tuple)):
        raise TypeError(
            "premises must be a list or tuple"
        )

    if not premises:
        raise ValueError(
            "At least one premise is required"
        )

    if len(premises) > MAX_PREMISES or not all(isinstance(p, str) for p in premises):
        raise PLParseError("Expected at most 128 premise strings.")

    if not isinstance(conclusion, str):
        raise TypeError(
            "conclusion must be a string"
        )

    premises = [
        p.strip() for p in premises
    ]

    conclusion = conclusion.strip()

    if not conclusion:
        raise ValueError(
            "Conclusion cannot be empty"
        )

    # --------------------------------------------------------
    # STEP 1: Check consistency of premises
    # --------------------------------------------------------

    consistency = check_satisfiability(premises)

    if not consistency["satisfiable"]:

        return {
            "status": "INCONSISTENT_PREMISES",
            "entailed": False,
            "premises_consistent": False,
            "reason": (
                "The premises are logically inconsistent. "
                "Under classical logic, an inconsistent "
                "set of premises entails every formula."
            ),
            "model": None,
            "sat_steps": {
                "consistency": consistency["steps"]
            },
            "proof_trace": {
                "consistency": consistency["proof_trace"]
            },
            "explanation": {
                "consistency": generate_trace_explanation(
                    consistency["proof_trace"]
                )
            }
        }

    # --------------------------------------------------------
    # STEP 2: Check entailment
    #
    # Premises AND NOT conclusion
    #
    # UNSAT => conclusion is entailed
    # --------------------------------------------------------

    entailment_test = check_satisfiability(
        premises + [f"!({conclusion})"]
    )

    if not entailment_test["satisfiable"]:

        return {
            "status": "ENTAILED",
            "entailed": True,
            "premises_consistent": True,
            "reason": (
                "The premises together with the negation "
                "of the conclusion are unsatisfiable. "
                "Therefore, the conclusion is logically entailed."
            ),
            "model": None,
            "sat_steps": {
                "consistency": consistency["steps"],
                "entailment": entailment_test["steps"]
            },
            "proof_trace": {
                "consistency": consistency["proof_trace"],
                "entailment": entailment_test["proof_trace"]
            },
            "explanation": {
                "consistency": generate_trace_explanation(
                    consistency["proof_trace"]
                ),
                "entailment": generate_trace_explanation(
                    entailment_test["proof_trace"]
                ),
                "final": (
                    "The premises together with the negated "
                    "conclusion are UNSAT. Hence, the conclusion "
                    "is entailed by the premises."
                )
            }
        }

    # --------------------------------------------------------
    # STEP 3: Check contradiction
    #
    # Premises AND conclusion
    #
    # UNSAT => premises entail NOT conclusion
    # --------------------------------------------------------

    contradiction_test = check_satisfiability(
        premises + [conclusion]
    )

    if not contradiction_test["satisfiable"]:

        return {
            "status": "CONTRADICTED",
            "entailed": False,
            "premises_consistent": True,
            "reason": (
                "The premises together with the conclusion "
                "are unsatisfiable. Therefore, the premises "
                "entail the negation of the conclusion."
            ),
            "model": entailment_test["model"],
            "sat_steps": {
                "consistency": consistency["steps"],
                "entailment": entailment_test["steps"],
                "contradiction": contradiction_test["steps"]
            },
            "proof_trace": {
                "consistency": consistency["proof_trace"],
                "entailment": entailment_test["proof_trace"],
                "contradiction": contradiction_test["proof_trace"]
            },
            "explanation": {
                "consistency": generate_trace_explanation(
                    consistency["proof_trace"]
                ),
                "entailment": generate_trace_explanation(
                    entailment_test["proof_trace"]
                ),
                "contradiction": generate_trace_explanation(
                    contradiction_test["proof_trace"]
                ),
                "final": (
                    "The premises together with the conclusion "
                    "are UNSAT. Therefore, the premises entail "
                    "the negation of the conclusion."
                )
            }
        }

    # --------------------------------------------------------
    # STEP 4: Neither conclusion nor its negation follows
    # --------------------------------------------------------

    return {
        "status": "UNKNOWN",
        "entailed": False,
        "premises_consistent": True,
        "reason": (
            "Both the conclusion and its negation are "
            "consistent with the premises. Therefore, "
            "the premises do not determine the conclusion."
        ),
        "model": entailment_test["model"],
        "sat_steps": {
            "consistency": consistency["steps"],
            "entailment": entailment_test["steps"],
            "contradiction": contradiction_test["steps"]
        },
        "proof_trace": {
            "consistency": consistency["proof_trace"],
            "entailment": entailment_test["proof_trace"],
            "contradiction": contradiction_test["proof_trace"]
        },
        "explanation": {
            "consistency": generate_trace_explanation(
                consistency["proof_trace"]
            ),
            "entailment": generate_trace_explanation(
                entailment_test["proof_trace"]
            ),
            "contradiction": generate_trace_explanation(
                contradiction_test["proof_trace"]
            ),
            "final": (
                "Both the conclusion and its negation are "
                "satisfiable with the premises. The premises "
                "therefore do not determine the conclusion."
            )
        }
    }


# ============================================================
# 8. MANUAL EXECUTION
# ============================================================

if __name__ == "__main__":

    premises = [
        "R -> W",
        "R"
    ]

    conclusion = "W"

    result = verify_pl(
        premises,
        conclusion
    )

    print("\nPROPOSITIONAL LOGIC VERIFICATION")
    print("=" * 65)

    print("\nPremises:")
    for premise in premises:
        print(" ", premise)

    print("\nConclusion:")
    print(" ", conclusion)

    print("\nVerification Status:")
    print(result["status"])

    print("\nReason:")
    print(result["reason"])

    print("\nSAT Solver Steps:")
    print(result["sat_steps"])

    print("\nProof Trace:")

    for check_name, events in result["proof_trace"].items():

        print(f"\n{check_name.upper()} CHECK")
        print("-" * 50)

        for event in events:
            print(event)

    print("\nHuman-readable Explanation:")

    for check_name, lines in result["explanation"].items():

        print(f"\n{check_name.upper()}")

        if isinstance(lines, list):
            for line in lines:
                print(" ", line)
        else:
            print(" ", lines)
