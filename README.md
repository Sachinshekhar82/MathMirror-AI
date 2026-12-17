# MathMirror AI

**Adaptive Misconception-Driven AI Tutor for Class 10 Mathematics (Real AI Mode + Smart Learning Rescue)**

MathMirror AI is not a solution-generating maths chatbot. When a Class 10 student uploads photos of a maths question and their handwritten attempt, MathMirror AI extracts the reasoning steps, verifies algebraic transformations with a restricted **SymPy** engine, isolates the **first meaningful reasoning breakdown**, probes suspected misconceptions with one diagnostic question at a time, adapts teaching strategies when confusion persists, activates **Smart Learning Rescue** (personalized Gemini query planning + YouTube Data API v3 ranking + post-video concept reassessment) when repeated strategies still leave the student stuck, and only marks understanding demonstrated after a new SymPy-verified transfer problem is solved with valid mathematical reasoning.

---

## Problem Statement

A Class 10 student uploads a photo of a maths question and their attempted handwritten solution. Build an AI that identifies where their thinking broke down and helps them reach the correct solution—without handing over answers prematurely or equating passive agreement with mastery.

## First-Principles Reasoning & Why a Conventional Chatbot Is Insufficient

Conventional maths chatbots fail learners in four predictable ways:
1. **Answer-first spoofing**: Printing the full worked solution immediately deprives the student of productive struggle and hides whether they grasped the missing step.
2. **Final-answer bias**: Grading only the final line (`x = -1`) misses *where* the reasoning diverged (Step 3) and conflates an accidental slip with a conceptual misconception.
3. **Repetitive explanations**: Repeating the same algebraic explanation when a student says "I'm confused" rarely unlocks conceptual understanding.
4. **Illusion of competence**: Treating `"Oh, I get it now!"` or watching an explanation video as proof of mastery leads to immediate failure on a slightly different problem.

## Product Innovation & Adaptive Learning Approach

- **Three Flexible Upload Modes + Editable Review**: Supports **Separate Photos** (`question_image` + `solution_image`), **Combined Photo** (`combined_image`), and **Type Question + Solution Photo** (`question_text` + `solution_image`), preserves uncertain/illegible symbols (`[illegible]`), detects mismatched question/attempt pairs, and requires student review before tutoring begins.
- **Observe First, Hypothesize Second**: Separates the objective **observed error** (e.g., Step 3 breaks equivalence) from competing **unconfirmed hypotheses** (invalid cancellation vs. zero-product misuse vs. calculation slip).
- **Deterministic Python State Machine + Gemini AI**: Gemini interprets student responses (including natural-language confusion in English, Hindi, and Hinglish) and generates adaptive tutoring language, while Python deterministically controls 13 states (`ANALYZING`, `AWAITING_TRANSCRIPTION_CONFIRMATION`, `DIAGNOSING`, `GUIDED_LEARNING`, `PREREQUISITE_REPAIR`, `RESOURCE_RECOMMENDATION`, `RESOURCE_ASSISTED_LEARNING`, `POST_RESOURCE_ASSESSMENT`, `RESUME_ORIGINAL_PROBLEM`, `INDEPENDENT_CORRECTION`, `TRANSFER_CHECK`, `UNDERSTANDING_DEMONSTRATED`, `NEEDS_ADDITIONAL_SUPPORT`), 8 teaching strategies, a 5-level Hint Ladder, and anti-spoiling / anti-repetition / anti-false-mastery guards.
- **Smart Learning Rescue (YouTube Data API v3 + Gemini Planner/Ranker)**:
  - Triggers automatically after `CONFUSION_THRESHOLD` (3) unsuccessful/confused responses across at least 2 attempted teaching strategies without demonstrated understanding, or manually via **"Learn with a Video"** / natural-language video request—never triggered for progressing quick learners, and bounded to prevent endless video loops.
  - Gemini generates prerequisite-focused educational queries tailored to **English**, **Hindi**, or **Hinglish** using only anonymized educational context (no PII, images, or full chat logs).
  - Retrieves real public videos from the official YouTube Data API v3 (`search.list` + `videos.list`, cached with TTL), strictly discards any ID not present in the API response, discloses that relevance is estimated from metadata (AI has not watched full videos), provides **Fallback YouTube Search Links** if the YouTube API is unavailable/quota-limited, and requires a **SymPy-verified post-video assessment** before resuming the original problem.
- **Restricted SymPy Verification Service**: Independently verifies algebraic equivalence, detects lost/extraneous roots and domain restrictions, generates root-avoiding numerical counterexamples, and gates `PREREQUISITE_REPAIR`, `POST_RESOURCE_ASSESSMENT`, `INDEPENDENT_CORRECTION`, and `TRANSFER_CHECK`—explicitly returning `unavailable` for out-of-scope problems.
- **Interactive SVG Pedagogical Visuals**: Parameterized, XSS-safe Balance Scale (with an interactive left-pan vs. both-pans toggle) and Concrete Factor Block diagrams driven by typed backend specifications.

## Alternatives Considered

| Area | Chosen Approach | Alternative Rejected | Rationale |
|---|---|---|---|
| **Tutor Control Flow** | Deterministic Python state machine (`state_machine.py`) + Gemini interpreter | Pure prompt-driven chatbot or external agent framework | Prevents prompt drift, skipped diagnostic steps, premature root leaks, video loops, and false mastery claims while remaining deterministic and unit-testable. |
| **Math Verification** | Restricted SymPy parser with character/identifier allowlists & `{"__builtins__": {}}` | LLM self-grading or unrestricted `sympify()` / `eval()` | Eliminates code-execution risks and catches algebraic errors (like lost `x = 0` roots) that LLMs frequently miss. |
| **Video Rescue** | Official YouTube Data API v3 (`httpx`) + Gemini query planner/ID-validated ranker + post-video SymPy assessment | Gemini-invented links, web scraping, or treating video clicks as mastery | Guarantees real thumbnails/durations/watch URLs, prevents hallucinated links, falls back safely to official search URLs, and verifies conceptual repair afterward. |
| **Persistence (MVP)** | Thread-safe in-memory session store + TTL video cache; zero disk persistence for images | PostgreSQL / vector DB / RAG | Avoids PII/image retention and extra infrastructure while keeping the MVP focused and self-contained. |

*(See [docs/DECISIONS.md](docs/DECISIONS.md) for deeper architectural notes.)*

---

## Architecture Diagram

```mermaid
flowchart LR
    U["Student Browser\nReact + Vite + KaTeX + SVG\n+ LearningRescuePanel"] -->|PNG/JPG/WEBP <= 10MB| API["FastAPI Backend"]
    API -->|Multimodal / JSON + Guard| GEM["Google GenAI SDK\nGEMINI_MODEL"]
    API -->|Safe AST / Allowlist| SYM["SymPy Verifier\nEquivalence + Roots + Domain"]
    API --> SM["Deterministic State Machine\n13 States / 8 Strategies / 5-Level Hint Ladder"]
    API --> REC["Recommendation Service\nQuery Planner + Candidate Ranker"]
    REC --> GEM
    REC -->|"REST v3 + TTL Cache (Key Server-Side)"| YT["YouTube Data API v3\nsearch.list + videos.list"]
    SM --> STORE[("In-Memory Session Store\nNo Permanent Image Storage")]
```

---

## Reviewer Onboarding & Local Setup

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm
- Google Gemini API key (`GEMINI_API_KEY`)
- YouTube Data API v3 key (`YOUTUBE_API_KEY`) for live YouTube video retrieval (if omitted, Smart Learning Rescue returns clear status + clickable YouTube search fallback links)

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env and set GEMINI_API_KEY and YOUTUBE_API_KEY
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open `http://localhost:5173`. In development, `frontend/vite.config.ts` proxies `/api` and `/health` to `http://localhost:8000`.

---

## Environment Variables

See `.env.example`, `backend/.env.example`, and `frontend/.env.example` (secrets are strictly backend-only; no `VITE_YOUTUBE_API_KEY` or `VITE_GEMINI_API_KEY` exists in `frontend/`):

| Variable | Location | Description | Default |
|---|---|---|---|
| `GEMINI_API_KEY` | `backend/.env` | Server-side Google Gemini API key (never commit) | `""` |
| `GEMINI_MODEL` | `backend/.env` | Multimodal Gemini model identifier | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODEL` | `backend/.env` | Fallback model on transient 503/404 responses | `gemini-3-flash-preview` |
| `GEMINI_TIMEOUT_SECONDS` | `backend/.env` | Gemini API request timeout | `25` |
| `GEMINI_MAX_RETRIES` | `backend/.env` | Bounded retry attempts | `2` |
| `MAX_UPLOAD_MB` | `backend/.env` | Max uploaded image size | `10` |
| `ALLOWED_ORIGINS` | `backend/.env` | Comma-separated CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `ALLOWED_ORIGIN_REGEX` | `backend/.env` | Regex allowing deployed MathMirror Vercel previews | `^https://mathmirror(-[a-z0-9-]+)*\.vercel\.app$` |
| `YOUTUBE_API_KEY` | `backend/.env` | Server-side YouTube Data API v3 key (never expose to frontend) | `""` |
| `YOUTUBE_RECOMMENDATIONS_ENABLED` | `backend/.env` | Toggle Smart Learning Rescue recommendations | `true` |
| `YOUTUBE_MAX_RESULTS` | `backend/.env` | Maximum ranked videos returned per rescue turn (1–5) | `3` |
| `CONFUSION_THRESHOLD` | `backend/.env` | Consecutive confused/incorrect threshold before auto-rescue | `3` |
| `YOUTUBE_REGION_CODE` | `backend/.env` | Region code for YouTube search results | `IN` |
| `YOUTUBE_REQUEST_TIMEOUT` | `backend/.env` | Timeout in seconds for YouTube REST API calls | `10` |
| `YOUTUBE_CACHE_TTL` | `backend/.env` | In-memory cache TTL in seconds for YouTube candidate queries | `3600` |
| `VITE_API_BASE_URL` | `frontend/.env` | Backend API base URL (`Config` type in Vercel; empty uses Vite proxy in dev) | `http://localhost:8000` |

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Service root status payload (`service`, `status`, `health`, `docs`, `gemini_model`) |
| `GET` | `/health` | Service health, Gemini configuration check, SymPy availability, and YouTube rescue availability flags |
| `GET` | `/api/demo/{scenario_id}` | Load prefilled synthetic Scenario A or B problem inputs for **Real AI Mode** |
| `POST` | `/api/analyze` | Multipart upload (`upload_mode`: `separate`, `combined`, `typed_question`; `question_image`, `solution_image`, `combined_image`, `question_text`; PNG/JPG/WEBP <= 10 MB) -> Gemini + SymPy analysis |
| `POST` | `/api/verify` | Re-run SymPy verification on student-edited transcription steps |
| `POST` | `/api/session` | Confirm transcription and start deterministic Real AI tutoring session |
| `POST` | `/api/session/{session_id}/respond` | Submit student response (or confusion/video signal) to advance state machine |
| `POST` | `/api/session/{session_id}/hint` | Request progressive hint (Levels 1–5) |
| `POST` | `/api/session/{session_id}/recommendations` | Generate Gemini search plan + fetch & rank YouTube Data API v3 videos (`preferred_language`, `explicit_video_request`, `refresh`) |
| `GET` | `/api/session/{session_id}/recommendations` | Fetch cached or fresh session video recommendations |
| `POST` | `/api/session/{session_id}/resource-feedback` | Record `watched_video`, `show_other_resources`, `continue_with_tutor`, or `skip_recommendations`; triggers `POST_RESOURCE_ASSESSMENT` on watched videos |
| `GET` | `/api/session/{session_id}` | Fetch full session detail, reasoning map, messages, timeline, active rescue, and milestones |
| `GET` | `/api/session/{session_id}/summary` | Fetch final diagnostic report, video checks, and next-step recommendations |

---

## Actual Test Cases Tried & Results

All **56 automated Pytest cases passed** (`backend\.venv\Scripts\python.exe -m pytest tests -v` -> `56 passed, 1 warning in 16.68s`, using real SymPy + mocked Gemini/YouTube HTTP for deterministic CI), the **frontend build passed** (`npm --prefix frontend run build` -> `✓ built in 2.81s`), and **live Gemini API probes** (`gemini-3.5-flash-lite`) were executed against the FastAPI app.

### Concrete Test Cases Matrix

| Case | Area | What Was Tried (Input / Scenario) | Expected Outcome | Observed Actual Result | Status |
|---|---|---|---|---|---|
| **TC-01** | Quick Learner (Live Gemini + SymPy) | Uploaded `demo-assets/scenario_quadratic_cancellation.png` (`x^2 - 5x + 6 = 0`); T1 explained removing `x` without dividing `-6` by `x`; T2 entered `x = 2 or x = 3` + factoring reasoning; T3 solved `x^2 - 7x + 12 = 0` with factoring explanation. | `DIAGNOSING` -> `INDEPENDENT_CORRECTION` -> `TRANSFER_CHECK` (`verified_valid`) -> `UNDERSTANDING_DEMONSTRATED`; no unnecessary video rescue. | Followed exact progression via live `gemini-3.5-flash-lite`; `rescue=False` on every turn; SymPy verified both solutions. | **PASS** |
| **TC-02** | Persistent Confusion -> Rescue (Live Gemini) | Same broken attempt (`x^2 - 5x + 6 = 0`); T1 cancelled `x` misconception; T2 wrong guided answer (`x = 20`); T3 `"I am confused"`; T4 `"Mujhe samajh nahi aaya"`. | Switch strategies cleanly across turns (`counterexamples`, `prerequisite_micro_exercises`, `concrete_analogies`), then activate `RESOURCE_RECOMMENDATION` at threshold without faking mastery. | Exact progression observed live (`GUIDED_LEARNING` -> `PREREQUISITE_REPAIR` x2 -> `RESOURCE_RECOMMENDATION`, `rescue=True`); tested in `test_qa_02_scenario_b_persistent_confusion_real_ai_e2e`. | **PASS** |
| **TC-03** | Multi-Language Rescue Search (Live Gemini) | Requested Smart Learning Rescue search plans in `english`, `hindi`, and `hinglish` for Step 3 cancellation breakdown. | Generate targeted Class 10 prerequisite queries per language (never generic `"Class 10 maths"` or PII). | Live Gemini generated distinct targeted queries (e.g. `zero product property quadratic equations class 10 ncert`, `quadratic equation mein common lene ki galti class 10`). | **PASS** |
| **TC-04** | Multi-Mode Image Upload | Tested Mode A (`separate` question + solution images), Mode B (`combined` photo), Mode C (`typed_question` + solution photo), missing image, blurry `[illegible]` photo, and unrelated question/attempt pair. | Label separate images independently, allow manual transcription edits + `/api/verify`, flag blurry `[illegible]` steps, and request confirmation on unrelated pairs. | All 8 cases passed (`tests/test_upload_modes.py`), plus blurry-to-corrected re-verification in `test_qa_05`. | **PASS** |
| **TC-05** | SymPy Equivalence, Lost Roots & Domain Guards | Tested invalid cancellation, lost `x = 0` root (`x^2 = 5*x -> x = 5`), extraneous domain root (`(x^2-4)/(x-2)=0`), sign error (`2(x-3)=10 -> 2x-3=10`), bad factorisation, and unsupported trig (`sin(x)^2 + cos(x)^2 = 1`). | Catch first invalid step, lost/extraneous roots, and signs; mark unsupported problems `unavailable`; block `__import__` / `eval` in restricted parser. | All 10 cases passed (`tests/test_verifier.py`) + `test_qa_04_unsupported_equation_marked_unavailable`. | **PASS** |
| **TC-06** | Educational Guardrails & Multi-Path Branching | Same Step 3 breakdown tested with 3 student answers (`calculation_slip`, zero-product misuse, invalid cancellation); `"Oh, I get it now!"` in diagnosis; missing reasoning in `TRANSFER_CHECK`; LLM leak of `x = 2`/`3`. | Branch to 3 distinct strategies; reject self-reported `"I get it now"` and reasoning-less answers; intercept leaked roots; avoid repeating identical replies. | All 7 cases passed (`tests/test_educational_audit.py`) + `test_incorrect_and_reasoningless_transfer_response`. | **PASS** |
| **TC-07** | YouTube API v3 Parsing, Cache & ID Validation | Mocked `search.list` + `videos.list` (`PT6M42S`, captions, embeddable) + Gemini ranker returning one hallucinated ID (`fakeHalluc1`) and one real ID (`realVid1234`). | Parse duration (`6:42`) & metadata, hit TTL `session_cache` on repeat query, and discard any `video_id` not present in real YouTube candidates. | Passed in `test_youtube_service_real_rest_parsing_and_cache` and `test_recommendation_service_filters_hallucinated_video_ids`. | **PASS** |
| **TC-08** | Missing Credentials, Quota, Timeout & Fallback Links | Tested `YOUTUBE_API_KEY=""` (both live local API & unit test), mocked `403 quotaExceeded`, and `httpx.TimeoutException`. | Raise controlled errors (`YouTubeConfigError`, `YouTubeQuotaError`, `YouTubeTimeoutError`), set `results_source="unavailable"`, and return clickable YouTube search fallback URLs (`https://www.youtube.com/results?search_query=...`). | Verified live locally (3 fallback links returned when `YOUTUBE_API_KEY` unset) and in `test_youtube_service_handles_missing_key_and_quota` + `test_youtube_timeout_and_fallback_search_links`. | **PASS** |
| **TC-09** | Post-Video Assessment & Loop Prevention | Clicked `"watched_video"` via `POST /api/session/{id}/resource-feedback`, answered `3x = 15` (`x = 5` + balancing reasoning), and tested repeated `"show_other_resources"` clicks. | Watching video alone never marks mastery; enforces SymPy-verified `POST_RESOURCE_ASSESSMENT` -> `RESUME_ORIGINAL_PROBLEM` -> `INDEPENDENT_CORRECTION`; caps rescue cycles at 2 -> `NEEDS_ADDITIONAL_SUPPORT`. | Verified in `test_api_recommendations_and_post_video_assessment_flow` and `test_resource_feedback_show_other_resources_and_loop_prevention`. | **PASS** |
| **TC-10** | Failure Handling, Security, Real AI & CORS | Tested blank `"    "` input (`422`), Gemini `504`/`429`/`503`/`502`, invalid MIME/magic-bytes/>10MB upload (`400`/`413`), prompt injection in image/chat, `mode="offline_demo"` (`422`), and Vercel prod + preview CORS headers. | Reject malformed/malicious inputs, block prompt injections, enforce `real_ai` only, and allow `mathmirror*.vercel.app` origins while blocking untrusted origins. | Verified across `test_qa_03`, `test_qa_06`, `test_qa_07`, `test_security_privacy.py` (3/3), and `test_cors_allows_vercel_production_and_preview_origins`. | **PASS** |

- **Frontend Build & Key Audit**: `npm --prefix frontend run build` (`tsc && vite build`) exited `0` (`dist/assets/index-CbLN5izt.js`); verified zero `YOUTUBE_API_KEY` or `offline` code in `frontend/src/`.
- **Live External YouTube Gap**: Because `YOUTUBE_API_KEY` is configured on Render rather than in local `backend/.env`, live YouTube API HTTP responses were validated using mocked `httpx.AsyncClient` payloads in Pytest while missing-key fallback search URLs ran live.

---

## Where MathMirror AI Still Fails, Trade-offs & What I'd Do Next

- **Where MathMirror AI Still Fails (Known Limitations)**:
  - SymPy verifier covers single-variable Class 10 arithmetic, algebraic expressions, linear equations, quadratic equations, and polynomial factorisation; geometry proofs, trigonometry, and multi-sentence word problems are explicitly marked `unavailable`.
  - Live YouTube Data API v3 calls require `YOUTUBE_API_KEY` to be added in backend environment settings (without it, the UI gracefully serves fallback YouTube search links generated from Gemini queries).
  - Relevance of retrieved YouTube videos is inferred from snippet metadata (`title`, `description`, `duration`, `captions`, `defaultAudioLanguage`), not full video transcript/frame watching.
  - Sessions and the YouTube TTL cache are in-memory only and reset on backend restart.
  - Very messy or cropped photos can still cause OCR ambiguity (mitigated by `[illegible]` flags and editable transcription review before diagnosis).
- **Trade-offs**:
  - In-memory session storage avoids database setup and prevents retaining student photos or PII, at the cost of non-persistence across server restarts.
  - Deterministic Python state transitions trade open-ended conversational freedom for strict diagnostic-before-teaching guarantees, loop prevention, and SymPy-gated mastery.
  - Restricted SymPy AST parsing excludes advanced topics (`sin`, `cos`, geometry proofs) to guarantee zero arbitrary-code execution and zero false verification claims.
- **Explicit Assumptions**: Class 10 real-number domain is primary; students may submit one combined photograph, two separate photographs, or a typed question with a handwritten solution photograph; students can review and edit extracted expressions before starting diagnosis.
- **Privacy Considerations**: Images are validated in-memory (MIME + magic bytes + 10 MB limit), never written to disk by MathMirror AI, and never sent to YouTube APIs. Only anonymized educational concept queries reach YouTube.
- **What I'd Do Next (Future Improvements)**:
  1. Add support for Class 10 systems of linear equations, word-problem equation extraction, and coordinate geometry checks in SymPy.
  2. Persist sessions, video feedback analytics, and Redis-backed YouTube caching across restarts.
  3. Run Playwright E2E UI tests against a live YouTube Data API v3 sandbox key in CI.
  4. Expand interactive manipulatives (algebra tiles for quadratic factorisation, number lines for roots).

---

## Deployment Configuration (Render Backend + Vercel Frontend)

- **Backend (Render)**: [render.yaml](render.yaml) configures the Python web service in `backend/` running `uvicorn app.main:app --host 0.0.0.0 --port $PORT` with health check `/health`. Set `GEMINI_API_KEY`, **`YOUTUBE_API_KEY`**, and `ALLOWED_ORIGINS` (`https://mathmirror-ai.vercel.app`) in Render's Environment dashboard.
- **Frontend (Vercel)**: Import `frontend/` as the Vercel Root Directory (Framework Preset: `Vite`, Build Command: `npm run build`, Output Directory: `dist`) and set `VITE_API_BASE_URL` as a **`Config`** variable (not `Secret`) pointing to `https://mathmirror-ai.onrender.com`. (Root [vercel.json](vercel.json) is also configured for root builds.)
