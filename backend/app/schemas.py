"""Pydantic v2 schemas for MathMirror AI analysis, verification, and tutoring."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, Field, StringConstraints

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class TutoringState(str, Enum):
    ANALYZING = "ANALYZING"
    AWAITING_TRANSCRIPTION_CONFIRMATION = "AWAITING_TRANSCRIPTION_CONFIRMATION"
    DIAGNOSING = "DIAGNOSING"
    GUIDED_LEARNING = "GUIDED_LEARNING"
    PREREQUISITE_REPAIR = "PREREQUISITE_REPAIR"
    INDEPENDENT_CORRECTION = "INDEPENDENT_CORRECTION"
    TRANSFER_CHECK = "TRANSFER_CHECK"
    UNDERSTANDING_DEMONSTRATED = "UNDERSTANDING_DEMONSTRATED"
    NEEDS_ADDITIONAL_SUPPORT = "NEEDS_ADDITIONAL_SUPPORT"


class TeachingStrategy(str, Enum):
    SOCRATIC_QUESTIONING = "socratic_questioning"
    TARGETED_HINTS = "targeted_hints"
    COUNTEREXAMPLES = "counterexamples"
    CONCRETE_ANALOGIES = "concrete_analogies"
    VISUAL_EXPLANATIONS = "visual_explanations"
    PREREQUISITE_MICRO_EXERCISES = "prerequisite_micro_exercises"
    WORKED_EXAMPLES = "worked_examples"
    INDEPENDENT_PRACTICE = "independent_practice"


class MisconceptionCategory(str, Enum):
    INVALID_CANCELLATION = "invalid_cancellation"
    INCORRECT_SIGN_HANDLING = "incorrect_sign_handling"
    MISAPPLICATION_OF_DISTRIBUTIVE_LAW = "misapplication_of_distributive_law"
    INCORRECT_FACTORISATION = "incorrect_factorisation"
    MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY = "misunderstanding_zero_product_property"
    CALCULATION_SLIP = "calculation_slip"
    INCORRECT_EQUATION_BALANCING = "incorrect_equation_balancing"
    OTHER = "other"


class StepStatus(str, Enum):
    CORRECT = "correct"
    INCORRECT = "incorrect"
    UNCERTAIN = "uncertain"


class VerificationStatus(str, Enum):
    VERIFIED_VALID = "verified_valid"
    VERIFIED_INVALID = "verified_invalid"
    UNAVAILABLE = "unavailable"


class EvidenceStatus(str, Enum):
    HYPOTHESIZED = "hypothesized"
    SUPPORTED = "supported"
    REFUTED = "refuted"
    CONFIRMED = "confirmed"


class ReasoningStep(BaseModel):
    step_number: int = Field(ge=1)
    expression: str = Field(min_length=1, max_length=300)
    explanation: str = Field(default="", max_length=500)
    status: StepStatus
    verification_note: str = Field(default="", max_length=500)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class MisconceptionHypothesis(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    category: MisconceptionCategory
    description: str = Field(min_length=1, max_length=400)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    evidence_status: EvidenceStatus = EvidenceStatus.HYPOTHESIZED


class TranscriptionUncertainty(BaseModel):
    has_uncertainty: bool = False
    uncertain_segments: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=500)


class SymPyStepVerification(BaseModel):
    step_number: int = Field(ge=1)
    expression: str
    status: VerificationStatus
    equivalent_to_previous: Optional[bool] = None
    lost_solutions: list[str] = Field(default_factory=list)
    extraneous_solutions: list[str] = Field(default_factory=list)
    domain_warnings: list[str] = Field(default_factory=list)
    note: str = ""


class SymPyAnalysisReport(BaseModel):
    overall_status: VerificationStatus
    problem_type: str = "unknown"
    expected_solutions: list[str] = Field(default_factory=list)
    first_invalid_step: Optional[int] = None
    first_invalid_reason: Optional[str] = None
    step_verifications: list[SymPyStepVerification] = Field(default_factory=list)
    notes: str = ""


class AnalysisResult(BaseModel):
    """Structured extraction & diagnostic analysis from image or demo input."""

    upload_mode: Literal["separate", "combined", "typed_question"] = "combined"
    original_question: str = Field(min_length=1, max_length=500)
    student_solution_raw: str = Field(min_length=1, max_length=2000)
    reasoning_steps: list[ReasoningStep] = Field(default_factory=list)
    first_breakdown_step: Optional[int] = Field(default=None, ge=1)
    first_breakdown_reason: Optional[str] = Field(default=None, max_length=500)
    alternative_interpretations: list[str] = Field(default_factory=list)
    potential_misconceptions: list[MisconceptionHypothesis] = Field(default_factory=list)
    missing_prerequisites: list[str] = Field(default_factory=list)
    transcription_uncertainty: TranscriptionUncertainty = Field(
        default_factory=TranscriptionUncertainty
    )
    question_solution_match: Literal["matched", "unrelated", "uncertain"] = "matched"
    mismatch_reason: Optional[str] = Field(default=None, max_length=500)
    clarification_needed: bool = False
    clarification_prompt: Optional[str] = Field(default=None, max_length=500)
    sympy_report: Optional[SymPyAnalysisReport] = None
    prompt_injection_detected: bool = False
    analysis_source: Literal["gemini", "offline_demo", "manual_or_reverified"] = "gemini"
    privacy_notice: str = (
        "Uploaded images are processed in-memory and sent to the configured Gemini API "
        "for analysis; MathMirror AI does not permanently store images."
    )


class VisualizationSpec(BaseModel):
    kind: Literal["balance_scale", "concrete_groups", "none"] = "none"
    title: str = ""
    caption: str = ""
    left_side: Optional[str] = None
    right_side: Optional[str] = None
    left_items: list[str] = Field(default_factory=list)
    right_items: list[str] = Field(default_factory=list)
    is_balanced: bool = True
    highlight_action: Optional[str] = None


class DiagnosticEvidenceItem(BaseModel):
    turn_number: int
    prompt_asked: str
    student_response: str
    assessment: Literal["correct", "incorrect", "confused", "partial"]
    interpretation: str
    updated_hypothesis_id: Optional[str] = None
    evidence_status: Optional[EvidenceStatus] = None


class StrategyTimelineEntry(BaseModel):
    turn_number: int
    state: TutoringState
    strategy: TeachingStrategy
    reason: str
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ReasoningMap(BaseModel):
    observed_error: str
    first_error_step: Optional[int] = None
    possible_causes: list[MisconceptionHypothesis] = Field(default_factory=list)
    diagnostic_evidence: list[DiagnosticEvidenceItem] = Field(default_factory=list)
    confirmed_misconception: Optional[str] = None
    current_learning_state: TutoringState = TutoringState.DIAGNOSING


class TransferQuestion(BaseModel):
    question: str
    expected_answer: str
    concept: str
    verified_by_sympy: bool = False


class ChatMessage(BaseModel):
    id: str
    role: Literal["tutor", "student", "system"]
    content: str
    strategy: Optional[TeachingStrategy] = None
    state: Optional[TutoringState] = None
    hint_level: Optional[int] = None
    visualization: Optional[VisualizationSpec] = None
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class CreateSessionRequest(BaseModel):
    original_question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    student_solution_raw: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    reasoning_steps: list[ReasoningStep] = Field(default_factory=list)
    first_breakdown_step: Optional[int] = None
    first_breakdown_reason: Optional[str] = None
    alternative_interpretations: list[str] = Field(default_factory=list)
    potential_misconceptions: list[MisconceptionHypothesis] = Field(default_factory=list)
    missing_prerequisites: list[str] = Field(default_factory=list)
    transcription_uncertainty: TranscriptionUncertainty = Field(
        default_factory=TranscriptionUncertainty
    )
    mode: Literal["real_ai", "offline_demo"] = "real_ai"
    demo_scenario_id: Optional[Literal["scenario_a", "scenario_b"]] = None


class RespondRequest(BaseModel):
    student_message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
    reasoning_explanation: Optional[str] = Field(default=None, max_length=1000)
    is_confused: bool = False


class HintRequest(BaseModel):
    requested_level: Optional[int] = Field(default=None, ge=1, le=5)


class StudentEvaluation(BaseModel):
    """Structured output expected from the LLM when interpreting a student turn."""

    understanding_status: Literal["correct", "partial", "incorrect", "confused"]
    demonstrated_reasoning_valid: bool = False
    detected_misconception_category: Optional[MisconceptionCategory] = None
    misconception_evidence_note: str = ""
    extracted_math_answer: Optional[str] = None
    tutor_reply: str = Field(min_length=1, max_length=1500)
    suggest_prerequisite_repair: bool = False


class TutorTurnResponse(BaseModel):
    session_id: str
    mode: Literal["real_ai", "offline_demo"]
    tutor_message: str
    selected_strategy: TeachingStrategy
    learning_state: TutoringState
    previous_state: Optional[TutoringState] = None
    hint_level: int = Field(default=0, ge=0, le=5)
    diagnostic_evidence: list[DiagnosticEvidenceItem] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.UNAVAILABLE
    verification_note: str = ""
    visualization: VisualizationSpec = Field(default_factory=VisualizationSpec)
    reasoning_map: ReasoningMap
    strategy_timeline: list[StrategyTimelineEntry] = Field(default_factory=list)
    transfer_question: Optional[TransferQuestion] = None
    requires_reasoning_input: bool = False
    is_offline_demo: bool = False
    demo_banner: Optional[str] = None


class SessionDetailResponse(BaseModel):
    session_id: str
    mode: Literal["real_ai", "offline_demo"]
    demo_scenario_id: Optional[str] = None
    original_question: str
    student_solution_raw: str
    reasoning_steps: list[ReasoningStep]
    sympy_report: Optional[SymPyAnalysisReport] = None
    learning_state: TutoringState
    selected_strategy: TeachingStrategy
    hint_level: int
    reasoning_map: ReasoningMap
    strategy_timeline: list[StrategyTimelineEntry]
    messages: list[ChatMessage]
    transfer_question: Optional[TransferQuestion] = None
    visualization: VisualizationSpec
    is_offline_demo: bool = False


class SessionSummaryResponse(BaseModel):
    session_id: str
    mode: Literal["real_ai", "offline_demo"]
    learning_state: TutoringState
    understanding_demonstrated: bool
    original_question: str
    first_error_step: Optional[int] = None
    observed_error: str
    confirmed_or_leading_misconception: Optional[str] = None
    strategies_attempted: list[TeachingStrategy]
    strategy_switches_count: int
    total_turns: int
    hints_used: int
    transfer_question: Optional[TransferQuestion] = None
    transfer_passed: bool
    sympy_verification_status: VerificationStatus
    recommendations: list[str]
    strategy_timeline: list[StrategyTimelineEntry]
    diagnostic_evidence: list[DiagnosticEvidenceItem]


class HealthResponse(BaseModel):
    status: str
    gemini_configured: bool
    gemini_model: str
    sympy_available: bool


class VerifyStepsRequest(BaseModel):
    original_question: str = Field(min_length=1, max_length=500)
    reasoning_steps: list[ReasoningStep] = Field(default_factory=list)


class VerifyStepsResponse(BaseModel):
    sympy_report: SymPyAnalysisReport
    reasoning_steps: list[ReasoningStep]
    first_breakdown_step: Optional[int] = None
    first_breakdown_reason: Optional[str] = None

