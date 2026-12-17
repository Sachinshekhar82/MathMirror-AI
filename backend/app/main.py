"""FastAPI entrypoint for MathMirror AI."""

from __future__ import annotations

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .demo_service import build_demo_analysis, evaluate_offline_demo_turn
from .gemini_service import GeminiService, GeminiServiceError
from .schemas import (
    AnalysisResult,
    CreateSessionRequest,
    HealthResponse,
    HintRequest,
    RespondRequest,
    SessionDetailResponse,
    SessionSummaryResponse,
    SymPyAnalysisReport,
    TutorTurnResponse,
    VerificationStatus,
    VerifyStepsRequest,
    VerifyStepsResponse,
)
from .session_store import session_store
from .state_machine import (
    apply_hint_request,
    apply_student_turn,
    build_session_summary,
    create_tutoring_session,
)
from .verifier import merge_sympy_into_steps, verify_step_sequence

_ALLOWED_MIME_TYPES = {
    "image/png": "image/png",
    "image/jpeg": "image/jpeg",
    "image/jpg": "image/jpeg",
    "image/webp": "image/webp",
}


def _detect_image_mime_from_magic(data: bytes) -> str | None:
    """Validate actual binary image signature (PNG, JPEG, WEBP)."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="MathMirror AI API",
        description="Adaptive misconception-driven Class 10 mathematics tutoring engine.",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.allowed_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()


def get_gemini_service(settings: Settings = Depends(get_settings)) -> GeminiService:
    return GeminiService(settings=settings)


@app.get("/")
async def root(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "service": "MathMirror AI API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
        "gemini_model": settings.gemini_model,
    }


@app.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        gemini_configured=settings.has_gemini_key,
        gemini_model=settings.gemini_model,
        sympy_available=True,
    )


@app.get("/api/demo/{scenario_id}", response_model=AnalysisResult)
async def get_demo_scenario(scenario_id: str) -> AnalysisResult:
    if scenario_id not in ("scenario_a", "scenario_b"):
        raise HTTPException(status_code=404, detail="Unknown demo scenario.")
    return build_demo_analysis(scenario_id)


@app.post("/api/verify", response_model=VerifyStepsResponse)
async def verify_edited_steps(req: VerifyStepsRequest) -> VerifyStepsResponse:
    report = verify_step_sequence(req.original_question, req.reasoning_steps)
    merged = merge_sympy_into_steps(req.reasoning_steps, report)
    first_step = report.first_invalid_step if report.overall_status == VerificationStatus.VERIFIED_INVALID else None
    first_reason = report.first_invalid_reason if first_step is not None else None
    return VerifyStepsResponse(
        sympy_report=report,
        reasoning_steps=merged,
        first_breakdown_step=first_step,
        first_breakdown_reason=first_reason,
    )


async def _read_and_validate_image(
    upload: UploadFile,
    field_label: str,
    settings: Settings,
) -> tuple[bytes, str]:
    """Validate MIME type, bounded file size, and actual image magic bytes in memory."""
    declared_mime = _ALLOWED_MIME_TYPES.get((upload.content_type or "").lower())
    if not declared_mime:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type for {field_label}. Upload a PNG, JPG, or WEBP image.",
        )

    image_bytes = await upload.read(settings.max_upload_bytes + 1)
    if len(image_bytes) == 0:
        raise HTTPException(
            status_code=400,
            detail=f"Uploaded {field_label} image file is empty.",
        )
    if len(image_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"{field_label.capitalize()} image exceeds maximum allowed size of {settings.max_upload_mb} MB.",
        )

    magic_mime = _detect_image_mime_from_magic(image_bytes)
    if magic_mime is None:
        raise HTTPException(
            status_code=400,
            detail=f"File content for {field_label} does not match a valid PNG, JPG, or WEBP image signature.",
        )
    return image_bytes, magic_mime


@app.post("/api/analyze", response_model=AnalysisResult)
async def analyze_image(
    upload_mode: str = Form("combined"),
    question_image: UploadFile | None = File(None),
    solution_image: UploadFile | None = File(None),
    combined_image: UploadFile | None = File(None),
    file: UploadFile | None = File(None),
    question_text: str | None = Form(None),
    settings: Settings = Depends(get_settings),
    gemini: GeminiService = Depends(get_gemini_service),
) -> AnalysisResult:
    mode = upload_mode.strip().lower()
    if mode not in ("separate", "combined", "typed_question"):
        raise HTTPException(
            status_code=400,
            detail="Invalid upload_mode. Supported modes: 'separate', 'combined', 'typed_question'.",
        )

    q_payload: tuple[bytes, str] | None = None
    s_payload: tuple[bytes, str] | None = None
    c_payload: tuple[bytes, str] | None = None

    if mode == "separate":
        if question_image is None:
            raise HTTPException(
                status_code=400,
                detail="Original maths question image is required for Separate Photos mode.",
            )
        if solution_image is None:
            raise HTTPException(
                status_code=400,
                detail="Student's attempted solution image is required for Separate Photos mode.",
            )
        q_payload = await _read_and_validate_image(question_image, "question", settings)
        s_payload = await _read_and_validate_image(solution_image, "attempted solution", settings)
    elif mode == "typed_question":
        if not question_text or not question_text.strip():
            raise HTTPException(
                status_code=400,
                detail="Original maths question text is required for Type Question mode.",
            )
        if solution_image is None:
            raise HTTPException(
                status_code=400,
                detail="Student's attempted solution image is required for Type Question mode.",
            )
        s_payload = await _read_and_validate_image(solution_image, "attempted solution", settings)
    else:
        target_combined = combined_image or file
        if target_combined is None:
            raise HTTPException(
                status_code=400,
                detail="Combined question and attempted solution image is required.",
            )
        c_payload = await _read_and_validate_image(target_combined, "combined", settings)

    try:
        if hasattr(gemini, "analyze_submission"):
            analysis = await gemini.analyze_submission(
                upload_mode=mode,
                question_image=q_payload,
                solution_image=s_payload,
                combined_image=c_payload,
                question_text=question_text,
            )
        else:
            # Backward compatibility for legacy test doubles
            fallback_img = c_payload or s_payload or q_payload
            assert fallback_img is not None
            analysis = await gemini.analyze_solution_image(fallback_img[0], fallback_img[1])
    except GeminiServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    # If Gemini detected an unrelated question and solution, avoid generating an unreliable diagnosis
    if analysis.question_solution_match == "unrelated":
        unrelated_report = SymPyAnalysisReport(
            overall_status=VerificationStatus.UNAVAILABLE,
            problem_type="unrelated_mismatch",
            notes=(
                analysis.mismatch_reason
                or "Question and attempted solution appear unrelated; awaiting student confirmation."
            ),
        )
        return analysis.model_copy(
            update={
                "upload_mode": mode,
                "clarification_needed": True,
                "clarification_prompt": (
                    analysis.clarification_prompt
                    or analysis.mismatch_reason
                    or "The uploaded question and attempted solution appear to belong to different problems. Please check or replace one of them, or confirm before continuing."
                ),
                "sympy_report": unrelated_report,
            }
        )

    # Run independent SymPy verification over extracted steps
    sympy_report = verify_step_sequence(
        analysis.original_question, analysis.reasoning_steps
    )
    merged_steps = merge_sympy_into_steps(analysis.reasoning_steps, sympy_report)

    first_step = analysis.first_breakdown_step
    first_reason = analysis.first_breakdown_reason
    if sympy_report.overall_status == VerificationStatus.VERIFIED_INVALID:
        if sympy_report.first_invalid_step is not None:
            first_step = sympy_report.first_invalid_step
            first_reason = sympy_report.first_invalid_reason or first_reason
    elif sympy_report.overall_status == VerificationStatus.VERIFIED_VALID:
        first_step = None
        first_reason = None

    return analysis.model_copy(
        update={
            "upload_mode": mode,
            "reasoning_steps": merged_steps,
            "sympy_report": sympy_report,
            "first_breakdown_step": first_step,
            "first_breakdown_reason": first_reason,
        }
    )


@app.post("/api/session", response_model=TutorTurnResponse)
async def create_session(req: CreateSessionRequest) -> TutorTurnResponse:
    session_id = session_store.create_id()
    session = create_tutoring_session(req, session_id=session_id)
    session_store.save(session)

    first_tutor_msg = session.messages[0].content if session.messages else ""
    return TutorTurnResponse(
        session_id=session.session_id,
        mode=session.mode,
        tutor_message=first_tutor_msg,
        selected_strategy=session.selected_strategy,
        learning_state=session.learning_state,
        previous_state=None,
        hint_level=session.hint_level,
        diagnostic_evidence=session.reasoning_map.diagnostic_evidence,
        verification_status=(
            session.sympy_report.overall_status
            if session.sympy_report
            else VerificationStatus.UNAVAILABLE
        ),
        verification_note=(
            session.sympy_report.notes if session.sympy_report else "Unavailable"
        ),
        visualization=session.visualization,
        reasoning_map=session.reasoning_map,
        strategy_timeline=session.strategy_timeline,
        transfer_question=session.transfer_question,
        requires_reasoning_input=(
            session.learning_state.value == "TRANSFER_CHECK"
        ),
        is_offline_demo=(session.mode == "offline_demo"),
        demo_banner=(
            "OFFLINE SCRIPTED DEMO — Not Live AI"
            if session.mode == "offline_demo"
            else None
        ),
    )


@app.post("/api/session/{session_id}/respond", response_model=TutorTurnResponse)
async def respond_to_session(
    session_id: str,
    req: RespondRequest,
    gemini: GeminiService = Depends(get_gemini_service),
) -> TutorTurnResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    if session.mode == "offline_demo":
        evaluation = evaluate_offline_demo_turn(
            session=session,
            student_message=req.student_message,
            reasoning_explanation=req.reasoning_explanation,
            is_confused=req.is_confused,
        )
    else:
        try:
            evaluation = await gemini.evaluate_student_response(
                session=session,
                student_message=req.student_message,
                reasoning_explanation=req.reasoning_explanation,
                is_confused=req.is_confused,
            )
        except GeminiServiceError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    turn_response = apply_student_turn(
        session=session,
        evaluation=evaluation,
        student_message=req.student_message,
        reasoning_explanation=req.reasoning_explanation,
        is_confused=req.is_confused,
    )
    session_store.save(session)
    return turn_response


@app.post("/api/session/{session_id}/hint", response_model=TutorTurnResponse)
async def request_hint(
    session_id: str,
    req: HintRequest = HintRequest(),
) -> TutorTurnResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    turn_response = apply_hint_request(session, requested_level=req.requested_level)
    session_store.save(session)
    return turn_response


@app.get("/api/session/{session_id}", response_model=SessionDetailResponse)
async def get_session(session_id: str) -> SessionDetailResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    return SessionDetailResponse(
        session_id=session.session_id,
        mode=session.mode,
        demo_scenario_id=session.demo_scenario_id,
        original_question=session.original_question,
        student_solution_raw=session.student_solution_raw,
        reasoning_steps=session.reasoning_steps,
        sympy_report=session.sympy_report,
        learning_state=session.learning_state,
        selected_strategy=session.selected_strategy,
        hint_level=session.hint_level,
        reasoning_map=session.reasoning_map,
        strategy_timeline=session.strategy_timeline,
        messages=session.messages,
        transfer_question=session.transfer_question,
        visualization=session.visualization,
        is_offline_demo=(session.mode == "offline_demo"),
    )


@app.get("/api/session/{session_id}/summary", response_model=SessionSummaryResponse)
async def get_session_summary(session_id: str) -> SessionSummaryResponse:
    session = session_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return build_session_summary(session)
