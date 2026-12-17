"""Restricted SymPy Mathematical Verification Service.

Supports Class 10 arithmetic, algebraic expressions, linear equations,
quadratic equations, and factorisation. Explicitly marks unsupported
problems or illegible inputs as `unavailable` rather than guessing.
"""

from __future__ import annotations

import re
from typing import Optional
import sympy as sp
from sympy import FiniteSet, S, Symbol, Union, fraction, simplify, solveset
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from .schemas import (
    ReasoningStep,
    StepStatus,
    SymPyAnalysisReport,
    SymPyStepVerification,
    VerificationStatus,
)

# Strict whitelist of allowed symbols and safe functions
_ALLOWED_VAR_NAMES = set("xyzabcnktpqr")
_SAFE_SYMBOLS: dict[str, Symbol] = {ch: sp.Symbol(ch, real=True) for ch in _ALLOWED_VAR_NAMES}
_SAFE_LOCAL_DICT: dict[str, object] = {
    **_SAFE_SYMBOLS,
    "sqrt": sp.sqrt,
    "Abs": sp.Abs,
    "abs": sp.Abs,
    "Rational": sp.Rational,
}
_SAFE_GLOBAL_DICT: dict[str, object] = {
    "__builtins__": {},
    "Integer": sp.Integer,
    "Float": sp.Float,
    "Rational": sp.Rational,
    "Symbol": sp.Symbol,
}
_ALLOWED_IDENTIFIERS = set(_SAFE_LOCAL_DICT.keys())

_FORBIDDEN_SUBSTRINGS = (
    "__",
    "import",
    "eval",
    "exec",
    "open",
    "lambda",
    "getattr",
    "setattr",
    "delattr",
    "compile",
    "globals",
    "locals",
    "system",
    "subprocess",
    "os.",
    "sys.",
)

_UNSUPPORTED_KEYWORDS = (
    "prove",
    "theorem",
    "triangle",
    "angle",
    "circle",
    "tangent",
    "chord",
    "radius",
    "diameter",
    "perimeter",
    "area",
    "volume",
    "surface",
    "probability",
    "mean",
    "median",
    "mode",
    "sin",
    "cos",
    "tan",
    "cot",
    "sec",
    "csc",
    "log",
    "ln",
    "lim",
    "integral",
    "derivative",
    "matrix",
    "illegible",
    "?",
)

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)


class UnsafeOrUnsupportedExpressionError(ValueError):
    """Raised when an expression is unsafe, malformed, or out of scope."""


def _preprocess_math_text(raw: str) -> str:
    """Normalize common Unicode and basic LaTeX math notation safely."""
    text = raw.strip()
    if not text:
        raise UnsafeOrUnsupportedExpressionError("Empty expression")

    # Strip leading step markers like "Step 1:" or "1)"
    text = re.sub(r"^(?:step\s*\d+\s*[:.\-]\s*|\d+\s*[).:]\s*)", "", text, flags=re.IGNORECASE)

    # Strip common question prefixes
    text = re.sub(
        r"^(?:solve(?:\s+for\s+[a-z])?\s*[:\-]?\s*|factori[sz]e\s*[:\-]?\s*|simplify\s*[:\-]?\s*|find\s+[a-z]\s*[:\-]?\s*)",
        "",
        text,
        flags=re.IGNORECASE,
    )

    # Strip LaTeX delimiters and formatting commands
    text = text.replace("$$", "").replace("$", "")
    text = text.replace(r"\left", "").replace(r"\right", "")
    text = re.sub(r"\\text\{[^}]*\}", "", text)

    # Replace basic LaTeX operators
    text = text.replace(r"\cdot", "*").replace(r"\times", "*").replace(r"\div", "/")

    # Replace bounded \frac{a}{b} (non-nested single level)
    for _ in range(3):
        text = re.sub(
            r"\\frac\{([^{}]+)\}\{([^{}]+)\}",
            r"((\1)/(\2))",
            text,
        )
    # Replace \sqrt{a}
    text = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", text)

    # Unicode replacements
    replacements = {
        "−": "-",
        "–": "-",
        "—": "-",
        "×": "*",
        "·": "*",
        "÷": "/",
        "²": "^2",
        "³": "^3",
        "¹": "^1",
        "⁰": "^0",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)

    return text.strip()


def _validate_safe_expression_string(expr_str: str) -> None:
    """Enforce strict character, length, and identifier allowlists before parsing."""
    if len(expr_str) > 200:
        raise UnsafeOrUnsupportedExpressionError("Expression exceeds maximum length")

    lowered = expr_str.lower()
    for bad in _FORBIDDEN_SUBSTRINGS:
        if bad in lowered:
            raise UnsafeOrUnsupportedExpressionError(f"Forbidden token in expression: {bad}")

    for kw in _UNSUPPORTED_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", lowered) if kw.isalpha() else kw in lowered:
            raise UnsafeOrUnsupportedExpressionError(f"Unsupported math topic or unclear token: {kw}")

    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/^().,\s]+", expr_str):
        raise UnsafeOrUnsupportedExpressionError("Unsupported characters in expression")

    # Verify every identifier is in the safe allowlist
    tokens = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", expr_str)
    for tok in tokens:
        if tok in _ALLOWED_IDENTIFIERS:
            continue
        # Implicit multiplication like "2x" won't match above since it starts with a digit,
        # but "xy" or "ax" would match as a single identifier; split single-letter vars only if all letters are vars
        if all(ch in _ALLOWED_VAR_NAMES for ch in tok):
            continue
        raise UnsafeOrUnsupportedExpressionError(f"Unsupported identifier: {tok}")


def safe_parse_expr(raw_expr: str) -> sp.Expr:
    """Parse a single mathematical expression safely with no eval()."""
    cleaned = _preprocess_math_text(raw_expr)
    if "=" in cleaned:
        raise UnsafeOrUnsupportedExpressionError("Expected expression without '='")
    # Handle implicit multiplication of multi-letter variable tokens like "xy" -> "x*y"
    _validate_safe_expression_string(cleaned)
    normalized = _expand_adjacent_vars(cleaned)
    try:
        expr = parse_expr(
            normalized,
            local_dict=_SAFE_LOCAL_DICT,
            global_dict=_SAFE_GLOBAL_DICT,
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except Exception as exc:
        raise UnsafeOrUnsupportedExpressionError(f"Could not parse expression: {raw_expr}") from exc

    if not isinstance(expr, sp.Basic):
        raise UnsafeOrUnsupportedExpressionError("Parsed object is not a SymPy expression")
    return expr


def _expand_adjacent_vars(expr_str: str) -> str:
    """Insert '*' between adjacent single-letter variable characters except known functions."""
    def _repl(match: re.Match[str]) -> str:
        word = match.group(0)
        if word in _ALLOWED_IDENTIFIERS:
            return word
        return "*".join(list(word))

    return re.sub(r"[a-zA-Z_][a-zA-Z0-9_]*", _repl, expr_str)


def _split_disjunction_clauses(raw: str) -> list[str]:
    """Split multi-root statements like 'x = 2 or x = 3' or 'x = 2, 3'."""
    cleaned = _preprocess_math_text(raw)
    # Match "x = 2, 3" or "x = 2, -3"
    multi_val_match = re.fullmatch(
        r"([a-zA-Z])\s*=\s*([^,=]+(?:\s*,\s*[^,=]+)+)",
        cleaned,
    )
    if multi_val_match:
        var_name = multi_val_match.group(1)
        vals = [v.strip() for v in multi_val_match.group(2).split(",") if v.strip()]
        return [f"{var_name} = {v}" for v in vals]

    # Split on " or " / ";"
    parts = re.split(r"\s+\bor\b\s+|;", cleaned, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _parse_equation_or_expr(raw: str) -> tuple[str, list[tuple[sp.Expr, Optional[sp.Expr]]]]:
    """Return ('equation', [(lhs, rhs), ...]) or ('expression', [(expr, None)])."""
    clauses = _split_disjunction_clauses(raw)
    if not clauses:
        raise UnsafeOrUnsupportedExpressionError("Empty mathematical statement")

    if any("=" in c for c in clauses):
        eqs: list[tuple[sp.Expr, Optional[sp.Expr]]] = []
        for c in clauses:
            if c.count("=") != 1:
                raise UnsafeOrUnsupportedExpressionError(f"Malformed equation: {c}")
            lhs_raw, rhs_raw = c.split("=", 1)
            lhs = safe_parse_expr(lhs_raw)
            rhs = safe_parse_expr(rhs_raw)
            eqs.append((lhs, rhs))
        return "equation", eqs

    if len(clauses) > 1:
        raise UnsafeOrUnsupportedExpressionError("Multiple expression clauses without '='")
    return "expression", [(safe_parse_expr(clauses[0]), None)]


def _extract_denominators(expr: sp.Expr) -> list[sp.Expr]:
    """Extract non-constant denominators from an expression."""
    denoms: list[sp.Expr] = []
    for sub in sp.preorder_traversal(expr):
        if isinstance(sub, sp.Pow) and sub.exp.is_Number and sub.exp < 0:
            denoms.append(sub.base)
    _, den = fraction(sp.together(expr))
    if den != 1:
        denoms.append(den)
    return [d for d in denoms if d.free_symbols]


def _solve_equation_clauses(
    eqs: list[tuple[sp.Expr, Optional[sp.Expr]]]
) -> tuple[Optional[sp.Set], Optional[Symbol], list[str]]:
    """Solve one or a disjunction of single-variable equations and check domain restrictions."""
    all_symbols: set[Symbol] = set()
    for lhs, rhs in eqs:
        all_symbols.update(lhs.free_symbols)
        if rhs is not None:
            all_symbols.update(rhs.free_symbols)

    if len(all_symbols) == 0:
        # Pure numeric equality check (e.g., "5 = 5" or "2 = 3")
        truths = [simplify(lhs - rhs) == 0 for lhs, rhs in eqs if rhs is not None]
        if all(truths):
            return S.Reals, None, []
        return S.EmptySet, None, []

    if len(all_symbols) > 1:
        # Multi-variable equations are treated conservatively unless directly equivalent algebraically
        return None, None, []

    var = next(iter(all_symbols))
    combined = S.EmptySet
    domain_warnings: list[str] = []
    excluded = S.EmptySet

    for lhs, rhs in eqs:
        assert rhs is not None
        diff = lhs - rhs
        denoms = _extract_denominators(lhs) + _extract_denominators(rhs)
        for d in denoms:
            bad = solveset(d, var, domain=S.Complexes)
            if isinstance(bad, FiniteSet) and len(bad) > 0:
                excluded = Union(excluded, bad)
                domain_warnings.append(
                    f"Domain restriction: {d} cannot equal 0 (excludes {var} = {', '.join(str(x) for x in bad)})."
                )
        sol = solveset(diff, var, domain=S.Complexes)
        combined = Union(combined, sol)

    if excluded != S.EmptySet and isinstance(combined, FiniteSet):
        filtered = FiniteSet(*(s for s in combined if s not in excluded))
        combined = filtered

    return combined, var, list(dict.fromkeys(domain_warnings))


def _format_solution_set(sol: Optional[sp.Set]) -> list[str]:
    if sol is None:
        return []
    if isinstance(sol, FiniteSet):
        ordered = sorted(list(sol), key=lambda v: (not v.is_real, str(v)))
        return [str(v) for v in ordered]
    return [str(sol)]


def _classify_problem_type(kind: str, parsed_items: list[tuple[sp.Expr, Optional[sp.Expr]]]) -> str:
    if kind == "expression":
        expr = parsed_items[0][0]
        if not expr.free_symbols:
            return "arithmetic"
        poly_deg = _max_degree(expr)
        if poly_deg == 2:
            return "quadratic_expression_or_factorisation"
        if poly_deg == 1:
            return "linear_expression"
        return "algebraic_expression"

    lhs, rhs = parsed_items[0]
    assert rhs is not None
    diff = simplify(lhs - rhs)
    if not diff.free_symbols:
        return "arithmetic_identity"
    deg = _max_degree(diff)
    if deg == 1:
        return "linear_equation"
    if deg == 2:
        return "quadratic_equation"
    return "algebraic_equation"


def _max_degree(expr: sp.Expr) -> int:
    syms = list(expr.free_symbols)
    if not syms:
        return 0
    try:
        poly = sp.Poly(sp.expand(expr), *syms)
        return int(poly.total_degree())
    except Exception:
        return -1


def verify_equivalence(statement_a: str, statement_b: str) -> dict:
    """Verify mathematical equivalence between two expressions or equations."""
    try:
        kind_a, items_a = _parse_equation_or_expr(statement_a)
        kind_b, items_b = _parse_equation_or_expr(statement_b)
    except UnsafeOrUnsupportedExpressionError as exc:
        return {
            "status": VerificationStatus.UNAVAILABLE,
            "equivalent": None,
            "lost_solutions": [],
            "extraneous_solutions": [],
            "domain_warnings": [],
            "note": str(exc),
        }

    if kind_a != kind_b:
        return {
            "status": VerificationStatus.VERIFIED_INVALID,
            "equivalent": False,
            "lost_solutions": [],
            "extraneous_solutions": [],
            "domain_warnings": [],
            "note": f"Cannot equate a {kind_a} with a {kind_b}.",
        }

    if kind_a == "expression":
        expr_a = items_a[0][0]
        expr_b = items_b[0][0]
        denoms_a = _extract_denominators(expr_a)
        denoms_b = _extract_denominators(expr_b)
        warnings = []
        if len(denoms_a) != len(denoms_b):
            warnings.append("Denominator structure changed; check domain restrictions.")
        is_eq = simplify(expr_a - expr_b) == 0
        return {
            "status": VerificationStatus.VERIFIED_VALID if is_eq else VerificationStatus.VERIFIED_INVALID,
            "equivalent": bool(is_eq),
            "lost_solutions": [],
            "extraneous_solutions": [],
            "domain_warnings": warnings,
            "note": (
                "Expressions are algebraically equivalent."
                if is_eq
                else "Expressions are NOT algebraically equivalent."
            ),
        }

    sol_a, var_a, warn_a = _solve_equation_clauses(items_a)
    sol_b, var_b, warn_b = _solve_equation_clauses(items_b)
    warnings = list(dict.fromkeys(warn_a + warn_b))

    if sol_a is None or sol_b is None:
        # Multi-variable fallback: check exact algebraic difference equivalence
        if len(items_a) == 1 and len(items_b) == 1:
            diff_a = simplify(items_a[0][0] - items_a[0][1])
            diff_b = simplify(items_b[0][0] - items_b[0][1])
            ratio = simplify(diff_a / diff_b) if diff_b != 0 else None
            is_eq = diff_a == diff_b or (ratio is not None and not ratio.free_symbols and ratio != 0)
            return {
                "status": VerificationStatus.VERIFIED_VALID if is_eq else VerificationStatus.VERIFIED_INVALID,
                "equivalent": bool(is_eq),
                "lost_solutions": [],
                "extraneous_solutions": [],
                "domain_warnings": warnings,
                "note": "Multi-variable equation equivalence checked algebraically.",
            }
        return {
            "status": VerificationStatus.UNAVAILABLE,
            "equivalent": None,
            "lost_solutions": [],
            "extraneous_solutions": [],
            "domain_warnings": warnings,
            "note": "Multi-variable disjunction cannot be symbolically verified.",
        }

    if var_a is not None and var_b is not None and var_a != var_b:
        return {
            "status": VerificationStatus.VERIFIED_INVALID,
            "equivalent": False,
            "lost_solutions": _format_solution_set(sol_a),
            "extraneous_solutions": _format_solution_set(sol_b),
            "domain_warnings": warnings,
            "note": f"Variable changed unexpectedly from {var_a} to {var_b}.",
        }

    if isinstance(sol_a, FiniteSet) and isinstance(sol_b, FiniteSet):
        lost = [str(x) for x in sorted(list(sol_a - sol_b), key=str)]
        extra = [str(x) for x in sorted(list(sol_b - sol_a), key=str)]
        is_eq = len(lost) == 0 and len(extra) == 0
        if is_eq:
            note = "Solution sets are identical."
        else:
            parts = []
            if lost:
                parts.append(f"lost solution(s): {', '.join(lost)}")
            if extra:
                parts.append(f"introduced extraneous/incorrect solution(s): {', '.join(extra)}")
            note = "Equations are NOT equivalent (" + "; ".join(parts) + ")."
        return {
            "status": VerificationStatus.VERIFIED_VALID if is_eq else VerificationStatus.VERIFIED_INVALID,
            "equivalent": is_eq,
            "lost_solutions": lost,
            "extraneous_solutions": extra,
            "domain_warnings": warnings,
            "note": note,
        }

    is_eq = sol_a == sol_b
    return {
        "status": VerificationStatus.VERIFIED_VALID if is_eq else VerificationStatus.VERIFIED_INVALID,
        "equivalent": bool(is_eq),
        "lost_solutions": [],
        "extraneous_solutions": [],
        "domain_warnings": warnings,
        "note": "Equations are equivalent." if is_eq else "Equation solution sets do not match.",
    }


def verify_step_sequence(
    original_question: str,
    steps: list[ReasoningStep],
) -> SymPyAnalysisReport:
    """Verify a student's step-by-step solution against the original question."""
    try:
        q_kind, q_items = _parse_equation_or_expr(original_question)
    except UnsafeOrUnsupportedExpressionError as exc:
        return SymPyAnalysisReport(
            overall_status=VerificationStatus.UNAVAILABLE,
            problem_type="unsupported",
            notes=f"Symbolic verification unavailable for original question: {exc}",
        )

    problem_type = _classify_problem_type(q_kind, q_items)
    expected_solutions: list[str] = []
    if q_kind == "equation":
        q_sol, _, _ = _solve_equation_clauses(q_items)
        expected_solutions = _format_solution_set(q_sol)

    if not steps:
        return SymPyAnalysisReport(
            overall_status=VerificationStatus.UNAVAILABLE,
            problem_type=problem_type,
            expected_solutions=expected_solutions,
            notes="No reasoning steps provided to verify.",
        )

    step_verifications: list[SymPyStepVerification] = []
    prev_statement = original_question
    first_invalid_step: Optional[int] = None
    first_invalid_reason: Optional[str] = None
    any_unavailable = False

    for step in steps:
        # Compare against previous step AND check consistency with original question
        res_prev = verify_equivalence(prev_statement, step.expression)
        res_orig = verify_equivalence(original_question, step.expression)

        if res_prev["status"] == VerificationStatus.UNAVAILABLE:
            any_unavailable = True
            step_verifications.append(
                SymPyStepVerification(
                    step_number=step.step_number,
                    expression=step.expression,
                    status=VerificationStatus.UNAVAILABLE,
                    equivalent_to_previous=None,
                    note=res_prev["note"],
                )
            )
            # Do not blindly chain past an unparseable step
            continue

        is_valid = bool(res_prev["equivalent"])
        if not is_valid and first_invalid_step is None:
            first_invalid_step = step.step_number
            first_invalid_reason = res_prev["note"]

        step_verifications.append(
            SymPyStepVerification(
                step_number=step.step_number,
                expression=step.expression,
                status=(
                    VerificationStatus.VERIFIED_VALID
                    if is_valid
                    else VerificationStatus.VERIFIED_INVALID
                ),
                equivalent_to_previous=is_valid,
                lost_solutions=res_prev["lost_solutions"],
                extraneous_solutions=res_prev["extraneous_solutions"],
                domain_warnings=res_prev["domain_warnings"],
                note=(
                    res_prev["note"]
                    if is_valid
                    else f"{res_prev['note']} (vs. original: {res_orig['note']})"
                ),
            )
        )
        prev_statement = step.expression

    if first_invalid_step is not None:
        overall = VerificationStatus.VERIFIED_INVALID
        notes = f"First symbolic breakdown detected at step {first_invalid_step}: {first_invalid_reason}"
    elif any_unavailable and all(
        sv.status == VerificationStatus.UNAVAILABLE for sv in step_verifications
    ):
        overall = VerificationStatus.UNAVAILABLE
        notes = "Symbolic verification unavailable for all steps."
    elif any_unavailable:
        overall = VerificationStatus.UNAVAILABLE
        notes = "Partial symbolic verification: one or more steps could not be parsed safely."
    else:
        overall = VerificationStatus.VERIFIED_VALID
        notes = "All steps are symbolically equivalent to the original problem."

    return SymPyAnalysisReport(
        overall_status=overall,
        problem_type=problem_type,
        expected_solutions=expected_solutions,
        first_invalid_step=first_invalid_step,
        first_invalid_reason=first_invalid_reason,
        step_verifications=step_verifications,
        notes=notes,
    )


def verify_candidate_solution(question: str, candidate: str) -> dict:
    """Verify whether a candidate answer (equation or roots) solves the question."""
    try:
        q_kind, q_items = _parse_equation_or_expr(question)
    except UnsafeOrUnsupportedExpressionError as exc:
        return {
            "status": VerificationStatus.UNAVAILABLE,
            "is_correct": None,
            "note": f"Cannot verify question symbolically: {exc}",
        }

    # If question is an equation and student submits bare numbers like "2, 3" or "2 and 3"
    normalized_candidate = candidate.strip()
    if q_kind == "equation" and "=" not in normalized_candidate:
        q_sol, var, _ = _solve_equation_clauses(q_items)
        if var is not None:
            # Normalize "2 and 3" -> "x = 2 or x = 3"
            parts = re.split(r"\s+and\s+|\s+or\s+|,", normalized_candidate, flags=re.IGNORECASE)
            parts = [p.strip() for p in parts if p.strip()]
            if parts:
                normalized_candidate = " or ".join(f"{var} = {p}" for p in parts)

    res = verify_equivalence(question, normalized_candidate)
    return {
        "status": res["status"],
        "is_correct": res["equivalent"],
        "lost_solutions": res["lost_solutions"],
        "extraneous_solutions": res["extraneous_solutions"],
        "domain_warnings": res["domain_warnings"],
        "note": res["note"],
    }


def verify_transfer_question(
    question: str,
    expected_answer: str,
    student_answer: Optional[str] = None,
) -> dict:
    """Verify that expected_answer solves question, and optionally grade student_answer."""
    expected_check = verify_candidate_solution(question, expected_answer)
    if expected_check["status"] != VerificationStatus.VERIFIED_VALID:
        return {
            "question_verified": False,
            "status": expected_check["status"],
            "student_correct": None,
            "note": f"Expected answer failed SymPy verification: {expected_check['note']}",
        }

    if student_answer is None:
        return {
            "question_verified": True,
            "status": VerificationStatus.VERIFIED_VALID,
            "student_correct": None,
            "note": "Transfer question and expected answer verified by SymPy.",
        }

    student_check = verify_candidate_solution(question, student_answer)
    return {
        "question_verified": True,
        "status": student_check["status"],
        "student_correct": student_check["is_correct"],
        "lost_solutions": student_check.get("lost_solutions", []),
        "extraneous_solutions": student_check.get("extraneous_solutions", []),
        "note": student_check["note"],
    }


def find_verified_counterexample(
    prev_statement: str,
    broken_statement: str,
    avoid_roots: Optional[list[str]] = None,
) -> Optional[str]:
    """Find a SymPy-verified numerical counterexample proving two equations are not equivalent.

    Prioritizes values outside `avoid_roots` so the counterexample does not leak
    the final answer to the student.
    """
    try:
        kind_a, items_a = _parse_equation_or_expr(prev_statement)
        kind_b, items_b = _parse_equation_or_expr(broken_statement)
    except UnsafeOrUnsupportedExpressionError:
        return None

    if kind_a != "equation" or kind_b != "equation" or len(items_a) != 1 or len(items_b) != 1:
        return None

    lhs_a, rhs_a = items_a[0]
    lhs_b, rhs_b = items_b[0]
    assert rhs_a is not None and rhs_b is not None

    syms = (lhs_a - rhs_a).free_symbols | (lhs_b - rhs_b).free_symbols
    if len(syms) != 1:
        return None
    var = next(iter(syms))

    avoid_set = set(avoid_roots or [])
    candidates = [4, -2, 5, 3, 1, -1, 6, 0, 2]
    # Try non-roots first, then fall back to roots if needed
    ordered = [c for c in candidates if str(c) not in avoid_set] + [
        c for c in candidates if str(c) in avoid_set
    ]

    for val in ordered:
        try:
            la = simplify(lhs_a.subs(var, val))
            ra = simplify(rhs_a.subs(var, val))
            lb = simplify(lhs_b.subs(var, val))
            rb = simplify(rhs_b.subs(var, val))
            eq_a = simplify(la - ra) == 0
            eq_b = simplify(lb - rb) == 0
            # Case 1: One equation holds at var=val while the other fails
            if eq_a != eq_b:
                return (
                    f"Test `{var} = {val}`: in `{prev_statement}`, the two sides are `{la}` and `{ra}` "
                    f"({'equal' if eq_a else 'not equal'}), whereas in `{broken_statement}`, the two sides are "
                    f"`{lb}` and `{rb}` ({'equal' if eq_b else 'not equal'}). Because truth values differ, "
                    "the transformation is not equivalent."
                )
        except Exception:
            continue

    # Case 2: Try showing a non-root breaks LHS transformation when RHS stayed constant
    for val in ordered:
        try:
            la = simplify(lhs_a.subs(var, val))
            ra = simplify(rhs_a.subs(var, val))
            lb = simplify(lhs_b.subs(var, val))
            rb = simplify(rhs_b.subs(var, val))
            if simplify(ra - rb) == 0 and simplify(la - lb) != 0:
                return (
                    f"Test `{var} = {val}`: in `{prev_statement}`, the left side gives `{la}`, whereas in "
                    f"`{broken_statement}`, the left side gives `{lb}` (`{la} != {lb}`), while the right side stayed `{rb}`. "
                    "Changing only one side breaks equality."
                )
        except Exception:
            continue

    return None


def merge_sympy_into_steps(
    steps: list[ReasoningStep],
    report: SymPyAnalysisReport,
) -> list[ReasoningStep]:
    """Enrich reasoning steps with SymPy verification notes without erasing uncertainty."""
    by_num = {sv.step_number: sv for sv in report.step_verifications}
    merged: list[ReasoningStep] = []
    for step in steps:
        sv = by_num.get(step.step_number)
        if sv is None:
            merged.append(step)
            continue

        new_status = step.status
        note = step.verification_note
        if step.status != StepStatus.UNCERTAIN:
            if sv.status == VerificationStatus.VERIFIED_INVALID:
                new_status = StepStatus.INCORRECT
                note = f"SymPy: {sv.note}"
            elif sv.status == VerificationStatus.VERIFIED_VALID:
                new_status = StepStatus.CORRECT
                note = f"SymPy: {sv.note}"
            else:
                note = note or f"SymPy unavailable: {sv.note}"
        else:
            note = f"{note} (SymPy: {sv.note})".strip()

        merged.append(
            step.model_copy(update={"status": new_status, "verification_note": note})
        )
    return merged
