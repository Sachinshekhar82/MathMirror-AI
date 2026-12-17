import { Award, CheckCircle2, RotateCcw, ShieldAlert, ShieldCheck } from "lucide-react";
import type { SessionSummaryResponse } from "../types";
import { MathText } from "./MathText";

interface SessionSummaryViewProps {
  summary: SessionSummaryResponse | null;
  onStartNew: () => void;
  onBackToTutor: () => void;
}

export function SessionSummaryView({
  summary,
  onStartNew,
  onBackToTutor,
}: SessionSummaryViewProps) {
  if (!summary) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <p className="text-sm text-slate-600 mx-auto">No active session summary yet.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Diagnostic Session Summary</h1>
          <p className="text-sm text-slate-600 max-w-2xl">
            Verified record of the initial breakdown, adaptive strategy switches, and independent transfer check.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onBackToTutor}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Back to Studio
          </button>
          <button
            type="button"
            onClick={onStartNew}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            <span>Analyze New Problem</span>
          </button>
        </div>
      </div>

      {/* Outcome Banner */}
      <div
        className={`rounded-2xl border p-5 flex items-start gap-4 ${
          summary.understanding_demonstrated
            ? "border-emerald-300 bg-emerald-50"
            : summary.learning_state === "NEEDS_ADDITIONAL_SUPPORT"
            ? "border-amber-300 bg-amber-50"
            : "border-indigo-200 bg-indigo-50"
        }`}
      >
        {summary.understanding_demonstrated ? (
          <Award className="h-7 w-7 text-emerald-700 shrink-0" aria-hidden="true" />
        ) : (
          <ShieldAlert className="h-7 w-7 text-amber-700 shrink-0" aria-hidden="true" />
        )}
        <div className="space-y-1">
          <div className="text-base font-bold text-slate-900">
            Outcome: {summary.learning_state.replace(/_/g, " ")}
          </div>
          <p className="text-sm text-slate-700">
            {summary.understanding_demonstrated
              ? "Student corrected the original reasoning breakdown and independently solved a new SymPy-verified transfer question with mathematical reasoning."
              : summary.learning_state === "NEEDS_ADDITIONAL_SUPPORT"
              ? "Confusion persisted after strategy switching and prerequisite repair. A scaffolded worked example was provided and human support is recommended—mastery was not falsely awarded."
              : "Session is currently in progress."}
          </p>
        </div>
      </div>

      {/* Actual Session Facts (no fabricated stats) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">First Error Step</div>
          <div className="mt-1 text-xl font-bold text-slate-900">
            {summary.first_error_step ? `Step ${summary.first_error_step}` : "None"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Strategy Switches</div>
          <div className="mt-1 text-xl font-bold text-indigo-800">
            {summary.strategy_switches_count}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Hints Used</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{summary.hints_used}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Transfer Verification</div>
          <div className="mt-1 text-xl font-bold text-slate-900">
            {summary.transfer_passed ? "Passed" : "Not Passed"}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">Diagnostic Findings</h2>
          <div className="text-sm space-y-2.5">
            <div>
              <span className="font-semibold text-slate-800">Original Question:</span>{" "}
              <MathText text={summary.original_question} forceMath />
            </div>
            <div>
              <span className="font-semibold text-slate-800">Observed Breakdown:</span>{" "}
              <span className="text-slate-700">{summary.observed_error}</span>
            </div>
            <div>
              <span className="font-semibold text-slate-800">Confirmed / Leading Cause:</span>{" "}
              <span className="text-slate-700">
                {summary.confirmed_or_leading_misconception || "N/A"}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-800">SymPy Status:</span>
              <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-indigo-900">
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{summary.sympy_verification_status}</span>
              </span>
            </div>
            {summary.transfer_question && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
                <div className="font-bold text-slate-800">Transfer Check Question</div>
                <MathText text={summary.transfer_question.question} forceMath />
              </div>
            )}
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">Next-Step Recommendations</h2>
          <ul className="space-y-2">
            {summary.recommendations.map((rec, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-slate-700">
                <CheckCircle2 className="h-4 w-4 text-indigo-700 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{rec}</span>
              </li>
            ))}
          </ul>
          <div className="pt-2">
            <div className="text-xs font-bold text-slate-600 uppercase mb-1.5">
              Strategies Attempted
            </div>
            <div className="flex flex-wrap gap-1.5">
              {summary.strategies_attempted.map((s) => (
                <span
                  key={s}
                  className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-900"
                >
                  {s.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          </div>
          {summary.recommended_videos_history && summary.recommended_videos_history.length > 0 && (
            <div className="pt-2 border-t border-slate-100 text-xs text-slate-700 space-y-1">
              <div className="font-bold text-slate-600 uppercase">Smart Learning Rescue</div>
              <p>
                Videos recommended: <strong>{summary.recommended_videos_history.length}</strong> •
                Student-reported watched: <strong>{summary.watched_video_ids?.length || 0}</strong> •
                Post-video checks passed:{" "}
                <strong>
                  {(summary.post_resource_assessments || []).filter((a) => a.passed).length}/
                  {(summary.post_resource_assessments || []).length}
                </strong>
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
