"""Offline Scripted Demo Mode and Demo Scenario Definitions.

Explicitly labelled so reviewers can explore Scenario A (Quick Learner) and
Scenario B (Persistent Confusion) without a Gemini API key, while never
presenting scripted outputs as live AI responses.
"""

from __future__ import annotations

import re
from typing import Optional

from .schemas import (
    AnalysisResult,
    EvidenceStatus,
    MisconceptionCategory,
    MisconceptionHypothesis,
    ReasoningStep,
    StepStatus,
    StudentEvaluation,
    TranscriptionUncertainty,
    TutoringState,
)
from .session_store import TutoringSession
from .verifier import verify_step_sequence, merge_sympy_into_steps

DEMO_QUESTION = "x^2 - 5x + 6 = 0"
DEMO_SOLUTION_RAW = "\n".join(
    [
        "x^2 - 5x = -6",
        "x(x - 5) = -6",
        "x - 5 = -6",
        "x = -1",
    ]
)


def build_demo_analysis(scenario_id: str = "scenario_a") -> AnalysisResult:
    """Return the pre-parsed analysis for the canonical Class 10 quadratic demo."""
    raw_steps = [
        ReasoningStep(
            step_number=1,
            expression="x^2 - 5x = -6",
            explanation="Subtracted 6 from both sides.",
            status=StepStatus.CORRECT,
            confidence=0.98,
        ),
        ReasoningStep(
            step_number=2,
            expression="x(x - 5) = -6",
            explanation="Factored x out of the left-hand side.",
            status=StepStatus.CORRECT,
            confidence=0.97,
        ),
        ReasoningStep(
            step_number=3,
            expression="x - 5 = -6",
            explanation="Removed the leading factor x without dividing the right-hand side (-6) by x.",
            status=StepStatus.INCORRECT,
            confidence=0.96,
        ),
        ReasoningStep(
            step_number=4,
            expression="x = -1",
            explanation="Added 5 to both sides starting from the invalid equation x - 5 = -6.",
            status=StepStatus.INCORRECT,
            confidence=0.95,
        ),
    ]

    sympy_report = verify_step_sequence(DEMO_QUESTION, raw_steps)
    merged_steps = merge_sympy_into_steps(raw_steps, sympy_report)

    return AnalysisResult(
        original_question=DEMO_QUESTION,
        student_solution_raw=DEMO_SOLUTION_RAW,
        reasoning_steps=merged_steps,
        first_breakdown_step=3,
        first_breakdown_reason=(
            "Removed factor x from the left-hand side without applying an equivalent division to -6 "
            "(and/or misapplied zero-product logic when RHS = -6 instead of 0)."
        ),
        alternative_interpretations=[
            "Student may have thought dividing by x cancels x on the left while forgetting to divide -6 by x.",
            "Student may have confused x(x - 5) = -6 with zero-product property logic (setting x - 5 = -6).",
        ],
        potential_misconceptions=[
            MisconceptionHypothesis(
                id="hyp-cancel",
                category=MisconceptionCategory.INVALID_CANCELLATION,
                description="Invalid cancellation: dropping a factor x from one side of an equation without dividing the other side.",
                confidence=0.82,
                evidence_status=EvidenceStatus.HYPOTHESIZED,
            ),
            MisconceptionHypothesis(
                id="hyp-zpp",
                category=MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
                description="Misapplying the zero-product property when the right-hand side is -6 instead of 0.",
                confidence=0.65,
                evidence_status=EvidenceStatus.HYPOTHESIZED,
            ),
        ],
        missing_prerequisites=[
            "Equivalent operations on both sides of an equation",
            "Zero-product property (A * B = 0 requires RHS = 0)",
        ],
        transcription_uncertainty=TranscriptionUncertainty(
            has_uncertainty=False,
            uncertain_segments=[],
            notes="Synthetic demo input transcribed clearly; verify before starting tutoring.",
        ),
        sympy_report=sympy_report,
        prompt_injection_detected=False,
        analysis_source="offline_demo",
    )


def _extract_math_candidate(raw: str) -> str:
    """Extract equations/roots from mixed student prose for SymPy verification."""
    text = raw.strip()
    # Match multi-root patterns like "x = 2 or x = 3" or "x = 2, 3"
    multi = re.search(
        r"([a-zA-Z]\s*=\s*[-+]?\d+(?:/\d+)?(?:\s*(?:or|and|,)\s*(?:[a-zA-Z]\s*=\s*)?[-+]?\d+(?:/\d+)?)+)",
        text,
        flags=re.IGNORECASE,
    )
    if multi:
        return multi.group(1).strip()
    # Match single equation like "x = 5" or "(x - 2)(x - 3) = 0"
    eq = re.search(
        r"([()0-9a-zA-Z+\-*/^.\s]+\s*=\s*[()0-9a-zA-Z+\-*/^.\s]+)",
        text,
    )
    if eq:
        candidate = eq.group(1).strip()
        # Strip trailing English words after numbers if any
        candidate = re.sub(r"\s+(?:because|since|so|as|by|and\s+then)\b.*$", "", candidate, flags=re.IGNORECASE)
        return candidate.strip()
    return text


def evaluate_offline_demo_turn(
    session: TutoringSession,
    student_message: str,
    reasoning_explanation: Optional[str] = None,
    is_confused: bool = False,
) -> StudentEvaluation:
    """Deterministic scripted evaluator for Offline Demo Mode (clearly labelled non-AI)."""
    msg = student_message.lower().strip()
    reason = (reasoning_explanation or "").lower().strip()
    combined = f"{msg} {reason}".strip()

    if is_confused or any(k in combined for k in ("confused", "don't understand", "dont understand", "no idea", "stuck", "help")):
        return StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            misconception_evidence_note="Offline scripted demo: student expressed confusion.",
            extracted_math_answer=None,
            tutor_reply=(
                "[Offline Scripted Demo] Let's try a different approach: imagine a two-pan balance scale. "
                "Removing a term or factor from only the left pan without doing the same operation to the right pan "
                "tilts the scale and breaks equality!"
            ),
            suggest_prerequisite_repair=False,
        )

    state = session.learning_state

    if state == TutoringState.DIAGNOSING:
        if any(k in combined for k in ("slip", "accident", "forgot to write", "typo")):
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                detected_misconception_category=MisconceptionCategory.CALCULATION_SLIP,
                misconception_evidence_note="Student identified an accidental slip rather than a conceptual misconception.",
                extracted_math_answer=None,
                tutor_reply=(
                    "[Offline Scripted Demo] Got it—an accidental slip! Let's fix that step on the original equation."
                ),
            )
        if any(k in combined for k in ("zero product", "like rhs=0", "equal to -6", "factor equal")):
            return StudentEvaluation(
                understanding_status="incorrect",
                demonstrated_reasoning_valid=False,
                detected_misconception_category=MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
                misconception_evidence_note="Student applied zero-product property when RHS is -6 instead of 0.",
                extracted_math_answer=None,
                tutor_reply=(
                    "[Offline Scripted Demo] Aha! Look at a counterexample: `2 × (-3) = -6`, yet neither `2` nor `-3` equals `-6`. "
                    "Setting a factor equal to the right-hand side only works when the right-hand side is `0`."
                ),
            )
        # Check if student recognizes the cancellation / balancing mistake
        if any(k in combined for k in ("both sides", "didn't divide", "did not divide", "only left", "forgot to divide", "rhs is -6", "not zero", "0")):
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
                misconception_evidence_note="Student spotted that x was dropped without dividing -6 by x.",
                extracted_math_answer=None,
                tutor_reply=(
                    "[Offline Scripted Demo] Spot on! Removing `x` from only the left side broke equivalence "
                    "because `-6` was not divided by `x` (and zero-product property only works when RHS is `0`)."
                ),
            )
        if any(k in combined for k in ("crossed out", "cancelled", "canceled", "dropped")) and not any(
            k in combined for k in ("because", "outside", "rule", "allowed", "so ")
        ):
            return StudentEvaluation(
                understanding_status="partial",
                demonstrated_reasoning_valid=False,
                detected_misconception_category=None,
                misconception_evidence_note="Student described what they did without clarifying whether it was a slip or rule.",
                extracted_math_answer=None,
                tutor_reply=(
                    "[Offline Scripted Demo] Was that accidental, or did you think a rule allowed dropping `x`?"
                ),
            )
        return StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            misconception_evidence_note="Student defended dropping x or gave an invalid rule.",
            extracted_math_answer=None,
            tutor_reply=(
                "[Offline Scripted Demo] Notice that removing `x` from only the left side leaves the right side unchanged. "
                "What happens to balance if you operate on only one pan?"
            ),
            suggest_prerequisite_repair=False,
        )

    if state == TutoringState.GUIDED_LEARNING:
        if any(k in combined for k in ("both sides", "divide", "zero", "factor", "(x - 2)(x - 3)", "2 and 3")):
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
                misconception_evidence_note="Student grasped why equivalence broke in guided learning.",
                extracted_math_answer=None,
                tutor_reply="[Offline Scripted Demo] Exactly! Keeping both sides balanced—or keeping 0 on the right side before factoring—preserves all solutions.",
            )
        return StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
            misconception_evidence_note="Student still unsure about balancing both sides.",
            extracted_math_answer=None,
            tutor_reply="[Offline Scripted Demo] Let's step back to an easier building block so the balancing rule feels crystal clear.",
            suggest_prerequisite_repair=True,
        )

    if state == TutoringState.PREREQUISITE_REPAIR:
        # Expecting x = 5 from "2x = 10"
        if "5" in combined and any(k in combined for k in ("divide", "both", "2")):
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                detected_misconception_category=None,
                misconception_evidence_note="Passed prerequisite balancing micro-exercise.",
                extracted_math_answer="x = 5",
                tutor_reply="[Offline Scripted Demo] Yes! Dividing both sides of `2x = 10` by `2` keeps the equation balanced and gives `x = 5`.",
            )
        return StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
            misconception_evidence_note="Failed prerequisite balancing check.",
            extracted_math_answer=student_message.strip(),
            tutor_reply=(
                "[Offline Scripted Demo] Look at the balance scale: multiplying `2` by `x` on the left pan "
                "is undone by dividing **both** pans by `2`. Try computing the right-hand side again."
            ),
        )

    if state == TutoringState.INDEPENDENT_CORRECTION:
        # Extract candidate answer (let SymPy verify it in state_machine!)
        has_factor_reason = any(k in combined for k in ("factor", "(x-2)", "(x - 2)", "zero", "multiply to 6", "add to -5"))
        extracted = _extract_math_candidate(student_message)
        return StudentEvaluation(
            understanding_status="correct" if has_factor_reason else "partial",
            demonstrated_reasoning_valid=has_factor_reason or len(combined) >= 10,
            detected_misconception_category=None,
            misconception_evidence_note="Evaluated student's corrected solution attempt.",
            extracted_math_answer=extracted,
            tutor_reply="[Offline Scripted Demo] Checking your corrected solution against SymPy...",
        )

    if state == TutoringState.TRANSFER_CHECK:
        has_reasoning = len(reason) >= 8 or any(
            k in combined for k in ("factor", "multiply", "add", "zero", "(x", "product", "sum", "because")
        )
        extracted = _extract_math_candidate(student_message)
        return StudentEvaluation(
            understanding_status="correct" if has_reasoning else "partial",
            demonstrated_reasoning_valid=has_reasoning,
            detected_misconception_category=None,
            misconception_evidence_note="Transfer response submitted in offline demo mode.",
            extracted_math_answer=extracted,
            tutor_reply="[Offline Scripted Demo] Verifying your transfer answer and reasoning...",
        )

    return StudentEvaluation(
        understanding_status="partial",
        demonstrated_reasoning_valid=False,
        tutor_reply="[Offline Scripted Demo] Session completed.",
    )
