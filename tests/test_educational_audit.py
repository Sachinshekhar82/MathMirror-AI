"""Educational reasoning audit tests for MathMirror AI tutoring engine."""

from app.demo_service import build_demo_analysis, evaluate_offline_demo_turn
from app.schemas import (
    CreateSessionRequest,
    EvidenceStatus,
    MisconceptionCategory,
    ReasoningStep,
    StepStatus,
    StudentEvaluation,
    TeachingStrategy,
    TutoringState,
)
from app.state_machine import (
    apply_hint_request,
    apply_student_turn,
    create_tutoring_session,
)
from app.verifier import find_verified_counterexample


def _demo_request() -> CreateSessionRequest:
    analysis = build_demo_analysis("scenario_a")
    return CreateSessionRequest(
        original_question=analysis.original_question,
        student_solution_raw=analysis.student_solution_raw,
        reasoning_steps=analysis.reasoning_steps,
        first_breakdown_step=analysis.first_breakdown_step,
        first_breakdown_reason=analysis.first_breakdown_reason,
        alternative_interpretations=analysis.alternative_interpretations,
        potential_misconceptions=analysis.potential_misconceptions,
        missing_prerequisites=analysis.missing_prerequisites,
        transcription_uncertainty=analysis.transcription_uncertainty,
        mode="real_ai",
        demo_scenario_id="scenario_a",
    )


def test_observed_error_distinct_from_unconfirmed_hypotheses():
    session = create_tutoring_session(_demo_request(), session_id="audit-obs")
    assert session.learning_state == TutoringState.DIAGNOSING
    assert session.reasoning_map.first_error_step == 3
    assert "not equivalent" in session.reasoning_map.observed_error.lower()
    assert session.reasoning_map.confirmed_misconception is None
    categories = {h.category for h in session.reasoning_map.possible_causes}
    assert MisconceptionCategory.INVALID_CANCELLATION in categories
    assert MisconceptionCategory.CALCULATION_SLIP in categories
    assert all(
        h.evidence_status == EvidenceStatus.HYPOTHESIZED
        for h in session.reasoning_map.possible_causes
    )


def test_ambiguous_diagnosis_asks_clarifying_diagnostic_question_before_teaching():
    session = create_tutoring_session(_demo_request(), session_id="audit-diag")
    t1 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="partial",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=None,
            tutor_reply="Tell me more.",
        ),
        student_message="I crossed out x.",
    )
    assert t1.learning_state == TutoringState.DIAGNOSING
    assert "accident" in t1.tutor_message.lower() or "rule" in t1.tutor_message.lower()


def test_same_mistake_produces_three_different_learning_paths():
    # Path 1: Calculation slip -> skips guided remediation straight to INDEPENDENT_CORRECTION
    s_slip = create_tutoring_session(_demo_request(), session_id="path-slip")
    r_slip = apply_student_turn(
        s_slip,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            detected_misconception_category=MisconceptionCategory.CALCULATION_SLIP,
            misconception_evidence_note="Student forgot to write /x by slip.",
            tutor_reply="Got it, just a slip!",
        ),
        student_message="Oops, that was an accidental slip—I know I have to divide both sides.",
    )
    assert r_slip.learning_state == TutoringState.INDEPENDENT_CORRECTION
    hyp_statuses = {h.category: h.evidence_status for h in s_slip.reasoning_map.possible_causes}
    assert hyp_statuses[MisconceptionCategory.CALCULATION_SLIP] == EvidenceStatus.CONFIRMED
    assert hyp_statuses[MisconceptionCategory.INVALID_CANCELLATION] == EvidenceStatus.REFUTED

    # Path 2: Zero-product property misconception -> COUNTEREXAMPLES + concrete_groups visual
    s_zpp = create_tutoring_session(_demo_request(), session_id="path-zpp")
    r_zpp = apply_student_turn(
        s_zpp,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
            misconception_evidence_note="Believed x(x-5)=-6 implies x-5=-6 like zero-product property.",
            tutor_reply="Let's test with numbers: 2 * (-3) = -6.",
        ),
        student_message="Because when factors multiply to -6, the factor x - 5 equals -6.",
    )
    assert r_zpp.learning_state == TutoringState.GUIDED_LEARNING
    assert r_zpp.selected_strategy == TeachingStrategy.COUNTEREXAMPLES
    assert r_zpp.visualization.kind == "concrete_groups"

    # Path 3: Invalid cancellation -> VISUAL_EXPLANATIONS + balance_scale visual
    s_bal = create_tutoring_session(_demo_request(), session_id="path-bal")
    r_bal = apply_student_turn(
        s_bal,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            misconception_evidence_note="Believed x can be cancelled on one side only.",
            tutor_reply="Let's inspect the balance scale.",
        ),
        student_message="You can just cancel x on the left side.",
    )
    assert r_bal.learning_state == TutoringState.GUIDED_LEARNING
    assert r_bal.selected_strategy == TeachingStrategy.VISUAL_EXPLANATIONS
    assert r_bal.visualization.kind == "balance_scale"


def test_prevents_premature_answer_disclosure_and_repetitive_explanations():
    session = create_tutoring_session(_demo_request(), session_id="audit-leak")

    # LLM accidentally leaks x = 2 and x = 3 during DIAGNOSING -> GUIDED_LEARNING
    t1 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            tutor_reply="Actually, the roots are x = 2 and x = 3.",
        ),
        student_message="I cancelled x.",
    )
    assert "x = 2" not in t1.tutor_message.lower()
    assert "x = 3" not in t1.tutor_message.lower()

    # Next turn repeats the exact same text while switching strategy -> blocked by repetition guard
    same_text = t1.tutor_message
    t2 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            tutor_reply=same_text,
        ),
        student_message="Still confused",
        is_confused=True,
    )
    assert t2.learning_state == TutoringState.PREREQUISITE_REPAIR
    assert t2.tutor_message != same_text

    # Offline demo in PREREQUISITE_REPAIR must not leak x = 5 on wrong attempt
    ev_off = evaluate_offline_demo_turn(session, "x = 20")
    assert "= 5" not in ev_off.tutor_reply


def test_prevents_unsupported_mastery_claims():
    session = create_tutoring_session(_demo_request(), session_id="audit-mastery")

    # Even if LLM mistakenly marks "I get it now!" as correct+valid, state machine overrides it
    t1 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            tutor_reply="Great!",
        ),
        student_message="Oh, I get it now!",
    )
    assert t1.learning_state != TutoringState.INDEPENDENT_CORRECTION
    assert t1.learning_state != TutoringState.UNDERSTANDING_DEMONSTRATED

    # In TRANSFER_CHECK, non-mathematical reasoning like "because it makes sense" must fail reasoning gate
    session.learning_state = TutoringState.TRANSFER_CHECK
    t_xfer = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            extracted_math_answer="x = 3 or x = 4",
            tutor_reply="Nice!",
        ),
        student_message="x = 3 or x = 4",
        reasoning_explanation="I understand how to do it now",
    )
    assert t_xfer.learning_state == TutoringState.TRANSFER_CHECK


def test_verified_dynamic_hints_never_reference_wrong_problem_or_leak_roots():
    # Counterexample for x(x-5)=-6 vs x-5=-6 must avoid roots 2 and 3
    cex = find_verified_counterexample("x(x - 5) = -6", "x - 5 = -6", avoid_roots=["2", "3"])
    assert cex is not None
    assert "x = 2" not in cex and "x = 3" not in cex

    # Hint Level 3 on a completely different linear equation (2(x - 3) = 10 -> 2x - 3 = 10)
    req = CreateSessionRequest(
        original_question="2(x - 3) = 10",
        student_solution_raw="2x - 3 = 10\n2x = 13\nx = 13/2",
        reasoning_steps=[
            ReasoningStep(step_number=1, expression="2x - 3 = 10", status=StepStatus.INCORRECT),
            ReasoningStep(step_number=2, expression="2x = 13", status=StepStatus.INCORRECT),
        ],
        first_breakdown_step=1,
        potential_misconceptions=[],
        mode="real_ai",
    )
    lin_session = create_tutoring_session(req, session_id="audit-lin-hint")
    h3 = apply_hint_request(lin_session, requested_level=3)
    assert "x(x - 5)" not in h3.tutor_message
    assert "2(x - 3) = 10" in h3.tutor_message
    assert "2x - 3 = 10" in h3.tutor_message

    h5 = apply_hint_request(lin_session, requested_level=5)
    assert "x^2 - 5x + 6" not in h5.tutor_message
    assert "2(x - 3) = 10" in h5.tutor_message


def test_persistent_confusion_in_independent_correction_routes_to_prereq_repair():
    session = create_tutoring_session(_demo_request(), session_id="audit-indep-prereq")
    # Student passes initial diagnosis quickly via slip/correction recognition
    apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            detected_misconception_category=MisconceptionCategory.CALCULATION_SLIP,
            tutor_reply="Good!",
        ),
        student_message="Oops I slipped and forgot to divide both sides.",
    )
    assert session.learning_state == TutoringState.INDEPENDENT_CORRECTION

    # Now student gets confused trying to fix the original problem -> must trigger PREREQUISITE_REPAIR
    t_conf = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            tutor_reply="Let's step back.",
        ),
        student_message="I am confused how to balance it.",
        is_confused=True,
    )
    assert t_conf.learning_state == TutoringState.PREREQUISITE_REPAIR
    assert t_conf.selected_strategy == TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
