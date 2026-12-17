"""Deterministic Python State Machine for Adaptive Misconception-Driven Tutoring."""

from __future__ import annotations

import re
import uuid
from typing import Optional

from .config import get_settings
from .schemas import (
    ChatMessage,
    CreateSessionRequest,
    DiagnosticEvidenceItem,
    EvidenceStatus,
    LearningLanguage,
    MisconceptionCategory,
    MisconceptionHypothesis,
    PostResourceAssessmentResult,
    ReasoningMap,
    RecommendationResponse,
    ResourceFeedbackRequest,
    SessionSummaryResponse,
    StrategyTimelineEntry,
    StudentEvaluation,
    TeachingStrategy,
    TransferQuestion,
    TutorTurnResponse,
    TutoringState,
    VerificationStatus,
    VisualizationSpec,
)
from .session_store import TutoringSession
from .verifier import (
    find_verified_counterexample,
    merge_sympy_into_steps,
    verify_candidate_solution,
    verify_step_sequence,
    verify_transfer_question,
)

# Ordered strategy escalation ladder to guarantee strategy switching without repetition
_STRATEGY_ESCALATION_ORDER: list[TeachingStrategy] = [
    TeachingStrategy.SOCRATIC_QUESTIONING,
    TeachingStrategy.COUNTEREXAMPLES,
    TeachingStrategy.CONCRETE_ANALOGIES,
    TeachingStrategy.VISUAL_EXPLANATIONS,
    TeachingStrategy.TARGETED_HINTS,
    TeachingStrategy.PREREQUISITE_MICRO_EXERCISES,
    TeachingStrategy.WORKED_EXAMPLES,
]

# Transfer question bank grouped by problem pattern, all verified with SymPy before use
_TRANSFER_QUESTION_BANK: list[dict[str, str]] = [
    {
        "pattern": "quadratic",
        "question": "x^2 - 7x + 12 = 0",
        "expected_answer": "x = 3 or x = 4",
        "concept": "Factoring quadratics and applying the zero-product property when RHS = 0",
    },
    {
        "pattern": "quadratic",
        "question": "x^2 - 6x + 8 = 0",
        "expected_answer": "x = 2 or x = 4",
        "concept": "Factoring quadratics and preserving equation equivalence",
    },
    {
        "pattern": "linear",
        "question": "3x - 7 = 11",
        "expected_answer": "x = 6",
        "concept": "Balancing linear equations with inverse operations on both sides",
    },
    {
        "pattern": "factorisation",
        "question": "x^2 - 9x + 20",
        "expected_answer": "(x - 4)(x - 5)",
        "concept": "Quadratic factorisation and sign verification",
    },
    {
        "pattern": "arithmetic",
        "question": "2*(3 + 5) - 4",
        "expected_answer": "12",
        "concept": "Order of operations and distributive property",
    },
]

_SELF_REPORTED_MASTERY_PATTERNS = (
    r"^(?:oh[,!]?\s*)?(?:i\s+)?(?:get|got|understand|understood)\s+(?:it|this|how\s+to\s+(?:do|solve)\s+(?:it|this))(?:\s+now)?[.!]*$",
    r"^(?:that\s+)?makes\s+sense(?:\s+now)?[.!]*$",
    r"^(?:ok|okay|aha|cool|thanks|thank\s+you)[.!]*$",
    r"^(?:i\s+)?(?:know|see)\s+(?:how\s+to\s+(?:do|solve)\s+(?:it|this)|now)(?:\s+now)?[.!]*$",
)

_REASONING_KEYWORDS = (
    "factor",
    "multiply",
    "multipl",
    "add",
    "subtract",
    "divide",
    "divided",
    "both sides",
    "zero",
    "product",
    "sum",
    "distribute",
    "sign",
    "balance",
    "because",
    "since",
    "therefore",
    "root",
    "substitute",
    "check",
)


def _is_vague_or_self_reported_mastery(text: str) -> bool:
    """Detect non-evidenced claims like 'I get it now' or 'makes sense'."""
    cleaned = text.strip().lower()
    if not cleaned:
        return True
    if any(re.fullmatch(pat, cleaned) for pat in _SELF_REPORTED_MASTERY_PATTERNS):
        return True
    return False


def _has_substantive_math_reasoning(text: str) -> bool:
    """Verify reasoning text contains actual mathematical justification, not empty praise."""
    cleaned = text.strip().lower()
    if len(cleaned) < 8 or _is_vague_or_self_reported_mastery(cleaned):
        return False
    return any(kw in cleaned for kw in _REASONING_KEYWORDS)


def _pick_next_strategy(
    attempted: list[TeachingStrategy],
    preferred: Optional[TeachingStrategy] = None,
) -> TeachingStrategy:
    """Choose an unattempted or non-repeating strategy."""
    last = attempted[-1] if attempted else None
    if preferred and preferred not in attempted and preferred != last:
        return preferred
    for strat in _STRATEGY_ESCALATION_ORDER:
        if strat not in attempted and strat != last:
            return strat
    if preferred and preferred != last:
        return preferred
    for strat in reversed(_STRATEGY_ESCALATION_ORDER):
        if strat != last:
            return strat
    return TeachingStrategy.WORKED_EXAMPLES


def _active_category(session: TutoringSession) -> MisconceptionCategory:
    """Return the most supported/confirmed misconception category, else leading hypothesis."""
    for status in (EvidenceStatus.CONFIRMED, EvidenceStatus.SUPPORTED):
        for hyp in session.reasoning_map.possible_causes:
            if hyp.evidence_status == status:
                return hyp.category
    if session.reasoning_map.possible_causes:
        return session.reasoning_map.possible_causes[0].category
    return MisconceptionCategory.OTHER


def _strategy_for_misconception(
    cat: MisconceptionCategory,
    attempted: list[TeachingStrategy],
) -> TeachingStrategy:
    """Select the initial remediation strategy tailored to the diagnosed misconception."""
    if cat == MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY:
        return _pick_next_strategy(attempted, TeachingStrategy.COUNTEREXAMPLES)
    if cat in (
        MisconceptionCategory.INVALID_CANCELLATION,
        MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
    ):
        return _pick_next_strategy(attempted, TeachingStrategy.VISUAL_EXPLANATIONS)
    if cat in (
        MisconceptionCategory.INCORRECT_SIGN_HANDLING,
        MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW,
    ):
        return _pick_next_strategy(attempted, TeachingStrategy.TARGETED_HINTS)
    if cat == MisconceptionCategory.INCORRECT_FACTORISATION:
        return _pick_next_strategy(attempted, TeachingStrategy.CONCRETE_ANALOGIES)
    return _pick_next_strategy(attempted, TeachingStrategy.COUNTEREXAMPLES)


def _step_pair_at_breakdown(session: TutoringSession) -> tuple[str, str]:
    """Return (previous_statement, broken_statement) around the first error step."""
    err_num = session.reasoning_map.first_error_step or 1
    broken = next(
        (s for s in session.reasoning_steps if s.step_number == err_num),
        session.reasoning_steps[0] if session.reasoning_steps else None,
    )
    prev = next(
        (s for s in session.reasoning_steps if s.step_number == err_num - 1),
        None,
    )
    prev_expr = prev.expression if prev else session.original_question
    broken_expr = broken.expression if broken else session.original_question
    return prev_expr, broken_expr


def _discloses_answer_prematurely(
    reply: str,
    session: TutoringSession,
    next_state: TutoringState,
    next_strategy: TeachingStrategy,
) -> bool:
    """Detect if a tutor message leaks the final answer before worked-example/mastery states."""
    if next_strategy == TeachingStrategy.WORKED_EXAMPLES or next_state in (
        TutoringState.NEEDS_ADDITIONAL_SUPPORT,
        TutoringState.UNDERSTANDING_DEMONSTRATED,
    ):
        return False

    lowered = reply.lower().replace(" ", "")

    # During prerequisite repair, guard the prerequisite expected answer
    if next_state == TutoringState.PREREQUISITE_REPAIR and session.current_prereq_expected:
        exp = session.current_prereq_expected.lower().replace(" ", "")
        if exp and exp in lowered and "=" in exp:
            return True
        if "/2=5" in lowered or "=5" in lowered and "2x=10" in (session.current_prereq_prompt or "").lower():
            return True

    # During transfer check, guard the transfer question roots
    if next_state == TutoringState.TRANSFER_CHECK and session.transfer_question:
        t_exp = session.transfer_question.expected_answer.lower().replace(" ", "")
        for part in re.split(r"\bor\b|,", t_exp):
            part = part.strip()
            if part and "=" in part and part in lowered:
                return True

    # Guard original question's SymPy-known roots (unless in TRANSFER_CHECK where original is already solved)
    if (
        next_state != TutoringState.TRANSFER_CHECK
        and session.sympy_report
        and session.sympy_report.expected_solutions
    ):
        roots = session.sympy_report.expected_solutions
        # Check for explicit solution statements like "x=2", "x=3", or "(x-2)(x-3)"
        matched_roots = 0
        for r in roots:
            r_clean = r.strip().lower().replace(" ", "")
            if re.search(rf"\b[a-z]\s*=\s*{re.escape(r_clean)}\b", reply.lower()):
                matched_roots += 1
        if len(roots) >= 2 and matched_roots >= 2:
            return True
        if len(roots) == 1 and matched_roots == 1:
            return True

    return False


def _non_spoiling_fallback(
    session: TutoringSession,
    strategy: TeachingStrategy,
    state: TutoringState,
) -> str:
    """Return a safe, strategy-aligned prompt if an LLM reply leaked the answer or repeated itself."""
    prev_expr, broken_expr = _step_pair_at_breakdown(session)
    if state == TutoringState.PREREQUISITE_REPAIR and session.current_prereq_prompt:
        return f"Let's focus on this quick building block without jumping ahead: {session.current_prereq_prompt}"
    if state == TutoringState.TRANSFER_CHECK and session.transfer_question:
        return (
            f"Try solving `{session.transfer_question.question}` on your own and share both "
            "your answer and a brief explanation of your reasoning."
        )
    if strategy == TeachingStrategy.COUNTEREXAMPLES:
        avoid = session.sympy_report.expected_solutions if session.sympy_report else None
        cex = find_verified_counterexample(prev_expr, broken_expr, avoid_roots=avoid)
        if cex:
            return f"Let's test whether `{prev_expr}` and `{broken_expr}` actually match:\n{cex}\nWhat operation would keep both sides equal instead?"
    if strategy in (TeachingStrategy.CONCRETE_ANALOGIES, TeachingStrategy.VISUAL_EXPLANATIONS):
        return (
            f"Think of `{prev_expr}` as a two-pan balance scale. Moving to `{broken_expr}` changed "
            "one side without doing the exact same thing to the other side. What operation on BOTH sides keeps the scale level?"
        )
    return (
        f"Look closely at the transition from `{prev_expr}` to `{broken_expr}`. "
        "Without jumping to the final number yet, what rule justifies that step?"
    )


def _is_repetitive_reply(new_reply: str, session: TutoringSession) -> bool:
    """Detect near-duplicate tutor explanations across consecutive turns."""
    prev_tutor_msgs = [m.content for m in session.messages if m.role == "tutor"]
    if not prev_tutor_msgs:
        return False
    tokens_new = set(re.findall(r"[a-z0-9]+", new_reply.lower()))
    if len(tokens_new) < 5:
        return False
    for old in prev_tutor_msgs[-2:]:
        tokens_old = set(re.findall(r"[a-z0-9]+", old.lower()))
        if not tokens_old:
            continue
        jaccard = len(tokens_new & tokens_old) / len(tokens_new | tokens_old)
        if jaccard >= 0.72:
            return True
    return False


def build_visualization(
    session: TutoringSession,
    strategy: TeachingStrategy,
    state: TutoringState,
) -> VisualizationSpec:
    """Build a structured, non-executable SVG visualization spec for the UI."""
    cat = _active_category(session)
    prev_expr, broken_expr = _step_pair_at_breakdown(session)

    if state in (TutoringState.PREREQUISITE_REPAIR, TutoringState.GUIDED_LEARNING) or strategy in (
        TeachingStrategy.VISUAL_EXPLANATIONS,
        TeachingStrategy.CONCRETE_ANALOGIES,
        TeachingStrategy.COUNTEREXAMPLES,
    ):
        if cat in (
            MisconceptionCategory.INVALID_CANCELLATION,
            MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
        ):
            if state == TutoringState.PREREQUISITE_REPAIR and session.current_prereq_prompt:
                return VisualizationSpec(
                    kind="balance_scale",
                    title="Equation Balance Scale (Micro-Exercise)",
                    caption="Whatever operation you apply to the left pan must also be applied to the right pan.",
                    left_side="2x",
                    right_side="10",
                    is_balanced=True,
                    highlight_action="Keep both pans equal by applying the same operation to both sides.",
                )
            left_b = broken_expr.split("=")[0].strip() if "=" in broken_expr else broken_expr
            right_b = broken_expr.split("=")[1].strip() if "=" in broken_expr else "RHS"
            return VisualizationSpec(
                kind="balance_scale",
                title="Why Operating on One Side Unbalances the Equation",
                caption=f"Moving from `{prev_expr}` to `{broken_expr}` altered one pan without matching it on the other.",
                left_side=left_b,
                right_side=f"{right_b} (unchanged)",
                is_balanced=False,
                highlight_action="Scale tilted: apply the exact same non-zero operation to BOTH sides!",
            )
        if cat == MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY:
            return VisualizationSpec(
                kind="concrete_groups",
                title="Zero-Product Property vs. Non-Zero Product",
                caption="A × B = 0 guarantees A = 0 or B = 0. When A × B ≠ 0, neither factor equals the product!",
                left_items=["Factor A", "×", "Factor B"],
                right_items=["= 0 required", "(for A=0 or B=0)"],
                is_balanced=False,
                highlight_action="Counterexample: 2 × (-3) = -6, yet neither 2 nor -3 equals -6.",
            )
        if cat in (
            MisconceptionCategory.INCORRECT_SIGN_HANDLING,
            MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW,
            MisconceptionCategory.INCORRECT_FACTORISATION,
        ):
            return VisualizationSpec(
                kind="concrete_groups",
                title="Sign & Factor Balance Check",
                caption="Check that multiplying your factors reproduces every term and sign of the original expression.",
                left_items=["Factor 1", "×", "Factor 2"],
                right_items=["Original Expression"],
                is_balanced=True,
                highlight_action="Verify both the product and sum of signed terms.",
            )
    return VisualizationSpec(kind="none")


def select_verified_transfer_question(session: TutoringSession) -> TransferQuestion:
    """Select a transfer question matching the concept and verify its answer with SymPy."""
    report = session.sympy_report
    ptype = report.problem_type if report else "quadratic_equation"

    target_pattern = "quadratic"
    if "linear" in ptype:
        target_pattern = "linear"
    elif "factorisation" in ptype:
        target_pattern = "factorisation"
    elif "arithmetic" in ptype:
        target_pattern = "arithmetic"

    candidates = [q for q in _TRANSFER_QUESTION_BANK if q["pattern"] == target_pattern]
    if not candidates:
        candidates = _TRANSFER_QUESTION_BANK

    for cand in candidates:
        if cand["question"].replace(" ", "") == session.original_question.replace(" ", ""):
            continue
        check = verify_transfer_question(cand["question"], cand["expected_answer"])
        if check["question_verified"]:
            return TransferQuestion(
                question=cand["question"],
                expected_answer=cand["expected_answer"],
                concept=cand["concept"],
                verified_by_sympy=True,
            )

    fallback = _TRANSFER_QUESTION_BANK[0]
    check = verify_transfer_question(fallback["question"], fallback["expected_answer"])
    return TransferQuestion(
        question=fallback["question"],
        expected_answer=fallback["expected_answer"],
        concept=fallback["concept"],
        verified_by_sympy=bool(check["question_verified"]),
    )


def _initial_diagnostic_question(session: TutoringSession) -> str:
    """Generate a neutral diagnostic question before choosing a teaching strategy."""
    step_num = session.reasoning_map.first_error_step
    sympy_note = ""
    if session.sympy_report and session.sympy_report.overall_status == VerificationStatus.UNAVAILABLE:
        sympy_note = (
            " (Note: automated symbolic verification is unavailable for this problem format, "
            "so we will examine the reasoning together.)"
        )

    if step_num is not None:
        prev_expr, broken_expr = _step_pair_at_breakdown(session)
        return (
            f"Thanks for confirming your steps{sympy_note}. Let's look closely at **Step {step_num}** "
            f"(`{broken_expr}`), right after `{prev_expr}`.\n\n"
            f"Before we jump into fixing it, what operation or rule did you use to get from `{prev_expr}` "
            f"to `{broken_expr}`, and why did you think that step was allowed?"
        )

    return (
        f"Let's walk through your solution together{sympy_note}. "
        "Which step are you least sure about, and why?"
    )


def _ensure_competing_hypotheses(
    hypotheses: list[MisconceptionHypothesis],
    first_error_step: Optional[int],
) -> list[MisconceptionHypothesis]:
    """Ensure conceptual hypotheses and a competing calculation-slip hypothesis exist."""
    result = [
        h.model_copy(update={"evidence_status": EvidenceStatus.HYPOTHESIZED})
        for h in hypotheses
    ]
    if first_error_step is not None:
        if not result:
            result.append(
                MisconceptionHypothesis(
                    id="hyp-1",
                    category=MisconceptionCategory.OTHER,
                    description="Potential conceptual or procedural gap at the divergent step (unconfirmed).",
                    confidence=0.5,
                    evidence_status=EvidenceStatus.HYPOTHESIZED,
                )
            )
        has_slip = any(h.category == MisconceptionCategory.CALCULATION_SLIP for h in result)
        if not has_slip:
            result.append(
                MisconceptionHypothesis(
                    id="hyp-slip",
                    category=MisconceptionCategory.CALCULATION_SLIP,
                    description="Accidental transcription or arithmetic slip despite knowing the underlying rule.",
                    confidence=0.35,
                    evidence_status=EvidenceStatus.HYPOTHESIZED,
                )
            )
    return result


def create_tutoring_session(req: CreateSessionRequest, session_id: str) -> TutoringSession:
    """Initialize a TutoringSession from student-confirmed transcription & SymPy check."""
    sympy_report = verify_step_sequence(req.original_question, req.reasoning_steps)
    merged_steps = merge_sympy_into_steps(req.reasoning_steps, sympy_report)

    # Objective observed error (kept strictly distinct from inferred misconception causes)
    first_error_step = req.first_breakdown_step
    observed_error = req.first_breakdown_reason or "Potential reasoning discrepancy observed."

    if sympy_report.overall_status == VerificationStatus.VERIFIED_INVALID:
        if sympy_report.first_invalid_step is not None:
            first_error_step = sympy_report.first_invalid_step
            observed_error = sympy_report.first_invalid_reason or observed_error
    elif sympy_report.overall_status == VerificationStatus.VERIFIED_VALID:
        first_error_step = None
        observed_error = "All submitted steps are symbolically equivalent to the original problem."

    hypotheses = _ensure_competing_hypotheses(req.potential_misconceptions, first_error_step)

    if sympy_report.overall_status == VerificationStatus.VERIFIED_VALID and first_error_step is None:
        initial_state = TutoringState.TRANSFER_CHECK
        initial_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
    else:
        initial_state = TutoringState.DIAGNOSING
        initial_strategy = TeachingStrategy.SOCRATIC_QUESTIONING

    reasoning_map = ReasoningMap(
        observed_error=observed_error,
        first_error_step=first_error_step,
        possible_causes=hypotheses,
        diagnostic_evidence=[],
        confirmed_misconception=None,
        current_learning_state=initial_state,
    )

    session = TutoringSession(
        session_id=session_id,
        mode=req.mode,
        demo_scenario_id=req.demo_scenario_id,
        original_question=req.original_question,
        student_solution_raw=req.student_solution_raw,
        reasoning_steps=merged_steps,
        sympy_report=sympy_report,
        learning_state=initial_state,
        selected_strategy=initial_strategy,
        reasoning_map=reasoning_map,
        missing_prerequisites=list(req.missing_prerequisites),
        attempted_strategies=[initial_strategy],
    )

    if initial_state == TutoringState.TRANSFER_CHECK:
        tq = select_verified_transfer_question(session)
        session.transfer_question = tq
        first_msg = (
            "SymPy verified that your submitted solution steps are mathematically valid! "
            "To verify independent mastery, let's test a fresh problem with new numbers:\n\n"
            f"Solve `{tq.question}` and share both your final answer and a brief explanation of your method."
        )
        session.journey_milestones.append(
            "All submitted reasoning steps verified; proceeding directly to transfer check."
        )
    else:
        first_msg = _initial_diagnostic_question(session)
        step_label = f"Step {first_error_step}" if first_error_step is not None else "Attempt"
        session.journey_milestones.append(
            f"{step_label} error observed: {observed_error}"
        )

    session.last_tutor_question = first_msg
    session.visualization = build_visualization(session, initial_strategy, initial_state)
    session.strategy_timeline.append(
        StrategyTimelineEntry(
            turn_number=0,
            state=initial_state,
            strategy=initial_strategy,
            reason=(
                "All steps verified valid; moving to independent transfer check."
                if initial_state == TutoringState.TRANSFER_CHECK
                else "Diagnose before teaching: asking neutral diagnostic question to distinguish conceptual gap from slip."
            ),
        )
    )
    session.messages.append(
        ChatMessage(
            id=uuid.uuid4().hex[:8],
            role="tutor",
            content=first_msg,
            strategy=initial_strategy,
            state=initial_state,
            visualization=session.visualization,
        )
    )
    return session


def _prereq_exercise_for(session: TutoringSession) -> tuple[str, str, str]:
    """Return a SymPy-verified (prompt, expected_answer, concept_note) for PREREQUISITE_REPAIR."""
    cat = _active_category(session)
    if cat in (
        MisconceptionCategory.INVALID_CANCELLATION,
        MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
        MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
    ):
        prompt = (
            "Let's step back to a simpler building block: `2x = 10`. "
            "What operation must you apply to **both** sides to isolate `x`, and what is `x`?"
        )
        expected = "x = 5"
        verify_candidate_solution("2x = 10", expected)
        return prompt, expected, "Equivalent operations on both sides of an equation"

    if cat in (
        MisconceptionCategory.INCORRECT_SIGN_HANDLING,
        MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW,
    ):
        prompt = (
            "Let's practice a simpler sign step first: expand `-2(x - 3)` carefully. "
            "What expression do you get?"
        )
        expected = "-2*x + 6"
        verify_candidate_solution("-2*(x - 3)", expected)
        return prompt, expected, "Distributing a negative sign across parentheses"

    prompt = (
        "Let's try a simpler factoring puzzle first: find two numbers that multiply to `6` "
        "and add to `5`, then write `x^2 + 5x + 6` in factored form."
    )
    expected = "(x + 2)(x + 3)"
    verify_candidate_solution("x^2 + 5x + 6", expected)
    return prompt, expected, "Sum-product factoring pattern"


def _append_milestone(session: TutoringSession, milestone: str) -> None:
    """Record ordered, deduplicated-adjacent milestones for Learning Journey."""
    cleaned = milestone.strip()
    if cleaned and (not session.journey_milestones or session.journey_milestones[-1] != cleaned):
        session.journey_milestones.append(cleaned)


def _post_video_assessment_for(
    session: TutoringSession,
    video_id: Optional[str] = None,
) -> tuple[str, str, str]:
    """Return a SymPy-verifiable (prompt, expected_answer, concept) for POST_RESOURCE_ASSESSMENT."""
    cat = _active_category(session)
    video_concept = ""
    if video_id and session.active_rescue:
        for v in session.active_rescue.recommendations:
            if v.video_id == video_id:
                video_concept = v.target_concept.lower()
                break

    if "factor" in video_concept or cat in (
        MisconceptionCategory.INCORRECT_FACTORISATION,
        MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
    ):
        prompt = (
            "Quick post-video check: Look at `x^2 - 8x + 15 = 0`. "
            "Which two numbers have a product of `15` and a sum of `-8`, and what values of `x` solve the equation? "
            "(Share both your answer and a brief explanation.)"
        )
        expected = "x = 3 or x = 5"
        verify_candidate_solution("x^2 - 8x + 15 = 0", expected)
        return prompt, expected, "Factorising quadratics and applying the zero-product property"

    if "distribut" in video_concept or "sign" in video_concept or cat in (
        MisconceptionCategory.INCORRECT_SIGN_HANDLING,
        MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW,
    ):
        prompt = (
            "Quick post-video check: Expand `-3(x - 4)` carefully and briefly explain how the signs work."
        )
        expected = "-3*x + 12"
        verify_candidate_solution("-3*(x - 4)", expected)
        return prompt, expected, "Distributive law and negative sign handling"

    if cat == MisconceptionCategory.INVALID_CANCELLATION and session.post_video_failures > 0:
        prompt = (
            "Quick post-video check: If `2(x + 3) = 10`, what happens when both sides are divided by `2`, "
            "and what value of `x` do you get? Explain briefly."
        )
        expected = "x = 2"
        verify_candidate_solution("2*(x + 3) = 10", expected)
        return prompt, expected, "Valid division vs. invalid cancellation across equations"

    prompt = (
        "Quick post-video check: If `3x = 15`, what operation must you perform on **both** sides to find `x`, "
        "what is `x`, and why?"
    )
    expected = "x = 5"
    verify_candidate_solution("3x = 15", expected)
    return prompt, expected, "Equivalent operations on both sides of an equation"


def _detect_video_request_phrase(text: str) -> tuple[bool, bool]:
    """Detect explicit student requests for a video explanation (plus exact-solution requests)."""
    low = text.lower()
    wants_video = any(
        p in low
        for p in (
            "show me a video",
            "watch a video",
            "learn with a video",
            "video explanation",
            "recommend a video",
            "youtube video",
        )
    )
    wants_exact = wants_video and any(
        p in low for p in ("solve this", "this exact", "original question", "exact problem")
    )
    return wants_video, wants_exact


def _should_trigger_auto_rescue(
    session: TutoringSession,
    evaluation: StudentEvaluation,
    effective_confused: bool,
) -> bool:
    """Deterministic trigger for Smart Learning Rescue after persistent confusion."""
    settings = get_settings()
    if not settings.youtube_recommendations_enabled:
        return False
    if session.rescue_cycles >= 1:
        return False
    if session.learning_state in (
        TutoringState.UNDERSTANDING_DEMONSTRATED,
        TutoringState.NEEDS_ADDITIONAL_SUPPORT,
        TutoringState.RESOURCE_RECOMMENDATION,
        TutoringState.RESOURCE_ASSISTED_LEARNING,
        TutoringState.POST_RESOURCE_ASSESSMENT,
    ):
        return False
    if not effective_confused and evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
        return False
    if len(session.attempted_strategies) < 2:
        return False
    threshold = max(1, settings.confusion_threshold)
    if session.consecutive_confused >= threshold:
        return True
    if session.consecutive_incorrect >= threshold and (
        session.prereq_failures >= 2
        or session.prereq_repair_completed
        or session.transfer_failures >= 2
    ):
        return True
    return False


def _build_worked_example_message(session: TutoringSession) -> str:
    """Build a scaffolded worked example tailored to the student's actual problem."""
    prev_expr, broken_expr = _step_pair_at_breakdown(session)
    step_num = session.reasoning_map.first_error_step or 1
    roots = (
        session.sympy_report.expected_solutions
        if session.sympy_report and session.sympy_report.expected_solutions
        else []
    )
    cat = _active_category(session)

    if (
        cat
        in (
            MisconceptionCategory.INVALID_CANCELLATION,
            MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
            MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
        )
        and "x^2-5x+6" in session.original_question.replace(" ", "").lower()
    ):
        return (
            "Here is a scaffolded worked example so you aren't stuck:\n"
            "1. Keep `0` on the right-hand side (`x^2 - 5x + 6 = 0`) so factoring lets us use the zero-product property.\n"
            "2. Find two numbers that multiply to `+6` and add to `-5`: `-2` and `-3`.\n"
            "3. Rewrite as `(x - 2)(x - 3) = 0`.\n"
            "4. Since the product is `0`, either `x - 2 = 0` (`x = 2`) or `x - 3 = 0` (`x = 3`).\n\n"
            f"Why did Step {step_num} (`{broken_expr}`) break down after `{prev_expr}`? "
            "Because removing `x` from only the left side left the right side unchanged instead of applying the same operation to both sides.\n\n"
            "Since confusion persisted, I recommend reviewing **equivalent equation operations and the zero-product property** with a teacher or peer for additional support."
        )

    roots_line = (
        f"- Verified solution(s) for `{session.original_question}`: `{', '.join(roots)}`.\n"
        if roots
        else ""
    )
    return (
        f"Here is a scaffolded worked example for `{session.original_question}`:\n"
        f"- At **Step {step_num}**, the transition from `{prev_expr}` to `{broken_expr}` did not preserve equivalence.\n"
        "- Apply the exact same valid operation to both sides (or verify distribution/signs term by term).\n"
        f"{roots_line}"
        "- Always substitute candidate answers back into the original problem to verify.\n\n"
        "Because this concept still feels tricky, I recommend reviewing it together with a teacher or tutor for extra human support."
    )


def _update_hypotheses_from_evidence(
    session: TutoringSession,
    evaluation: StudentEvaluation,
    effective_confused: bool,
) -> tuple[Optional[str], Optional[EvidenceStatus]]:
    """Update the matching hypothesis (or add a newly evidenced one) and refute disproved causes."""
    cat = evaluation.detected_misconception_category
    if not cat:
        return None, None

    target_hyp = next(
        (h for h in session.reasoning_map.possible_causes if h.category == cat),
        None,
    )
    if target_hyp is None:
        target_hyp = MisconceptionHypothesis(
            id=f"hyp-{cat.value[:8]}",
            category=cat,
            description=evaluation.misconception_evidence_note
            or f"Evidence observed for {cat.value.replace('_', ' ')}.",
            confidence=0.75,
            evidence_status=EvidenceStatus.HYPOTHESIZED,
        )
        session.reasoning_map.possible_causes.append(target_hyp)

    if cat == MisconceptionCategory.CALCULATION_SLIP and (
        evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid
    ):
        target_hyp.evidence_status = EvidenceStatus.CONFIRMED
        session.reasoning_map.confirmed_misconception = target_hyp.description
        for h in session.reasoning_map.possible_causes:
            if h.id != target_hyp.id and h.evidence_status == EvidenceStatus.HYPOTHESIZED:
                h.evidence_status = EvidenceStatus.REFUTED
        return target_hyp.id, EvidenceStatus.CONFIRMED

    if effective_confused or evaluation.understanding_status in ("incorrect", "partial"):
        if target_hyp.evidence_status != EvidenceStatus.CONFIRMED:
            target_hyp.evidence_status = EvidenceStatus.SUPPORTED
            return target_hyp.id, EvidenceStatus.SUPPORTED
        return target_hyp.id, target_hyp.evidence_status

    if evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
        target_hyp.evidence_status = EvidenceStatus.CONFIRMED
        session.reasoning_map.confirmed_misconception = target_hyp.description
        return target_hyp.id, EvidenceStatus.CONFIRMED

    return target_hyp.id, target_hyp.evidence_status


def apply_student_turn(
    session: TutoringSession,
    evaluation: StudentEvaluation,
    student_message: str,
    reasoning_explanation: Optional[str] = None,
    is_confused: bool = False,
) -> TutorTurnResponse:
    """Advance the deterministic tutoring state machine based on student input & SymPy."""
    session.turn_count += 1
    prev_state = session.learning_state

    # Guard against equating self-reported understanding ("I get it now") with mastery
    combined_student_text = f"{student_message} {reasoning_explanation or ''}".strip()
    if _is_vague_or_self_reported_mastery(combined_student_text) and not is_confused:
        evaluation = evaluation.model_copy(
            update={
                "understanding_status": "partial",
                "demonstrated_reasoning_valid": False,
                "misconception_evidence_note": (
                    "Student self-reported understanding without mathematical evidence; not treated as mastery."
                ),
            }
        )

    effective_confused = is_confused or evaluation.understanding_status == "confused"
    phrase_wants_video, _phrase_wants_exact = _detect_video_request_phrase(student_message)
    explicit_video = bool(evaluation.explicit_video_request or phrase_wants_video)

    if effective_confused:
        session.consecutive_confused += 1
        session.consecutive_incorrect += 1
        session.total_unsuccessful_attempts += 1
    elif evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
        session.consecutive_confused = 0
    else:
        session.consecutive_confused = 0
        session.consecutive_incorrect += 1
        session.total_unsuccessful_attempts += 1

    full_student_text = student_message
    if reasoning_explanation:
        full_student_text = f"{student_message}\n[Reasoning]: {reasoning_explanation}"
    session.messages.append(
        ChatMessage(
            id=uuid.uuid4().hex[:8],
            role="student",
            content=full_student_text,
            state=prev_state,
        )
    )

    verification_status = VerificationStatus.UNAVAILABLE
    verification_note = ""
    next_state = prev_state
    next_strategy = session.selected_strategy
    tutor_reply = evaluation.tutor_reply
    transition_reason = ""

    updated_hyp_id, updated_status = _update_hypotheses_from_evidence(
        session, evaluation, effective_confused
    )

    session.reasoning_map.diagnostic_evidence.append(
        DiagnosticEvidenceItem(
            turn_number=session.turn_count,
            prompt_asked=session.last_tutor_question,
            student_response=full_student_text,
            assessment=(
                "confused" if effective_confused else evaluation.understanding_status
            ),
            interpretation=evaluation.misconception_evidence_note or evaluation.tutor_reply[:160],
            updated_hypothesis_id=updated_hyp_id,
            evidence_status=updated_status,
        )
    )

    # Deterministic State Transitions
    if prev_state in (
        TutoringState.UNDERSTANDING_DEMONSTRATED,
        TutoringState.NEEDS_ADDITIONAL_SUPPORT,
    ):
        next_state = prev_state
        next_strategy = session.selected_strategy
        transition_reason = "Session already reached a terminal learning outcome."

    elif (
        explicit_video
        and get_settings().youtube_recommendations_enabled
        and session.rescue_cycles < 2
    ):
        session.rescue_cycles += 1
        session.rescue_active = True
        session.rescue_trigger_reason = "Student explicitly requested a video explanation."
        next_state = TutoringState.RESOURCE_RECOMMENDATION
        next_strategy = TeachingStrategy.VISUAL_EXPLANATIONS
        tutor_reply = (
            "Let's try learning this concept in a different way. "
            "I'm finding targeted educational videos that may help you understand the rule behind this step."
        )
        transition_reason = "Smart Learning Rescue activated by explicit student video request."
        _append_milestone(session, "Smart Learning Rescue activated (explicit student request)")

    elif prev_state == TutoringState.DIAGNOSING:
        session.diagnostic_turns += 1
        active_cat = _active_category(session)

        if effective_confused:
            session.confusion_count += 1
            session.incorrect_streak += 1
            next_state = TutoringState.GUIDED_LEARNING
            next_strategy = _pick_next_strategy(
                session.attempted_strategies, TeachingStrategy.COUNTEREXAMPLES
            )
            transition_reason = "Student expressed confusion during diagnosis; switching to guided counterexample."
        elif evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
            session.incorrect_streak = 0
            next_state = TutoringState.INDEPENDENT_CORRECTION
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            if active_cat == MisconceptionCategory.CALCULATION_SLIP:
                transition_reason = "Diagnostic evidence confirmed a calculation slip rather than conceptual gap; advancing to independent correction."
            else:
                transition_reason = "Student diagnosed the breakdown with valid reasoning; advancing to independent correction."
            tutor_reply = (
                f"{tutor_reply}\n\nNow try solving the original problem `{session.original_question}` "
                "from the broken step onward and share your corrected solution."
            )
        elif (
            evaluation.understanding_status == "partial"
            and evaluation.detected_misconception_category is None
            and session.diagnostic_turns < 2
        ):
            # Gather clearer diagnostic evidence before choosing a teaching strategy
            next_state = TutoringState.DIAGNOSING
            next_strategy = TeachingStrategy.SOCRATIC_QUESTIONING
            prev_expr, broken_expr = _step_pair_at_breakdown(session)
            tutor_reply = (
                "Thanks—to help me understand your thinking, did you drop/change terms between "
                f"`{prev_expr}` and `{broken_expr}` by accident, or did you believe an algebraic rule allowed it?"
            )
            transition_reason = "Diagnostic evidence still ambiguous; asking one clarifying diagnostic question before selecting strategy."
        else:
            session.incorrect_streak += 1
            if session.incorrect_streak >= 2 or evaluation.suggest_prerequisite_repair:
                next_state = TutoringState.PREREQUISITE_REPAIR
                next_strategy = TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
                prompt, expected, _ = _prereq_exercise_for(session)
                session.current_prereq_prompt = prompt
                session.current_prereq_expected = expected
                tutor_reply = prompt
                transition_reason = "Diagnostic turns indicate foundational gap; routing to prerequisite micro-exercise."
            else:
                next_state = TutoringState.GUIDED_LEARNING
                next_strategy = _strategy_for_misconception(
                    active_cat, session.attempted_strategies
                )
                transition_reason = (
                    f"Diagnostic evidence supports {active_cat.value}; selecting tailored strategy {next_strategy.value}."
                )

    elif prev_state == TutoringState.GUIDED_LEARNING:
        if effective_confused:
            session.confusion_count += 1
            session.incorrect_streak += 1
            if session.confusion_count >= 2 or session.incorrect_streak >= 2:
                next_state = TutoringState.PREREQUISITE_REPAIR
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies,
                    TeachingStrategy.PREREQUISITE_MICRO_EXERCISES,
                )
                prompt, expected, _ = _prereq_exercise_for(session)
                session.current_prereq_prompt = prompt
                session.current_prereq_expected = expected
                tutor_reply = prompt
                transition_reason = "Persistent confusion in guided learning; switching to simpler prerequisite micro-exercise."
            else:
                next_state = TutoringState.GUIDED_LEARNING
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.CONCRETE_ANALOGIES
                )
                transition_reason = "Student confused; switching teaching strategy."
        elif evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
            session.incorrect_streak = 0
            next_state = TutoringState.INDEPENDENT_CORRECTION
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"{tutor_reply}\n\nGreat—now apply this to correct the original problem "
                f"`{session.original_question}` and write out your answer."
            )
            transition_reason = "Guided concept grasped; advancing to independent correction."
        else:
            session.incorrect_streak += 1
            if session.incorrect_streak >= 2:
                if not session.prereq_repair_completed:
                    next_state = TutoringState.PREREQUISITE_REPAIR
                    next_strategy = TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
                    prompt, expected, _ = _prereq_exercise_for(session)
                    session.current_prereq_prompt = prompt
                    session.current_prereq_expected = expected
                    tutor_reply = prompt
                    transition_reason = "Repeated guided errors; routing to prerequisite repair."
                else:
                    next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
                    next_strategy = TeachingStrategy.WORKED_EXAMPLES
                    tutor_reply = _build_worked_example_message(session)
                    transition_reason = "Repeated failure after prerequisite repair; providing worked example and human support advice."
            else:
                next_state = TutoringState.GUIDED_LEARNING
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.VISUAL_EXPLANATIONS
                )
                transition_reason = "Incorrect guided response; switching teaching strategy."

    elif prev_state == TutoringState.PREREQUISITE_REPAIR:
        prereq_verified = None
        if session.current_prereq_expected and evaluation.extracted_math_answer:
            check = verify_candidate_solution(
                session.current_prereq_expected, evaluation.extracted_math_answer
            )
            verification_status = check["status"]
            verification_note = check["note"]
            if check["status"] != VerificationStatus.UNAVAILABLE:
                prereq_verified = bool(check["is_correct"])

        is_prereq_ok = (
            prereq_verified is True
            or (prereq_verified is None and evaluation.understanding_status == "correct")
        )
        if not effective_confused and is_prereq_ok and evaluation.demonstrated_reasoning_valid:
            session.incorrect_streak = 0
            session.prereq_repair_completed = True
            next_state = TutoringState.INDEPENDENT_CORRECTION
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"{tutor_reply}\n\nNice work on the building block! Now bring that exact idea back to "
                f"`{session.original_question}` and try correcting your original solution."
            )
            transition_reason = "Prerequisite micro-exercise passed; returning to correct original problem."
        else:
            session.prereq_failures += 1
            session.incorrect_streak += 1
            if effective_confused:
                session.confusion_count += 1
            if session.prereq_failures >= 2 or session.confusion_count >= 3:
                next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
                next_strategy = TeachingStrategy.WORKED_EXAMPLES
                tutor_reply = _build_worked_example_message(session)
                transition_reason = (
                    "Persistent confusion during prerequisite repair; providing scaffolded worked example "
                    "and recommending additional human support."
                )
            else:
                next_state = TutoringState.PREREQUISITE_REPAIR
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.CONCRETE_ANALOGIES
                )
                transition_reason = "Prerequisite check incomplete; switching to concrete analogy/visual explanation."

    elif prev_state == TutoringState.INDEPENDENT_CORRECTION:
        candidate = evaluation.extracted_math_answer or student_message
        sympy_check = verify_candidate_solution(session.original_question, candidate)
        verification_status = sympy_check["status"]
        verification_note = sympy_check["note"]

        math_passed = False
        if verification_status == VerificationStatus.VERIFIED_VALID:
            math_passed = bool(sympy_check["is_correct"])
        elif verification_status == VerificationStatus.UNAVAILABLE:
            math_passed = evaluation.understanding_status == "correct"

        if not effective_confused and math_passed and evaluation.demonstrated_reasoning_valid:
            session.incorrect_streak = 0
            tq = select_verified_transfer_question(session)
            session.transfer_question = tq
            next_state = TutoringState.TRANSFER_CHECK
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"Your corrected solution to `{session.original_question}` is verified! "
                "Before we wrap up, let's check if you can transfer this skill to a brand-new question:\n\n"
                f"**Transfer Question:** `{tq.question}`\n"
                "Please provide both your final answer AND a brief explanation of your reasoning."
            )
            transition_reason = "Original problem corrected and verified; advancing to independent transfer check."
        else:
            session.incorrect_streak += 1
            if (effective_confused or session.incorrect_streak >= 2) and not session.prereq_repair_completed:
                next_state = TutoringState.PREREQUISITE_REPAIR
                next_strategy = TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
                prompt, expected, _ = _prereq_exercise_for(session)
                session.current_prereq_prompt = prompt
                session.current_prereq_expected = expected
                tutor_reply = prompt
                transition_reason = "Persistent difficulty during independent correction; routing to prerequisite micro-exercise."
            elif session.incorrect_streak >= 2 or (session.prereq_failures >= 1 and effective_confused):
                next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
                next_strategy = TeachingStrategy.WORKED_EXAMPLES
                tutor_reply = _build_worked_example_message(session)
                transition_reason = "Repeated failure in independent correction; escalating to scaffolded worked example and human support."
            else:
                next_state = TutoringState.GUIDED_LEARNING
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.TARGETED_HINTS
                )
                if verification_status == VerificationStatus.VERIFIED_INVALID:
                    tutor_reply = f"{tutor_reply}\n\n(SymPy check: {verification_note})"
                transition_reason = "Correction not yet valid; returning to guided learning with a new strategy."

    elif prev_state == TutoringState.TRANSFER_CHECK:
        tq = session.transfer_question or select_verified_transfer_question(session)
        session.transfer_question = tq
        candidate = evaluation.extracted_math_answer or student_message
        t_check = verify_transfer_question(tq.question, tq.expected_answer, candidate)
        verification_status = t_check["status"]
        verification_note = t_check["note"]

        if reasoning_explanation is not None and reasoning_explanation.strip():
            has_reasoning = _has_substantive_math_reasoning(reasoning_explanation)
        else:
            has_reasoning = bool(
                evaluation.demonstrated_reasoning_valid
                and _has_substantive_math_reasoning(student_message)
            )
        math_ok = (
            t_check["student_correct"] is True
            if verification_status != VerificationStatus.UNAVAILABLE
            else evaluation.understanding_status == "correct"
        )

        if not effective_confused and math_ok and has_reasoning:
            session.transfer_passed = True
            next_state = TutoringState.UNDERSTANDING_DEMONSTRATED
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"Well done! SymPy confirmed your answer to `{tq.question}`, and your reasoning "
                "shows independent understanding of the concept. You have demonstrated mastery for this topic!"
            )
            transition_reason = "Transfer question solved accurately with valid independent reasoning."
        elif not effective_confused and math_ok and not has_reasoning:
            next_state = TutoringState.TRANSFER_CHECK
            next_strategy = TeachingStrategy.SOCRATIC_QUESTIONING
            tutor_reply = (
                "Your numerical answer matches, but getting the right number isn't enough without mathematical reasoning. "
                "Briefly explain **which mathematical steps or operations** gave you that answer."
            )
            transition_reason = "Transfer answer matches, awaiting substantive mathematical reasoning."
        else:
            session.transfer_failures += 1
            if session.transfer_failures >= 2 or effective_confused:
                next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
                next_strategy = TeachingStrategy.WORKED_EXAMPLES
                tutor_reply = _build_worked_example_message(session)
                transition_reason = "Transfer check failed repeatedly; providing scaffolded worked example and recommending support."
            else:
                next_state = TutoringState.GUIDED_LEARNING
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.COUNTEREXAMPLES
                )
                tutor_reply = (
                    f"{tutor_reply}\n\nLet's revisit the underlying concept for `{tq.question}` before retrying."
                )
                transition_reason = "Transfer check failed; returning to guided learning on the relevant concept."

    elif prev_state in (
        TutoringState.RESOURCE_RECOMMENDATION,
        TutoringState.RESOURCE_ASSISTED_LEARNING,
    ):
        session.rescue_active = False
        if "skip" in student_message.lower() or "continue" in student_message.lower():
            next_state = TutoringState.PREREQUISITE_REPAIR
            next_strategy = _pick_next_strategy(
                session.attempted_strategies, TeachingStrategy.CONCRETE_ANALOGIES
            )
            prompt, expected, _ = _prereq_exercise_for(session)
            session.current_prereq_prompt = prompt
            session.current_prereq_expected = expected
            tutor_reply = f"No problem—let's continue together with the AI tutor.\n\n{prompt}"
            transition_reason = "Student continued with AI tutor from video recommendations."
            _append_milestone(session, "Returned to AI tutor from video recommendations")
        elif evaluation.understanding_status == "correct" and evaluation.demonstrated_reasoning_valid:
            session.consecutive_incorrect = 0
            session.consecutive_confused = 0
            session.incorrect_streak = 0
            next_state = TutoringState.INDEPENDENT_CORRECTION
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"{tutor_reply}\n\nNow let's revisit `{session.original_question}`—write out your corrected steps and answer."
            )
            transition_reason = "Student demonstrated readiness to resume the original problem."
            _append_milestone(session, "Original problem revisited")
        else:
            next_state = TutoringState.PREREQUISITE_REPAIR
            next_strategy = _pick_next_strategy(
                session.attempted_strategies, TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
            )
            prompt, expected, _ = _prereq_exercise_for(session)
            session.current_prereq_prompt = prompt
            session.current_prereq_expected = expected
            tutor_reply = prompt
            transition_reason = "Resumed AI-guided prerequisite exercise."

    elif prev_state == TutoringState.POST_RESOURCE_ASSESSMENT:
        expected = session.current_post_video_expected
        candidate = evaluation.extracted_math_answer or student_message
        pv_check = (
            verify_candidate_solution(expected, candidate)
            if expected
            else {"status": VerificationStatus.UNAVAILABLE, "is_correct": False, "note": "Unavailable"}
        )
        verification_status = pv_check["status"]
        verification_note = pv_check["note"]

        math_ok = (
            bool(pv_check["is_correct"])
            if verification_status != VerificationStatus.UNAVAILABLE
            else evaluation.understanding_status == "correct"
        )
        if reasoning_explanation and reasoning_explanation.strip():
            reasoning_ok = _has_substantive_math_reasoning(reasoning_explanation)
        else:
            reasoning_ok = bool(
                evaluation.demonstrated_reasoning_valid
                and (_has_substantive_math_reasoning(student_message) or evaluation.understanding_status == "correct")
            )
        passed = not effective_confused and math_ok and reasoning_ok
        session.post_resource_assessments.append(
            PostResourceAssessmentResult(
                video_id=session.current_post_video_id,
                concept=session.current_post_video_concept or "Foundational concept",
                question=session.current_post_video_prompt or "",
                expected_answer=expected or "",
                passed=passed,
                student_answer=student_message,
            )
        )
        if passed:
            session.consecutive_incorrect = 0
            session.consecutive_confused = 0
            session.incorrect_streak = 0
            session.prereq_repair_completed = True
            session.rescue_active = False
            session.current_post_video_prompt = None
            _append_milestone(session, "Post-video understanding assessment passed")
            _append_milestone(session, "Original problem revisited")
            session.strategy_timeline.append(
                StrategyTimelineEntry(
                    turn_number=session.turn_count,
                    state=TutoringState.RESUME_ORIGINAL_PROBLEM,
                    strategy=TeachingStrategy.INDEPENDENT_PRACTICE,
                    reason="Post-video check passed; resuming original problem.",
                )
            )
            next_state = TutoringState.INDEPENDENT_CORRECTION
            next_strategy = TeachingStrategy.INDEPENDENT_PRACTICE
            tutor_reply = (
                f"Nice work—your post-video check is verified! You're ready to revisit `{session.original_question}`. "
                "Apply that exact rule to rewrite the broken step and solve for `x`."
            )
            transition_reason = "Post-video assessment passed; resumed original problem for independent correction."
        else:
            session.post_video_failures += 1
            session.incorrect_streak += 1
            _append_milestone(session, "Post-video assessment showed continued difficulty")
            if session.post_video_failures >= 2 or session.rescue_cycles >= 2:
                session.rescue_active = False
                session.current_post_video_prompt = None
                next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
                next_strategy = TeachingStrategy.WORKED_EXAMPLES
                tutor_reply = _build_worked_example_message(session)
                transition_reason = (
                    "Continued confusion after video-assisted learning; providing worked example "
                    "and recommending teacher support without looping."
                )
            else:
                next_state = TutoringState.PREREQUISITE_REPAIR
                next_strategy = _pick_next_strategy(
                    session.attempted_strategies, TeachingStrategy.CONCRETE_ANALOGIES
                )
                prompt, expected_pr, _ = _prereq_exercise_for(session)
                session.current_prereq_prompt = prompt
                session.current_prereq_expected = expected_pr
                tutor_reply = (
                    "Not quite yet—watching the video is just the first step. Let's practice one more "
                    f"simple example together (or you can request another video if needed):\n\n{prompt}"
                )
                transition_reason = "Post-video check incomplete; switching to guided prerequisite exercise."

    # Reset confusion streaks on genuine progress to original correction / transfer / mastery
    if next_state in (
        TutoringState.INDEPENDENT_CORRECTION,
        TutoringState.TRANSFER_CHECK,
        TutoringState.UNDERSTANDING_DEMONSTRATED,
    ) and prev_state not in (
        TutoringState.INDEPENDENT_CORRECTION,
        TutoringState.TRANSFER_CHECK,
    ):
        session.consecutive_incorrect = 0
        session.consecutive_confused = 0

    # Deterministic automatic Smart Learning Rescue trigger after repeated confusion/failures
    if (
        not explicit_video
        and next_state != TutoringState.RESOURCE_RECOMMENDATION
        and _should_trigger_auto_rescue(session, evaluation, effective_confused)
    ):
        session.rescue_cycles += 1
        session.rescue_active = True
        session.rescue_trigger_reason = (
            f"Detected {session.consecutive_incorrect} consecutive unsuccessful/confused responses "
            f"across {len(session.attempted_strategies)} teaching strategies without demonstrated understanding."
        )
        next_state = TutoringState.RESOURCE_RECOMMENDATION
        next_strategy = TeachingStrategy.VISUAL_EXPLANATIONS
        tutor_reply = (
            "Let's try learning this concept in a different way. "
            "I'm finding some short educational videos that may help you understand the rule behind this step."
        )
        transition_reason = (
            "Persistent confusion threshold reached; activating Smart Learning Rescue."
        )
        _append_milestone(session, "Persistent confusion detected")
        _append_milestone(session, "Smart Learning Rescue activated")

    # Track high-level strategy milestones cleanly
    if next_strategy == TeachingStrategy.CONCRETE_ANALOGIES:
        _append_milestone(session, "Concrete analogy attempted")
    elif next_strategy == TeachingStrategy.VISUAL_EXPLANATIONS and next_state != TutoringState.RESOURCE_RECOMMENDATION:
        _append_milestone(session, "Visual explanation attempted")
    elif next_strategy == TeachingStrategy.PREREQUISITE_MICRO_EXERCISES:
        _append_milestone(session, "Prerequisite exercise attempted")
    elif next_state == TutoringState.NEEDS_ADDITIONAL_SUPPORT:
        _append_milestone(session, "Additional human support & worked example provided")
    elif next_state == TutoringState.UNDERSTANDING_DEMONSTRATED:
        _append_milestone(session, "Independent understanding verified")

    # Guard against premature answer disclosure & repetitive explanations
    if _discloses_answer_prematurely(tutor_reply, session, next_state, next_strategy):
        tutor_reply = _non_spoiling_fallback(session, next_strategy, next_state)
    elif (
        prev_state != next_state or session.selected_strategy != next_strategy
    ) and _is_repetitive_reply(tutor_reply, session):
        tutor_reply = _non_spoiling_fallback(session, next_strategy, next_state)

    session.learning_state = next_state
    session.selected_strategy = next_strategy
    session.reasoning_map.current_learning_state = next_state
    if next_strategy not in session.attempted_strategies:
        session.attempted_strategies.append(next_strategy)
    session.last_tutor_question = tutor_reply

    vis = build_visualization(session, next_strategy, next_state)
    session.visualization = vis

    session.strategy_timeline.append(
        StrategyTimelineEntry(
            turn_number=session.turn_count,
            state=next_state,
            strategy=next_strategy,
            reason=transition_reason,
        )
    )
    session.messages.append(
        ChatMessage(
            id=uuid.uuid4().hex[:8],
            role="tutor",
            content=tutor_reply,
            strategy=next_strategy,
            state=next_state,
            visualization=vis,
        )
    )

    return TutorTurnResponse(
        session_id=session.session_id,
        mode=session.mode,
        tutor_message=tutor_reply,
        selected_strategy=next_strategy,
        learning_state=next_state,
        previous_state=prev_state,
        hint_level=session.hint_level,
        diagnostic_evidence=session.reasoning_map.diagnostic_evidence,
        verification_status=verification_status,
        verification_note=verification_note,
        visualization=vis,
        reasoning_map=session.reasoning_map,
        strategy_timeline=session.strategy_timeline,
        transfer_question=session.transfer_question,
        requires_reasoning_input=(
            next_state in (TutoringState.TRANSFER_CHECK, TutoringState.POST_RESOURCE_ASSESSMENT)
        ),
        rescue_recommended=(next_state == TutoringState.RESOURCE_RECOMMENDATION),
        rescue_trigger_reason=session.rescue_trigger_reason,
        preferred_language=session.preferred_language,
        post_video_question=session.current_post_video_prompt,
    )


def prepare_rescue_activation(
    session: TutoringSession,
    preferred_language: LearningLanguage = "english",
    explicit_video_request: bool = False,
) -> str:
    """Record rescue activation state before/during recommendation generation."""
    session.preferred_language = preferred_language
    session.rescue_active = True
    if explicit_video_request:
        trigger = "Student requested a video explanation ('Learn with a Video')."
        if session.learning_state not in (
            TutoringState.RESOURCE_RECOMMENDATION,
            TutoringState.RESOURCE_ASSISTED_LEARNING,
        ):
            session.rescue_cycles = min(2, session.rescue_cycles + 1)
    else:
        trigger = session.rescue_trigger_reason or (
            f"Activated after {session.consecutive_incorrect} unsuccessful attempts across multiple strategies."
        )
    session.rescue_trigger_reason = trigger
    if session.learning_state not in (
        TutoringState.RESOURCE_RECOMMENDATION,
        TutoringState.RESOURCE_ASSISTED_LEARNING,
    ):
        session.learning_state = TutoringState.RESOURCE_RECOMMENDATION
        session.reasoning_map.current_learning_state = TutoringState.RESOURCE_RECOMMENDATION
        session.strategy_timeline.append(
            StrategyTimelineEntry(
                turn_number=session.turn_count,
                state=TutoringState.RESOURCE_RECOMMENDATION,
                strategy=TeachingStrategy.VISUAL_EXPLANATIONS,
                reason=trigger,
            )
        )
    _append_milestone(session, "Smart Learning Rescue activated")
    return trigger


def record_rescue_delivery(
    session: TutoringSession,
    rec_response: RecommendationResponse,
) -> None:
    """Update session state and journey log after real YouTube recommendations are retrieved."""
    session.active_rescue = rec_response
    _append_milestone(session, "Concept-specific YouTube search performed")
    if rec_response.recommendations:
        existing_ids = {v.video_id for v in session.recommended_videos_history}
        for v in rec_response.recommendations:
            if v.video_id not in session.previously_recommended_video_ids:
                session.previously_recommended_video_ids.append(v.video_id)
            if v.video_id not in existing_ids:
                session.recommended_videos_history.append(v)
        if session.learning_state != TutoringState.RESOURCE_ASSISTED_LEARNING:
            session.learning_state = TutoringState.RESOURCE_ASSISTED_LEARNING
            session.reasoning_map.current_learning_state = TutoringState.RESOURCE_ASSISTED_LEARNING
            session.strategy_timeline.append(
                StrategyTimelineEntry(
                    turn_number=session.turn_count,
                    state=TutoringState.RESOURCE_ASSISTED_LEARNING,
                    strategy=TeachingStrategy.VISUAL_EXPLANATIONS,
                    reason=f"Delivered {len(rec_response.recommendations)} personalized video recommendation(s) in {rec_response.preferred_language}.",
                )
            )
        _append_milestone(
            session,
            f"Recommended {len(rec_response.recommendations)} personalized educational video(s)",
        )


def apply_resource_feedback(
    session: TutoringSession,
    req: ResourceFeedbackRequest,
) -> TutorTurnResponse:
    """Process student interactions with recommended videos safely without faking mastery."""
    prev_state = session.learning_state
    session.turn_count += 1
    if req.preferred_language:
        session.preferred_language = req.preferred_language

    verification_status = VerificationStatus.UNAVAILABLE
    verification_note = ""

    if req.action == "watched_video":
        if req.video_id and req.video_id not in session.watched_video_ids:
            session.watched_video_ids.append(req.video_id)
        session.rescue_active = False
        prompt, expected, concept = _post_video_assessment_for(session, video_id=req.video_id)
        session.current_post_video_prompt = prompt
        session.current_post_video_expected = expected
        session.current_post_video_concept = concept
        session.current_post_video_id = req.video_id

        next_state = TutoringState.POST_RESOURCE_ASSESSMENT
        next_strategy = TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
        tutor_reply = (
            "Thanks for watching the video! Watching a video alone doesn't prove we've nailed it yet, "
            f"so let's do a quick check together:\n\n{prompt}"
        )
        transition_reason = (
            "Student self-reported watching recommended video; asking concept verification question."
        )
        _append_milestone(session, "Student reported watching a video")
        _append_milestone(session, "Post-video assessment started")
    elif req.action == "show_other_resources":
        if session.rescue_cycles < 2:
            session.rescue_cycles += 1
            session.rescue_active = True
            next_state = TutoringState.RESOURCE_RECOMMENDATION
            next_strategy = TeachingStrategy.VISUAL_EXPLANATIONS
            tutor_reply = (
                "Let's look for a different video explanation targeting this concept."
            )
            transition_reason = "Student requested alternative video resources."
            _append_milestone(session, "Requested alternative video resources")
        else:
            session.rescue_active = False
            next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
            next_strategy = TeachingStrategy.WORKED_EXAMPLES
            tutor_reply = _build_worked_example_message(session)
            transition_reason = (
                "Maximum video recommendation cycles reached; providing worked example and recommending teacher help."
            )
            _append_milestone(session, "Additional human support & worked example provided")
    else:
        session.rescue_active = False
        if session.rescue_cycles >= 2 and session.prereq_failures >= 2:
            next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT
            next_strategy = TeachingStrategy.WORKED_EXAMPLES
            tutor_reply = _build_worked_example_message(session)
            transition_reason = (
                "Student exited rescue after repeated difficulties; providing worked example and suggesting teacher support."
            )
            _append_milestone(session, "Additional human support & worked example provided")
        else:
            next_state = TutoringState.PREREQUISITE_REPAIR
            next_strategy = _pick_next_strategy(
                session.attempted_strategies, TeachingStrategy.CONCRETE_ANALOGIES
            )
            prompt, expected, _ = _prereq_exercise_for(session)
            session.current_prereq_prompt = prompt
            session.current_prereq_expected = expected
            tutor_reply = (
                "Got it—let's keep working step by step with the AI tutor.\n\n"
                f"{prompt}"
            )
            transition_reason = (
                "Student skipped/exited video recommendations to continue with AI tutor."
            )
            _append_milestone(session, "Continued with AI tutor")

    session.learning_state = next_state
    session.selected_strategy = next_strategy
    session.reasoning_map.current_learning_state = next_state
    if next_strategy not in session.attempted_strategies:
        session.attempted_strategies.append(next_strategy)
    session.last_tutor_question = tutor_reply

    vis = build_visualization(session, next_strategy, next_state)
    session.visualization = vis
    session.strategy_timeline.append(
        StrategyTimelineEntry(
            turn_number=session.turn_count,
            state=next_state,
            strategy=next_strategy,
            reason=transition_reason,
        )
    )
    session.messages.append(
        ChatMessage(
            id=uuid.uuid4().hex[:8],
            role="tutor",
            content=tutor_reply,
            strategy=next_strategy,
            state=next_state,
            visualization=vis,
        )
    )

    return TutorTurnResponse(
        session_id=session.session_id,
        mode=session.mode,
        tutor_message=tutor_reply,
        selected_strategy=next_strategy,
        learning_state=next_state,
        previous_state=prev_state,
        hint_level=session.hint_level,
        diagnostic_evidence=session.reasoning_map.diagnostic_evidence,
        verification_status=verification_status,
        verification_note=verification_note,
        visualization=vis,
        reasoning_map=session.reasoning_map,
        strategy_timeline=session.strategy_timeline,
        transfer_question=session.transfer_question,
        requires_reasoning_input=(next_state == TutoringState.POST_RESOURCE_ASSESSMENT),
        rescue_recommended=False,
        rescue_trigger_reason=session.rescue_trigger_reason,
        preferred_language=session.preferred_language,
        post_video_question=session.current_post_video_prompt,
    )


def apply_hint_request(
    session: TutoringSession,
    requested_level: Optional[int] = None,
) -> TutorTurnResponse:
    """Escalate the 5-level hint ladder deterministically with SymPy-verified hints."""
    prev_state = session.learning_state
    if requested_level is not None:
        level = max(1, min(5, requested_level))
    else:
        level = min(5, session.hint_level + 1)

    session.hint_level = level
    session.hints_used += 1
    session.turn_count += 1

    step_num = session.reasoning_map.first_error_step or 1
    cat = _active_category(session)
    prev_expr, broken_expr = _step_pair_at_breakdown(session)
    next_state = prev_state

    if level == 1:
        strategy = TeachingStrategy.TARGETED_HINTS
        msg = (
            f"**Hint Level 1 (Focus Step):** Look closely at **Step {step_num}** (`{broken_expr}`). "
            f"Compare both sides of `{broken_expr}` with `{prev_expr}` right above it."
        )
    elif level == 2:
        strategy = TeachingStrategy.TARGETED_HINTS
        if cat in (
            MisconceptionCategory.INVALID_CANCELLATION,
            MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
        ):
            rule = (
                "An equation stays true only when you apply the **exact same non-zero operation** to both sides, "
                "and the zero-product property only applies when a product equals `0`."
            )
        elif cat == MisconceptionCategory.INCORRECT_SIGN_HANDLING:
            rule = "When subtracting or distributing a negative term, every term inside parentheses changes sign."
        else:
            rule = "Check that each algebraic transformation preserves equivalence for all valid values of the variable."
        msg = f"**Hint Level 2 (Key Rule):** {rule}"
    elif level == 3:
        strategy = TeachingStrategy.COUNTEREXAMPLES
        avoid = session.sympy_report.expected_solutions if session.sympy_report else None
        cex = find_verified_counterexample(prev_expr, broken_expr, avoid_roots=avoid)
        if cex:
            msg = f"**Hint Level 3 (Verified Counterexample & Visual):** {cex}"
        else:
            msg = (
                f"**Hint Level 3 (Concrete Check & Visual):** Compare `{prev_expr}` and `{broken_expr}` "
                "by substituting a simple test number for the variable to check whether both lines agree."
            )
    elif level == 4:
        strategy = TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
        prompt, expected, _ = _prereq_exercise_for(session)
        session.current_prereq_prompt = prompt
        session.current_prereq_expected = expected
        if prev_state not in (
            TutoringState.TRANSFER_CHECK,
            TutoringState.UNDERSTANDING_DEMONSTRATED,
            TutoringState.NEEDS_ADDITIONAL_SUPPORT,
        ):
            next_state = TutoringState.PREREQUISITE_REPAIR
        msg = f"**Hint Level 4 (Micro-Exercise):** {prompt}"
    else:
        strategy = TeachingStrategy.WORKED_EXAMPLES
        msg = f"**Hint Level 5 (Scaffolded Worked Example):**\n{_build_worked_example_message(session)}"
        if prev_state not in (
            TutoringState.TRANSFER_CHECK,
            TutoringState.UNDERSTANDING_DEMONSTRATED,
        ):
            next_state = TutoringState.NEEDS_ADDITIONAL_SUPPORT

    session.learning_state = next_state
    session.selected_strategy = strategy
    session.reasoning_map.current_learning_state = next_state
    if strategy not in session.attempted_strategies:
        session.attempted_strategies.append(strategy)
    session.last_tutor_question = msg

    vis = build_visualization(session, strategy, next_state)
    session.visualization = vis
    session.strategy_timeline.append(
        StrategyTimelineEntry(
            turn_number=session.turn_count,
            state=next_state,
            strategy=strategy,
            reason=f"Student requested Hint Level {level}.",
        )
    )
    session.messages.append(
        ChatMessage(
            id=uuid.uuid4().hex[:8],
            role="tutor",
            content=msg,
            strategy=strategy,
            state=next_state,
            hint_level=level,
            visualization=vis,
        )
    )

    return TutorTurnResponse(
        session_id=session.session_id,
        mode=session.mode,
        tutor_message=msg,
        selected_strategy=strategy,
        learning_state=next_state,
        previous_state=prev_state,
        hint_level=level,
        diagnostic_evidence=session.reasoning_map.diagnostic_evidence,
        verification_status=(
            session.sympy_report.overall_status
            if session.sympy_report
            else VerificationStatus.UNAVAILABLE
        ),
        verification_note="Hint ladder step delivered.",
        visualization=vis,
        reasoning_map=session.reasoning_map,
        strategy_timeline=session.strategy_timeline,
        transfer_question=session.transfer_question,
        requires_reasoning_input=(next_state == TutoringState.TRANSFER_CHECK),
    )


def build_session_summary(session: TutoringSession) -> SessionSummaryResponse:
    """Assemble diagnostic summary and learning outcome for a session."""
    unique_strategies = list(dict.fromkeys(e.strategy for e in session.strategy_timeline))
    switches = sum(
        1
        for i in range(1, len(session.strategy_timeline))
        if session.strategy_timeline[i].strategy != session.strategy_timeline[i - 1].strategy
    )

    recommendations: list[str] = []
    if session.learning_state == TutoringState.UNDERSTANDING_DEMONSTRATED:
        recommendations.append(
            "Great progress! Continue practicing problems where you explain each step's equivalence."
        )
    elif session.learning_state == TutoringState.NEEDS_ADDITIONAL_SUPPORT:
        recommendations.append(
            "Schedule a short 1-on-1 check-in with your teacher or tutor using the Reasoning Map above."
        )
        recommendations.append(
            "Practice balancing simple equations with numbers on both sides before tackling factored quadratics."
        )
    else:
        recommendations.append(
            "Complete the independent correction and transfer check to verify mastery."
        )

    return SessionSummaryResponse(
        session_id=session.session_id,
        mode=session.mode,
        learning_state=session.learning_state,
        understanding_demonstrated=(
            session.learning_state == TutoringState.UNDERSTANDING_DEMONSTRATED
        ),
        original_question=session.original_question,
        first_error_step=session.reasoning_map.first_error_step,
        observed_error=session.reasoning_map.observed_error,
        confirmed_or_leading_misconception=(
            session.reasoning_map.confirmed_misconception
            or (
                session.reasoning_map.possible_causes[0].description
                if session.reasoning_map.possible_causes
                else None
            )
        ),
        strategies_attempted=unique_strategies,
        strategy_switches_count=switches,
        total_turns=session.turn_count,
        hints_used=session.hints_used,
        transfer_question=session.transfer_question,
        transfer_passed=session.transfer_passed,
        sympy_verification_status=(
            session.sympy_report.overall_status
            if session.sympy_report
            else VerificationStatus.UNAVAILABLE
        ),
        recommendations=recommendations,
        strategy_timeline=session.strategy_timeline,
        diagnostic_evidence=session.reasoning_map.diagnostic_evidence,
        recommended_videos_history=session.recommended_videos_history,
        watched_video_ids=session.watched_video_ids,
        post_resource_assessments=session.post_resource_assessments,
        journey_milestones=session.journey_milestones,
    )
