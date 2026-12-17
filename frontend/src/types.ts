export type TutoringState =
  | "ANALYZING"
  | "AWAITING_TRANSCRIPTION_CONFIRMATION"
  | "DIAGNOSING"
  | "GUIDED_LEARNING"
  | "PREREQUISITE_REPAIR"
  | "RESOURCE_RECOMMENDATION"
  | "RESOURCE_ASSISTED_LEARNING"
  | "POST_RESOURCE_ASSESSMENT"
  | "RESUME_ORIGINAL_PROBLEM"
  | "INDEPENDENT_CORRECTION"
  | "TRANSFER_CHECK"
  | "UNDERSTANDING_DEMONSTRATED"
  | "NEEDS_ADDITIONAL_SUPPORT";

export type LearningLanguage = "english" | "hindi" | "hinglish";
export type RecommendationType =
  | "prerequisite_concept"
  | "visual_explanation"
  | "similar_problem"
  | "original_problem_solution";

export type TeachingStrategy =
  | "socratic_questioning"
  | "targeted_hints"
  | "counterexamples"
  | "concrete_analogies"
  | "visual_explanations"
  | "prerequisite_micro_exercises"
  | "worked_examples"
  | "independent_practice";

export type MisconceptionCategory =
  | "invalid_cancellation"
  | "incorrect_sign_handling"
  | "misapplication_of_distributive_law"
  | "incorrect_factorisation"
  | "misunderstanding_zero_product_property"
  | "calculation_slip"
  | "incorrect_equation_balancing"
  | "other";

export type StepStatus = "correct" | "incorrect" | "uncertain";
export type VerificationStatus = "verified_valid" | "verified_invalid" | "unavailable";
export type EvidenceStatus = "hypothesized" | "supported" | "refuted" | "confirmed";

export interface ReasoningStep {
  step_number: number;
  expression: string;
  explanation: string;
  status: StepStatus;
  verification_note: string;
  confidence: number;
}

export interface MisconceptionHypothesis {
  id: string;
  category: MisconceptionCategory;
  description: string;
  confidence: number;
  evidence_status: EvidenceStatus;
}

export interface TranscriptionUncertainty {
  has_uncertainty: boolean;
  uncertain_segments: string[];
  notes: string;
}

export interface SymPyStepVerification {
  step_number: number;
  expression: string;
  status: VerificationStatus;
  equivalent_to_previous: boolean | null;
  lost_solutions: string[];
  extraneous_solutions: string[];
  domain_warnings: string[];
  note: string;
}

export interface SymPyAnalysisReport {
  overall_status: VerificationStatus;
  problem_type: string;
  expected_solutions: string[];
  first_invalid_step: number | null;
  first_invalid_reason: string | null;
  step_verifications: SymPyStepVerification[];
  notes: string;
}

export type UploadMode = "separate" | "combined" | "typed_question";

export interface AnalysisResult {
  upload_mode?: UploadMode;
  original_question: string;
  student_solution_raw: string;
  reasoning_steps: ReasoningStep[];
  first_breakdown_step: number | null;
  first_breakdown_reason: string | null;
  alternative_interpretations: string[];
  potential_misconceptions: MisconceptionHypothesis[];
  missing_prerequisites: string[];
  transcription_uncertainty: TranscriptionUncertainty;
  question_solution_match?: "matched" | "unrelated" | "uncertain";
  mismatch_reason?: string | null;
  clarification_needed?: boolean;
  clarification_prompt?: string | null;
  sympy_report: SymPyAnalysisReport | null;
  prompt_injection_detected: boolean;
  analysis_source: "gemini" | "demo_prefill" | "manual_or_reverified";
  privacy_notice: string;
}

export interface VisualizationSpec {
  kind: "balance_scale" | "concrete_groups" | "none";
  title: string;
  caption: string;
  left_side?: string | null;
  right_side?: string | null;
  left_items: string[];
  right_items: string[];
  is_balanced: boolean;
  highlight_action?: string | null;
}

export interface DiagnosticEvidenceItem {
  turn_number: number;
  prompt_asked: string;
  student_response: string;
  assessment: "correct" | "incorrect" | "confused" | "partial";
  interpretation: string;
  updated_hypothesis_id: string | null;
  evidence_status: EvidenceStatus | null;
}

export interface StrategyTimelineEntry {
  turn_number: number;
  state: TutoringState;
  strategy: TeachingStrategy;
  reason: string;
  timestamp: string;
}

export interface ReasoningMap {
  observed_error: string;
  first_error_step: number | null;
  possible_causes: MisconceptionHypothesis[];
  diagnostic_evidence: DiagnosticEvidenceItem[];
  confirmed_misconception: string | null;
  current_learning_state: TutoringState;
}

export interface TransferQuestion {
  question: string;
  expected_answer: string;
  concept: string;
  verified_by_sympy: boolean;
}

export interface ChatMessage {
  id: string;
  role: "tutor" | "student" | "system";
  content: string;
  strategy?: TeachingStrategy | null;
  state?: TutoringState | null;
  hint_level?: number | null;
  visualization?: VisualizationSpec | null;
  timestamp: string;
}

export interface RecommendedVideo {
  video_id: string;
  title: string;
  channel_name: string;
  description: string;
  thumbnail_url: string;
  video_url: string;
  duration_seconds: number;
  duration_display: string;
  published_at?: string | null;
  target_concept: string;
  recommendation_reason: string;
  recommendation_type: RecommendationType;
  difficulty_estimate: "beginner" | "intermediate" | "class_10_standard";
  language_if_known?: string | null;
  embeddable: boolean;
  caption_available?: boolean | null;
  metadata_source: "youtube_data_api_v3" | "session_cache";
}

export interface FallbackSearchLink {
  label: string;
  query: string;
  search_url: string;
  purpose: string;
}

export interface RecommendationResponse {
  session_id: string;
  learning_state: TutoringState;
  trigger_reason: string;
  identified_misconception?: string | null;
  missing_prerequisite: string;
  preferred_language: LearningLanguage;
  search_queries_used: string[];
  recommendations: RecommendedVideo[];
  fallback_search_links?: FallbackSearchLink[];
  results_source: "live_youtube_api" | "cached_youtube_api" | "unavailable" | "fallback";
  uncertainty_disclosure: string;
  error_message?: string | null;
  support_message: string;
}

export interface PostResourceAssessmentResult {
  video_id?: string | null;
  concept: string;
  question: string;
  expected_answer: string;
  passed: boolean;
  student_answer?: string | null;
  recorded_at: string;
}

export interface TutorTurnResponse {
  session_id: string;
  mode: "real_ai";
  tutor_message: string;
  selected_strategy: TeachingStrategy;
  learning_state: TutoringState;
  previous_state: TutoringState | null;
  hint_level: number;
  diagnostic_evidence: DiagnosticEvidenceItem[];
  verification_status: VerificationStatus;
  verification_note: string;
  visualization: VisualizationSpec;
  reasoning_map: ReasoningMap;
  strategy_timeline: StrategyTimelineEntry[];
  transfer_question: TransferQuestion | null;
  requires_reasoning_input: boolean;
  rescue_recommended?: boolean;
  rescue_trigger_reason?: string | null;
  preferred_language?: LearningLanguage;
  post_video_question?: string | null;
}

export interface SessionDetailResponse {
  session_id: string;
  mode: "real_ai";
  demo_scenario_id: string | null;
  original_question: string;
  student_solution_raw: string;
  reasoning_steps: ReasoningStep[];
  sympy_report: SymPyAnalysisReport | null;
  learning_state: TutoringState;
  selected_strategy: TeachingStrategy;
  hint_level: number;
  reasoning_map: ReasoningMap;
  strategy_timeline: StrategyTimelineEntry[];
  messages: ChatMessage[];
  transfer_question: TransferQuestion | null;
  visualization: VisualizationSpec;
  preferred_language: LearningLanguage;
  consecutive_incorrect: number;
  consecutive_confused: number;
  total_unsuccessful_attempts: number;
  rescue_active: boolean;
  rescue_trigger_reason?: string | null;
  active_rescue?: RecommendationResponse | null;
  recommended_videos_history: RecommendedVideo[];
  watched_video_ids: string[];
  post_resource_assessments: PostResourceAssessmentResult[];
  post_video_question?: string | null;
  journey_milestones: string[];
}

export interface SessionSummaryResponse {
  session_id: string;
  mode: "real_ai";
  learning_state: TutoringState;
  understanding_demonstrated: boolean;
  original_question: string;
  first_error_step: number | null;
  observed_error: string;
  confirmed_or_leading_misconception: string | null;
  strategies_attempted: TeachingStrategy[];
  strategy_switches_count: number;
  total_turns: number;
  hints_used: number;
  transfer_question: TransferQuestion | null;
  transfer_passed: boolean;
  sympy_verification_status: VerificationStatus;
  recommendations: string[];
  strategy_timeline: StrategyTimelineEntry[];
  diagnostic_evidence: DiagnosticEvidenceItem[];
  recommended_videos_history?: RecommendedVideo[];
  watched_video_ids?: string[];
  post_resource_assessments?: PostResourceAssessmentResult[];
  journey_milestones?: string[];
}

export interface HealthResponse {
  status: string;
  gemini_configured: boolean;
  gemini_model: string;
  sympy_available: boolean;
  youtube_recommendations_enabled?: boolean;
  youtube_configured?: boolean;
}

export type AppView =
  | "landing"
  | "upload_review"
  | "xray"
  | "tutoring"
  | "journey"
  | "summary";
