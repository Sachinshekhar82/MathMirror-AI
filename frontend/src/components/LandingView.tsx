import {
  ArrowRight,
  CheckCircle2,
  FlaskConical,
  Upload,
  XCircle,
} from "lucide-react";
import { MathText } from "./MathText";

interface LandingViewProps {
  onStartUpload: () => void;
  onOpenDemoModal: () => void;
  geminiConfigured: boolean;
}

export function LandingView({
  onStartUpload,
  onOpenDemoModal,
  geminiConfigured,
}: LandingViewProps) {
  const steps = [
    {
      num: "1",
      title: "Upload Question & Attempt",
      desc: "Upload separate photos, one combined photo, or type the question with a photo of your work.",
    },
    {
      num: "2",
      title: "Review & Find First Error",
      desc: "Check the transcription and see the exact step where your maths reasoning broke down.",
    },
    {
      num: "3",
      title: "Guided Adaptive Tutoring",
      desc: "Answer one short question at a time. Switch to visuals or simpler problems if stuck.",
    },
    {
      num: "4",
      title: "Prove Understanding",
      desc: "Fix the problem and solve one fresh SymPy-verified question to confirm you've got it.",
    },
  ];

  return (
    <div className="space-y-10 py-2">
      {/* Clean, Focused Hero */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 sm:p-10 shadow-sm">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-7 space-y-5">
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-900">
              <span>Class 10 Maths Tutor</span>
              <span className="text-indigo-400">•</span>
              <span>{geminiConfigured ? "Live AI Ready" : "Real AI + SymPy"}</span>
            </span>

            <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
              Find where your maths thinking broke down—and fix it step by step.
            </h1>

            <p className="text-base text-slate-600 max-w-xl leading-relaxed">
              Instead of dumping the final answer, <strong className="text-slate-900">MathMirror AI</strong> reads
              both your maths question and your handwritten attempt, pinpoints the first mistake, and guides you until
              you can solve a new problem on your own.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={onStartUpload}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 transition-colors"
              >
                <Upload className="h-4 w-4" aria-hidden="true" />
                <span>Upload Question &amp; Solution</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>

              <button
                type="button"
                onClick={onOpenDemoModal}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
              >
                <FlaskConical className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                <span>Try Demo Scenarios</span>
              </button>
            </div>
          </div>

          {/* Simple Example Preview */}
          <div className="lg:col-span-5">
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 space-y-3">
              <div className="flex items-center justify-between text-xs font-semibold text-indigo-950">
                <span>Example: Reasoning X-Ray</span>
                <span className="text-indigo-700">SymPy Checked</span>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800">
                Question: <MathText text="2x + 3(x - 4) = 18" forceMath />
              </div>

              <ol className="space-y-1.5 text-xs">
                <li className="flex items-center justify-between rounded-lg bg-white border border-slate-200 px-3 py-2">
                  <span className="flex items-center gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    <MathText text="2x + 3x - 12 = 18" forceMath />
                  </span>
                  <span className="text-emerald-700 font-medium">Valid</span>
                </li>
                <li className="flex items-center justify-between rounded-lg bg-white border border-slate-200 px-3 py-2">
                  <span className="flex items-center gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                    <MathText text="5x - 12 = 18" forceMath />
                  </span>
                  <span className="text-emerald-700 font-medium">Valid</span>
                </li>
                <li className="flex items-center justify-between rounded-lg bg-rose-50 border border-rose-300 px-3 py-2">
                  <span className="flex items-center gap-2 font-semibold text-rose-950">
                    <XCircle className="h-3.5 w-3.5 text-rose-700" aria-hidden="true" />
                    <MathText text="5x = 6" forceMath />
                  </span>
                  <span className="rounded bg-rose-700 px-2 py-0.5 text-[10px] font-bold text-white">
                    First Error
                  </span>
                </li>
              </ol>

              <p className="text-xs text-slate-600">
                Tutor checks how <code className="font-mono">-12</code> moved across <code className="font-mono">=</code>—adapting if you get stuck.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Simple 4-Step Flow */}
      <section aria-labelledby="how-it-works" className="space-y-4">
        <h2 id="how-it-works" className="text-base font-bold text-slate-900">
          How It Works in 4 Simple Steps
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {steps.map((s) => (
            <div
              key={s.num}
              className="rounded-xl border border-slate-200 bg-white p-4 space-y-1.5"
            >
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-indigo-50 text-xs font-bold text-indigo-700 border border-indigo-200">
                {s.num}
              </span>
              <h3 className="text-sm font-bold text-slate-900">{s.title}</h3>
              <p className="text-xs text-slate-600 leading-relaxed">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
