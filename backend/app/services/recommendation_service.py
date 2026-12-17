"""Personalized educational search-query generator and video ranking engine."""

from __future__ import annotations

import json
import re
from typing import Optional
from urllib.parse import quote_plus

from pydantic import ValidationError

from ..config import Settings, get_settings
from ..gemini_service import GeminiService, GeminiServiceError
from ..schemas import (
    FallbackSearchLink,
    GeminiVideoRankingOutput,
    GeneratedSearchPlan,
    LearningLanguage,
    MisconceptionCategory,
    RecommendationResponse,
    RecommendedVideo,
    SearchQuerySpec,
)
from ..session_store import TutoringSession
from .youtube_service import (
    YouTubeCandidateVideo,
    YouTubeService,
    YouTubeServiceError,
)

_QUERY_GEN_SYSTEM_INSTRUCTION = """You are an educational search strategist for Class 10 mathematics students in India.
Given a minimal, anonymized diagnostic summary of a student's mistake, generate 3 to 4 focused YouTube search queries
that help repair the student's underlying conceptual difficulty.

RULES:
1. Prioritize the missing prerequisite and conceptual rule BEFORE searching for the exact problem, UNLESS `solve_original_requested` is true.
2. NEVER generate lazy generic queries like "Class 10 quadratic equations". Make queries specific to the exact breakdown (e.g., "why divide both sides of algebraic equation", "invalid cancellation in algebra equations", "zero product property when RHS is not zero", "splitting middle term class 10").
3. Adapt natural phrasing to `preferred_language`:
   - `english`: clear English CBSE/NCERT Class 10 terms.
   - `hindi`: natural Hindi / CBSE Class 10 search phrasing in Hindi or Roman Hindi/English terms used on Indian YouTube channels.
   - `hinglish`: natural Hinglish Class 10 search terms (e.g. "equation balance kaise kare class 10", "quadratic splitting middle term hindi").
4. Return JSON strictly matching GeneratedSearchPlan. Do not include any student personal info.
"""

_RANKING_SYSTEM_INSTRUCTION = """You are an educational curator ranking real YouTube candidate videos for a Class 10 student.

RULES:
1. You MUST select ONLY `video_id` values present in `candidates`. NEVER invent, alter, or guess any video ID.
2. Return at most 3 videos (fewer if candidates are irrelevant — never force 3 when good matches aren't present).
3. Aim for educational diversity when available:
   - `prerequisite_concept`: Concept Builder explaining the missing rule
   - `visual_explanation`: Visual Learner intuition (e.g. balance scale, concrete visual)
   - `similar_problem`: Practice Guide showing a worked example of a similar problem
   - `original_problem_solution`: ONLY if `solve_original_requested` is true AND title/description clearly match the original question.
4. Prefer Class 10 appropriate, beginner-friendly explanations over clickbait or college-level lectures. Prefer captioned videos if helpful.
5. `recommendation_reason` must clearly connect the video's title/description to the student's specific breakdown step and concept without claiming you watched the full video.
6. Set `language_if_known` ONLY if clearly supported by candidate `default_audio_language` or explicit title/description cues; otherwise set `null`.
7. Return JSON strictly matching GeminiVideoRankingOutput.
"""


def _strip_fences(raw: str) -> str:
    txt = raw.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _infer_active_misconception(session: TutoringSession) -> tuple[Optional[MisconceptionCategory], str]:
    if session.reasoning_map.possible_causes:
        top = session.reasoning_map.possible_causes[0]
        return top.category, top.description
    return None, session.reasoning_map.confirmed_misconception or session.reasoning_map.observed_error


def _infer_missing_prerequisite(session: TutoringSession, cat: Optional[MisconceptionCategory]) -> str:
    if session.missing_prerequisites:
        return session.missing_prerequisites[0]
    mapping = {
        MisconceptionCategory.INVALID_CANCELLATION: "Applying equivalent operations to both sides of an equation",
        MisconceptionCategory.INCORRECT_EQUATION_BALANCING: "Balancing algebraic equations by transforming both sides equally",
        MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY: "Zero-product property requires one side equal to 0 before splitting factors",
        MisconceptionCategory.INCORRECT_SIGN_HANDLING: "Handling negative signs during subtraction and expansion",
        MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW: "Applying the distributive law across all terms in brackets",
        MisconceptionCategory.INCORRECT_FACTORISATION: "Factorising quadratics via middle-term splitting and sign checks",
    }
    return mapping.get(cat, "Step-by-step algebraic equivalence") if cat else "Step-by-step algebraic equivalence"


def _sanitized_educational_context(
    session: TutoringSession,
    preferred_language: LearningLanguage,
    solve_original_requested: bool,
) -> dict:
    """Build strictly minimal, PII-free educational context for Gemini & query planning."""
    cat, misconception_desc = _infer_active_misconception(session)
    prereq = _infer_missing_prerequisite(session, cat)
    evidence_notes = [
        e.interpretation[:140]
        for e in session.reasoning_map.diagnostic_evidence[-4:]
        if e.interpretation
    ]
    return {
        "curriculum_level": "Class 10 Mathematics",
        "original_question": session.original_question,
        "first_error_step": session.reasoning_map.first_error_step,
        "observed_error": session.reasoning_map.observed_error[:240],
        "misconception_category": cat.value if cat else "unknown",
        "suspected_or_supported_misconception": misconception_desc[:240],
        "diagnostic_evidence_summary": evidence_notes,
        "missing_prerequisite": prereq,
        "previous_teaching_strategies": [s.value for s in session.attempted_strategies],
        "preferred_language": preferred_language,
        "solve_original_requested": solve_original_requested,
    }


def _fallback_search_plan(
    session: TutoringSession,
    preferred_language: LearningLanguage,
    solve_original_requested: bool,
) -> GeneratedSearchPlan:
    """Deterministic prerequisite-focused query plan used only if Gemini query generation fails."""
    cat, _ = _infer_active_misconception(session)
    prereq = _infer_missing_prerequisite(session, cat)
    lang_suffix = (
        "hindi"
        if preferred_language == "hindi"
        else ("hinglish hindi" if preferred_language == "hinglish" else "class 10")
    )

    if cat in (
        MisconceptionCategory.INVALID_CANCELLATION,
        MisconceptionCategory.INCORRECT_EQUATION_BALANCING,
        MisconceptionCategory.MISUNDERSTANDING_ZERO_PRODUCT_PROPERTY,
    ):
        queries = [
            SearchQuerySpec(
                query=f"why divide both sides of algebraic equation balancing scale {lang_suffix}",
                purpose="Repair invalid cancellation and equation balancing misconception",
                target_type="prerequisite_concept",
                priority=1,
            ),
            SearchQuerySpec(
                query=f"algebra cancellation rules zero product property explained {lang_suffix}",
                purpose="Clarify why zero-product logic requires RHS = 0",
                target_type="visual_explanation",
                priority=2,
            ),
            SearchQuerySpec(
                query=f"splitting the middle term quadratic equation class 10 {lang_suffix}",
                purpose="Walk through solving a similar Class 10 quadratic safely",
                target_type="similar_problem",
                priority=3,
            ),
        ]
    elif cat in (
        MisconceptionCategory.INCORRECT_SIGN_HANDLING,
        MisconceptionCategory.MISAPPLICATION_OF_DISTRIBUTIVE_LAW,
    ):
        queries = [
            SearchQuerySpec(
                query=f"distributive property negative signs algebra {lang_suffix}",
                purpose="Repair negative sign distribution errors",
                target_type="prerequisite_concept",
                priority=1,
            ),
            SearchQuerySpec(
                query=f"visualizing distributive law algebra tiles {lang_suffix}",
                purpose="Visual explanation of multiplying terms across parentheses",
                target_type="visual_explanation",
                priority=2,
            ),
        ]
    else:
        queries = [
            SearchQuerySpec(
                query=f"{prereq[:70]} {lang_suffix}",
                purpose="Target missing mathematical prerequisite",
                target_type="prerequisite_concept",
                priority=1,
            ),
            SearchQuerySpec(
                query=f"quadratic factorisation splitting middle term visual {lang_suffix}",
                purpose="Visual worked guide on a similar Class 10 example",
                target_type="similar_problem",
                priority=2,
            ),
        ]

    if solve_original_requested:
        queries.insert(
            0,
            SearchQuerySpec(
                query=f"solve {session.original_question} class 10 {lang_suffix}",
                purpose="Direct worked example requested by student",
                target_type="original_problem_solution",
                priority=1,
            ),
        )

    return GeneratedSearchPlan(
        target_concept=cat.value.replace("_", " ") if cat else "Algebraic equivalence",
        prerequisite_focus=prereq,
        language=preferred_language,
        queries=queries[:4],
    )


def _language_label_from_metadata(candidate: YouTubeCandidateVideo) -> Optional[str]:
    """Never guess spoken language unless explicit metadata/script signals support it."""
    if candidate.default_audio_language:
        code = candidate.default_audio_language.lower()
        if code.startswith("hi"):
            return "Hindi (from video metadata)"
        if code.startswith("en"):
            return "English (from video metadata)"
        return candidate.default_audio_language
    text = f"{candidate.title} {candidate.description[:120]}"
    if re.search(r"[\u0900-\u097F]", text):
        return "Hindi (Devanagari script in metadata)"
    return None


def _heuristic_rank_candidates(
    candidates: list[YouTubeCandidateVideo],
    plan: GeneratedSearchPlan,
    preferred_language: LearningLanguage,
    max_results: int,
) -> list[RecommendedVideo]:
    """Fallback scorer over real retrieved YouTube candidates when Gemini ranking fails."""
    keywords = set(
        re.findall(r"[a-z]{3,}", f"{plan.target_concept} {plan.prerequisite_focus}".lower())
    )
    scored: list[tuple[float, YouTubeCandidateVideo]] = []
    for c in candidates:
        score = 0.0
        blob = f"{c.title} {c.description}".lower()
        overlap = sum(1 for kw in keywords if kw in blob)
        score += overlap * 2.0
        if 120 <= c.duration_seconds <= 1200:
            score += 2.0
        elif c.duration_seconds > 1800:
            score -= 1.0
        if c.caption_available:
            score += 0.5
        if c.embeddable:
            score += 0.5
        if preferred_language in ("hindi", "hinglish") and (
            "hindi" in blob or (c.default_audio_language or "").startswith("hi")
        ):
            score += 1.5
        if overlap == 0 and score < 1.5:
            continue
        scored.append((score, c))

    scored.sort(key=lambda item: item[0], reverse=True)
    selected: list[RecommendedVideo] = []
    types_cycle: list = ["prerequisite_concept", "visual_explanation", "similar_problem"]
    for idx, (_, c) in enumerate(scored[:max_results]):
        rec_type = types_cycle[min(idx, len(types_cycle) - 1)]
        selected.append(
            RecommendedVideo(
                video_id=c.video_id,
                title=c.title,
                channel_name=c.channel_name,
                description=c.description,
                thumbnail_url=c.thumbnail_url,
                video_url=c.video_url,
                duration_seconds=c.duration_seconds,
                duration_display=c.duration_display,
                published_at=c.published_at,
                target_concept=plan.prerequisite_focus,
                recommendation_reason=(
                    f"Retrieved for `{plan.prerequisite_focus}` based on title/description overlap "
                    "with the broken step in your attempt."
                ),
                recommendation_type=rec_type,
                difficulty_estimate="beginner" if idx == 0 else "class_10_standard",
                language_if_known=_language_label_from_metadata(c),
                embeddable=c.embeddable,
                caption_available=c.caption_available,
                metadata_source=(
                    "session_cache" if c.metadata_source == "session_cache" else "youtube_data_api_v3"
                ),
            )
        )
    return selected


def _build_fallback_search_links(plan: GeneratedSearchPlan) -> list[FallbackSearchLink]:
    """Build official YouTube search URLs from generated queries when API results are unavailable."""
    links: list[FallbackSearchLink] = []
    for idx, q in enumerate(sorted(plan.queries, key=lambda x: x.priority)[:3], start=1):
        encoded = quote_plus(q.query.strip())
        links.append(
            FallbackSearchLink(
                label=f"YouTube Search {idx}: {q.target_type.replace('_', ' ').title()}",
                query=q.query.strip(),
                search_url=f"https://www.youtube.com/results?search_query={encoded}",
                purpose=q.purpose,
            )
        )
    return links


class RecommendationService:
    """Orchestrates Gemini query generation, real YouTube retrieval, and ranking."""

    def __init__(
        self,
        gemini_service: GeminiService,
        youtube_service: YouTubeService,
        settings: Optional[Settings] = None,
    ) -> None:
        self.gemini = gemini_service
        self.youtube = youtube_service
        self.settings = settings or get_settings()

    async def generate_search_plan(
        self,
        session: TutoringSession,
        preferred_language: LearningLanguage,
        solve_original_requested: bool = False,
    ) -> GeneratedSearchPlan:
        ctx = _sanitized_educational_context(session, preferred_language, solve_original_requested)
        prompt = (
            "Generate a targeted educational YouTube search plan for this Class 10 student's mistake.\n"
            f"EDUCATIONAL CONTEXT:\n{json.dumps(ctx, indent=2)}"
        )
        try:
            raw = await self.gemini.generate_structured_json(
                contents=[prompt],
                system_instruction=_QUERY_GEN_SYSTEM_INSTRUCTION,
                response_schema=GeneratedSearchPlan,
            )
            plan = GeneratedSearchPlan.model_validate(json.loads(_strip_fences(raw)))
            return plan
        except (GeminiServiceError, json.JSONDecodeError, ValidationError):
            return _fallback_search_plan(session, preferred_language, solve_original_requested)

    async def recommend_for_session(
        self,
        session: TutoringSession,
        preferred_language: LearningLanguage = "english",
        trigger_reason: str = "Activated by student request.",
        solve_original_requested: bool = False,
    ) -> RecommendationResponse:
        cat, misconception_desc = _infer_active_misconception(session)
        prereq = _infer_missing_prerequisite(session, cat)
        plan = await self.generate_search_plan(
            session, preferred_language, solve_original_requested=solve_original_requested
        )
        queries_used = [q.query for q in sorted(plan.queries, key=lambda x: x.priority)][:3]

        all_candidates: dict[str, YouTubeCandidateVideo] = {}
        any_from_cache = False
        try:
            for query in queries_used:
                batch, from_cache = await self.youtube.search_videos(
                    query=query,
                    preferred_language=preferred_language,
                    max_results=10,
                )
                if from_cache:
                    any_from_cache = True
                for cand in batch:
                    if cand.video_id not in all_candidates:
                        all_candidates[cand.video_id] = cand
        except YouTubeServiceError as exc:
            return RecommendationResponse(
                session_id=session.session_id,
                learning_state=session.learning_state,
                trigger_reason=trigger_reason,
                identified_misconception=misconception_desc,
                missing_prerequisite=prereq,
                preferred_language=preferred_language,
                search_queries_used=queries_used,
                recommendations=[],
                fallback_search_links=_build_fallback_search_links(plan),
                results_source="unavailable",
                error_message=str(exc),
            )

        # Prefer candidates not yet shown to the student in this session
        fresh_candidates = [
            c for vid, c in all_candidates.items() if vid not in session.previously_recommended_video_ids
        ]
        pool = fresh_candidates if fresh_candidates else list(all_candidates.values())
        if not pool:
            return RecommendationResponse(
                session_id=session.session_id,
                learning_state=session.learning_state,
                trigger_reason=trigger_reason,
                identified_misconception=misconception_desc,
                missing_prerequisite=prereq,
                preferred_language=preferred_language,
                search_queries_used=queries_used,
                recommendations=[],
                fallback_search_links=_build_fallback_search_links(plan),
                results_source="live_youtube_api" if not any_from_cache else "cached_youtube_api",
                error_message="No relevant Class 10 educational videos were returned for this query. Try another language or continue with the AI tutor.",
            )

        ranked_videos = await self._rank_candidates(
            session=session,
            plan=plan,
            candidates=pool,
            preferred_language=preferred_language,
            solve_original_requested=solve_original_requested,
        )

        return RecommendationResponse(
            session_id=session.session_id,
            learning_state=session.learning_state,
            trigger_reason=trigger_reason,
            identified_misconception=misconception_desc,
            missing_prerequisite=plan.prerequisite_focus or prereq,
            preferred_language=preferred_language,
            search_queries_used=queries_used,
            recommendations=ranked_videos,
            fallback_search_links=_build_fallback_search_links(plan) if not ranked_videos else [],
            results_source="cached_youtube_api" if any_from_cache and all(v.metadata_source == "session_cache" for v in ranked_videos) else "live_youtube_api",
        )

    async def _rank_candidates(
        self,
        session: TutoringSession,
        plan: GeneratedSearchPlan,
        candidates: list[YouTubeCandidateVideo],
        preferred_language: LearningLanguage,
        solve_original_requested: bool,
    ) -> list[RecommendedVideo]:
        max_results = max(1, min(3, self.settings.youtube_max_results))
        by_id = {c.video_id: c for c in candidates}
        ctx = _sanitized_educational_context(session, preferred_language, solve_original_requested)
        candidate_payload = [
            {
                "video_id": c.video_id,
                "title": c.title,
                "channel_name": c.channel_name,
                "description": c.description[:280],
                "duration_display": c.duration_display,
                "duration_seconds": c.duration_seconds,
                "caption_available": c.caption_available,
                "default_audio_language": c.default_audio_language,
            }
            for c in candidates[:12]
        ]

        prompt = (
            f"Rank and select up to {max_results} diverse educational videos from `candidates`.\n"
            "Only pick video_id values present in `candidates`.\n\n"
            f"CONTEXT:\n{json.dumps(ctx, indent=2)}\n\n"
            f"SEARCH PLAN FOCUS: {plan.prerequisite_focus}\n\n"
            f"CANDIDATES:\n{json.dumps(candidate_payload, indent=2)}"
        )

        try:
            raw = await self.gemini.generate_structured_json(
                contents=[prompt],
                system_instruction=_RANKING_SYSTEM_INSTRUCTION,
                response_schema=GeminiVideoRankingOutput,
            )
            parsed = GeminiVideoRankingOutput.model_validate(json.loads(_strip_fences(raw)))
            validated: list[RecommendedVideo] = []
            seen: set[str] = set()
            for choice in parsed.selected_videos:
                cand = by_id.get(choice.video_id)
                if cand is None or choice.video_id in seen:
                    continue
                seen.add(choice.video_id)
                rec_type = choice.recommendation_type
                if rec_type == "original_problem_solution" and not solve_original_requested:
                    rec_type = "similar_problem"
                lang_meta = _language_label_from_metadata(cand) or choice.language_if_known
                validated.append(
                    RecommendedVideo(
                        video_id=cand.video_id,
                        title=cand.title,
                        channel_name=cand.channel_name,
                        description=cand.description,
                        thumbnail_url=cand.thumbnail_url,
                        video_url=cand.video_url,
                        duration_seconds=cand.duration_seconds,
                        duration_display=cand.duration_display,
                        published_at=cand.published_at,
                        target_concept=choice.target_concept,
                        recommendation_reason=choice.recommendation_reason,
                        recommendation_type=rec_type,
                        difficulty_estimate=choice.difficulty_estimate,
                        language_if_known=lang_meta,
                        embeddable=cand.embeddable,
                        caption_available=cand.caption_available,
                        metadata_source=(
                            "session_cache"
                            if cand.metadata_source == "session_cache"
                            else "youtube_data_api_v3"
                        ),
                    )
                )
                if len(validated) >= max_results:
                    break
            if validated:
                return validated
        except (GeminiServiceError, json.JSONDecodeError, ValidationError):
            pass

        return _heuristic_rank_candidates(candidates, plan, preferred_language, max_results)
