"""Senior QA end-to-end verification suite covering functional, failure, security, and mode checks."""

import io
import json
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageFilter

from app.config import Settings
from app.gemini_service import (
    GeminiConfigError,
    GeminiQuotaError,
    GeminiService,
    GeminiTimeoutError,
)
from app.main import app, get_gemini_service
from app.schemas import StudentEvaluation, TutoringState

client = TestClient(app)


def _make_blurry_png_bytes() -> bytes:
    img = Image.new("RGB", (320, 180), (245, 245, 240))
    blurred = img.filter(ImageFilter.GaussianBlur(radius=4))
    buf = io.BytesIO()
    blurred.save(buf, format="PNG")
    return buf.getvalue()


def test_qa_01_scenario_a_quick_learner_real_ai_e2e():
    class _ScenarioAGemini:
        async def evaluate_student_response(self, session, student_message, reasoning_explanation=None, is_confused=False):
            if session.learning_state == TutoringState.DIAGNOSING:
                return StudentEvaluation(
                    understanding_status="correct",
                    demonstrated_reasoning_valid=True,
                    tutor_reply="Exactly! Now write the corrected solution for the original quadratic.",
                )
            extracted = "x = 2 or x = 3" if "(x - 2)(x - 3)" in student_message else student_message
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=bool(reasoning_explanation),
                extracted_math_answer=extracted,
                tutor_reply="Verified!",
            )

    app.dependency_overrides[get_gemini_service] = lambda: _ScenarioAGemini()
    try:
        demo = client.get("/api/demo/scenario_a").json()
        assert demo["analysis_source"] == "demo_prefill"
        assert demo["first_breakdown_step"] == 3

        s = client.post(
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
                "demo_scenario_id": "scenario_a",
            },
        ).json()
        sid = s["session_id"]
        assert s["mode"] == "real_ai"
        assert s["learning_state"] == "DIAGNOSING"

        # Turn 1: Quick recognition
        r1 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I removed x from the left side without dividing -6 by x on both sides."},
        ).json()
        assert r1["learning_state"] == "INDEPENDENT_CORRECTION"

        # Turn 2: Mixed prose + math correction -> SymPy must extract & verify
        r2 = client.post(
            f"/api/session/{sid}/respond",
            json={
                "student_message": "(x - 2)(x - 3) = 0, so x = 2 or x = 3",
                "reasoning_explanation": "Factored x^2 - 5x + 6 = 0 and used zero-product property.",
            },
        ).json()
        assert r2["learning_state"] == "TRANSFER_CHECK"
        assert r2["verification_status"] == "verified_valid"
        assert r2["transfer_question"]["verified_by_sympy"] is True

        # Turn 3: Solve transfer question with valid reasoning
        r3 = client.post(
            f"/api/session/{sid}/respond",
            json={
                "student_message": r2["transfer_question"]["expected_answer"],
                "reasoning_explanation": "Factored into (x - 3)(x - 4) = 0 because -3 * -4 = 12 and -3 + -4 = -7.",
            },
        ).json()
        assert r3["learning_state"] == "UNDERSTANDING_DEMONSTRATED"

        summary = client.get(f"/api/session/{sid}/summary").json()
        assert summary["understanding_demonstrated"] is True
        assert summary["transfer_passed"] is True
    finally:
        app.dependency_overrides.clear()


def test_qa_02_scenario_b_persistent_confusion_real_ai_e2e():
    class _ScenarioBGemini:
        async def evaluate_student_response(self, session, student_message, reasoning_explanation=None, is_confused=False):
            if is_confused:
                return StudentEvaluation(
                    understanding_status="confused",
                    demonstrated_reasoning_valid=False,
                    tutor_reply="Let's try a different concrete way to see this.",
                )
            return StudentEvaluation(
                understanding_status="incorrect",
                demonstrated_reasoning_valid=False,
                extracted_math_answer=student_message,
                tutor_reply="Notice both sides must stay equal.",
            )

    app.dependency_overrides[get_gemini_service] = lambda: _ScenarioBGemini()
    try:
        demo = client.get("/api/demo/scenario_b").json()
        s = client.post(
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
        ).json()
        sid = s["session_id"]
        assert s["mode"] == "real_ai"

        # Turn 1: Misconception response
        r1 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I cancelled x because x is outside the bracket."},
        ).json()
        assert r1["learning_state"] == "GUIDED_LEARNING"
        assert r1["selected_strategy"] != s["selected_strategy"]
        assert r1["visualization"]["kind"] == "balance_scale"

        # Turn 2: Wrong guided answer -> Prerequisite repair
        r2 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "x = 20 because we multiply 10 by 2."},
        ).json()
        assert r2["learning_state"] == "PREREQUISITE_REPAIR"
        assert r2["selected_strategy"] == "prerequisite_micro_exercises"

        # Turn 3: Confused in prerequisite repair (1st failure) -> switches strategy without leaking x = 5
        r3 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I am confused.", "is_confused": True},
        ).json()
        assert r3["learning_state"] == "PREREQUISITE_REPAIR"
        assert r3["selected_strategy"] != "prerequisite_micro_exercises"

        # Turn 4: Fails again -> triggers Smart Learning Rescue instead of giving up prematurely
        r4 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "Still stuck, maybe x = 8?", "is_confused": True},
        ).json()
        assert r4["learning_state"] == "RESOURCE_RECOMMENDATION"
        assert r4["rescue_recommended"] is True

        # Student skips videos and fails one more check -> NEEDS_ADDITIONAL_SUPPORT without fake mastery
        client.post(
            f"/api/session/{sid}/resource-feedback",
            json={"action": "skip_recommendations", "preferred_language": "english"},
        )
        r5 = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I still don't get it.", "is_confused": True},
        ).json()
        assert r5["learning_state"] == "NEEDS_ADDITIONAL_SUPPORT"
        assert r5["selected_strategy"] == "worked_examples"

        summary = client.get(f"/api/session/{sid}/summary").json()
        assert summary["understanding_demonstrated"] is False
        assert summary["strategy_switches_count"] >= 3
    finally:
        app.dependency_overrides.clear()


def test_qa_03_whitespace_and_invalid_student_inputs():
    class _DummyGemini:
        async def evaluate_student_response(self, session, student_message, reasoning_explanation=None, is_confused=False):
            if session.learning_state == TutoringState.DIAGNOSING:
                return StudentEvaluation(
                    understanding_status="correct",
                    demonstrated_reasoning_valid=True,
                    tutor_reply="Now correct the original problem.",
                )
            return StudentEvaluation(
                understanding_status="incorrect",
                demonstrated_reasoning_valid=False,
                extracted_math_answer=student_message,
                tutor_reply="Please enter a valid mathematical step.",
            )

    app.dependency_overrides[get_gemini_service] = lambda: _DummyGemini()
    try:
        demo = client.get("/api/demo/scenario_a").json()
        s = client.post(
            "/api/session",
            json={
                "original_question": demo["original_question"],
                "student_solution_raw": demo["student_solution_raw"],
                "reasoning_steps": demo["reasoning_steps"],
                "first_breakdown_step": demo["first_breakdown_step"],
                "mode": "real_ai",
            },
        ).json()
        sid = s["session_id"]

        # Whitespace-only message rejected with 422
        r_ws = client.post(f"/api/session/{sid}/respond", json={"student_message": "    "})
        assert r_ws.status_code == 422

        # Advance to INDEPENDENT_CORRECTION and send garbage + code injection
        client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "I did not divide both sides by x."},
        )
        r_bad = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "banana"},
        ).json()
        assert r_bad["learning_state"] != "TRANSFER_CHECK"

        # Malicious SymPy string
        r_inj = client.post(
            f"/api/session/{sid}/respond",
            json={"student_message": "__import__('os').system('echo pwned')"},
        ).json()
        assert r_inj["learning_state"] != "TRANSFER_CHECK"
    finally:
        app.dependency_overrides.clear()


def test_qa_04_unsupported_equation_marked_unavailable():
    verify_resp = client.post(
        "/api/verify",
        json={
            "original_question": "Prove sin(x)^2 + cos(x)^2 = 1",
            "reasoning_steps": [
                {"step_number": 1, "expression": "sin(x)^2 = 1 - cos(x)^2", "status": "uncertain"}
            ],
        },
    )
    assert verify_resp.status_code == 200
    body = verify_resp.json()
    assert body["sympy_report"]["overall_status"] == "unavailable"

    # Session still creates cleanly without falsely claiming symbolic verification
    sess = client.post(
        "/api/session",
        json={
            "original_question": "Prove sin(x)^2 + cos(x)^2 = 1",
            "student_solution_raw": "sin(x)^2 = 1 - cos(x)^2",
            "reasoning_steps": body["reasoning_steps"],
            "first_breakdown_step": 1,
            "mode": "real_ai",
        },
    ).json()
    assert sess["verification_status"] == "unavailable"
    assert "unavailable" in sess["tutor_message"].lower()


def test_qa_05_blurry_image_and_incorrect_transcription_manual_correction():
    blurry_bytes = _make_blurry_png_bytes()
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    blurry_json = json.dumps(
        {
            "original_question": "x^2 - 5x + 6 = 0",
            "student_solution_raw": "x^2 - 5x = -6\n[illegible]",
            "reasoning_steps": [
                {"step_number": 1, "expression": "x^2 - 5x = -6", "status": "correct", "confidence": 0.85},
                {"step_number": 2, "expression": "x(x - [illegible]) = -6", "status": "uncertain", "confidence": 0.3},
            ],
            "first_breakdown_step": None,
            "transcription_uncertainty": {
                "has_uncertainty": True,
                "uncertain_segments": ["Step 2 constant inside parenthesis"],
                "notes": "Handwriting is blurry near the minus sign.",
            },
            "potential_misconceptions": [],
            "missing_prerequisites": [],
            "alternative_interpretations": ["Could be (x - 5) or (x - 6)"],
            "prompt_injection_detected": False,
        }
    )

    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        with patch.object(svc, "_generate_json", return_value=blurry_json):
            r = client.post(
                "/api/analyze",
                files={"file": ("blurry.png", blurry_bytes, "image/png")},
            )
        assert r.status_code == 200
        analyzed = r.json()
        assert analyzed["transcription_uncertainty"]["has_uncertainty"] is True
        assert analyzed["reasoning_steps"][1]["status"] == "uncertain"
        assert analyzed["sympy_report"]["overall_status"] == "unavailable"

        # Student manually corrects the transcription and re-verifies with SymPy
        corrected_steps = [
            {"step_number": 1, "expression": "x^2 - 5x = -6", "status": "uncertain", "confidence": 1.0},
            {"step_number": 2, "expression": "x(x - 5) = -6", "status": "uncertain", "confidence": 1.0},
            {"step_number": 3, "expression": "x - 5 = -6", "status": "uncertain", "confidence": 1.0},
        ]
        reverified = client.post(
            "/api/verify",
            json={
                "original_question": analyzed["original_question"],
                "reasoning_steps": corrected_steps,
            },
        ).json()
        assert reverified["sympy_report"]["overall_status"] == "verified_invalid"
        assert reverified["first_breakdown_step"] == 3
    finally:
        app.dependency_overrides.clear()


def test_qa_06_api_failure_modes_on_analyze_and_respond():
    class _FailingGemini:
        def __init__(self, exc):
            self.exc = exc

        async def analyze_solution_image(self, *args, **kwargs):
            raise self.exc

        async def evaluate_student_response(self, *args, **kwargs):
            raise self.exc

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24

    for exc, expected_code in (
        (GeminiTimeoutError("Timed out"), 504),
        (GeminiQuotaError("Quota exceeded"), 429),
        (GeminiConfigError("Key rejected"), 503),
    ):
        app.dependency_overrides[get_gemini_service] = lambda e=exc: _FailingGemini(e)
        try:
            r_an = client.post("/api/analyze", files={"file": ("a.png", png_bytes, "image/png")})
            assert r_an.status_code == expected_code

            sess = client.post(
                "/api/session",
                json={
                    "original_question": "x^2 - 5x + 6 = 0",
                    "student_solution_raw": "x - 5 = -6",
                    "reasoning_steps": [{"step_number": 1, "expression": "x - 5 = -6", "status": "incorrect"}],
                    "first_breakdown_step": 1,
                    "mode": "real_ai",
                },
            ).json()
            r_resp = client.post(
                f"/api/session/{sess['session_id']}/respond",
                json={"student_message": "Because I divided."},
            )
            assert r_resp.status_code == expected_code
        finally:
            app.dependency_overrides.clear()

    # Invalid JSON during /respond
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        sess = client.post(
            "/api/session",
            json={
                "original_question": "x^2 - 5x + 6 = 0",
                "student_solution_raw": "x - 5 = -6",
                "reasoning_steps": [{"step_number": 1, "expression": "x - 5 = -6", "status": "incorrect"}],
                "first_breakdown_step": 1,
                "mode": "real_ai",
            },
        ).json()
        with patch.object(svc, "_generate_json", return_value="NOT JSON AT ALL"):
            r_bad_json = client.post(
                f"/api/session/{sess['session_id']}/respond",
                json={"student_message": "I divided both sides."},
            )
            assert r_bad_json.status_code == 502
    finally:
        app.dependency_overrides.clear()


def test_qa_07_real_ai_mode_enforced():
    demo = client.get("/api/demo/scenario_a").json()
    real_sess = client.post(
        "/api/session",
        json={
            "original_question": demo["original_question"],
            "student_solution_raw": demo["student_solution_raw"],
            "reasoning_steps": demo["reasoning_steps"],
            "first_breakdown_step": demo["first_breakdown_step"],
            "mode": "real_ai",
        },
    ).json()
    rejected = client.post(
        "/api/session",
        json={
            "original_question": demo["original_question"],
            "student_solution_raw": demo["student_solution_raw"],
            "reasoning_steps": demo["reasoning_steps"],
            "first_breakdown_step": demo["first_breakdown_step"],
            "mode": "offline_demo",
            "demo_scenario_id": "scenario_a",
        },
    )

    assert real_sess["mode"] == "real_ai"
    assert rejected.status_code == 422
