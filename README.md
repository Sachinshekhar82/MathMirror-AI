# MathMirror AI

**Adaptive Misconception-Driven AI Tutor for Class 10 Mathematics**

MathMirror AI is not a solution-generating maths chatbot. When a Class 10 student uploads a photo of a maths question and their handwritten attempt, MathMirror AI extracts the reasoning steps, verifies algebraic transformations with a restricted **SymPy** engine, isolates the **first meaningful reasoning breakdown**, probes suspected misconceptions with one diagnostic question at a time, adapts teaching strategies when confusion persists, and only marks understanding demonstrated after a new SymPy-verified transfer problem is solved with valid mathematical reasoning.

---

## Problem Statement

A Class 10 student uploads a photo of a maths question and their attempted handwritten solution. Build an AI that identifies where their thinking broke down and helps them reach the correct solution—without handing over answers prematurely or equating passive agreement with mastery.

## First-Principles Reasoning & Why a Conventional Chatbot Is Insufficient

Conventional maths chatbots fail learners in four predictable ways:
1. **Answer-first spoofing**: Printing the full worked solution immediately deprives the student of productive struggle and hides whether they grasped the missing step.
2. **Final-answer bias**: Grading only the final line (`x = -1`) misses *where* the reasoning diverged (Step 3) and conflates an accidental slip with a conceptual misconception.
3. **Repetitive explanations**: Repeating the same algebraic explanation when a student says "I'm confused" rarely unlocks conceptual understanding.
4. **Illusion of competence**: Treating `"Oh, I get it now!"` or parroting a worked example as mastery leads to immediate failure on a slightly different problem.

## Product Innovation & Adaptive Learning Approach

- **Reasoning X-Ray + Editable Transcription Review**: Extracts structured steps, preserves uncertain/illegible symbols (`[illegible]`), and lets the student review and correct transcriptions before tutoring begins.
- **Observe First, Hypothesize Second**: Separates the objective **observed error** (e.g., Step 3 breaks equivalence) from competing **unconfirmed hypotheses** (invalid cancellation vs. zero-product misuse vs. calculation slip).
- **Deterministic Python State Machine + LLM**: Gemini interprets student responses and generates adaptive explanations, while Python deterministically controls 9 states (`ANALYZING` -> `AWAITING_TRANSCRIPTION_CONFIRMATION` -> `DIAGNOSING` -> `GUIDED_LEARNING` -> `PREREQUISITE_REPAIR` -> `INDEPENDENT_CORRECTION` -> `TRANSFER_CHECK` -> `UNDERSTANDING_DEMONSTRATED` / `NEEDS_ADDITIONAL_SUPPORT`), 8 teaching strategies, a 5-level Hint Ladder, and anti-spoiling / anti-repetition / anti-false-mastery guards.
- **Restricted SymPy Verification Service**: Independently verifies algebraic equivalence, detects lost/extraneous roots and domain restrictions, generates root-avoiding numerical counterexamples, and gates `INDEPENDENT_CORRECTION` and `TRANSFER_CHECK`—explicitly returning `unavailable` for out-of-scope problems.
- **Interactive SVG Pedagogical Visuals**: Parameterized, XSS-safe Balance Scale (with an interactive left-pan vs. both-pans toggle) and Concrete Factor Block diagrams driven by typed backend specifications.

## Alternatives Considered

| Area | Chosen Approach | Alternative Rejected | Rationale |
|---|---|---|---|
| **Tutor Control Flow** | Deterministic Python state machine (`state_machine.py`) + LLM interpreter | Pure prompt-driven chatbot or external agent framework | Prevents prompt drift, skipped diagnostic steps, premature root leaks, and false mastery claims while keeping behavior unit-testable. |
| **Math Verification** | Restricted SymPy parser with character/identifier allowlists & `{"__builtins__": {}}` | LLM self-grading or unrestricted `sympify()` / `eval()` | Eliminates code-execution risks and catches algebraic errors (like lost `x = 0` roots) that LLMs frequently miss. |
| **Handwriting OCR** | Editable `AWAITING_TRANSCRIPTION_CONFIRMATION` review + `[illegible]` flags | Auto-tutoring directly from raw OCR output | Handwritten exponents and minus signs are error-prone; reviewing prevents tutoring on a misread equation. |
| **Persistence (MVP)** | Thread-safe in-memory session store; zero disk persistence for images | PostgreSQL / vector DB / RAG | Avoids PII/image retention and unnecessary infrastructure while keeping the MVP focused and self-contained. |

*(See [docs/DECISIONS.md](docs/DECISIONS.md) for deeper architectural notes.)*

---

## Architecture Diagram

```mermaid
flowchart LR
    U[Student Browser\nReact + Vite + KaTeX + SVG] -->|PNG/JPG/WEBP <= 10MB| API[FastAPI Backend]
    API -->|Multimodal JSON + Injection Guard| GEM[Google GenAI SDK\nGEMINI_MODEL]
    API -->|Safe AST / Allowlist| SYM[SymPy Verifier\nEquivalence + Roots + Domain]
    API --> SM[Deterministic State Machine\n9 States / 8 Strategies / 5-Level Hint Ladder]
    SM --> STORE[(In-Memory Session Store\nNo Permanent Image Storage)]
```

---

## Reviewer Onboarding & Local Setup

### 2-Minute Reviewer Quickstart
Reviewers can explore both **Scenario A (Quick Learner)** and **Scenario B (Persistent Confusion)** immediately with **Offline Scripted Demo Mode** (no Gemini API key needed, explicitly badged `OFFLINE SCRIPTED DEMO — Not Live AI`), or supply a valid `GEMINI_API_KEY` in `backend/.env` to test **Real AI Mode** and live image uploads (`demo-assets/scenario_quadratic_cancellation.png` or `demo-assets/scenario_sign_error.png`).

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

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
# Edit backend/.env and set GEMINI_API_KEY=<your_active_gemini_key>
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

See `.env.example`, `backend/.env.example`, and `frontend/.env.example`:

| Variable | Location | Description | Default |
|---|---|---|---|
| `GEMINI_API_KEY` | `backend/.env` | Server-side Google Gemini API key (never commit) | `""` |
| `GEMINI_MODEL` | `backend/.env` | Multimodal Gemini model identifier | `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODEL` | `backend/.env` | Fallback model on transient 503/404 responses | `gemini-3-flash-preview` |
| `GEMINI_TIMEOUT_SECONDS` | `backend/.env` | API request timeout | `25` |
| `GEMINI_MAX_RETRIES` | `backend/.env` | Bounded retry attempts | `2` |
| `MAX_UPLOAD_MB` | `backend/.env` | Max uploaded image size | `10` |
| `ALLOWED_ORIGINS` | `backend/.env` | Comma-separated CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `VITE_API_BASE_URL` | `frontend/.env` | Backend API base URL (empty uses Vite proxy in dev) | `http://localhost:8000` |

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health, Gemini configuration check, SymPy availability |
| `GET` | `/api/demo/{scenario_id}` | Load synthetic Scenario A or B analysis |
| `POST` | `/api/analyze` | Multipart upload (`upload_mode`: `separate`, `combined`, `typed_question`; `question_image`, `solution_image`, `combined_image`, `question_text`; PNG/JPG/WEBP <= 10 MB) -> Gemini + SymPy analysis |
| `POST` | `/api/verify` | Re-run SymPy verification on student-edited transcription steps |
| `POST` | `/api/session` | Confirm transcription and start deterministic tutoring session |
| `POST` | `/api/session/{session_id}/respond` | Submit student response (or confusion signal) to advance state machine |
| `POST` | `/api/session/{session_id}/hint` | Request progressive hint (Levels 1–5) |
| `GET` | `/api/session/{session_id}` | Fetch full session detail, reasoning map, messages, and timeline |
| `GET` | `/api/session/{session_id}/summary` | Fetch final diagnostic report and recommendations |

---

## Two Demo Scenarios (Under 5-Minute Walkthrough)

Both scenarios use the same synthetic handwritten input (`demo-assets/scenario_quadratic_cancellation.png`) for `x^2 - 5x + 6 = 0`:
```text
x^2 - 5x = -6
x(x - 5) = -6
x - 5 = -6      <-- First invalid step (drops x without dividing -6 by x)
x = -1
```

- **Scenario A (Quick Learner)**: Recognizes the cancellation error after one diagnostic question -> corrects the original equation `(x - 2)(x - 3) = 0` -> solves a SymPy-verified transfer question (`x^2 - 7x + 12 = 0`) with reasoning -> `UNDERSTANDING_DEMONSTRATED`.
- **Scenario B (Persistent Confusion)**: Continues misunderstanding cancellation -> fails guided balancing -> routes to `PREREQUISITE_REPAIR` (`2x = 10` + Balance Scale SVG) -> switches strategies across turns -> delivers scaffolded worked example and transitions honestly to `NEEDS_ADDITIONAL_SUPPORT` without faking mastery.

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the step-by-step video walkthrough script (< 5 minutes).

---

## Actual Test Results

### Automated Pytest Suite (`backend/.venv/Scripts/python.exe -m pytest tests -v`)
All **46 tests passed** (`46 passed in 8.10s`) — see [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for the full QA test matrix:
- `tests/test_upload_modes.py` (8 passed): Mode A separate question & solution images sent together with explicit labels, Mode B combined photo, Mode C typed question + solution photo, missing question/solution rejections, blurry question & blurry solution uncertainty handling, unrelated question–solution mismatch confirmation, separate-mode invalid file/oversized checks, transcription correction recomputation & Gemini failure codes.
- `tests/test_verifier.py` (10 passed): invalid cancellation, lost `x = 0` root, domain restriction, valid equivalence, sign errors, incorrect factorisation, unsupported problems (`unavailable`), unclear `[illegible]` steps (`unavailable`), transfer verification, restricted parser blocking `__import__` / `eval`.
- `tests/test_state_machine.py` (5 passed): valid attempt skipping remediation, Scenario A quick-learner transitions, Scenario B persistent confusion & strategy switching, 5-level hint escalation, incorrect & reasoning-less transfer rejection.
- `tests/test_educational_audit.py` (7 passed): observed error vs. unconfirmed hypotheses, clarifying diagnostic follow-ups, multi-path branching from the same mistake, anti-answer-leak & anti-repetition guards, anti-false-mastery checks, dynamic SymPy-verified hints, prerequisite repair routing.
- `tests/test_qa_suite.py` (7 passed): Scenario A & B offline demo E2E, whitespace/invalid/malicious inputs, unsupported trig problem, blurry image + manual transcription correction, API failure codes (`504`/`429`/`503`/`502`), and Real AI vs. Offline Demo distinction.
- `tests/test_gemini_service.py` (3 passed, mocked Gemini): schema extraction & hypothesis normalization, invalid LLM JSON handling, timeout handling.
- `tests/test_api_integration.py` (3 passed, mocked Gemini + real SymPy): `/health`, full `/api/analyze -> /api/session -> /respond -> /hint -> /summary` flow, offline demo mode banner & execution.
- `tests/test_security_privacy.py` (3 passed): invalid MIME/magic-bytes/empty/>10MB upload rejection, prompt injection in image transcription & student messages.

### Frontend Build & Live HTTP Smoke Probe
- `npm --prefix frontend run build` (`tsc && vite build`) succeeded with 0 errors (`2.85s`).
- Live HTTP probe (`uvicorn` on `:8000` + `vite preview` on `:5173`): `GET /` (`200`), `GET /demo-assets/scenario_quadratic_cancellation.png` (`200`), Scenario A & Scenario B E2E transitions verified over live HTTP.
- **Live Gemini Multimodal API Probe (`gemini-3.5-flash-lite` & `gemini-2.5-flash`)**:
  - `POST /api/analyze` (`combined` mode with `demo-assets/scenario_quadratic_cancellation.png` on `gemini-3.5-flash-lite`) returned `200` (`Solve x^2 - 5x + 6 = 0`, `first_breakdown_step: 3`, SymPy `verified_invalid`).
  - `POST /api/analyze` (`separate` mode with mismatched question & solution images) returned `200` (`question_solution_match: "unrelated"`, `clarification_needed: true`).
  - `POST /api/session` + `POST /api/session/{id}/respond` (`real_ai` mode) returned `200` (`GUIDED_LEARNING`, `visual_explanations`).

---

## Where MathMirror AI Still Fails, Trade-offs & What I'd Do Next

- **Where MathMirror AI Still Fails (Known Limitations)**:
  - SymPy verifier covers single-variable Class 10 arithmetic, algebraic expressions, linear equations, quadratic equations, and polynomial factorisation; geometry proofs, trigonometry, and multi-sentence word problems are explicitly marked `unavailable`.
  - Transfer-check reasoning validation combines SymPy answer verification with LLM evaluation and keyword/length guards; adversarial prose using math keywords is still reliant on LLM judgment.
  - Sessions are in-memory only and reset on backend restart.
  - Very messy or cropped photos can still cause OCR ambiguity (mitigated by explicit `[illegible]` flags and editable transcription review before diagnosis).
- **Trade-offs**:
  - In-memory session storage avoids database setup and prevents retaining student photos or PII, at the cost of non-persistence across server restarts.
  - Deterministic Python state transitions trade open-ended conversational freedom for strict diagnostic-before-teaching guarantees, strategy switching, and SymPy-gated mastery.
  - Restricted SymPy AST parsing excludes advanced topics (`sin`, `cos`, geometry proofs) to guarantee zero arbitrary-code execution and zero false verification claims.
- **Explicit Assumptions**: Class 10 real-number domain is primary; students may submit either one combined photograph containing both the question and attempted solution, two separate photographs (`question_image` + `solution_image`), or a typed question paired with a handwritten solution photograph; students can review and edit extracted expressions before starting diagnosis.
- **Privacy Considerations**: Images are validated in-memory (MIME + magic bytes + 10 MB limit), never written to disk by MathMirror AI, and sent to the configured Gemini API for inference (no provider-side deletion guarantees are claimed). No unnecessary personal information is collected.
- **What I'd Do Next (Future Improvements)**:
  1. Add support for Class 10 systems of linear equations, word-problem equation extraction, and coordinate geometry checks in SymPy.
  2. Persist sessions and diagnostic analytics in PostgreSQL/Redis with teacher export.
  3. Add headless Playwright end-to-end UI tests in CI alongside the 46 Pytest unit/integration tests.
  4. Expand interactive manipulatives (algebra tiles for quadratic factorisation, number lines for roots).

---

## Deployment Configuration (Render Backend + Vercel Frontend)

- **Backend (Render)**: [render.yaml](render.yaml) configures a Python web service in `backend/` running `uvicorn app.main:app --host 0.0.0.0 --port $PORT` with health check `/health`. Set `GEMINI_API_KEY` and `ALLOWED_ORIGINS` (your Vercel origin) in Render's environment dashboard.
- **Frontend (Vercel)**: [vercel.json](vercel.json) builds `frontend/` into `frontend/dist` with SPA rewrites. Set `VITE_API_BASE_URL` in Vercel project settings to your Render backend URL.
