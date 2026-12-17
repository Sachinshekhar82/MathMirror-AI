import { useEffect, useId, useRef, useState } from "react";
import { FlaskConical, Sparkles, X } from "lucide-react";

interface DemoSelectorModalProps {
  open: boolean;
  geminiConfigured: boolean;
  onClose: () => void;
  onSelectScenario: (
    scenarioId: "scenario_a" | "scenario_b",
    mode: "real_ai" | "offline_demo"
  ) => Promise<void>;
}

export function DemoSelectorModal({
  open,
  geminiConfigured,
  onClose,
  onSelectScenario,
}: DemoSelectorModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [selectedMode, setSelectedMode] = useState<"real_ai" | "offline_demo">(
    geminiConfigured ? "real_ai" : "offline_demo"
  );
  const [loadingId, setLoadingId] = useState<string | null>(null);

  useEffect(() => {
    setSelectedMode(geminiConfigured ? "real_ai" : "offline_demo");
  }, [geminiConfigured]);

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  const handleLaunch = async (scenarioId: "scenario_a" | "scenario_b") => {
    setLoadingId(scenarioId);
    try {
      await onSelectScenario(scenarioId, selectedMode);
      onClose();
    } finally {
      setLoadingId(null);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={onClose}
      className="w-full max-w-2xl rounded-2xl border border-indigo-200 bg-white p-0 shadow-xl backdrop:bg-slate-900/50"
    >
      <div className="p-6 space-y-5">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id={titleId} className="text-xl font-bold text-slate-900">
              Select a Demo Scenario
            </h2>
            <p className="text-sm text-slate-600 mt-1">
              Both scenarios use synthetic handwritten inputs for{" "}
              <code className="font-mono bg-indigo-50 px-1.5 py-0.5 rounded">
                x² − 5x + 6 = 0
              </code>{" "}
              where Step 3 drops <code className="font-mono">x</code> improperly.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close demo selector"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {/* Mode Selector */}
        <fieldset className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2">
          <legend className="text-xs font-semibold uppercase tracking-wide text-slate-700 px-1">
            Execution Mode
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <label
              className={`flex items-start gap-2.5 rounded-lg border p-3 cursor-pointer ${
                selectedMode === "real_ai"
                  ? "border-indigo-600 bg-white"
                  : "border-slate-200 bg-white/60"
              } ${!geminiConfigured ? "opacity-60 cursor-not-allowed" : ""}`}
            >
              <input
                type="radio"
                name="demo-mode"
                value="real_ai"
                disabled={!geminiConfigured}
                checked={selectedMode === "real_ai"}
                onChange={() => setSelectedMode("real_ai")}
                className="mt-0.5"
              />
              <div className="text-xs">
                <div className="font-semibold text-slate-900 flex items-center gap-1">
                  <Sparkles className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
                  <span>Real AI Mode</span>
                </div>
                <p className="text-slate-600 mt-0.5">
                  Prefills demo inputs; all responses run through live Gemini + SymPy + state machine.
                </p>
              </div>
            </label>

            <label
              className={`flex items-start gap-2.5 rounded-lg border p-3 cursor-pointer ${
                selectedMode === "offline_demo"
                  ? "border-amber-600 bg-white"
                  : "border-slate-200 bg-white/60"
              }`}
            >
              <input
                type="radio"
                name="demo-mode"
                value="offline_demo"
                checked={selectedMode === "offline_demo"}
                onChange={() => setSelectedMode("offline_demo")}
                className="mt-0.5"
              />
              <div className="text-xs">
                <div className="font-semibold text-slate-900 flex items-center gap-1">
                  <FlaskConical className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                  <span>Offline Scripted Demo</span>
                </div>
                <p className="text-slate-600 mt-0.5">
                  Works with no API key. Clearly labelled as deterministic scripted output.
                </p>
              </div>
            </label>
          </div>
        </fieldset>

        {/* Scenario Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 flex flex-col justify-between space-y-3">
            <div className="space-y-1.5">
              <span className="inline-block rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                Scenario A • Quick Learner
              </span>
              <h3 className="text-sm font-bold text-slate-900">
                Recognizes Cancellation Error
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Spots the invalid removal of <code className="font-mono">x</code> after a single diagnostic question, factorises{" "}
                <code className="font-mono">(x-2)(x-3)=0</code>, and passes a SymPy-verified transfer check.
              </p>
            </div>
            <button
              type="button"
              onClick={() => handleLaunch("scenario_a")}
              disabled={loadingId !== null}
              className="w-full rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {loadingId === "scenario_a" ? "Loading..." : "Launch Scenario A"}
            </button>
          </div>

          <div className="rounded-xl border border-amber-200 bg-amber-50/40 p-4 flex flex-col justify-between space-y-3">
            <div className="space-y-1.5">
              <span className="inline-block rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                Scenario B • Persistent Confusion
              </span>
              <h3 className="text-sm font-bold text-slate-900">
                Strategy Switching &amp; Escalation
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Fails diagnosis and equation-balancing check; tutor switches to balance-scale analogy &amp; micro-exercises without faking mastery.
              </p>
            </div>
            <button
              type="button"
              onClick={() => handleLaunch("scenario_b")}
              disabled={loadingId !== null}
              className="w-full rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
            >
              {loadingId === "scenario_b" ? "Loading..." : "Launch Scenario B"}
            </button>
          </div>
        </div>
      </div>
    </dialog>
  );
}
