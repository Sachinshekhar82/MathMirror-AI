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

## Actual Test Results & End-to-End Audit

### Automated Pytest Suite (`backend\.venv\Scripts\python.exe -m pytest tests -v`)
All **56 tests passed** (`56 passed, 1 warning in 13.06s`, mocked external HTTP/LLM calls for deterministic CI execution):
- `tests/test_learning_rescue.py` (9 passed): ISO-8601 duration parsing (`PT7M42S`), auto-trigger on 3 consecutive natural-language confused responses (`"Mujhe samajh nahi aaya"`), immediate explicit video request + non-activation for quick learners, real YouTube REST `search.list` + `videos.list` parsing + TTL cache hit, missing key (`YouTubeConfigError`) + quota exhaustion (`YouTubeQuotaError`) + timeout (`YouTubeTimeoutError`) with fallback YouTube search links, hallucinated `video_id` filtering, `POST /recommendations` + `GET /recommendations` + `POST /resource-feedback` -> SymPy-verified `POST_RESOURCE_ASSESSMENT` -> `RESUME_ORIGINAL_PROBLEM` -> `INDEPENDENT_CORRECTION`, loop prevention across `show_other_resources`, and secret non-disclosure in `/health`.
- `tests/test_upload_modes.py` (8 passed): Separate, combined, and typed question modes; missing image, blurry image, unrelated mismatch, invalid file/size checks; transcription correction recomputation & Gemini failure status codes.
- `tests/test_verifier.py` (10 passed): Invalid cancellation, lost `x = 0` root, domain restriction, valid equivalence, sign errors, incorrect factorisation, unsupported problems (`unavailable`), `[illegible]` steps (`unavailable`), transfer verification, restricted parser blocking `__import__` / `eval`.
- `tests/test_state_machine.py` (5 passed): Valid attempt skipping remediation, Scenario A quick learner, Scenario B persistent confusion & strategy switching -> Smart Learning Rescue -> `NEEDS_ADDITIONAL_SUPPORT`, 5-level hint escalation, incorrect & reasoning-less transfer rejection.
- `tests/test_educational_audit.py` (7 passed): Observed error vs. unconfirmed hypotheses, clarifying diagnostic follow-ups, multi-path branching, anti-answer-leak & anti-repetition guards, anti-false-mastery checks, dynamic SymPy-verified hints, prerequisite repair routing.
- `tests/test_qa_suite.py` (7 passed): Scenario A & B Real AI E2E, whitespace/invalid/malicious inputs, unsupported trig equation, blurry image correction, API failure codes (`504`/`429`/`503`/`502`), and Real AI enforcement (`422` when `offline_demo` is requested).
- `tests/test_api_integration.py` (4 passed): `/health`, full `/api/analyze -> /api/session -> /respond -> /hint -> /summary` flow, Real AI scenario prefill + `offline_demo` rejection, and CORS verification for Vercel production + preview origins.
- `tests/test_gemini_service.py` (3 passed): Extraction schema & hypothesis normalization, invalid LLM JSON handling, timeout handling.
- `tests/test_security_privacy.py` (3 passed): Invalid MIME/magic-bytes/empty/>10MB upload rejection, prompt injection in image transcription & student messages.

### Frontend Production Build & Security Verification
- `npm --prefix frontend run build` (`tsc && vite build`): **Passed** (`✓ built in 6.83s`, `dist/assets/index-COd3oYdc.js`).
- Verified zero occurrences of `YOUTUBE_API_KEY` or `offline` scripts inside `frontend/src/`.

### Live Gemini API End-to-End Audit (`gemini-3.5-flash-lite`)
Executed against the FastAPI app using the real `GEMINI_API_KEY` in `backend/.env`:
- **`POST /api/analyze`** (`combined` mode with `demo-assets/scenario_quadratic_cancellation.png`): returned `200` (`Solve x^2 - 5x + 6 = 0`, `first_breakdown_step: 3`, SymPy `verified_invalid`).
- **Scenario A (Quick Learner, Real AI)**: `DIAGNOSING` -> T1 valid error identification -> `INDEPENDENT_CORRECTION` (`rescue=False`) -> T2 corrected solution verified valid by SymPy -> `TRANSFER_CHECK` (`x^2 - 7x + 12 = 0`) -> T3 valid transfer answer + reasoning -> **`UNDERSTANDING_DEMONSTRATED`** (`rescue=False`, zero unnecessary video recommendations).
- **Scenario B (Persistent Confusion, Real AI)**: `DIAGNOSING` -> T1 `GUIDED_LEARNING` (`counterexamples`) -> T2 `PREREQUISITE_REPAIR` (`prerequisite_micro_exercises`) -> T3 `PREREQUISITE_REPAIR` (`concrete_analogies`) -> T4 `"Mujhe samajh nahi aaya"` -> **`RESOURCE_RECOMMENDATION`** (`rescue=True`).
- **Live Gemini Query Plans across Languages**: Generated targeted prerequisite search queries for `english`, `hindi`, and `hinglish` (e.g., `zero product property quadratic equations class 10 ncert`, `quadratic equation mein common lene ki galti class 10`, `why rhs must be zero in quadratic equations factoring class 10`).
- **Live YouTube API Key Status Locally**: Since `YOUTUBE_API_KEY` is not yet configured in local `backend/.env`, live `POST /api/session/{id}/recommendations` returned `results_source: "unavailable"`, clear configuration guidance in `error_message`, and **3 clickable fallback YouTube search URLs** (`https://www.youtube.com/results?search_query=...`). Live external YouTube HTTP responses were therefore tested via mocked `httpx.AsyncClient` in automated tests; live YouTube API calls in production depend on setting `YOUTUBE_API_KEY` in Render.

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
