import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  ExternalLink,
  Globe,
  Info,
  PlayCircle,
  RefreshCw,
  SkipForward,
  Sparkles,
  Video,
  X,
} from "lucide-react";
import type {
  LearningLanguage,
  RecommendationResponse,
  RecommendedVideo,
  TutoringState,
} from "../types";

interface LearningRescuePanelProps {
  learningState: TutoringState;
  rescue: RecommendationResponse | null;
  preferredLanguage: LearningLanguage;
  isLoading: boolean;
  errorMsg: string | null;
  onLanguageChange: (language: LearningLanguage) => void;
  onRefreshResources: (language: LearningLanguage, solveOriginal?: boolean) => Promise<void>;
  onMarkWatched: (videoId: string) => Promise<void>;
  onContinueWithTutor: () => Promise<void>;
  onSkipRecommendations: () => Promise<void>;
}

const VALID_YT_ID = /^[A-Za-z0-9_-]{6,20}$/;

const TYPE_LABELS: Record<RecommendedVideo["recommendation_type"], string> = {
  prerequisite_concept: "Concept Builder",
  visual_explanation: "Visual Learner",
  similar_problem: "Practice Guide",
  original_problem_solution: "Worked Example",
};

const DIFFICULTY_LABELS: Record<RecommendedVideo["difficulty_estimate"], string> = {
  beginner: "Beginner Friendly",
  intermediate: "Intermediate",
  class_10_standard: "Class 10 Standard",
};

const LANGUAGES: { id: LearningLanguage; label: string }[] = [
  { id: "english", label: "English" },
  { id: "hindi", label: "Hindi" },
  { id: "hinglish", label: "Hinglish" },
];

export function LearningRescuePanel({
  learningState,
  rescue,
  preferredLanguage,
  isLoading,
  errorMsg,
  onLanguageChange,
  onRefreshResources,
  onMarkWatched,
  onContinueWithTutor,
  onSkipRecommendations,
}: LearningRescuePanelProps) {
  const [selectedVideo, setSelectedVideo] = useState<RecommendedVideo | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  const safeVideoId =
    selectedVideo && VALID_YT_ID.test(selectedVideo.video_id)
      ? selectedVideo.video_id
      : null;

  const runAction = async (fn: () => Promise<void>) => {
    setActionBusy(true);
    try {
      await fn();
    } finally {
      setActionBusy(false);
    }
  };

  const activeWatchUrl =
    safeVideoId !== null
      ? `https://www.youtube.com/watch?v=${encodeURIComponent(safeVideoId)}`
      : null;

  return (
    <section
      aria-label="Smart Learning Rescue video recommendations"
      className="rounded-2xl border border-indigo-200 bg-white p-4 sm:p-5 shadow-sm space-y-4"
    >
      {/* Header & Supportive Framing */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-3.5">
        <div className="space-y-1 max-w-2xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-2.5 py-0.5 text-[11px] font-semibold text-white">
              <Sparkles className="h-3 w-3" aria-hidden="true" />
              <span>Smart Learning Rescue</span>
            </span>
            <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-800">
              {learningState.replace(/_/g, " ")}
            </span>
          </div>
          <p className="text-sm font-semibold text-slate-900 pt-1">
            {rescue?.support_message ||
              "Let's try learning this concept in a different way. I've found some videos that may help you understand the rule behind this step."}
          </p>
          {rescue && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600 pt-0.5">
              <span>
                <strong className="text-slate-800">Concept focus:</strong>{" "}
                {rescue.missing_prerequisite}
              </span>
              <span>
                <strong className="text-slate-800">Why triggered:</strong>{" "}
                {rescue.trigger_reason}
              </span>
            </div>
          )}
        </div>

        {/* Language Personalization */}
        <div className="flex flex-col items-start sm:items-end gap-1">
          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600">
            <Globe className="h-3 w-3 text-indigo-600" aria-hidden="true" />
            <span>Explanation Language</span>
          </span>
          <div
            role="group"
            aria-label="Preferred video explanation language"
            className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-0.5"
          >
            {LANGUAGES.map((lang) => {
              const active = preferredLanguage === lang.id;
              return (
                <button
                  key={lang.id}
                  type="button"
                  disabled={isLoading || actionBusy}
                  onClick={() => {
                    onLanguageChange(lang.id);
                    void onRefreshResources(lang.id);
                  }}
                  aria-pressed={active}
                  className={`rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-indigo-600 text-white"
                      : "text-slate-700 hover:bg-white"
                  }`}
                >
                  {lang.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Loading Skeleton */}
      {isLoading && (
        <div role="status" aria-live="polite" className="space-y-3">
          <div className="text-xs font-medium text-indigo-800 flex items-center gap-2">
            <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            <span>Generating concept-targeted queries and ranking real YouTube videos...</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2.5 animate-pulse"
              >
                <div className="h-28 w-full rounded-lg bg-slate-200" />
                <div className="h-3.5 w-3/4 rounded bg-slate-200" />
                <div className="h-3 w-1/2 rounded bg-slate-200" />
                <div className="h-8 w-full rounded-lg bg-slate-200" />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Controlled Error State */}
      {!isLoading && (errorMsg || rescue?.error_message) && (
        <div
          role="alert"
          className="rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-start gap-2 max-w-2xl">
            <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-0.5">
              <div className="font-semibold">Video search note</div>
              <p>{errorMsg || rescue?.error_message}</p>
            </div>
          </div>
          <button
            type="button"
            disabled={isLoading || actionBusy}
            onClick={() => void onRefreshResources(preferredLanguage)}
            className="inline-flex items-center gap-1 rounded-lg border border-amber-400 bg-white px-3 py-1.5 text-xs font-semibold text-amber-950 hover:bg-amber-100"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry Search</span>
          </button>
        </div>
      )}

      {/* Safe Fallback YouTube Search Links when live YouTube Data API results are unavailable */}
      {!isLoading &&
        rescue &&
        rescue.recommendations.length === 0 &&
        rescue.fallback_search_links &&
        rescue.fallback_search_links.length > 0 && (
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold text-indigo-950">
                Fallback YouTube Search Links (Live API metadata unavailable)
              </span>
              <span className="text-[11px] text-slate-600">
                Generated strictly for your missing prerequisite
              </span>
            </div>
            <ul className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
              {rescue.fallback_search_links.map((item, idx) => (
                <li
                  key={idx}
                  className="rounded-lg border border-slate-200 bg-white p-2.5 flex flex-col justify-between gap-2 text-xs"
                >
                  <div className="space-y-1">
                    <div className="font-semibold text-slate-900">{item.label}</div>
                    <p className="text-[11px] text-slate-600">{item.purpose}</p>
                    <p className="text-[10px] font-mono text-slate-500 break-words">
                      &ldquo;{item.query}&rdquo;
                    </p>
                  </div>
                  <a
                    href={item.search_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center justify-center gap-1 rounded-lg border border-indigo-300 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-semibold text-indigo-900 hover:bg-indigo-100"
                  >
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                    <span>Search on YouTube</span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}

      {/* Embedded Privacy-Enhanced Video Player (never autoplays) */}
      {selectedVideo && safeVideoId && (
        <div className="rounded-xl border border-indigo-200 bg-slate-50 p-3.5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wide text-indigo-700">
                Selected Video • {TYPE_LABELS[selectedVideo.recommendation_type]}
              </span>
              <h3 className="text-sm font-bold text-slate-900">{selectedVideo.title}</h3>
            </div>
            <div className="flex items-center gap-2">
              {activeWatchUrl && (
                <a
                  href={activeWatchUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  <span>Open on YouTube</span>
                </a>
              )}
              <button
                type="button"
                onClick={() => setSelectedVideo(null)}
                aria-label="Close video player"
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-200"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          {selectedVideo.embeddable ? (
            <div className="aspect-video w-full overflow-hidden rounded-lg border border-slate-200 bg-slate-900">
              <iframe
                title={selectedVideo.title}
                src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(
                  safeVideoId
                )}?rel=0&autoplay=0`}
                className="h-full w-full"
                allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            </div>
          ) : (
            <div className="rounded-lg border border-slate-200 bg-white p-4 text-xs text-slate-700 flex flex-wrap items-center justify-between gap-2">
              <span>This uploader disabled embedded playback. Open the official YouTube page to watch safely.</span>
              {activeWatchUrl && (
                <a
                  href={activeWatchUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-700"
                >
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Watch on YouTube</span>
                </a>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <span className="text-[11px] text-slate-600">
              After watching, click below for a short check to verify the concept before returning to your problem.
            </span>
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => void runAction(() => onMarkWatched(safeVideoId))}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
              <span>I&apos;ve Watched the Video</span>
            </button>
          </div>
        </div>
      )}

      {/* Video Cards */}
      {!isLoading && rescue && rescue.recommendations.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
          {rescue.recommendations.map((video) => {
            const validId = VALID_YT_ID.test(video.video_id);
            const watchHref = validId
              ? `https://www.youtube.com/watch?v=${encodeURIComponent(video.video_id)}`
              : "#";
            const isSelected = selectedVideo?.video_id === video.video_id;

            return (
              <article
                key={video.video_id}
                className={`rounded-xl border p-3 flex flex-col justify-between gap-3 transition-colors ${
                  isSelected
                    ? "border-indigo-600 bg-indigo-50/40"
                    : "border-slate-200 bg-white hover:border-indigo-300"
                }`}
              >
                <div className="space-y-2.5">
                  <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-slate-100 aspect-video">
                    {video.thumbnail_url ? (
                      <img
                        src={video.thumbnail_url}
                        alt={`Thumbnail for ${video.title}`}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="h-full w-full flex items-center justify-center text-slate-400">
                        <Video className="h-8 w-8" aria-hidden="true" />
                      </div>
                    )}
                    <span className="absolute bottom-1.5 right-1.5 inline-flex items-center gap-1 rounded bg-slate-900/85 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                      <Clock className="h-2.5 w-2.5" aria-hidden="true" />
                      <span>{video.duration_display}</span>
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                      {TYPE_LABELS[video.recommendation_type]}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                      {DIFFICULTY_LABELS[video.difficulty_estimate]}
                    </span>
                  </div>

                  <h3 className="text-xs font-bold text-slate-900 line-clamp-2 leading-snug">
                    {video.title}
                  </h3>
                  <div className="text-[11px] font-medium text-slate-600">
                    {video.channel_name}
                  </div>

                  <div className="rounded-lg bg-slate-50 border border-slate-100 p-2 text-[11px] text-slate-700 space-y-1">
                    <div>
                      <strong className="text-indigo-900">Target:</strong> {video.target_concept}
                    </div>
                    <p className="leading-relaxed">{video.recommendation_reason}</p>
                    <div className="text-[10px] text-slate-500">
                      Language: {video.language_if_known || "Not specified in metadata"}
                      {video.caption_available === true ? " • Captions available" : ""}
                    </div>
                  </div>
                </div>

                <div className="space-y-1.5 pt-1">
                  {video.embeddable && validId ? (
                    <button
                      type="button"
                      onClick={() => setSelectedVideo(video)}
                      className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <PlayCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{isSelected ? "Playing Above" : "Watch Video"}</span>
                    </button>
                  ) : (
                    <a
                      href={watchHref}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Watch on YouTube</span>
                    </a>
                  )}
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void runAction(() => onMarkWatched(video.video_id))}
                    className="w-full inline-flex items-center justify-center gap-1 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 text-[11px] font-semibold text-emerald-900 hover:bg-emerald-100 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                    <span>I&apos;ve Watched the Video</span>
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Footer Actions & Transparency Disclosure */}
      <div className="border-t border-slate-100 pt-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isLoading || actionBusy}
            onClick={() => void onRefreshResources(preferredLanguage)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            <span>Show Other Resources</span>
          </button>

          <button
            type="button"
            disabled={actionBusy}
            onClick={() => void runAction(onContinueWithTutor)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-50 border border-indigo-200 px-3 py-1.5 text-xs font-semibold text-indigo-900 hover:bg-indigo-100 disabled:opacity-50"
          >
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Continue with AI Tutor</span>
          </button>

          <button
            type="button"
            disabled={actionBusy}
            onClick={() => void runAction(onSkipRecommendations)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
          >
            <SkipForward className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Skip Recommendations</span>
          </button>
        </div>
      </div>

      {rescue && (
        <div className="rounded-lg bg-slate-50 px-3 py-2 text-[11px] text-slate-600 flex items-start gap-2">
          <Info className="h-3.5 w-3.5 text-slate-500 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="space-y-0.5">
            <p>{rescue.uncertainty_disclosure}</p>
            {rescue.search_queries_used.length > 0 && (
              <p className="text-[10px] text-slate-500">
                Queries used: {rescue.search_queries_used.join(" • ")}
              </p>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
