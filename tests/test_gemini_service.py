"""Unit tests for GeminiService error handling, schema validation, timeouts, and injection guards."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.config import Settings
from app.gemini_service import (
    GeminiInvalidOutputError,
    GeminiService,
    GeminiTimeoutError,
)
from app.schemas import AnalysisResult


def _settings() -> Settings:
    return Settings(
        GEMINI_API_KEY="test-fake-key",
        GEMINI_MODEL="gemini-2.5-flash",
        GEMINI_TIMEOUT_SECONDS=1.0,
        GEMINI_MAX_RETRIES=0,
    )


def test_correct_reasoning_step_extraction_schema():
    payload = {
        "original_question": "x^2 - 5x + 6 = 0",
        "student_solution_raw": "x^2 - 5x = -6\nx(x - 5) = -6\nx - 5 = -6\nx = -1",
        "reasoning_steps": [
            {
                "step_number": 1,
                "expression": "x^2 - 5x = -6",
                "explanation": "Moved 6 to RHS",
                "status": "correct",
                "verification_note": "",
                "confidence": 0.95,
            },
            {
                "step_number": 2,
                "expression": "x(x - 5) = -6",
                "explanation": "Factored x",
                "status": "correct",
                "verification_note": "",
                "confidence": 0.94,
            },
            {
                "step_number": 3,
                "expression": "x - 5 = -6",
                "explanation": "Dropped x",
                "status": "incorrect",
                "verification_note": "",
                "confidence": 0.92,
            },
        ],
        "first_breakdown_step": 3,
        "first_breakdown_reason": "Removed x without dividing -6 by x.",
        "alternative_interpretations": [],
        "potential_misconceptions": [
            {
                "id": "h1",
                "category": "invalid_cancellation",
                "description": "Invalid cancellation of x",
                "confidence": 0.8,
                "evidence_status": "confirmed",  # Service should reset to hypothesized!
            }
        ],
        "missing_prerequisites": ["Equation balancing"],
        "transcription_uncertainty": {
            "has_uncertainty": False,
            "uncertain_segments": [],
            "notes": "",
        },
        "prompt_injection_detected": False,
    }

    svc = GeminiService(settings=_settings())
    with patch.object(
        svc, "_generate_json", return_value=json.dumps(payload)
    ):
        result = asyncio.run(svc.analyze_solution_image(b"\x89PNG\r\n\x1a\n123", "image/png"))

    assert isinstance(result, AnalysisResult)
    assert result.first_breakdown_step == 3
    # Must enforce diagnose-before-teaching: hypotheses start as hypothesized
    assert result.potential_misconceptions[0].evidence_status.value == "hypothesized"


def test_invalid_llm_json_raises_controlled_error():
    svc = GeminiService(settings=_settings())
    with patch.object(svc, "_generate_json", return_value="{not valid json"):
        with pytest.raises(GeminiInvalidOutputError):
            asyncio.run(svc.analyze_solution_image(b"\x89PNG\r\n\x1a\n123", "image/png"))


def test_api_timeout_raises_gemini_timeout_error():
    svc = GeminiService(settings=_settings())

    def _slow_call(*args, **kwargs):
        import time
        time.sleep(2.5)
        return SimpleNamespace(text="{}")

    with patch.object(svc, "_build_client") as mock_client_fn:
        mock_client_fn.return_value.models.generate_content.side_effect = _slow_call
        with pytest.raises(GeminiTimeoutError):
            asyncio.run(svc.analyze_solution_image(b"\x89PNG\r\n\x1a\n123", "image/png"))
