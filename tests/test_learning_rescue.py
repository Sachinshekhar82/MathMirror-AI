"""Automated unit and integration tests for Smart Learning Rescue."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
import httpx
import pytest

from app.config import Settings
from app.demo_service import build_demo_analysis
from app.gemini_service import GeminiService
from app.main import app, get_gemini_service, get_recommendation_service
from app.schemas import (
    CreateSessionRequest,
    StudentEvaluation,
    TutoringState,
)
from app.services.recommendation_service import RecommendationService
from app.services.youtube_service import (
    YouTubeCandidateVideo,
    YouTubeConfigError,
    YouTubeQuotaError,
    YouTubeService,
    YouTubeTimeoutError,
    parse_iso8601_duration,
)
from app.state_machine import apply_student_turn, create_tutoring_session

client = TestClient(app)


def _new_demo_session(sid: str = "rescue-test-1"):
    demo = build_demo_analysis("scenario_b")
    req = CreateSessionRequest(
        original_question=demo.original_question,
        student_solution_raw=demo.student_solution_raw,
        reasoning_steps=demo.reasoning_steps,
        first_breakdown_step=demo.first_breakdown_step,
        first_breakdown_reason=demo.first_breakdown_reason,
        alternative_interpretations=demo.alternative_interpretations,
        potential_misconceptions=demo.potential_misconceptions,
        missing_prerequisites=demo.missing_prerequisites,
        transcription_uncertainty=demo.transcription_uncertainty,
        mode="real_ai",
        demo_scenario_id="scenario_b",
    )
    return create_tutoring_session(req, session_id=sid)


def test_iso8601_duration_parser():
    assert parse_iso8601_duration("PT7M42S") == (462, "7:42")
    assert parse_iso8601_duration("PT1H02M05S") == (3725, "1:02:05")
    assert parse_iso8601_duration("invalid") == (0, "0:00")


def test_automatic_trigger_on_three_consecutive_confused_responses():
    session = _new_demo_session("rescue-conf-3")
    for idx, msg in enumerate(
        (
            "I don't understand why that step failed.",
            "Mujhe samajh nahi aaya",
            "Please explain again, I cannot solve this.",
        ),
        start=1,
    ):
        res = apply_student_turn(
            session,
            StudentEvaluation(
                understanding_status="confused",
                demonstrated_reasoning_valid=False,
                tutor_reply=f"Let's look closely (turn {idx}).",
            ),
            student_message=msg,
        )
    assert res.learning_state == TutoringState.RESOURCE_RECOMMENDATION
    assert res.rescue_recommended is True
    assert session.consecutive_confused == 3


def test_explicit_video_request_triggers_immediately_and_not_for_quick_learner():
    # Progressing quick learner does NOT trigger rescue
    ql_session = _new_demo_session("rescue-ql")
    t1 = apply_student_turn(
        ql_session,
        StudentEvaluation(
            understanding_status="correct",
            demonstrated_reasoning_valid=True,
            tutor_reply="Spot on!",
        ),
        student_message="I removed x from LHS without dividing -6 by x on RHS.",
    )
    assert t1.learning_state == TutoringState.INDEPENDENT_CORRECTION
    assert t1.rescue_recommended is False

    # Student explicitly requesting a video activates rescue immediately
    vid_session = _new_demo_session("rescue-explicit")
    t_vid = apply_student_turn(
        vid_session,
        StudentEvaluation(
            understanding_status="confused",
            demonstrated_reasoning_valid=False,
            explicit_video_request=True,
            tutor_reply="Here is a video explanation.",
        ),
        student_message="Can you show me a video?",
    )
    assert t_vid.learning_state == TutoringState.RESOURCE_RECOMMENDATION
    assert t_vid.rescue_recommended is True


@pytest.mark.anyio
async def test_youtube_service_real_rest_parsing_and_cache():
    settings = Settings(
        YOUTUBE_API_KEY="fake-yt-key",
        YOUTUBE_REGION_CODE="IN",
        YOUTUBE_CACHE_TTL=3600,
    )
    yt = YouTubeService(settings=settings)

    search_payload = {
        "items": [
            {"id": {"videoId": "dQw4w9WgXcQ"}},
            {"id": {"videoId": "abc12345XYZ"}},
        ]
    }
    videos_payload = {
        "items": [
            {
                "id": "dQw4w9WgXcQ",
                "snippet": {
                    "title": "Why We Divide Both Sides in Algebra Equations (Class 10)",
                    "channelTitle": "Math Foundations India",
                    "description": "Balancing equations explained step by step.",
                    "publishedAt": "2024-01-10T10:00:00Z",
                    "defaultAudioLanguage": "hi",
                    "thumbnails": {
                        "high": {"url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg"}
                    },
                },
                "contentDetails": {"duration": "PT6M42S", "caption": "true"},
                "status": {"embeddable": True},
            }
        ]
    }

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    class _FakeClient:
        calls = 0

        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            _FakeClient.calls += 1
            assert params["key"] == "fake-yt-key"
            if "search" in url:
                assert params["safeSearch"] == "strict"
                assert params["videoEmbeddable"] == "true"
                assert params["relevanceLanguage"] == "hi"
                return _FakeResp(200, search_payload)
            return _FakeResp(200, videos_payload)

    with patch("app.services.youtube_service.httpx.AsyncClient", _FakeClient):
        vids, from_cache = await yt.search_videos("balancing equations class 10", "hindi")
        assert from_cache is False
        assert len(vids) == 1
        assert vids[0].video_id == "dQw4w9WgXcQ"
        assert vids[0].duration_seconds == 402
        assert vids[0].duration_display == "6:42"
        assert vids[0].caption_available is True
        assert vids[0].embeddable is True
        assert vids[0].video_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

        # Second call hits TTL cache without another HTTP roundtrip
        cached_vids, from_cache_2 = await yt.search_videos("balancing equations class 10", "hindi")
        assert from_cache_2 is True
        assert cached_vids[0].metadata_source == "session_cache"
        assert _FakeClient.calls == 2


@pytest.mark.anyio
async def test_youtube_service_handles_missing_key_and_quota():
    yt_no_key = YouTubeService(settings=Settings(YOUTUBE_API_KEY=""))
    with pytest.raises(YouTubeConfigError):
        await yt_no_key.search_videos("equation balancing")

    yt = YouTubeService(settings=Settings(YOUTUBE_API_KEY="fake-yt"))

    class _QuotaResp:
        status_code = 403
        text = "quotaExceeded"

        def json(self):
            return {"error": {"message": "Quota exceeded", "errors": [{"reason": "quotaExceeded"}]}}

    class _QuotaClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            return _QuotaResp()

    with patch("app.services.youtube_service.httpx.AsyncClient", _QuotaClient):
        with pytest.raises(YouTubeQuotaError):
            await yt.search_videos("algebra rules")


@pytest.mark.anyio
async def test_recommendation_service_filters_hallucinated_video_ids():
    gemini = GeminiService(settings=Settings(GEMINI_API_KEY="fake-gem"))
    yt = YouTubeService(settings=Settings(YOUTUBE_API_KEY="fake-yt"))
    recommender = RecommendationService(gemini, yt, Settings(YOUTUBE_MAX_RESULTS=3))

    query_plan_json = json.dumps(
        {
            "target_concept": "Invalid cancellation vs balancing",
            "prerequisite_focus": "Dividing both sides equally in algebra",
            "language": "hinglish",
            "queries": [
                {
                    "query": "algebra equation balance scale kaise solve kare class 10",
                    "purpose": "Explain balancing scale rule",
                    "target_type": "prerequisite_concept",
                    "priority": 1,
                }
            ],
        }
    )

    real_candidate = YouTubeCandidateVideo(
        video_id="realVid1234",
        title="Balancing Algebraic Equations Using a Scale (Hinglish)",
        channel_name="CBSE Maths Visual",
        description="Shows why you must divide both sides of an equation.",
        thumbnail_url="https://i.ytimg.com/vi/realVid1234/hqdefault.jpg",
        video_url="https://www.youtube.com/watch?v=realVid1234",
        duration_seconds=360,
        duration_display="6:00",
        published_at="2025-01-01T00:00:00Z",
        caption_available=True,
        embeddable=True,
        default_audio_language=None,
    )

    # Gemini attempts to return one hallucinated video ID ("fakeHalluc1") plus the real one ("realVid1234")
    ranking_json = json.dumps(
        {
            "selected_videos": [
                {
                    "video_id": "fakeHalluc1",
                    "target_concept": "Hallucinated video",
                    "recommendation_reason": "Should be discarded!",
                    "recommendation_type": "visual_explanation",
                    "difficulty_estimate": "beginner",
                },
                {
                    "video_id": "realVid1234",
                    "target_concept": "Equivalent operations on both sides",
                    "recommendation_reason": "Explains why both sides of an equation must undergo the same operation.",
                    "recommendation_type": "prerequisite_concept",
                    "difficulty_estimate": "beginner",
                    "language_if_known": None,
                },
            ],
            "selection_notes": "Ranked from candidates.",
        }
    )

    session = _new_demo_session("rescue-rank-val")
    with (
        patch.object(gemini, "generate_structured_json", side_effect=[query_plan_json, ranking_json]),
        patch.object(yt, "search_videos", new=AsyncMock(return_value=([real_candidate], False))),
    ):
        resp = await recommender.recommend_for_session(
            session=session,
            preferred_language="hinglish",
            trigger_reason="3 consecutive confused turns",
        )

    assert len(resp.recommendations) == 1
    assert resp.recommendations[0].video_id == "realVid1234"
    assert resp.recommendations[0].language_if_known is None
    assert "metadata" in resp.uncertainty_disclosure.lower()


def test_api_recommendations_and_post_video_assessment_flow():
    class _RescueGemini:
        async def evaluate_student_response(
            self, session, student_message, reasoning_explanation=None, is_confused=False
        ):
            if session.learning_state == TutoringState.POST_RESOURCE_ASSESSMENT:
                return StudentEvaluation(
                    understanding_status="correct",
                    demonstrated_reasoning_valid=True,
                    extracted_math_answer="x = 5",
                    tutor_reply="Well explained!",
                )
            return StudentEvaluation(
                understanding_status="correct",
                demonstrated_reasoning_valid=True,
                extracted_math_answer=student_message,
                tutor_reply="Verified!",
            )

    gemini = GeminiService(settings=Settings(GEMINI_API_KEY="fake-gem"))
    yt = YouTubeService(settings=Settings(YOUTUBE_API_KEY="fake-yt"))
    recommender = RecommendationService(gemini, yt, Settings(YOUTUBE_MAX_RESULTS=3))

    cand = YouTubeCandidateVideo(
        video_id="vidCheck123",
        title="How to Balance Algebraic Equations Properly",
        channel_name="Class 10 Tutor",
        description="Dividing both sides of an equation.",
        thumbnail_url="https://i.ytimg.com/vi/vidCheck123/hqdefault.jpg",
        video_url="https://www.youtube.com/watch?v=vidCheck123",
        duration_seconds=310,
        duration_display="5:10",
        published_at="2025-02-01T00:00:00Z",
        caption_available=True,
        embeddable=True,
        default_audio_language="en",
    )

    plan_json = json.dumps(
        {
            "target_concept": "Equation balancing",
            "prerequisite_focus": "Dividing both sides of an equation",
            "language": "english",
            "queries": [
                {
                    "query": "why divide both sides of algebraic equation",
                    "purpose": "Teach balancing rule",
                    "target_type": "prerequisite_concept",
                    "priority": 1,
                }
            ],
        }
    )
    rank_json = json.dumps(
        {
            "selected_videos": [
                {
                    "video_id": "vidCheck123",
                    "target_concept": "Dividing both sides equally",
                    "recommendation_reason": "Directly explains the balancing rule behind your cancellation step.",
                    "recommendation_type": "prerequisite_concept",
                    "difficulty_estimate": "beginner",
                    "language_if_known": "English",
                }
            ]
        }
    )

    app.dependency_overrides[get_gemini_service] = lambda: _RescueGemini()
    app.dependency_overrides[get_recommendation_service] = lambda: recommender
    try:
        demo = client.get("/api/demo/scenario_b").json()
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

        with (
            patch.object(gemini, "generate_structured_json", side_effect=[plan_json, rank_json]),
            patch.object(yt, "search_videos", new=AsyncMock(return_value=([cand], False))),
        ):
            rec_resp = client.post(
                f"/api/session/{sid}/recommendations",
                json={"preferred_language": "english", "explicit_video_request": True},
            )
            assert rec_resp.status_code == 200
            rec = rec_resp.json()
            assert rec["learning_state"] == "RESOURCE_ASSISTED_LEARNING"
            assert rec["recommendations"][0]["video_id"] == "vidCheck123"

            # GET recommendations returns cached session recommendations without re-calling YouTube
            get_rec = client.get(f"/api/session/{sid}/recommendations?preferred_language=english")
            assert get_rec.status_code == 200
            assert len(get_rec.json()["recommendations"]) == 1

        # Student reports watching video -> enters POST_RESOURCE_ASSESSMENT (never auto-mastered!)
        fb = client.post(
            f"/api/session/{sid}/resource-feedback",
            json={"action": "watched_video", "video_id": "vidCheck123", "preferred_language": "english"},
        )
        assert fb.status_code == 200
        fb_data = fb.json()
        assert fb_data["learning_state"] == "POST_RESOURCE_ASSESSMENT"
        assert fb_data["requires_reasoning_input"] is True
        assert "3x = 15" in fb_data["tutor_message"]

        # Student answers post-video check with valid reasoning -> RESUME_ORIGINAL_PROBLEM -> INDEPENDENT_CORRECTION
        pv = client.post(
            f"/api/session/{sid}/respond",
            json={
                "student_message": "x = 5",
                "reasoning_explanation": "Because we divide both sides of 3x = 15 by 3 to keep the equation balanced.",
            },
        )
        assert pv.status_code == 200
        pv_data = pv.json()
        assert pv_data["learning_state"] == "INDEPENDENT_CORRECTION"
        assert any(t["state"] == "RESUME_ORIGINAL_PROBLEM" for t in pv_data["strategy_timeline"])

        # Summary & health checks never expose secrets
        health_resp = client.get("/health").json()
        assert "youtube_recommendations_enabled" in health_resp
        assert "youtube_api_key" not in health_resp

        summary = client.get(f"/api/session/{sid}/summary").json()
        assert len(summary["recommended_videos_history"]) == 1
        assert summary["watched_video_ids"] == ["vidCheck123"]
        assert summary["post_resource_assessments"][0]["passed"] is True
        assert len(summary["journey_milestones"]) >= 3
    finally:
        app.dependency_overrides.clear()


@pytest.mark.anyio
async def test_youtube_timeout_and_fallback_search_links():
    gemini = GeminiService(settings=Settings(GEMINI_API_KEY=""))
    yt_no_key = YouTubeService(settings=Settings(YOUTUBE_API_KEY=""))
    rec_no_key = RecommendationService(gemini, yt_no_key, Settings(YOUTUBE_MAX_RESULTS=3))

    session = _new_demo_session("rescue-fallback-links")
    resp_missing = await rec_no_key.recommend_for_session(
        session=session,
        preferred_language="hindi",
        trigger_reason="3 consecutive confused turns",
    )
    assert resp_missing.results_source == "unavailable"
    assert resp_missing.recommendations == []
    assert "YOUTUBE_API_KEY" in (resp_missing.error_message or "")
    assert len(resp_missing.fallback_search_links) >= 1
    assert resp_missing.fallback_search_links[0].search_url.startswith(
        "https://www.youtube.com/results?search_query="
    )

    # Timeout raises YouTubeTimeoutError and still produces fallback search links
    yt_timeout = YouTubeService(settings=Settings(YOUTUBE_API_KEY="fake-yt", YOUTUBE_REQUEST_TIMEOUT=1.0))

    class _TimeoutClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, *args, **kwargs):
            raise httpx.TimeoutException("timed out")

    with patch("app.services.youtube_service.httpx.AsyncClient", _TimeoutClient):
        with pytest.raises(YouTubeTimeoutError):
            await yt_timeout.search_videos("algebra rules", "english")

        rec_timeout = RecommendationService(gemini, yt_timeout, Settings())
        resp_to = await rec_timeout.recommend_for_session(session=session, preferred_language="hinglish")
        assert resp_to.results_source == "unavailable"
        assert "timed out" in (resp_to.error_message or "").lower()
        assert len(resp_to.fallback_search_links) >= 1


def test_resource_feedback_show_other_resources_and_loop_prevention():
    demo = client.get("/api/demo/scenario_b").json()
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

    # First resource refresh keeps rescue active
    r1 = client.post(
        f"/api/session/{sid}/resource-feedback",
        json={"action": "show_other_resources", "preferred_language": "hinglish"},
    ).json()
    assert r1["learning_state"] == "RESOURCE_RECOMMENDATION"
    assert r1["preferred_language"] == "hinglish"

    # Second refresh hits cycle limit 2 -> still offers one more if < 2, next one stops loop -> NEEDS_ADDITIONAL_SUPPORT
    r2 = client.post(
        f"/api/session/{sid}/resource-feedback",
        json={"action": "show_other_resources", "preferred_language": "hinglish"},
    ).json()
    assert r2["learning_state"] == "RESOURCE_RECOMMENDATION"

    r3 = client.post(
        f"/api/session/{sid}/resource-feedback",
        json={"action": "show_other_resources", "preferred_language": "hinglish"},
    ).json()
    assert r3["learning_state"] == "NEEDS_ADDITIONAL_SUPPORT"
