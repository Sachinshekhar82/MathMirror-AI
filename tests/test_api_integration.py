"""Integration tests for FastAPI endpoints using TestClient and mocked Gemini."""

import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app, get_gemini_service
from app.schemas import (
    AnalysisResult,
    EvidenceStatus,
    MisconceptionCategory,
    MisconceptionHypothesis,
    ReasoningStep,
    StepStatus,
    StudentEvaluation,
    TranscriptionUncertainty,
)

client = TestClient(app)


class _MockGeminiService:
    async def analyze_solution_image(self, image_bytes: bytes, mime_type: str) -> AnalysisResult:
        return AnalysisResult(
            original_question="x^2 - 5x + 6 = 0",
            student_solution_raw="x^2 - 5x = -6\nx(x - 5) = -6\nx - 5 = -6\nx = -1",
            reasoning_steps=[
                ReasoningStep(step_number=1, expression="x^2 - 5x = -6", status=StepStatus.CORRECT),
                ReasoningStep(step_number=2, expression="x(x - 5) = -6", status=StepStatus.CORRECT),
                ReasoningStep(step_number=3, expression="x - 5 = -6", status=StepStatus.INCORRECT),
                ReasoningStep(step_number=4, expression="x = -1", status=StepStatus.INCORRECT),
            ],
            first_breakdown_step=3,
            first_breakdown_reason="Removed x from LHS only.",
            potential_misconceptions=[
                MisconceptionHypothesis(
                    id="h1",
                    category=MisconceptionCategory.INVALID_CANCELLATION,
                    description="Removed variable factor without dividing RHS.",
                    confidence=0.85,
                    evidence_status=EvidenceStatus.HYPOTHESIZED,
                )
            ],
            transcription_uncertainty=TranscriptionUncertainty(has_uncertainty=False),
            analysis_source="gemini",
        )

    async def evaluate_student_response(self, session, student_message, reasoning_explanation=None, is_confused=False):
        if is_confused:
            return StudentEvaluation(
                understanding_status="confused",
                demonstrated_reasoning_valid=False,
                tutor_reply="Let's try a balance scale visual.",
            )
        if "divided" in student_message.lower() or "both sides" in student_message.lower():
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                detected_misconception_category=MisconceptionCategory.INVALID_CANCELLATION,
                tutor_reply="Exactly! Now fix the original equation.",
            )
        return StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=bool(reasoning_explanation or "factor" in student_message.lower() or "=" in student_message),
            extracted_math_answer=student_message,
            tutor_reply="Checked!",
        )


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["sympy_available"] is True


def test_end_to_end_analyze_and_tutoring_flow():
    app.dependency_overrides[get_gemini_service] = lambda: _MockGeminiService()
    try:
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        analyze_resp = client.post(
            "/api/analyze",
            files={"file": ("attempt.png", png_bytes, "image/png")},
        )
        assert analyze_resp.status_code == 200
        analyzed = analyze_resp.json()
        assert analyzed["first_breakdown_step"] == 3
        assert analyzed["sympy_report"]["overall_status"] == "verified_invalid"

        # Create session
        sess_resp = client.post(
            "/api/session",
            json={
                "original_question": analyzed["original_question"],
                "student_solution_raw": analyzed["student_solution_raw"],
                "reasoning_steps": analyzed["reasoning_steps"],
                "first_breakdown_step": analyzed["first_breakdown_step"],
                "first_breakdown_reason": analyzed["first_breakdown_reason"],
                "alternative_interpretations": analyzed["alternative_interpretations"],
                "potential_misconceptions": analyzed["potential_misconceptions"],
                "missing_prerequisites": analyzed["missing_prerequisites"],
                "transcription_uncertainty": analyzed["transcription_uncertainty"],
                "mode": "real_ai",
            },
        )
        assert sess_resp.status_code == 200
        s_data = sess_resp.json()
        sid = s_data["session_id"]
        assert s_data["learning_state"] == "DIAGNOSING"

        # Turn 1: spot error
        r1 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I removed x without dividing both sides."},
        )
        assert r1.status_code == 200
        assert r1.json()["learning_state"] == "INDEPENDENT_CORRECTION"

        # Hint check
        h1 = client.post(f"/api/session/{sid}/hint", json={})
        assert h1.status_code == 200
        assert h1.json()["hint_level"] == 1

        # Turn 2: solve original
        r2 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "x = 2 or x = 3"},
        )
        assert r2.status_code == 200
        assert r2.json()["learning_state"] == "TRANSFER_CHECK"
        tq = r2.json()["transfer_question"]

        # Turn 3: solve transfer question
        r3 = client.post(
            f"/api/session/{sid}/respond",
            json={
                "student_message": tq["expected_answer"],
                "reasoning_explanation": "Factored into (x - 3)(x - 4) = 0 and set each factor to 0.",
            },
        )
        assert r3.status_code == 200
        assert r3.json()["learning_state"] == "UNDERSTANDING_DEMONSTRATED"

        # Summary & Detail
        det = client.get(f"/api/session/{sid}")
        assert det.status_code == 200
        summ = client.get(f"/api/session/{sid}/summary")
        assert summ.status_code == 200
        assert summ.json()["understanding_demonstrated"] is True
        assert summ.json()["transfer_passed"] is True
    finally:
        app.dependency_overrides.clear()


def test_demo_scenario_loads_for_real_ai_mode():
    demo_resp = client.get("/api/demo/scenario_b")
    assert demo_resp.status_code == 200
    demo = demo_resp.json()
    assert demo["analysis_source"] == "demo_prefill"

    sess_resp = client.post(
        "/api/session",
        json={
            "original_question": demo["original_question"],
            "student_solution_raw": demo["student_solution_raw"],
            "reasoning_steps": demo["reasoning_steps"],
            "first_breakdown_step": demo["first_breakdown_step"],
            "first_breakdown_reason": demo["first_breakdown_reason"],
            "alternative_interpretations": demo["alternative_interpretations"],
            "potential_misconceptions": demo["potential_misconceptions"],
            "missing_prerequisites": demo["missing_prerequisites"],
            "transcription_uncertainty": demo["transcription_uncertainty"],
            "mode": "real_ai",
            "demo_scenario_id": "scenario_b",
        },
    )
    assert sess_resp.status_code == 200
    data = sess_resp.json()
    assert data["mode"] == "real_ai"

    rejected = client.post(
        "/api/session",
        json={
            "original_question": demo["original_question"],
            "student_solution_raw": demo["student_solution_raw"],
            "mode": "offline_demo",
        },
    )
    assert rejected.status_code == 422


def test_cors_allows_vercel_production_and_preview_origins():
    for origin in (
        "https://mathmirror-ai.vercel.app",
        "https://mathmirror-a000xre0t-sachin-shekhars-projects.vercel.app",
    ):
        resp = client.get("/health", headers={"Origin": origin})
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == origin

    disallowed = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert disallowed.status_code == 200
    assert "access-control-allow-origin" not in disallowed.headers
