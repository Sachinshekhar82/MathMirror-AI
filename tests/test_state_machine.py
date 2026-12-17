"""Unit tests for the deterministic adaptive tutoring state machine."""

from app.demo_service import build_demo_analysis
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


def _create_demo_session():
    analysis = build_demo_analysis("scenario_a")
    req = CreateSessionRequest(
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
    return create_tutoring_session(req, session_id="sess-test-1")


def test_correct_student_attempt_skips_remediation_to_transfer():
    req = CreateSessionRequest(
        original_question="x^2 - 5x + 6 = 0",
        student_solution_raw="(x - 2)(x - 3) = 0\nx = 2 or x = 3",
        reasoning_steps=[
            ReasoningStep(step_number=1, expression="(x - 2)(x - 3) = 0", status=StepStatus.CORRECT),
            ReasoningStep(step_number=2, expression="x = 2 or x = 3", status=StepStatus.CORRECT),
        ],
        mode="real_ai",
    )
    session = create_tutoring_session(req, session_id="sess-valid")
    assert session.learning_state == TutoringState.TRANSFER_CHECK
    assert session.transfer_question is not None
    assert session.transfer_question.verified_by_sympy is True


def test_quick_learner_state_transitions():
    session = _create_demo_session()
    assert session.learning_state == TutoringState.DIAGNOSING
    assert session.reasoning_map.possible_causes[0].evidence_status == EvidenceStatus.HYPOTHESIZED

    # Turn 1: Student identifies the invalid cancellation
    t1 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            misconception_evidence_note="Student recognized removing x broke equivalence.",
            tutor_reply="Exactly right!",
        ),
        student_message="I removed x from the left without dividing -6 by x.",
    )
    assert t1.learning_state == TutoringState.INDEPENDENT_CORRECTION
    assert session.reasoning_map.possible_causes[0].evidence_status == EvidenceStatus.CONFIRMED

    # Turn 2: Student corrects original quadratic (verified by SymPy)
    t2 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            extracted_math_answer="x = 2 or x = 3",
            tutor_reply="Correctly factored!",
        ),
        student_message="(x - 2)(x - 3) = 0, so x = 2 or x = 3",
    )
    assert t2.learning_state == TutoringState.TRANSFER_CHECK
    assert t2.transfer_question is not None

    # Turn 3: Student solves transfer question with valid reasoning
    t3 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            extracted_math_answer=t2.transfer_question.expected_answer,
            tutor_reply="Great job!",
        ),
        student_message=t2.transfer_question.expected_answer,
        reasoning_explanation="Because -3 and -4 multiply to +12 and add to -7.",
    )
    assert t3.learning_state == TutoringState.UNDERSTANDING_DEMONSTRATED


def test_persistent_confusion_and_strategy_switching():
    session = _create_demo_session()
    initial_strategy = session.selected_strategy
    assert initial_strategy == TeachingStrategy.SOCRATIC_QUESTIONING

    # Turn 1: Student is confused -> must switch strategy
    t1 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
            tutor_reply="Let's look at a counterexample.",
        ),
        student_message="I am confused.",
        is_confused=True,
    )
    assert t1.learning_state == TutoringState.GUIDED_LEARNING
    assert t1.selected_strategy != initial_strategy

    # Turn 2: Still confused -> routes to PREREQUISITE_REPAIR with new strategy
    t2 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            tutor_reply="Let's try a simpler balancing check.",
        ),
        student_message="Still stuck.",
        is_confused=True,
    )
    assert t2.learning_state == TutoringState.PREREQUISITE_REPAIR
    assert t2.selected_strategy == TeachingStrategy.PREREQUISITE_MICRO_EXERCISES
    assert t2.visualization.kind == "balance_scale"

    # Turn 3: Fails prerequisite check -> switches to concrete analogy / visual
    t3 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            extracted_math_answer="x = 20",
            tutor_reply="Not x = 20; look at the balance scale.",
        ),
        student_message="x = 20",
    )
    assert t3.learning_state == TutoringState.PREREQUISITE_REPAIR
    assert t3.selected_strategy != TeachingStrategy.PREREQUISITE_MICRO_EXERCISES

    # Turn 4: Fails again -> triggers Smart Learning Rescue (RESOURCE_RECOMMENDATION)
    t4 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            extracted_math_answer="x = 8",
            tutor_reply="Still incorrect.",
        ),
        student_message="x = 8",
    )
    assert t4.learning_state == TutoringState.RESOURCE_RECOMMENDATION
    assert t4.rescue_recommended is True

    # If student still struggles after rescue -> escalates to NEEDS_ADDITIONAL_SUPPORT with worked example
    t5 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="incorrect",
            demonstrated_reasoning_valid=False,
            extracted_math_answer="x = 8",
            tutor_reply="Still stuck.",
        ),
        student_message="skip",
    )
    assert t5.learning_state == TutoringState.PREREQUISITE_REPAIR

    t6 = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            tutor_reply="Still unsure.",
        ),
        student_message="Still stuck",
        is_confused=True,
    )
    assert t6.learning_state == TutoringState.NEEDS_ADDITIONAL_SUPPORT
    assert t6.selected_strategy == TeachingStrategy.WORKED_EXAMPLES
    assert "worked example" in t6.tutor_message.lower()


def test_hint_ladder_escalation():
    session = _create_demo_session()
    h1 = apply_hint_request(session)
    h2 = apply_hint_request(session)
    h3 = apply_hint_request(session)
    h4 = apply_hint_request(session)
    h5 = apply_hint_request(session)

    assert [h1.hint_level, h2.hint_level, h3.hint_level, h4.hint_level, h5.hint_level] == [
        1,
        2,
        3,
        4,
        5,
    ]
    assert h4.learning_state == TutoringState.PREREQUISITE_REPAIR
    assert h5.learning_state == TutoringState.NEEDS_ADDITIONAL_SUPPORT
    assert h5.selected_strategy == TeachingStrategy.WORKED_EXAMPLES


def test_incorrect_and_reasoningless_transfer_response():
    session = _create_demo_session()
    # Fast-forward to TRANSFER_CHECK via valid diagnosis & correction
    apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            tutor_reply="Good catch.",
        ),
        student_message="Forgot to divide -6 by x.",
    )
    t_corr = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            extracted_math_answer="x = 2 or x = 3",
            tutor_reply="Verified.",
        ),
        student_message="x = 2 or x = 3",
    )
    assert t_corr.learning_state == TutoringState.TRANSFER_CHECK

    # Wrong math answer on transfer check -> returns to GUIDED_LEARNING
    t_wrong = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",  # Even if LLM mistakenly says correct, SymPy must catch it!
            demonstrated_reasoning_valid=True,
            extracted_math_answer="x = 1 or x = 12",
            tutor_reply="Looks good.",
        ),
        student_message="x = 1 or x = 12",
        reasoning_explanation="I guessed 1 and 12.",
    )
    assert t_wrong.learning_state == TutoringState.GUIDED_LEARNING
    assert t_wrong.learning_state != TutoringState.UNDERSTANDING_DEMONSTRATED

    # Recover back to TRANSFER_CHECK and send right answer WITHOUT reasoning
    session.learning_state = TutoringState.TRANSFER_CHECK
    tq = session.transfer_question
    assert tq is not None
    t_no_reason = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=False,
            extracted_math_answer=tq.expected_answer,
            tutor_reply="Right number.",
        ),
        student_message=tq.expected_answer,
        reasoning_explanation="",
    )
    assert t_no_reason.learning_state == TutoringState.TRANSFER_CHECK

    # Now provide valid reasoning -> UNDERSTANDING_DEMONSTRATED
    t_pass = apply_student_turn(
        session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            extracted_math_answer=tq.expected_answer,
            tutor_reply="Well explained!",
        ),
        student_message=tq.expected_answer,
        reasoning_explanation="Factored into (x - 3)(x - 4) = 0 and used zero-product property.",
    )
    assert t_pass.learning_state == TutoringState.UNDERSTANDING_DEMONSTRATED
