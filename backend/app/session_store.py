"""In-memory session store for MathMirror AI MVP."""

from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from typing import Literal, Optional
import uuid

from .schemas import (
    ChatMessage,
    LearningLanguage,
    PostResourceAssessmentResult,
    ReasoningMap,
    ReasoningStep,
    RecommendationResponse,
    RecommendedVideo,
    StrategyTimelineEntry,
    SymPyAnalysisReport,
    TeachingStrategy,
    TransferQuestion,
    TutoringState,
    VisualizationSpec,
)


@dataclass
class TutoringSession:
    session_id: str
    mode: Literal["real_ai"]
    demo_scenario_id: Optional[str]
    original_question: str
    student_solution_raw: str
    reasoning_steps: list[ReasoningStep]
    sympy_report: Optional[SymPyAnalysisReport]
    learning_state: TutoringState
    selected_strategy: TeachingStrategy
    reasoning_map: ReasoningMap
    missing_prerequisites: list[str] = field(default_factory=list)
    hint_level: int = 0
    hints_used: int = 0
    turn_count: int = 0
    incorrect_streak: int = 0
    confusion_count: int = 0
    consecutive_incorrect: int = 0
    consecutive_confused: int = 0
    total_unsuccessful_attempts: int = 0
    diagnostic_turns: int = 0
    prereq_failures: int = 0
    prereq_repair_completed: bool = False
    transfer_failures: int = 0
    attempted_strategies: list[TeachingStrategy] = field(default_factory=list)
    strategy_timeline: list[StrategyTimelineEntry] = field(default_factory=list)
    messages: list[ChatMessage] = field(default_factory=list)
    transfer_question: Optional[TransferQuestion] = None
    transfer_passed: bool = False
    current_prereq_prompt: Optional[str] = None
    current_prereq_expected: Optional[str] = None
    last_tutor_question: str = ""
    visualization: VisualizationSpec = field(default_factory=VisualizationSpec)
    demo_step_index: int = 0
    preferred_language: LearningLanguage = "english"
    rescue_cycles: int = 0
    rescue_active: bool = False
    rescue_trigger_reason: Optional[str] = None
    active_rescue: Optional[RecommendationResponse] = None
    recommended_videos_history: list[RecommendedVideo] = field(default_factory=list)
    previously_recommended_video_ids: list[str] = field(default_factory=list)
    watched_video_ids: list[str] = field(default_factory=list)
    post_resource_assessments: list[PostResourceAssessmentResult] = field(default_factory=list)
    current_post_video_prompt: Optional[str] = None
    current_post_video_expected: Optional[str] = None
    current_post_video_concept: Optional[str] = None
    current_post_video_id: Optional[str] = None
    post_video_failures: int = 0
    journey_milestones: list[str] = field(default_factory=list)


class InMemorySessionStore:
    """Thread-safe in-memory store; no permanent database or image storage."""

    def __init__(self) -> None:
        self._sessions: dict[str, TutoringSession] = {}
        self._lock = Lock()

    def create_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def save(self, session: TutoringSession) -> TutoringSession:
        with self._lock:
            self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> Optional[TutoringSession]:
        with self._lock:
            return self._sessions.get(session_id)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()


session_store = InMemorySessionStore()
