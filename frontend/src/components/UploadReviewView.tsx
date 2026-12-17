import { useEffect, useId, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ImagePlus,
  Keyboard,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  ScanSearch,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { analyzeSubmission, reverifySteps } from "../api";
import type { AnalysisResult, ReasoningStep, UploadMode } from "../types";
import { MathText } from "./MathText";

export interface UploadedPreviews {
  questionUrl: string | null;
  solutionUrl: string | null;
  combinedUrl: string | null;
}

interface UploadReviewViewProps {
  analysis: AnalysisResult | null;
  previews: UploadedPreviews;
  demoScenarioId: "scenario_a" | "scenario_b" | null;
  onAnalysisReady: (result: AnalysisResult, previews: UploadedPreviews) => void;
  onClearAnalysis: () => void;
  onConfirmAndStart: (editedAnalysis: AnalysisResult) => Promise<void>;
  onOpenXRay: () => void;
  onOpenDemoModal: () => void;
}

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ALLOWED_TYPES = new Set([
  "image/png",
  "image/jpeg",
  "image/jpg",
  "image/webp",
  "image/x-png",
  "image/pjpeg",
]);
const ALLOWED_EXT_RE = /\.(png|jpe?g|webp)$/i;

function isSupportedImageFile(file: File): boolean {
  const mime = (file.type || "").toLowerCase().trim();
  if (mime) {
    return ALLOWED_TYPES.has(mime);
  }
  return ALLOWED_EXT_RE.test(file.name || "");
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

interface ImageDropCardProps {
  title: string;
  hint: string;
  file: File | null;
  previewUrl: string | null;
  onSelectFile: (file: File | null) => void;
  onValidationError: (msg: string) => void;
}

function ImageDropCard({
  title,
  hint,
  file,
  previewUrl,
  onSelectFile,
  onValidationError,
}: ImageDropCardProps) {
  const inputId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const validateAndSet = (picked: File | null) => {
    if (!picked) return;
    if (!isSupportedImageFile(picked)) {
      onValidationError(`Unsupported file for "${title}". Please upload PNG, JPG, or WEBP.`);
      return;
    }
    if (picked.size === 0 || picked.size > MAX_FILE_BYTES) {
      onValidationError(`"${title}" must be under 10 MB.`);
      return;
    }
    onSelectFile(picked);
  };

  const openPicker = () => {
    fileInputRef.current?.click();
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
      <div>
        <h3 className="text-sm font-bold text-slate-900">{title}</h3>
        <p className="text-xs text-slate-500">{hint}</p>
      </div>

      <input
        ref={fileInputRef}
        id={inputId}
        type="file"
        accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
        className="hidden"
        onChange={(e) => {
          validateAndSet(e.target.files?.[0] ?? null);
          e.target.value = "";
        }}
      />

      {!previewUrl ? (
        <div
          role="button"
          tabIndex={0}
          aria-label={`Upload ${title}`}
          onClick={openPicker}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              openPicker();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDragging(false);
            validateAndSet(e.dataTransfer.files?.[0] ?? null);
          }}
          className={`cursor-pointer rounded-xl border-2 border-dashed p-5 text-center space-y-2 transition-colors ${
            isDragging ? "border-indigo-600 bg-indigo-50" : "border-slate-300 bg-slate-50/50 hover:border-indigo-400"
          }`}
        >
          <Upload className="h-6 w-6 text-indigo-600 mx-auto" aria-hidden="true" />
          <p className="text-xs text-slate-600 mx-auto">Click or drop PNG, JPG, or WEBP (max 10 MB)</p>
          <div>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                openPicker();
              }}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <ImagePlus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Choose Photo</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          <div className="aspect-[4/3] w-full rounded-lg border border-slate-200 bg-slate-50 overflow-hidden flex items-center justify-center p-2">
            <img
              src={previewUrl}
              alt={`${title} preview`}
              className="max-h-full max-w-full object-contain"
            />
          </div>
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="text-slate-600 truncate">
              {file ? `${file.name} (${formatBytes(file.size)})` : "Uploaded photo"}
            </span>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={openPicker}
                className="cursor-pointer font-semibold text-indigo-700 hover:underline"
              >
                Replace
              </button>
              <button
                type="button"
                onClick={() => onSelectFile(null)}
                className="font-semibold text-rose-700 hover:underline"
              >
                Remove
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function UploadReviewView({
  analysis,
  previews,
  demoScenarioId,
  onAnalysisReady,
  onClearAnalysis,
  onConfirmAndStart,
  onOpenXRay,
  onOpenDemoModal,
}: UploadReviewViewProps) {
  const typedQuestionId = useId();
  const questionInputId = useId();
  const rawInputId = useId();
  const confirmMismatchId = useId();

  const [uploadMode, setUploadMode] = useState<UploadMode>("separate");
  const [questionFile, setQuestionFile] = useState<File | null>(null);
  const [solutionFile, setSolutionFile] = useState<File | null>(null);
  const [combinedFile, setCombinedFile] = useState<File | null>(null);
  const [localPreviews, setLocalPreviews] = useState<UploadedPreviews>(previews);
  const [typedQuestion, setTypedQuestion] = useState("");
  const [showRawText, setShowRawText] = useState(false);

  const prevAnalysisRef = useRef<AnalysisResult | null>(analysis);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [mismatchConfirmed, setMismatchConfirmed] = useState(false);

  useEffect(() => {
    const hadAnalysis = prevAnalysisRef.current !== null;
    prevAnalysisRef.current = analysis;
    if (demoScenarioId && previews.combinedUrl) {
      setUploadMode("combined");
      setLocalPreviews(previews);
      setQuestionFile(null);
      setSolutionFile(null);
      setCombinedFile(null);
      setErrorMsg(null);
      setMismatchConfirmed(false);
    } else if (hadAnalysis && !analysis) {
      setLocalPreviews({ questionUrl: null, solutionUrl: null, combinedUrl: null });
      setQuestionFile(null);
      setSolutionFile(null);
      setCombinedFile(null);
      setTypedQuestion("");
      setErrorMsg(null);
      setMismatchConfirmed(false);
    }
  }, [demoScenarioId, previews, analysis]);

  const setFileAndUrl = (kind: "question" | "solution" | "combined", file: File | null) => {
    setErrorMsg(null);
    const nextUrl = file ? URL.createObjectURL(file) : null;
    if (kind === "question") {
      setQuestionFile(file);
      setLocalPreviews((p) => ({ ...p, questionUrl: nextUrl }));
    } else if (kind === "solution") {
      setSolutionFile(file);
      setLocalPreviews((p) => ({ ...p, solutionUrl: nextUrl }));
    } else {
      setCombinedFile(file);
      setLocalPreviews((p) => ({ ...p, combinedUrl: nextUrl }));
    }
  };

  const canAnalyze =
    !isAnalyzing &&
    ((uploadMode === "separate" && Boolean(questionFile) && Boolean(solutionFile)) ||
      (uploadMode === "combined" && Boolean(combinedFile)) ||
      (uploadMode === "typed_question" &&
        typedQuestion.trim().length > 0 &&
        Boolean(solutionFile)));

  const handleAnalyze = async () => {
    if (!canAnalyze) return;
    setIsAnalyzing(true);
    setErrorMsg(null);
    setMismatchConfirmed(false);
    try {
      const result = await analyzeSubmission({
        uploadMode,
        questionImage: questionFile,
        solutionImage: solutionFile,
        combinedImage: combinedFile,
        questionText: typedQuestion,
      });
      const activePreviews: UploadedPreviews =
        uploadMode === "separate"
          ? { questionUrl: localPreviews.questionUrl, solutionUrl: localPreviews.solutionUrl, combinedUrl: null }
          : uploadMode === "typed_question"
          ? { questionUrl: null, solutionUrl: localPreviews.solutionUrl, combinedUrl: null }
          : { questionUrl: null, solutionUrl: null, combinedUrl: localPreviews.combinedUrl };
      onAnalysisReady(result, activePreviews);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to analyze submission.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const updateField = <K extends keyof AnalysisResult>(key: K, value: AnalysisResult[K]) => {
    if (!analysis) return;
    onAnalysisReady({ ...analysis, [key]: value }, previews);
  };

  const updateStep = (idx: number, patch: Partial<ReasoningStep>) => {
    if (!analysis) return;
    updateField(
      "reasoning_steps",
      analysis.reasoning_steps.map((s, i) => (i === idx ? { ...s, ...patch } : s))
    );
  };

  const addStep = () => {
    if (!analysis) return;
    const nextNum =
      analysis.reasoning_steps.length > 0
        ? Math.max(...analysis.reasoning_steps.map((s) => s.step_number)) + 1
        : 1;
    updateField("reasoning_steps", [
      ...analysis.reasoning_steps,
      {
        step_number: nextNum,
        expression: "",
        explanation: "",
        status: "uncertain",
        verification_note: "",
        confidence: 0.7,
      },
    ]);
  };

  const removeStep = (idx: number) => {
    if (!analysis) return;
    updateField(
      "reasoning_steps",
      analysis.reasoning_steps
        .filter((_, i) => i !== idx)
        .map((s, i) => ({ ...s, step_number: i + 1 }))
    );
  };

  const handleReverify = async () => {
    if (!analysis) return;
    setIsVerifying(true);
    setErrorMsg(null);
    try {
      const cleaned = analysis.reasoning_steps.filter((s) => s.expression.trim().length > 0);
      const res = await reverifySteps(analysis.original_question, cleaned);
      onAnalysisReady(
        {
          ...analysis,
          reasoning_steps: res.reasoning_steps,
          sympy_report: res.sympy_report,
          first_breakdown_step: res.first_breakdown_step,
          first_breakdown_reason: res.first_breakdown_reason,
          analysis_source: "manual_or_reverified",
        },
        previews
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "SymPy reverification failed.");
    } finally {
      setIsVerifying(false);
    }
  };

  const needsExplicitConfirm = Boolean(
    analysis && (analysis.question_solution_match === "unrelated" || analysis.clarification_needed)
  );

  const handleConfirm = async () => {
    if (!analysis) return;
    if (needsExplicitConfirm && !mismatchConfirmed) {
      setErrorMsg("Please confirm the warning above or replace your photo(s) before starting.");
      return;
    }
    setIsStarting(true);
    setErrorMsg(null);
    try {
      await onConfirmAndStart(analysis);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to start tutoring.");
    } finally {
      setIsStarting(false);
    }
  };

  // STAGE A: Clean, single-focus Upload Screen when no analysis exists yet
  if (!analysis) {
    const tabs: { id: UploadMode; label: string; icon: typeof Layers }[] = [
      { id: "separate", label: "Separate Photos", icon: Layers },
      { id: "combined", label: "Combined Photo", icon: ImagePlus },
      { id: "typed_question", label: "Type Question", icon: Keyboard },
    ];

    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Upload Question &amp; Solution</h1>
            <p className="text-sm text-slate-600">
              Choose how you want to share the maths question and your handwritten work.
            </p>
          </div>
          <button
            type="button"
            onClick={onOpenDemoModal}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Try Demo Instead
          </button>
        </div>

        {errorMsg && (
          <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 p-3.5 text-sm text-rose-900 flex items-center justify-between gap-2">
            <span>{errorMsg}</span>
            {canAnalyze && (
              <button
                type="button"
                onClick={() => void handleAnalyze()}
                className="rounded-lg bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-800"
              >
                Retry
              </button>
            )}
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-sm space-y-5">
          {/* Mode Selector */}
          <div role="tablist" aria-label="Upload mode" className="grid grid-cols-3 gap-2 rounded-xl bg-slate-100 p-1">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = uploadMode === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => {
                    setUploadMode(tab.id);
                    setErrorMsg(null);
                  }}
                  className={`flex items-center justify-center gap-1.5 rounded-lg py-2 px-2 text-xs font-semibold transition-colors ${
                    active ? "bg-white text-indigo-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          {uploadMode === "separate" && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <ImageDropCard
                key="separate-question"
                title="1. Question Photo"
                hint="Photo of the original maths problem"
                file={questionFile}
                previewUrl={localPreviews.questionUrl}
                onSelectFile={(f) => setFileAndUrl("question", f)}
                onValidationError={setErrorMsg}
              />
              <ImageDropCard
                key="separate-solution"
                title="2. Attempted Solution"
                hint="Photo of your handwritten steps"
                file={solutionFile}
                previewUrl={localPreviews.solutionUrl}
                onSelectFile={(f) => setFileAndUrl("solution", f)}
                onValidationError={setErrorMsg}
              />
            </div>
          )}

          {uploadMode === "combined" && (
            <ImageDropCard
              key="combined-photo"
              title="Question & Attempted Solution Photo"
              hint="One photo showing both the question and your handwritten attempt"
              file={combinedFile}
              previewUrl={localPreviews.combinedUrl}
              onSelectFile={(f) => setFileAndUrl("combined", f)}
              onValidationError={setErrorMsg}
            />
          )}

          {uploadMode === "typed_question" && (
            <div className="space-y-4">
              <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-2">
                <label htmlFor={typedQuestionId} className="block text-sm font-bold text-slate-900">
                  1. Original Maths Question
                </label>
                <input
                  id={typedQuestionId}
                  type="text"
                  value={typedQuestion}
                  onChange={(e) => setTypedQuestion(e.target.value)}
                  placeholder="e.g. x^2 - 5x + 6 = 0"
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-mono focus:border-indigo-600"
                />
                {typedQuestion.trim() && (
                  <div className="text-xs text-slate-700 pt-1">
                    Preview: <MathText text={typedQuestion} forceMath />
                  </div>
                )}
              </div>
              <ImageDropCard
                key="typed-solution"
                title="2. Attempted Solution"
                hint="Photo of your handwritten steps"
                file={solutionFile}
                previewUrl={localPreviews.solutionUrl}
                onSelectFile={(f) => setFileAndUrl("solution", f)}
                onValidationError={setErrorMsg}
              />
            </div>
          )}

          <button
            type="button"
            onClick={() => void handleAnalyze()}
            disabled={!canAnalyze}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            {isAnalyzing ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-4 w-4" aria-hidden="true" />
            )}
            <span>{isAnalyzing ? "Analysing Reasoning..." : "Analyse My Reasoning"}</span>
          </button>

          {isAnalyzing && (
            <div role="status" aria-live="polite" className="text-center text-xs text-indigo-800 font-medium">
              Extracting question &amp; steps, checking equivalence with SymPy, and identifying the first breakdown...
            </div>
          )}

          <p className="text-[11px] text-slate-500 text-center mx-auto">
            Images are validated in-memory (PNG/JPG/WEBP, max 10 MB), sent to the configured Gemini API, and never permanently stored.
          </p>
        </div>
      </div>
    );
  }

  // STAGE B: Clean Transcription Review once analysis is ready
  const previewList = [
    previews.questionUrl ? { label: "Question", url: previews.questionUrl } : null,
    previews.solutionUrl ? { label: "Attempted Solution", url: previews.solutionUrl } : null,
    previews.combinedUrl ? { label: "Question & Attempt", url: previews.combinedUrl } : null,
  ].filter((x): x is { label: string; url: string } => x !== null);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <button
            type="button"
            onClick={() => {
              onClearAnalysis();
              setErrorMsg(null);
            }}
            className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline mb-1"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Upload different photos</span>
          </button>
          <h1 className="text-2xl font-bold text-slate-900">Check Extracted Maths</h1>
          <p className="text-sm text-slate-600">
            Fix any misread symbols below before tutoring starts.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-900">
            Real AI + SymPy
          </span>
          <button
            type="button"
            onClick={onOpenXRay}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <ScanSearch className="h-3.5 w-3.5 text-indigo-700" aria-hidden="true" />
            <span>View X-Ray</span>
          </button>
        </div>
      </div>

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-rose-300 bg-rose-50 p-3.5 text-sm text-rose-900">
          {errorMsg}
        </div>
      )}

      {(analysis.question_solution_match === "unrelated" || analysis.clarification_needed) && (
        <div role="alert" className="rounded-xl border-2 border-amber-400 bg-amber-50 p-4 text-xs text-amber-950 space-y-2">
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" aria-hidden="true" />
            <div>
              <p className="font-bold text-sm">
                {analysis.question_solution_match === "unrelated"
                  ? "Question & Attempted Solution Appear Unrelated"
                  : "Please Check Unclear Details"}
              </p>
              <p>{analysis.mismatch_reason || analysis.clarification_prompt}</p>
            </div>
          </div>
          <label htmlFor={confirmMismatchId} className="inline-flex items-center gap-2 font-semibold cursor-pointer">
            <input
              id={confirmMismatchId}
              type="checkbox"
              checked={mismatchConfirmed}
              onChange={(e) => setMismatchConfirmed(e.target.checked)}
            />
            <span>I reviewed the transcription and want to continue</span>
          </label>
        </div>
      )}

      {analysis.transcription_uncertainty.has_uncertainty && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950 flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>
            <strong>Uncertain handwriting:</strong> {analysis.transcription_uncertainty.notes}
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Compact Photo Reference & First Breakdown Summary */}
        <div className="lg:col-span-4 space-y-4">
          {previewList.map((item) => (
            <figure key={item.label} className="rounded-xl border border-slate-200 bg-white p-3 space-y-1.5">
              <figcaption className="text-xs font-semibold text-slate-700">{item.label}</figcaption>
              <div className="aspect-[4/3] w-full rounded-lg bg-slate-50 overflow-hidden flex items-center justify-center p-1">
                <img src={item.url} alt={item.label} className="max-h-full max-w-full object-contain" />
              </div>
            </figure>
          ))}

          <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 text-xs space-y-1">
            <div className="font-bold text-indigo-950">Quick Diagnostic Preview</div>
            <p className="text-slate-700">
              {analysis.first_breakdown_step
                ? `First error detected at Step ${analysis.first_breakdown_step}.`
                : "No breakdown detected yet."}
            </p>
            {analysis.first_breakdown_reason && (
              <p className="text-slate-600">{analysis.first_breakdown_reason}</p>
            )}
          </div>
        </div>

        {/* Right: Clean Editable Question + Steps */}
        <div className="lg:col-span-8 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-5">
          {/* Original Question */}
          <div className="space-y-1.5">
            <label htmlFor={questionInputId} className="block text-xs font-bold uppercase tracking-wide text-slate-700">
              Original Maths Question
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 items-center">
              <input
                id={questionInputId}
                type="text"
                value={analysis.original_question}
                onChange={(e) => updateField("original_question", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:border-indigo-600"
              />
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm overflow-x-auto">
                <MathText text={analysis.original_question} forceMath />
              </div>
            </div>
          </div>

          {/* Attempted Solution Steps */}
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wide text-slate-700">
                Student&apos;s Attempted Steps ({analysis.reasoning_steps.length})
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowRawText((v) => !v)}
                  className="text-xs font-medium text-slate-600 hover:text-indigo-700"
                >
                  {showRawText ? "Hide raw text" : "Edit raw text"}
                </button>
                <button
                  type="button"
                  onClick={addStep}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Add Step</span>
                </button>
              </div>
            </div>

            {showRawText && (
              <div>
                <label htmlFor={rawInputId} className="visually-hidden">
                  Raw handwritten transcript
                </label>
                <textarea
                  id={rawInputId}
                  rows={3}
                  value={analysis.student_solution_raw}
                  onChange={(e) => updateField("student_solution_raw", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono"
                />
              </div>
            )}

            <div className="space-y-2">
              {analysis.reasoning_steps.map((step, idx) => {
                const isFirst = analysis.first_breakdown_step === step.step_number;
                return (
                  <div
                    key={idx}
                    className={`rounded-xl border p-3 flex flex-col sm:flex-row sm:items-center gap-2.5 ${
                      isFirst ? "border-rose-300 bg-rose-50/50" : "border-slate-200 bg-slate-50/40"
                    }`}
                  >
                    <div className="flex items-center gap-2 sm:w-24 shrink-0">
                      <span className="text-xs font-bold text-slate-800">Step {step.step_number}</span>
                      {isFirst && (
                        <span className="rounded bg-rose-700 px-1.5 py-0.5 text-[10px] font-bold text-white">
                          Error
                        </span>
                      )}
                    </div>

                    <div className="flex-1 min-w-0">
                      <label htmlFor={`step-expr-${idx}`} className="visually-hidden">
                        Step {step.step_number} expression
                      </label>
                      <input
                        id={`step-expr-${idx}`}
                        type="text"
                        value={step.expression}
                        onChange={(e) => updateStep(idx, { expression: e.target.value })}
                        className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono"
                      />
                    </div>

                    <div className="sm:w-36 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs overflow-x-auto">
                      {step.expression.trim() ? <MathText text={step.expression} forceMath /> : "—"}
                    </div>

                    <button
                      type="button"
                      onClick={() => removeStep(idx)}
                      aria-label={`Remove step ${step.step_number}`}
                      className="self-end sm:self-center p-1 text-slate-400 hover:text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleReverify}
                disabled={isVerifying}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50"
              >
                {isVerifying ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>Re-check with SymPy</span>
              </button>
            </div>

            <button
              type="button"
              onClick={handleConfirm}
              disabled={isStarting || (needsExplicitConfirm && !mismatchConfirmed)}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {isStarting ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              )}
              <span>Confirm &amp; Start Tutoring</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
