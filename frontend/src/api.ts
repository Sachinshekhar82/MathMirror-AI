import type {
  AnalysisResult,
  HealthResponse,
  LearningLanguage,
  ReasoningStep,
  RecommendationResponse,
  SessionDetailResponse,
  SessionSummaryResponse,
  TutorTurnResponse,
  UploadMode,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const REQUEST_TIMEOUT_MS = 35_000;

export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 500) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = REQUEST_TIMEOUT_MS
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) {
          detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
        }
      } catch {
        // Ignore JSON parse failure on error body
      }
      throw new ApiError(detail, res.status);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("Request timed out. Please retry.", 504);
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Network error communicating with backend.",
      0
    );
  } finally {
    window.clearTimeout(timer);
  }
}

export async function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}

export async function getDemoScenario(
  scenarioId: "scenario_a" | "scenario_b"
): Promise<AnalysisResult> {
  return requestJson<AnalysisResult>(`/api/demo/${scenarioId}`);
}

export async function analyzeSubmission(payload: {
  uploadMode: UploadMode;
  questionImage?: File | null;
  solutionImage?: File | null;
  combinedImage?: File | null;
  questionText?: string;
}): Promise<AnalysisResult> {
  const form = new FormData();
  form.append("upload_mode", payload.uploadMode);

  if (payload.uploadMode === "separate") {
    if (payload.questionImage) form.append("question_image", payload.questionImage);
    if (payload.solutionImage) form.append("solution_image", payload.solutionImage);
  } else if (payload.uploadMode === "typed_question") {
    if (payload.questionText) form.append("question_text", payload.questionText);
    if (payload.solutionImage) form.append("solution_image", payload.solutionImage);
  } else {
    if (payload.combinedImage) form.append("combined_image", payload.combinedImage);
  }

  return requestJson<AnalysisResult>(
    "/api/analyze",
    {
      method: "POST",
      body: form,
    },
    75_000
  );
}

export async function reverifySteps(
  originalQuestion: string,
  reasoningSteps: ReasoningStep[]
): Promise<{
  sympy_report: AnalysisResult["sympy_report"];
  reasoning_steps: ReasoningStep[];
  first_breakdown_step: number | null;
  first_breakdown_reason: string | null;
}> {
  return requestJson("/api/verify", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      original_question: originalQuestion,
      reasoning_steps: reasoningSteps,
    }),
  });
}

export async function createSession(payload: {
  original_question: string;
  student_solution_raw: string;
  reasoning_steps: ReasoningStep[];
  first_breakdown_step: number | null;
  first_breakdown_reason: string | null;
  alternative_interpretations: string[];
  potential_misconceptions: AnalysisResult["potential_misconceptions"];
  missing_prerequisites: string[];
  transcription_uncertainty: AnalysisResult["transcription_uncertainty"];
  mode: "real_ai";
  demo_scenario_id?: "scenario_a" | "scenario_b" | null;
}): Promise<TutorTurnResponse> {
  return requestJson<TutorTurnResponse>("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getSessionDetail(
  sessionId: string
): Promise<SessionDetailResponse> {
  return requestJson<SessionDetailResponse>(`/api/session/${sessionId}`);
}

export async function respondToSession(
  sessionId: string,
  payload: {
    student_message: string;
    reasoning_explanation?: string;
    is_confused?: boolean;
  }
): Promise<TutorTurnResponse> {
  return requestJson<TutorTurnResponse>(`/api/session/${sessionId}/respond`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function requestHint(
  sessionId: string,
  requestedLevel?: number
): Promise<TutorTurnResponse> {
  return requestJson<TutorTurnResponse>(`/api/session/${sessionId}/hint`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(
      requestedLevel ? { requested_level: requestedLevel } : {}
    ),
  });
}

export async function getSessionSummary(
  sessionId: string
): Promise<SessionSummaryResponse> {
  return requestJson<SessionSummaryResponse>(`/api/session/${sessionId}/summary`);
}

export async function requestRecommendations(
  sessionId: string,
  payload: {
    preferred_language: LearningLanguage;
    explicit_video_request?: boolean;
    solve_original_requested?: boolean;
    refresh?: boolean;
  }
): Promise<RecommendationResponse> {
  return requestJson<RecommendationResponse>(
    `/api/session/${sessionId}/recommendations`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export async function submitResourceFeedback(
  sessionId: string,
  payload: {
    action:
      | "watched_video"
      | "continue_with_tutor"
      | "skip_recommendations"
      | "show_other_resources";
    video_id?: string | null;
    preferred_language?: LearningLanguage;
  }
): Promise<TutorTurnResponse> {
  return requestJson<TutorTurnResponse>(
    `/api/session/${sessionId}/resource-feedback`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}
