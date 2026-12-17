import { ArrowLeft, CheckCircle2, Circle, GitBranch, Repeat } from "lucide-react";
import type { SessionDetailResponse, TutoringState } from "../types";

interface LearningJourneyViewProps {
  session: SessionDetailResponse | null;
  onBackToTutor: () => void;
}

const ORDERED_STATES: { state: TutoringState; label: string; desc: string }[] = [
  {
    state: "ANALYZING",
    label: "1. Analyzing",
    desc: "Multimodal extraction + SymPy equivalence trace.",
  },
  {
    state: "AWAITING_TRANSCRIPTION_CONFIRMATION",
    label: "2. Transcription Review",
    desc: "Student inspects and edits extracted expressions.",
  },
  {
    state: "DIAGNOSING",
    label: "3. Diagnosing",
    desc: "Diagnostic questioning to test hypotheses vs. slip.",
  },
  {
    state: "GUIDED_LEARNING",
    label: "4. Guided Learning",
    desc: "Adaptive strategy switching (counterexamples, visuals, analogies).",
  },
  {
    state: "PREREQUISITE_REPAIR",
    label: "5. Prerequisite Repair",
    desc: "Simpler micro-exercise isolating foundational concepts.",
  },
  {
    state: "INDEPENDENT_CORRECTION",
    label: "6. Independent Correction",
    desc: "Student fixes original problem; gated by SymPy verification.",
  },
  {
    state: "TRANSFER_CHECK",
    label: "7. Transfer Check",
    desc: "Fresh SymPy-verified problem requiring answer + reasoning.",
  },
  {
    state: "UNDERSTANDING_DEMONSTRATED",
    label: "8A. Understanding Demonstrated",
    desc: "Mastery verified via independent transfer evidence.",
  },
  {
    state: "NEEDS_ADDITIONAL_SUPPORT",
    label: "8B. Additional Support",
    desc: "Scaffolded worked example delivered; human follow-up suggested.",
  },
];

export function LearningJourneyView({
  session,
  onBackToTutor,
}: LearningJourneyViewProps) {
  if (!session) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <p className="text-sm text-slate-600 mx-auto">
          Start a tutoring session to view the learning journey.
        </p>
      </div>
    );
  }

  const visited = new Set<TutoringState>([
    "ANALYZING",
    "AWAITING_TRANSCRIPTION_CONFIRMATION",
    ...session.strategy_timeline.map((t) => t.state),
  ]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Learning Journey &amp; Adaptive Strategy Log
          </h1>
          <p className="text-sm text-slate-600 max-w-2xl">
            Every state transition, strategy switch, and piece of diagnostic evidence captured deterministically during this session.
          </p>
        </div>
        <button
          type="button"
          onClick={onBackToTutor}
          className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-white px-4 py-2 text-sm font-semibold text-indigo-800 hover:bg-indigo-50"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to Tutoring</span>
        </button>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <GitBranch className="h-4 w-4 text-indigo-700" aria-hidden="true" />
          <span>Deterministic State Progression</span>
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {ORDERED_STATES.map((item) => {
            const isCurrent = session.learning_state === item.state;
            const isVisited = visited.has(item.state);
            return (
              <div
                key={item.state}
                className={`rounded-xl border p-3.5 space-y-1 ${
                  isCurrent
                    ? "border-indigo-600 bg-indigo-50 ring-1 ring-indigo-600"
                    : isVisited
                    ? "border-emerald-300 bg-emerald-50/40"
                    : "border-slate-200 bg-slate-50/60 opacity-75"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900">{item.label}</span>
                  {isVisited ? (
                    <CheckCircle2
                      className={`h-4 w-4 ${isCurrent ? "text-indigo-700" : "text-emerald-700"}`}
                      aria-hidden="true"
                    />
                  ) : (
                    <Circle className="h-4 w-4 text-slate-300" aria-hidden="true" />
                  )}
                </div>
                <p className="text-xs text-slate-600">{item.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">Strategy Adaptation Timeline</h2>
          <ol className="space-y-2.5">
            {session.strategy_timeline.map((entry, i) => {
              const prev = i > 0 ? session.strategy_timeline[i - 1] : null;
              const switched = prev && prev.strategy !== entry.strategy;
              return (
                <li
                  key={i}
                  className={`rounded-xl border p-3 space-y-1 text-xs ${
                    switched
                      ? "border-indigo-300 bg-indigo-50/50"
                      : "border-slate-200 bg-slate-50/60"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-indigo-950">
                      Turn {entry.turn_number} • {entry.state.replace(/_/g, " ")}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-white px-2.5 py-0.5 font-semibold text-indigo-800">
                      {switched && <Repeat className="h-3 w-3" aria-hidden="true" />}
                      <span>{entry.strategy.replace(/_/g, " ")}</span>
                    </span>
                  </div>
                  <p className="text-slate-700">{entry.reason}</p>
                </li>
              );
            })}
          </ol>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">Diagnostic Evidence Log</h2>
          {session.reasoning_map.diagnostic_evidence.length === 0 ? (
            <p className="text-xs text-slate-500">
              No student diagnostic responses recorded yet.
            </p>
          ) : (
            <ol className="space-y-2.5">
              {session.reasoning_map.diagnostic_evidence.map((ev, i) => (
                <li
                  key={i}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">Turn {ev.turn_number}</span>
                    <span className="rounded-full border border-slate-300 bg-white px-2 py-0.5 font-semibold text-slate-700">
                      {ev.assessment}
                    </span>
                  </div>
                  <p className="text-slate-800">
                    <strong>Student:</strong> {ev.student_response}
                  </p>
                  <p className="text-slate-600">{ev.interpretation}</p>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </div>
  );
}
