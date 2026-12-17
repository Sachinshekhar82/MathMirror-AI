import { useEffect, useState } from "react";
import { FlaskConical, Sparkles } from "lucide-react";
import {
  createSession,
  getDemoScenario,
  getHealth,
  getSessionDetail,
  getSessionSummary,
  requestHint,
  requestRecommendations,
  respondToSession,
  submitResourceFeedback,
} from "./api";
import { DemoSelectorModal } from "./components/DemoSelectorModal";
import { LandingView } from "./components/LandingView";
import { LearningJourneyView } from "./components/LearningJourneyView";
import { ReasoningXRayView } from "./components/ReasoningXRayView";
import { SessionSummaryView } from "./components/SessionSummaryView";
import { TutoringWorkspace } from "./components/TutoringWorkspace";
import { UploadReviewView, type UploadedPreviews } from "./components/UploadReviewView";
import type {
  AnalysisResult,
  AppView,
  LearningLanguage,
  RecommendationResponse,
  SessionDetailResponse,
  SessionSummaryResponse,
} from "./types";

export default function App() {
  const [view, setView] = useState<AppView>("landing");
  const [geminiConfigured, setGeminiConfigured] = useState(false);
  const [demoModalOpen, setDemoModalOpen] = useState(false);

  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [previews, setPreviews] = useState<UploadedPreviews>({
    questionUrl: null,
    solutionUrl: null,
    combinedUrl: null,
  });
  const [demoScenarioId, setDemoScenarioId] = useState<
    "scenario_a" | "scenario_b" | null
  >(null);

  const [session, setSession] = useState<SessionDetailResponse | null>(null);
  const [summary, setSummary] = useState<SessionSummaryResponse | null>(null);

  useEffect(() => {
    getHealth()
      .then((h) => {
        setGeminiConfigured(h.gemini_configured);
      })
      .catch(() => setGeminiConfigured(false));
  }, []);

  const handleSelectDemoScenario = async (
    scenarioId: "scenario_a" | "scenario_b"
  ) => {
    const result = await getDemoScenario(scenarioId);
    setDemoScenarioId(scenarioId);
    setAnalysis(result);
    setPreviews({
      questionUrl: null,
      solutionUrl: null,
      combinedUrl: "/demo-assets/scenario_quadratic_cancellation.png",
    });
    setSession(null);
    setSummary(null);
    setView("upload_review");
  };

  const handleConfirmAndStart = async (editedAnalysis: AnalysisResult) => {
    setAnalysis(editedAnalysis);
    const turn = await createSession({
      original_question: editedAnalysis.original_question,
      student_solution_raw: editedAnalysis.student_solution_raw,
      reasoning_steps: editedAnalysis.reasoning_steps,
      first_breakdown_step: editedAnalysis.first_breakdown_step,
      first_breakdown_reason: editedAnalysis.first_breakdown_reason,
      alternative_interpretations: editedAnalysis.alternative_interpretations,
      potential_misconceptions: editedAnalysis.potential_misconceptions,
      missing_prerequisites: editedAnalysis.missing_prerequisites,
      transcription_uncertainty: editedAnalysis.transcription_uncertainty,
      mode: "real_ai",
      demo_scenario_id: demoScenarioId,
    });
    const detail = await getSessionDetail(turn.session_id);
    setSession(detail);
    setSummary(null);
    setView("tutoring");
  };

  const handleRespond = async (payload: {
    student_message: string;
    reasoning_explanation?: string;
    is_confused?: boolean;
  }) => {
    if (!session) return;
    await respondToSession(session.session_id, payload);
    const detail = await getSessionDetail(session.session_id);
    setSession(detail);
  };

  const handleHint = async () => {
    if (!session) return;
    await requestHint(session.session_id);
    const detail = await getSessionDetail(session.session_id);
    setSession(detail);
  };

  const handleRequestRescue = async (payload: {
    preferred_language: LearningLanguage;
    explicit_video_request?: boolean;
    solve_original_requested?: boolean;
    refresh?: boolean;
  }): Promise<RecommendationResponse | null> => {
    if (!session) return null;
    const rec = await requestRecommendations(session.session_id, payload);
    const detail = await getSessionDetail(session.session_id);
    setSession(detail);
    return rec;
  };

  const handleResourceFeedback = async (payload: {
    action:
      | "watched_video"
      | "continue_with_tutor"
      | "skip_recommendations"
      | "show_other_resources";
    video_id?: string | null;
    preferred_language?: LearningLanguage;
  }) => {
    if (!session) return;
    await submitResourceFeedback(session.session_id, payload);
    const detail = await getSessionDetail(session.session_id);
    setSession(detail);
  };

  const handleOpenSummary = async () => {
    if (!session) return;
    const s = await getSessionSummary(session.session_id);
    setSummary(s);
    setView("summary");
  };

  const handleReset = () => {
    setAnalysis(null);
    setPreviews({ questionUrl: null, solutionUrl: null, combinedUrl: null });
    setSession(null);
    setSummary(null);
    setDemoScenarioId(null);
    setView("upload_review");
  };

  const steps: { id: AppView; label: string; disabled?: boolean }[] = [
    { id: "landing", label: "Start" },
    { id: "upload_review", label: analysis ? "1. Review" : "1. Upload" },
    { id: "xray", label: "2. X-Ray", disabled: !analysis },
    { id: "tutoring", label: "3. Tutor", disabled: !session },
    { id: "summary", label: "4. Summary", disabled: !session },
  ];

  return (
    <div className="min-h-dvh flex flex-col bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="visually-hidden fixed top-2 left-2 z-50 rounded-lg bg-indigo-700 px-3 py-2 text-xs font-semibold text-white"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white sticky top-0 z-30">
        <div className="mx-auto max-w-6xl px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => setView("landing")}
            className="flex items-center gap-2 text-left rounded-lg"
          >
            <div className="h-8 w-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            </div>
            <span className="text-base font-bold tracking-tight text-slate-900">
              MathMirror AI
            </span>
          </button>

          <nav aria-label="Learning flow" className="flex flex-wrap items-center gap-1">
            {steps.map((step) => {
              const isCurrent =
                view === step.id || (view === "journey" && step.id === "tutoring");
              return (
                <button
                  key={step.id}
                  type="button"
                  disabled={step.disabled}
                  onClick={() => {
                    if (step.id === "summary" && session) {
                      void handleOpenSummary();
                    } else {
                      setView(step.id);
                    }
                  }}
                  aria-current={isCurrent ? "page" : undefined}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    isCurrent
                      ? "bg-indigo-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 disabled:opacity-35 disabled:pointer-events-none"
                  }`}
                >
                  {step.label}
                </button>
              );
            })}
          </nav>

          <button
            type="button"
            onClick={() => setDemoModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
          >
            <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Demo Scenarios</span>
          </button>
        </div>
      </header>

      <main id="main-content" tabIndex={-1} className="flex-1 mx-auto w-full max-w-6xl px-4 py-6 sm:py-8">
        {view === "landing" && (
          <LandingView
            onStartUpload={() => setView("upload_review")}
            onOpenDemoModal={() => setDemoModalOpen(true)}
            geminiConfigured={geminiConfigured}
          />
        )}

        {view === "upload_review" && (
          <UploadReviewView
            analysis={analysis}
            previews={previews}
            demoScenarioId={demoScenarioId}
            onAnalysisReady={(res, nextPreviews) => {
              setAnalysis(res);
              setPreviews(nextPreviews);
            }}
            onClearAnalysis={() => {
              setAnalysis(null);
              setPreviews({ questionUrl: null, solutionUrl: null, combinedUrl: null });
              setDemoScenarioId(null);
            }}
            onConfirmAndStart={handleConfirmAndStart}
            onOpenXRay={() => setView("xray")}
            onOpenDemoModal={() => setDemoModalOpen(true)}
          />
        )}

        {view === "xray" && (
          <ReasoningXRayView
            analysis={analysis}
            onBackToReview={() => setView("upload_review")}
            onStartTutoring={() => {
              if (analysis) void handleConfirmAndStart(analysis);
            }}
          />
        )}

        {view === "tutoring" && (
          <TutoringWorkspace
            session={session}
            previews={previews}
            onRespond={handleRespond}
            onRequestHint={handleHint}
            onRequestRescue={handleRequestRescue}
            onResourceFeedback={handleResourceFeedback}
            onOpenSummary={() => void handleOpenSummary()}
            onOpenJourney={() => setView("journey")}
            onGoToUpload={() => setView("upload_review")}
          />
        )}

        {view === "journey" && (
          <LearningJourneyView
            session={session}
            onBackToTutor={() => setView("tutoring")}
          />
        )}

        {view === "summary" && (
          <SessionSummaryView
            summary={summary}
            onStartNew={handleReset}
            onBackToTutor={() => setView("tutoring")}
          />
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white py-3 px-4 text-center text-xs text-slate-500">
        MathMirror AI • Class 10 Adaptive Maths Tutor • Images are processed in-memory and never stored
      </footer>

      <DemoSelectorModal
        open={demoModalOpen}
        geminiConfigured={geminiConfigured}
        onClose={() => setDemoModalOpen(false)}
        onSelectScenario={handleSelectDemoScenario}
      />
    </div>
  );
}
