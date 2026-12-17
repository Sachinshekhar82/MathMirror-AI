"""Demo Scenario Definitions for Real AI Tutoring Walkthroughs.

Prefills synthetic Class 10 student inputs for Scenario A (Quick Learner) and
Scenario B (Persistent Confusion) so reviewers can test the live Gemini +
SymPy + adaptive tutoring engine with one click.
"""

from __future__ import annotations

from .schemas import (
    AnalysisResult,
    EvidenceStatus,
    MisconceptionCategory,
    MisconceptionHypothesis,
    ReasoningStep,
    StepStatus,
    TranscriptionUncertainty,
)
from .verifier import merge_sympy_into_steps, verify_step_sequence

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
        analysis_source="demo_prefill",
    )
