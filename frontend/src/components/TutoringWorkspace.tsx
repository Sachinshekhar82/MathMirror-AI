import { useEffect, useId, useRef, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  Lightbulb,
  Loader2,
  RefreshCw,
  Send,
  Video,
  X,
  XCircle,
} from "lucide-react";
import type {
  LearningLanguage,
  RecommendationResponse,
  SessionDetailResponse,
} from "../types";
import type { UploadedPreviews } from "./UploadReviewView";
import { BalanceScaleSVG } from "./BalanceScaleSVG";
import { ConcreteObjectsSVG } from "./ConcreteObjectsSVG";
import { LearningRescuePanel } from "./LearningRescuePanel";
import { MathText } from "./MathText";

interface TutoringWorkspaceProps {
  session: SessionDetailResponse | null;
  previews: UploadedPreviews;
  onRespond: (payload: {
    student_message: string;
    reasoning_explanation?: string;
    is_confused?: boolean;
  }) => Promise<void>;
  onRequestHint: () => Promise<void>;
  onRequestRescue: (payload: {
    preferred_language: LearningLanguage;
    explicit_video_request?: boolean;
    solve_original_requested?: boolean;
    refresh?: boolean;
  }) => Promise<RecommendationResponse | null>;
  onResourceFeedback: (payload: {
    action:
      | "watched_video"
      | "continue_with_tutor"
      | "skip_recommendations"
      | "show_other_resources";
    video_id?: string | null;
    preferred_language?: LearningLanguage;
  }) => Promise<void>;
  onOpenSummary: () => void;
  onOpenJourney: () => void;
  onGoToUpload: () => void;
}

const DEMO_PREFILLS: Record<
  "scenario_a" | "scenario_b",
  Array<{ label: string; message: string; reasoning?: string }>
> = {
  scenario_a: [
    {
      label: "1. Spot error",
      message: "I removed x from the left side without dividing -6 by x on both sides.",
    },
    {
      label: "2. Fix quadratic",
      message: "x = 2 or x = 3",
      reasoning: "Factoring x^2 - 5x + 6 = 0 gives (x - 2)(x - 3) = 0, so x = 2 or x = 3.",
    },
    {
      label: "3. Transfer answer",
      message: "x = 3 or x = 4",
      reasoning: "In x^2 - 7x + 12 = 0, -3 and -4 multiply to +12 and add to -7.",
    },
  ],
  scenario_b: [
    {
      label: "1. Misconception",
      message: "I cancelled x because x is outside the bracket.",
    },
    {
      label: "2. Wrong balance",
      message: "x = 20 because we multiply 10 by 2.",
    },
    {
      label: "3. Still confused",
      message: "I am still confused about why we cannot drop x here.",
    },
  ],
};

export function TutoringWorkspace({
  session,
  previews,
  onRespond,
  onRequestHint,
  onRequestRescue,
  onResourceFeedback,
  onOpenSummary,
  onOpenJourney,
  onGoToUpload,
}: TutoringWorkspaceProps) {
  const inputId = useId();
  const reasonId = useId();
  const zoomDialogRef = useRef<HTMLDialogElement>(null);
  const chatEndRef = useRef<HTMLDivElement>(null);

  const [mobilePanel, setMobilePanel] = useState<"left" | "center" | "right">("center");
  const [zoomedImg, setZoomedImg] = useState<{ url: string; label: string } | null>(null);
  const [message, setMessage] = useState("");
  const [reasoning, setReasoning] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [lastAction, setLastAction] = useState<(() => Promise<void>) | null>(null);

  const [preferredLanguage, setPreferredLanguage] = useState<LearningLanguage>(
    session?.preferred_language || "english"
  );
  const [rescueLoading, setRescueLoading] = useState(false);
  const [rescueError, setRescueError] = useState<string | null>(null);
  const [showRescuePanel, setShowRescuePanel] = useState(false);
  const autoFetchedSessionRef = useRef<string | null>(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [session?.messages.length, isSending]);

  useEffect(() => {
    if (!session) return;
    if (session.preferred_language && session.preferred_language !== preferredLanguage) {
      setPreferredLanguage(session.preferred_language);
    }
  }, [session?.preferred_language]);

  useEffect(() => {
    if (!session) return;
    const isRescueState =
      session.learning_state === "RESOURCE_RECOMMENDATION" ||
      session.learning_state === "RESOURCE_ASSISTED_LEARNING";
    if (isRescueState) {
      setShowRescuePanel(true);
    }
    if (
      session.learning_state === "RESOURCE_RECOMMENDATION" &&
      !session.active_rescue &&
      !rescueLoading &&
      autoFetchedSessionRef.current !== `${session.session_id}:${session.strategy_timeline.length}`
    ) {
      autoFetchedSessionRef.current = `${session.session_id}:${session.strategy_timeline.length}`;
      setRescueLoading(true);
      setRescueError(null);
      onRequestRescue({
        preferred_language: preferredLanguage,
        explicit_video_request: false,
      })
        .catch((err) => {
          setRescueError(
            err instanceof Error ? err.message : "Could not load video recommendations."
          );
        })
        .finally(() => setRescueLoading(false));
    }
  }, [
    session?.session_id,
    session?.strategy_timeline.length,
    session?.learning_state,
    session?.active_rescue,
    rescueLoading,
    preferredLanguage,
    onRequestRescue,
  ]);

  if (!session) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center space-y-3">
        <h1 className="text-xl font-bold text-slate-900">Tutoring Workspace</h1>
        <p className="text-sm text-slate-600 mx-auto">
          Upload a question and solution or choose a demo scenario to begin.
        </p>
        <button
          type="button"
          onClick={onGoToUpload}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Upload Question &amp; Solution
        </button>
      </div>
    );
  }

  const isTerminal =
    session.learning_state === "UNDERSTANDING_DEMONSTRATED" ||
    session.learning_state === "NEEDS_ADDITIONAL_SUPPORT";
  const needsReasoning =
    session.learning_state === "TRANSFER_CHECK" ||
    session.learning_state === "POST_RESOURCE_ASSESSMENT";
  const canShowLearnWithVideo =
    session.consecutive_confused > 0 ||
    session.consecutive_incorrect >= 2 ||
    session.learning_state === "PREREQUISITE_REPAIR" ||
    session.rescue_active ||
    session.learning_state === "RESOURCE_RECOMMENDATION" ||
    session.learning_state === "RESOURCE_ASSISTED_LEARNING";
  const isRescueVisible =
    showRescuePanel ||
    session.learning_state === "RESOURCE_RECOMMENDATION" ||
    session.learning_state === "RESOURCE_ASSISTED_LEARNING";

  const runAction = async (fn: () => Promise<void>) => {
    setIsSending(true);
    setErrorMsg(null);
    setLastAction(() => fn);
    try {
      await fn();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to reach tutoring engine.");
    } finally {
      setIsSending(false);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim() || isSending) return;
    const payload = {
      student_message: message.trim(),
      reasoning_explanation: reasoning.trim() || undefined,
      is_confused: false,
    };
    await runAction(async () => {
      await onRespond(payload);
      setMessage("");
      setReasoning("");
    });
  };

  const handleConfused = async () => {
    if (isSending) return;
    const payload = {
      student_message: message.trim() || "I am confused and need a different explanation.",
      is_confused: true,
    };
    await runAction(async () => {
      await onRespond(payload);
      setMessage("");
    });
  };

  const handleHint = async () => {
    if (isSending) return;
    await runAction(async () => {
      await onRequestHint();
    });
  };

  const handleLearnWithVideo = async () => {
    if (rescueLoading || isSending) return;
    setShowRescuePanel(true);
    setRescueLoading(true);
    setRescueError(null);
    try {
      await onRequestRescue({
        preferred_language: preferredLanguage,
        explicit_video_request: true,
        refresh: Boolean(session.active_rescue),
      });
    } catch (err) {
      setRescueError(
        err instanceof Error ? err.message : "Could not load video recommendations."
      );
    } finally {
      setRescueLoading(false);
    }
  };

  const handleRefreshRescue = async (lang: LearningLanguage, solveOriginal = false) => {
    setRescueLoading(true);
    setRescueError(null);
    try {
      await onRequestRescue({
        preferred_language: lang,
        explicit_video_request: true,
        solve_original_requested: solveOriginal,
        refresh: true,
      });
    } catch (err) {
      setRescueError(
        err instanceof Error ? err.message : "Failed to refresh video recommendations."
      );
    } finally {
      setRescueLoading(false);
    }
  };

  const prefillList =
    session.demo_scenario_id === "scenario_a" || session.demo_scenario_id === "scenario_b"
      ? DEMO_PREFILLS[session.demo_scenario_id]
      : null;

  const imgs = [
    previews.questionUrl ? { url: previews.questionUrl, label: "Question" } : null,
    previews.solutionUrl ? { url: previews.solutionUrl, label: "Solution" } : null,
    previews.combinedUrl ? { url: previews.combinedUrl, label: "Question & Solution" } : null,
  ].filter((x): x is { url: string; label: string } => x !== null);

  return (
    <div className="space-y-4">
      {isRescueVisible && (
        <LearningRescuePanel
          learningState={session.learning_state}
          rescue={session.active_rescue || null}
          preferredLanguage={preferredLanguage}
          isLoading={rescueLoading}
          errorMsg={rescueError}
          onLanguageChange={(lang) => setPreferredLanguage(lang)}
          onRefreshResources={handleRefreshRescue}
          onMarkWatched={async (videoId) => {
            await onResourceFeedback({
              action: "watched_video",
              video_id: videoId,
              preferred_language: preferredLanguage,
            });
            setShowRescuePanel(false);
          }}
          onContinueWithTutor={async () => {
            await onResourceFeedback({
              action: "continue_with_tutor",
              preferred_language: preferredLanguage,
            });
            setShowRescuePanel(false);
          }}
          onSkipRecommendations={async () => {
            await onResourceFeedback({
              action: "skip_recommendations",
              preferred_language: preferredLanguage,
            });
            setShowRescuePanel(false);
          }}
        />
      )}

      {/* Mobile Tabs */}
      <div
        role="tablist"
        aria-label="Workspace panels"
        className="grid grid-cols-3 gap-1 rounded-xl border border-slate-200 bg-white p-1 lg:hidden"
      >
        {(
          [
            ["left", "Your Work"],
            ["center", "Tutor"],
            ["right", "Progress"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={mobilePanel === key}
            onClick={() => setMobilePanel(key)}
            className={`rounded-lg py-2 text-xs font-semibold ${
              mobilePanel === key ? "bg-indigo-600 text-white" : "text-slate-700"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Clean 3-Panel Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* LEFT PANEL: Your Question & Attempted Steps */}
        <section
          aria-label="Your work"
          className={`lg:col-span-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-4 ${
            mobilePanel === "left" ? "block" : "hidden lg:block"
          }`}
        >
          <h1 className="text-sm font-bold text-slate-900">Your Work</h1>

          {imgs.length > 0 && (
            <div className="grid grid-cols-1 gap-2">
              {imgs.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => {
                    setZoomedImg(item);
                    zoomDialogRef.current?.showModal();
                  }}
                  className="text-left rounded-xl border border-slate-200 bg-slate-50 p-1.5 hover:border-indigo-300 transition-colors"
                >
                  <img
                    src={item.url}
                    alt={`${item.label} (click to zoom)`}
                    className="w-full max-h-28 object-contain rounded"
                  />
                  <span className="block text-[10px] font-medium text-slate-500 mt-1 text-center">
                    {item.label} (click to zoom)
                  </span>
                </button>
              ))}
            </div>
          )}

          <div className="rounded-xl bg-indigo-50/70 px-3 py-2.5">
            <div className="text-[11px] font-semibold text-indigo-800">Question</div>
            <div className="mt-0.5 text-sm font-semibold text-slate-900">
              <MathText text={session.original_question} forceMath />
            </div>
          </div>

          <ol className="space-y-1.5">
            {session.reasoning_steps.map((step) => {
              const isFirst = session.reasoning_map.first_error_step === step.step_number;
              return (
                <li
                  key={step.step_number}
                  className={`rounded-lg border px-2.5 py-2 text-xs ${
                    isFirst ? "border-rose-300 bg-rose-50" : "border-slate-200 bg-white"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1 mb-0.5">
                    <span className="inline-flex items-center gap-1 font-semibold text-slate-800">
                      {step.status === "correct" ? (
                        <CheckCircle2 className="h-3 w-3 text-emerald-600" aria-hidden="true" />
                      ) : step.status === "incorrect" ? (
                        <XCircle className="h-3 w-3 text-rose-600" aria-hidden="true" />
                      ) : (
                        <HelpCircle className="h-3 w-3 text-amber-600" aria-hidden="true" />
                      )}
                      <span>Step {step.step_number}</span>
                    </span>
                    {isFirst && (
                      <span className="text-[10px] font-bold text-rose-700">First Error</span>
                    )}
                  </div>
                  <div className="overflow-x-auto text-slate-900">
                    <MathText text={step.expression} forceMath />
                  </div>
                </li>
              );
            })}
          </ol>
        </section>

        {/* CENTER PANEL: Clean Tutor Dialogue */}
        <section
          aria-label="Tutor conversation"
          className={`lg:col-span-6 rounded-2xl border border-slate-200 bg-white shadow-sm flex flex-col min-w-0 lg:h-[76dvh] ${
            mobilePanel === "center" ? "flex" : "hidden lg:flex"
          }`}
        >
          <div className="border-b border-slate-200 px-4 py-3 flex items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Guided Tutoring</h2>
              <p className="text-[11px] text-slate-500">
                Strategy: {session.selected_strategy.replace(/_/g, " ")}
              </p>
            </div>
            <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-800">
              Hints {session.hint_level}/5
            </span>
          </div>

          <div className="flex-1 panel-scroll p-4 space-y-4">
            {session.messages.map((msg) => {
              const isTutor = msg.role === "tutor";
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col gap-2 ${isTutor ? "items-stretch" : "items-end"}`}
                >
                  {isTutor ? (
                    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-1.5">
                      <div className="flex items-center justify-between text-[11px] text-slate-500">
                        <span className="font-bold text-indigo-900">MathMirror Tutor</span>
                        {msg.hint_level ? (
                          <span className="font-semibold text-amber-800">Hint {msg.hint_level}</span>
                        ) : (
                          msg.strategy && <span>{msg.strategy.replace(/_/g, " ")}</span>
                        )}
                      </div>
                      <div className="text-sm text-slate-800 leading-relaxed">
                        <MathText text={msg.content} />
                      </div>
                    </div>
                  ) : (
                    <div className="max-w-[85%] rounded-xl bg-indigo-600 px-3.5 py-2.5 text-sm text-white">
                      <MathText text={msg.content} className="text-white" />
                    </div>
                  )}

                  {isTutor && msg.visualization?.kind === "balance_scale" && (
                    <BalanceScaleSVG spec={msg.visualization} interactive />
                  )}
                  {isTutor && msg.visualization?.kind === "concrete_groups" && (
                    <ConcreteObjectsSVG spec={msg.visualization} />
                  )}
                </div>
              );
            })}

            {isSending && (
              <div role="status" aria-live="polite" className="flex items-center gap-2 text-xs text-indigo-800 px-2">
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                <span>Checking your reasoning...</span>
              </div>
            )}
            <div ref={chatEndRef} />
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="mx-4 mb-2 rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-900 flex items-center justify-between gap-2"
            >
              <span>{errorMsg}</span>
              {lastAction && (
                <button
                  type="button"
                  onClick={() => void runAction(lastAction)}
                  className="inline-flex items-center gap-1 rounded bg-rose-700 px-2.5 py-1 text-[11px] font-semibold text-white"
                >
                  <RefreshCw className="h-3 w-3" aria-hidden="true" />
                  <span>Retry</span>
                </button>
              )}
            </div>
          )}

          {isTerminal ? (
            <div
              className={`border-t p-4 flex flex-wrap items-center justify-between gap-3 ${
                session.learning_state === "UNDERSTANDING_DEMONSTRATED"
                  ? "bg-emerald-50 border-emerald-200"
                  : "bg-amber-50 border-amber-200"
              }`}
            >
              <span className="text-sm font-bold text-slate-900">
                {session.learning_state === "UNDERSTANDING_DEMONSTRATED"
                  ? "Understanding Demonstrated!"
                  : "Additional Support Recommended"}
              </span>
              <button
                type="button"
                onClick={onOpenSummary}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <span>View Summary</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          ) : (
            <form onSubmit={handleSend} className="border-t border-slate-200 p-3.5 space-y-2.5 bg-slate-50/50">
              {prefillList && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-slate-500">Quick fill:</span>
                  {prefillList.map((item, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        setMessage(item.message);
                        setReasoning(item.reasoning || "");
                      }}
                      className="rounded-full border border-indigo-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-indigo-800 hover:bg-indigo-50"
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              )}

              <div>
                <label htmlFor={inputId} className="visually-hidden">
                  Your answer or explanation
                </label>
                <textarea
                  id={inputId}
                  rows={2}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder={
                    needsReasoning
                      ? "Your answer (e.g., x = 3 or x = 4)..."
                      : "Type your answer or thinking..."
                  }
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-600"
                />
              </div>

              {needsReasoning && (
                <div>
                  <label htmlFor={reasonId} className="block text-xs font-semibold text-indigo-900 mb-1">
                    Brief Reasoning (Required)
                  </label>
                  <input
                    id={reasonId}
                    type="text"
                    value={reasoning}
                    onChange={(e) => setReasoning(e.target.value)}
                    placeholder="Why does this answer work?"
                    className="w-full rounded-xl border border-indigo-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handleHint}
                    disabled={isSending || session.hint_level >= 5}
                    className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-45"
                  >
                    <Lightbulb className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
                    <span>{session.hint_level >= 5 ? "Hint 5/5" : `Hint (${session.hint_level + 1}/5)`}</span>
                  </button>

                  <button
                    type="button"
                    onClick={handleConfused}
                    disabled={isSending}
                    className="inline-flex items-center gap-1 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-950 hover:bg-amber-100 disabled:opacity-45"
                  >
                    <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>I am confused</span>
                  </button>

                  {canShowLearnWithVideo && (
                    <button
                      type="button"
                      onClick={() => void handleLearnWithVideo()}
                      disabled={isSending || rescueLoading}
                      className="inline-flex items-center gap-1 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-900 hover:bg-indigo-100 disabled:opacity-45"
                    >
                      <Video className="h-3.5 w-3.5 text-indigo-700" aria-hidden="true" />
                      <span>{rescueLoading ? "Finding Videos..." : "Learn with a Video"}</span>
                    </button>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={isSending || !message.trim()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-45"
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Send</span>
                </button>
              </div>
            </form>
          )}
        </section>

        {/* RIGHT PANEL: Clean Progress & Reasoning Map */}
        <aside
          aria-label="Learning progress"
          className={`lg:col-span-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-4 ${
            mobilePanel === "right" ? "block" : "hidden lg:block"
          }`}
        >
          <div className="space-y-1.5">
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Current Stage
            </div>
            <div className="rounded-xl bg-indigo-600 px-3 py-2 text-xs font-bold text-white">
              {session.learning_state.replace(/_/g, " ")}
            </div>
            <p className="text-xs text-slate-600">
              <strong className="text-slate-800">Strategy:</strong>{" "}
              {session.selected_strategy.replace(/_/g, " ")}
            </p>
          </div>

          <div className="space-y-2 border-t border-slate-100 pt-3">
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Possible Causes
            </div>
            <ul className="space-y-1.5 text-xs">
              {session.reasoning_map.possible_causes.map((h) => (
                <li key={h.id} className="flex items-start justify-between gap-2 text-slate-700">
                  <span>{h.category.replace(/_/g, " ")}</span>
                  <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                    {h.evidence_status}
                  </span>
                </li>
              ))}
            </ul>
          </div>

          <div className="space-y-2 border-t border-slate-100 pt-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Strategy History
              </span>
              <button
                type="button"
                onClick={onOpenJourney}
                className="text-[11px] font-semibold text-indigo-700 hover:underline"
              >
                Full Journey
              </button>
            </div>
            <ol className="space-y-1.5 max-h-48 panel-scroll text-[11px]">
              {session.strategy_timeline.map((entry, idx) => (
                <li key={idx} className="text-slate-700 border-l-2 border-indigo-200 pl-2">
                  <span className="font-semibold text-indigo-950">
                    T{entry.turn_number}: {entry.strategy.replace(/_/g, " ")}
                  </span>
                  <span className="block text-slate-500">{entry.state.replace(/_/g, " ")}</span>
                </li>
              ))}
            </ol>
          </div>

          <button
            type="button"
            onClick={onOpenSummary}
            className="w-full rounded-xl border border-slate-300 bg-white py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            View Session Summary
          </button>
        </aside>
      </div>

      {/* Lightbox Zoom Dialog */}
      <dialog
        ref={zoomDialogRef}
        aria-label={zoomedImg?.label || "Zoomed image"}
        onCancel={() => zoomDialogRef.current?.close()}
        className="max-w-3xl w-full rounded-2xl border border-slate-300 bg-white p-4 shadow-xl backdrop:bg-slate-900/60"
      >
        <div className="flex items-center justify-between pb-3 border-b border-slate-200">
          <span className="text-sm font-bold text-slate-900">{zoomedImg?.label}</span>
          <button
            type="button"
            onClick={() => zoomDialogRef.current?.close()}
            aria-label="Close zoom"
            className="rounded-lg p-1 text-slate-600 hover:bg-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        {zoomedImg && (
          <div className="mt-3 flex justify-center bg-slate-50 rounded-xl p-2">
            <img src={zoomedImg.url} alt={zoomedImg.label} className="max-h-[75dvh] w-auto object-contain" />
          </div>
        )}
      </dialog>
    </div>
  );
}
