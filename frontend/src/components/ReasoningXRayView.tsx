import {
  AlertCircle,
  ArrowDown,
  CheckCircle2,
  HelpCircle,
  Play,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import type { AnalysisResult } from "../types";
import { MathText } from "./MathText";

interface ReasoningXRayViewProps {
  analysis: AnalysisResult | null;
  onBackToReview: () => void;
  onStartTutoring: () => void;
}

export function ReasoningXRayView({
  analysis,
  onBackToReview,
  onStartTutoring,
}: ReasoningXRayViewProps) {
  if (!analysis) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center space-y-3">
        <h1 className="text-xl font-bold text-slate-900">Reasoning X-Ray</h1>
        <p className="text-sm text-slate-600 mx-auto">
          Upload a solution or select a demo scenario first to inspect the step-by-step X-Ray.
        </p>
        <button
          type="button"
          onClick={onBackToReview}
          className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Go to Upload &amp; Review
        </button>
      </div>
    );
  }

  const sympy = analysis.sympy_report;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reasoning X-Ray</h1>
          <p className="text-sm text-slate-600 max-w-2xl">
            Separates observed step-by-step mathematical divergence from unconfirmed misconception hypotheses before tutoring begins.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onBackToReview}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Edit Transcription
          </button>
          <button
            type="button"
            onClick={onStartTutoring}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Play className="h-4 w-4" aria-hidden="true" />
            <span>Start Diagnostic Tutoring</span>
          </button>
        </div>
      </div>

      {/* Diagnostic Distinction Banner */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl border border-indigo-200 bg-white p-4 shadow-sm space-y-1.5">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Original Problem
          </div>
          <div className="text-lg font-semibold text-slate-900">
            <MathText text={analysis.original_question} forceMath />
          </div>
          {sympy && sympy.expected_solutions.length > 0 && (
            <div className="text-xs text-slate-600">
              SymPy Reference Solutions:{" "}
              <span className="font-mono font-semibold text-indigo-900">
                {sympy.expected_solutions.join(", ")}
              </span>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-4 shadow-sm space-y-1.5">
          <div className="text-xs font-semibold uppercase tracking-wide text-rose-800">
            Observed First Breakdown
          </div>
          <div className="text-lg font-bold text-rose-800">
            {analysis.first_breakdown_step
              ? `Step ${analysis.first_breakdown_step}`
              : "No breakdown detected"}
          </div>
          <p className="text-xs text-slate-700">
            {analysis.first_breakdown_reason || "All steps appear logically equivalent."}
          </p>
        </div>

        <div className="rounded-xl border border-indigo-200 bg-white p-4 shadow-sm space-y-1.5">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            SymPy Symbolic Verification
          </div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-indigo-700" aria-hidden="true" />
            <span className="text-sm font-bold text-slate-900">
              {sympy ? sympy.overall_status.replace(/_/g, " ").toUpperCase() : "UNAVAILABLE"}
            </span>
          </div>
          <p className="text-xs text-slate-600">
            {sympy?.notes || "Symbolic verification unavailable for this problem."}
          </p>
        </div>
      </div>

      {/* Connected X-Ray Reasoning Spine */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold text-slate-900">
            Step-by-Step Equivalence Trace
          </h2>
          <span className="text-xs text-slate-500">
            Each transition is compared against the preceding valid line
          </span>
        </div>

        <ol className="space-y-3">
          {analysis.reasoning_steps.map((step, idx) => {
            const isFirst = analysis.first_breakdown_step === step.step_number;
            const isDownstream =
              analysis.first_breakdown_step !== null &&
              step.step_number > analysis.first_breakdown_step;
            const sv = sympy?.step_verifications.find(
              (s) => s.step_number === step.step_number
            );

            return (
              <li key={step.step_number} className="space-y-2">
                {idx > 0 && (
                  <div className="flex items-center gap-2 pl-4 text-[11px] text-slate-500">
                    <ArrowDown
                      className={`h-3.5 w-3.5 ${
                        isFirst ? "text-rose-600" : "text-slate-400"
                      }`}
                      aria-hidden="true"
                    />
                    <span>
                      {isFirst
                        ? "Equivalence breaks here"
                        : isDownstream
                        ? "Carried forward from earlier breakdown"
                        : "Equivalent transformation"}
                    </span>
                  </div>
                )}

                <div
                  className={`rounded-xl border p-4 ${
                    isFirst
                      ? "border-2 border-rose-400 bg-rose-50/70"
                      : step.status === "correct"
                      ? "border-emerald-200 bg-emerald-50/30"
                      : step.status === "incorrect"
                      ? "border-rose-200 bg-rose-50/30"
                      : "border-amber-200 bg-amber-50/40"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      {step.status === "correct" && (
                        <CheckCircle2 className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                      )}
                      {step.status === "incorrect" && (
                        <XCircle className="h-4 w-4 text-rose-700" aria-hidden="true" />
                      )}
                      {step.status === "uncertain" && (
                        <HelpCircle className="h-4 w-4 text-amber-700" aria-hidden="true" />
                      )}
                      <span className="text-sm font-bold text-slate-900">
                        Step {step.step_number}
                      </span>
                      {isFirst && (
                        <span className="rounded-full bg-rose-700 px-2.5 py-0.5 text-[11px] font-bold text-white">
                          First Reasoning Breakdown
                        </span>
                      )}
                      {isDownstream && (
                        <span className="rounded-full border border-rose-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-rose-800">
                          Downstream Consequence
                        </span>
                      )}
                    </div>
                    <span className="text-xs font-medium text-slate-500">
                      OCR Confidence: {Math.round(step.confidence * 100)}%
                    </span>
                  </div>

                  <div className="mt-2.5 text-base font-semibold text-slate-900">
                    <MathText text={step.expression} forceMath />
                  </div>
                  {step.explanation && (
                    <p className="mt-1 text-xs text-slate-600">{step.explanation}</p>
                  )}
                  {step.verification_note && (
                    <p className="mt-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-indigo-950">
                      {step.verification_note}
                    </p>
                  )}
                  {sv && sv.domain_warnings.length > 0 && (
                    <p className="mt-1.5 text-xs font-medium text-amber-900">
                      {sv.domain_warnings.join(" ")}
                    </p>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </section>

      {/* Inferred Misconception Hypotheses vs. Alternatives */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-bold text-slate-900">
              Candidate Misconception Hypotheses
            </h2>
            <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-800">
              Unconfirmed
            </span>
          </div>
          <p className="text-xs text-slate-500">
            Treated strictly as testable hypotheses until the student&apos;s diagnostic response provides evidence.
          </p>
          {analysis.potential_misconceptions.length === 0 ? (
            <p className="text-sm text-slate-500">No misconception hypotheses generated.</p>
          ) : (
            <ul className="space-y-2.5">
              {analysis.potential_misconceptions.map((h) => (
                <li
                  key={h.id}
                  className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-3 space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-indigo-900 uppercase">
                      {h.category.replace(/_/g, " ")}
                    </span>
                    <span className="rounded-full border border-indigo-200 bg-white px-2 py-0.5 text-[11px] font-medium text-indigo-800">
                      {h.evidence_status} ({Math.round(h.confidence * 100)}%)
                    </span>
                  </div>
                  <p className="text-xs text-slate-700">{h.description}</p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">
            Alternative Interpretations &amp; Prerequisites
          </h2>
          <div className="space-y-3 text-xs">
            <div>
              <h3 className="font-semibold text-slate-800 mb-1">
                Alternative Valid Interpretations
              </h3>
              {analysis.alternative_interpretations.length === 0 ? (
                <p className="text-slate-500">None flagged.</p>
              ) : (
                <ul className="list-disc pl-4 space-y-1 text-slate-700">
                  {analysis.alternative_interpretations.map((alt, i) => (
                    <li key={i}>{alt}</li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <h3 className="font-semibold text-slate-800 mb-1">
                Missing Prerequisite Concepts
              </h3>
              {analysis.missing_prerequisites.length === 0 ? (
                <p className="text-slate-500">None flagged.</p>
              ) : (
                <ul className="space-y-1.5">
                  {analysis.missing_prerequisites.map((pre, i) => (
                    <li
                      key={i}
                      className="flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-amber-950 font-medium"
                    >
                      <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      <span>{pre}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
