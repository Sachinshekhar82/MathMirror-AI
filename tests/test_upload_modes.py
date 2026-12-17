"""Tests for multi-mode upload workflow (separate, combined, typed_question)."""

import io
import json
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image, ImageFilter

from app.config import Settings
from app.gemini_service import (
    GeminiQuotaError,
    GeminiService,
    GeminiTimeoutError,
)
from app.main import app, get_gemini_service

client = TestClient(app)


def _png_bytes(blur: bool = False) -> bytes:
    img = Image.new("RGB", (200, 120), (250, 250, 248))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(radius=4))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _valid_analysis_json(
    *,
    original_question: str = "x^2 - 5x + 6 = 0",
    step3_expr: str = "x - 5 = -6",
    step3_status: str = "incorrect",
    has_uncertainty: bool = False,
    uncertain_segments: list[str] | None = None,
    uncertainty_notes: str = "",
    question_solution_match: str = "matched",
    mismatch_reason: str | None = None,
    clarification_needed: bool = False,
    clarification_prompt: str | None = None,
) -> str:
    return json.dumps(
        {
            "original_question": original_question,
            "student_solution_raw": f"x^2 - 5x = -6\nx(x - 5) = -6\n{step3_expr}",
            "reasoning_steps": [
                {"step_number": 1, "expression": "x^2 - 5x = -6", "status": "correct", "confidence": 0.96},
                {"step_number": 2, "expression": "x(x - 5) = -6", "status": "correct", "confidence": 0.95},
                {"step_number": 3, "expression": step3_expr, "status": step3_status, "confidence": 0.9},
            ],
            "first_breakdown_step": 3 if step3_status == "incorrect" else None,
            "first_breakdown_reason": "Removed x without dividing -6 by x." if step3_status == "incorrect" else None,
            "alternative_interpretations": [],
            "potential_misconceptions": [
                {
                    "id": "h1",
                    "category": "invalid_cancellation",
                    "description": "Removed x without dividing RHS.",
                    "confidence": 0.85,
                    "evidence_status": "hypothesized",
                }
            ],
            "missing_prerequisites": ["Equation balancing"],
            "transcription_uncertainty": {
                "has_uncertainty": has_uncertainty,
                "uncertain_segments": uncertain_segments or [],
                "notes": uncertainty_notes,
            },
            "question_solution_match": question_solution_match,
            "mismatch_reason": mismatch_reason,
            "clarification_needed": clarification_needed,
            "clarification_prompt": clarification_prompt,
        }
    )


def test_separate_question_and_solution_images_sent_together():
    captured_contents = []
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))

    async def _fake_generate(contents, system_instruction, response_schema):
        captured_contents.append(contents)
        return _valid_analysis_json()

    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        with patch.object(svc, "_generate_json", side_effect=_fake_generate):
            resp = client.post(
                "/api/analyze",
                data={"upload_mode": "separate"},
                files={
                    "question_image": ("q.png", _png_bytes(), "image/png"),
                    "solution_image": ("s.png", _png_bytes(), "image/png"),
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["upload_mode"] == "separate"
        assert body["first_breakdown_step"] == 3
        assert body["sympy_report"]["overall_status"] == "verified_invalid"

        # Verify BOTH labelled images were passed in the same multimodal request
        sent = captured_contents[0]
        joined_text = " ".join(x for x in sent if isinstance(x, str))
        assert "IMAGE 1 — ORIGINAL MATHS QUESTION" in joined_text
        assert "IMAGE 2 — STUDENT'S HANDWRITTEN ATTEMPTED SOLUTION" in joined_text
        parts = [x for x in sent if not isinstance(x, str)]
        assert len(parts) == 2
    finally:
        app.dependency_overrides.clear()


def test_combined_question_and_solution_image():
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        with patch.object(svc, "_generate_json", return_value=_valid_analysis_json()):
            resp = client.post(
                "/api/analyze",
                data={"upload_mode": "combined"},
                files={"combined_image": ("both.png", _png_bytes(), "image/png")},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["upload_mode"] == "combined"
        assert body["original_question"] == "x^2 - 5x + 6 = 0"
        assert body["sympy_report"]["overall_status"] == "verified_invalid"

        # Mobile/drag-drop generic MIME (application/octet-stream) still works if magic bytes are PNG/JPG/WEBP
        with patch.object(svc, "_generate_json", return_value=_valid_analysis_json()):
            resp_octet = client.post(
                "/api/analyze",
                data={"upload_mode": "combined"},
                files={"combined_image": ("both.png", _png_bytes(), "application/octet-stream")},
            )
        assert resp_octet.status_code == 200
        assert resp_octet.json()["upload_mode"] == "combined"
    finally:
        app.dependency_overrides.clear()


def test_typed_question_with_handwritten_solution_image():
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        with patch.object(
            svc,
            "_generate_json",
            return_value=_valid_analysis_json(original_question="x^2 - 5x + 6 = 0"),
        ):
            resp = client.post(
                "/api/analyze",
                data={
                    "upload_mode": "typed_question",
                    "question_text": "x^2 - 5x + 6 = 0",
                },
                files={"solution_image": ("sol.png", _png_bytes(), "image/png")},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["upload_mode"] == "typed_question"
        assert body["original_question"] == "x^2 - 5x + 6 = 0"
        assert body["first_breakdown_step"] == 3
    finally:
        app.dependency_overrides.clear()


def test_missing_question_or_solution_rejected():
    # Mode A missing question_image
    r1 = client.post(
        "/api/analyze",
        data={"upload_mode": "separate"},
        files={"solution_image": ("s.png", _png_bytes(), "image/png")},
    )
    assert r1.status_code == 400
    assert "question" in r1.json()["detail"].lower()

    # Mode A missing solution_image
    r2 = client.post(
        "/api/analyze",
        data={"upload_mode": "separate"},
        files={"question_image": ("q.png", _png_bytes(), "image/png")},
    )
    assert r2.status_code == 400
    assert "solution" in r2.json()["detail"].lower()

    # Mode C missing typed question_text
    r3 = client.post(
        "/api/analyze",
        data={"upload_mode": "typed_question", "question_text": "   "},
        files={"solution_image": ("s.png", _png_bytes(), "image/png")},
    )
    assert r3.status_code == 400

    # Mode C missing solution_image
    r4 = client.post(
        "/api/analyze",
        data={"upload_mode": "typed_question", "question_text": "x^2 - 5x + 6 = 0"},
    )
    assert r4.status_code == 400

    # Mode B missing combined_image
    r5 = client.post("/api/analyze", data={"upload_mode": "combined"})
    assert r5.status_code == 400


def test_blurry_question_and_blurry_solution_images():
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        # Blurry question image
        blurry_q = _valid_analysis_json(
            original_question="x^2 - [illegible] + 6 = 0",
            has_uncertainty=True,
            uncertain_segments=["Middle term of question image"],
            uncertainty_notes="Question photo is blurry.",
            clarification_needed=True,
            clarification_prompt="Could you type or re-upload a clearer photo of the question?",
        )
        with patch.object(svc, "_generate_json", return_value=blurry_q):
            rq = client.post(
                "/api/analyze",
                data={"upload_mode": "separate"},
                files={
                    "question_image": ("blur_q.png", _png_bytes(blur=True), "image/png"),
                    "solution_image": ("s.png", _png_bytes(), "image/png"),
                },
            )
        assert rq.status_code == 200
        bq = rq.json()
        assert bq["transcription_uncertainty"]["has_uncertainty"] is True
        assert bq["clarification_needed"] is True
        assert bq["sympy_report"]["overall_status"] == "unavailable"

        # Blurry solution image
        blurry_s = _valid_analysis_json(
            step3_expr="x - [illegible] = -6",
            step3_status="uncertain",
            has_uncertainty=True,
            uncertain_segments=["Step 3 constant"],
            uncertainty_notes="Handwritten digit is illegible.",
            clarification_needed=True,
        )
        with patch.object(svc, "_generate_json", return_value=blurry_s):
            rs = client.post(
                "/api/analyze",
                data={"upload_mode": "separate"},
                files={
                    "question_image": ("q.png", _png_bytes(), "image/png"),
                    "solution_image": ("blur_s.png", _png_bytes(blur=True), "image/png"),
                },
            )
        assert rs.status_code == 200
        bs = rs.json()
        assert bs["reasoning_steps"][2]["status"] == "uncertain"
        assert bs["sympy_report"]["overall_status"] == "unavailable"
    finally:
        app.dependency_overrides.clear()


def test_unrelated_question_and_solution_requests_confirmation():
    svc = GeminiService(settings=Settings(GEMINI_API_KEY="fake-key"))
    app.dependency_overrides[get_gemini_service] = lambda: svc
    try:
        unrelated_json = _valid_analysis_json(
            question_solution_match="unrelated",
            mismatch_reason="Question asks to solve x^2 - 5x + 6 = 0, while handwritten steps solve 3y + 4 = 19.",
            clarification_needed=False,
        )
        with patch.object(svc, "_generate_json", return_value=unrelated_json):
            resp = client.post(
                "/api/analyze",
                data={"upload_mode": "separate"},
                files={
                    "question_image": ("q.png", _png_bytes(), "image/png"),
                    "solution_image": ("other_s.png", _png_bytes(), "image/png"),
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["question_solution_match"] == "unrelated"
        assert body["clarification_needed"] is True
        assert body["sympy_report"]["overall_status"] == "unavailable"
        assert body["sympy_report"]["problem_type"] == "unrelated_mismatch"
    finally:
        app.dependency_overrides.clear()


def test_separate_mode_invalid_file_type_and_oversized_image():
    # Invalid type on question_image
    r_type = client.post(
        "/api/analyze",
        data={"upload_mode": "separate"},
        files={
            "question_image": ("q.txt", b"hello", "text/plain"),
            "solution_image": ("s.png", _png_bytes(), "image/png"),
        },
    )
    assert r_type.status_code == 400

    # Oversized solution_image (>10 MB)
    huge = b"\x89PNG\r\n\x1a\n" + b"\x00" * (10 * 1024 * 1024 + 10)
    r_big = client.post(
        "/api/analyze",
        data={"upload_mode": "separate"},
        files={
            "question_image": ("q.png", _png_bytes(), "image/png"),
            "solution_image": ("huge.png", huge, "image/png"),
        },
    )
    assert r_big.status_code == 413


def test_transcription_correction_recomputes_sympy_and_gemini_failure():
    # Student edits a misread step and re-verifies with /api/verify
    reverified = client.post(
        "/api/verify",
        json={
            "original_question": "x^2 - 5x + 6 = 0",
            "reasoning_steps": [
                {"step_number": 1, "expression": "(x - 2)(x - 3) = 0", "status": "uncertain"},
                {"step_number": 2, "expression": "x = 2 or x = 3", "status": "uncertain"},
            ],
        },
    )
    assert reverified.status_code == 200
    assert reverified.json()["sympy_report"]["overall_status"] == "verified_valid"

    # Gemini API failure in separate mode
    class _ErrGemini:
        def __init__(self, exc):
            self.exc = exc

        async def analyze_submission(self, **kwargs):
            raise self.exc

    for exc, code in ((GeminiTimeoutError("timeout"), 504), (GeminiQuotaError("quota"), 429)):
        app.dependency_overrides[get_gemini_service] = lambda e=exc: _ErrGemini(e)
        try:
            r = client.post(
                "/api/analyze",
                data={"upload_mode": "separate"},
                files={
                    "question_image": ("q.png", _png_bytes(), "image/png"),
                    "solution_image": ("s.png", _png_bytes(), "image/png"),
                },
            )
            assert r.status_code == code
        finally:
            app.dependency_overrides.clear()
