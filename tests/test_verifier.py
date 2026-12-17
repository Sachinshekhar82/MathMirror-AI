"""Unit tests for the restricted SymPy mathematical verification service."""

import pytest

from app.schemas import ReasoningStep, StepStatus, VerificationStatus
from app.verifier import (
    UnsafeOrUnsupportedExpressionError,
    safe_parse_expr,
    verify_candidate_solution,
    verify_equivalence,
    verify_step_sequence,
    verify_transfer_question,
)


def test_invalid_cancellation_detection():
    steps = [
        ReasoningStep(step_number=1, expression="x^2 - 5x = -6", status=StepStatus.CORRECT),
        ReasoningStep(step_number=2, expression="x(x - 5) = -6", status=StepStatus.CORRECT),
        ReasoningStep(step_number=3, expression="x - 5 = -6", status=StepStatus.UNCERTAIN),
        ReasoningStep(step_number=4, expression="x = -1", status=StepStatus.UNCERTAIN),
    ]
    report = verify_step_sequence("x^2 - 5x + 6 = 0", steps)
    assert report.overall_status == VerificationStatus.VERIFIED_INVALID
    assert report.first_invalid_step == 3
    assert set(report.expected_solutions) == {"2", "3"}
    assert "2" in report.step_verifications[2].lost_solutions
    assert "3" in report.step_verifications[2].lost_solutions


def test_lost_solution_when_dividing_by_variable():
    res = verify_equivalence("x^2 = 5*x", "x = 5")
    assert res["status"] == VerificationStatus.VERIFIED_INVALID
    assert res["equivalent"] is False
    assert "0" in res["lost_solutions"]


def test_domain_restriction_extraneous_root():
    res = verify_candidate_solution("(x^2 - 4)/(x - 2) = 0", "x = 2")
    assert res["status"] == VerificationStatus.VERIFIED_INVALID
    assert res["is_correct"] is False
    assert len(res["domain_warnings"]) >= 1


def test_correct_mathematical_equivalence():
    steps = [
        ReasoningStep(step_number=1, expression="(x - 2)(x - 3) = 0", status=StepStatus.CORRECT),
        ReasoningStep(step_number=2, expression="x = 2 or x = 3", status=StepStatus.CORRECT),
    ]
    report = verify_step_sequence("x^2 - 5x + 6 = 0", steps)
    assert report.overall_status == VerificationStatus.VERIFIED_VALID
    assert report.first_invalid_step is None


def test_sign_error_detection():
    steps = [
        ReasoningStep(step_number=1, expression="2x - 3 = 10", status=StepStatus.UNCERTAIN),
        ReasoningStep(step_number=2, expression="2x = 13", status=StepStatus.UNCERTAIN),
    ]
    report = verify_step_sequence("2(x - 3) = 10", steps)
    assert report.overall_status == VerificationStatus.VERIFIED_INVALID
    assert report.first_invalid_step == 1


def test_incorrect_factorisation_detection():
    res = verify_equivalence("x^2 - 5x + 6", "(x - 1)(x - 6)")
    assert res["status"] == VerificationStatus.VERIFIED_INVALID
    assert res["equivalent"] is False

    valid_res = verify_equivalence("x^2 - 5x + 6", "(x - 2)(x - 3)")
    assert valid_res["status"] == VerificationStatus.VERIFIED_VALID
    assert valid_res["equivalent"] is True


def test_unsupported_maths_problem_marked_unavailable():
    steps = [
        ReasoningStep(step_number=1, expression="sin(x)^2 + cos(x)^2 = 1", status=StepStatus.UNCERTAIN)
    ]
    report = verify_step_sequence("Prove sin(x)^2 + cos(x)^2 = 1 for triangle ABC", steps)
    assert report.overall_status == VerificationStatus.UNAVAILABLE


def test_unclear_handwriting_marked_unavailable():
    steps = [
        ReasoningStep(step_number=1, expression="x^2 - [illegible] = -6", status=StepStatus.UNCERTAIN)
    ]
    report = verify_step_sequence("x^2 - 5x + 6 = 0", steps)
    assert report.overall_status == VerificationStatus.UNAVAILABLE
    assert report.step_verifications[0].status == VerificationStatus.UNAVAILABLE


def test_transfer_question_verification():
    ok = verify_transfer_question("x^2 - 7x + 12 = 0", "x = 3 or x = 4", "3, 4")
    assert ok["question_verified"] is True
    assert ok["student_correct"] is True

    bad = verify_transfer_question("x^2 - 7x + 12 = 0", "x = 3 or x = 4", "x = 2 or x = 6")
    assert bad["question_verified"] is True
    assert bad["student_correct"] is False


def test_restricted_parser_blocks_unsafe_eval_input():
    with pytest.raises(UnsafeOrUnsupportedExpressionError):
        safe_parse_expr("__import__('os').system('echo hi')")
    with pytest.raises(UnsafeOrUnsupportedExpressionError):
        safe_parse_expr("eval('1+1')")
