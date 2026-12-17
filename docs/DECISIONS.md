# Architectural Decisions (`DECISIONS.md`)

## 1. Deterministic Python State Machine vs. Pure Prompt-Driven Chatbot
- **Decision**: Separate conversational interpretation (Gemini) from pedagogical control flow (a deterministic Python state machine in `backend/app/state_machine.py`).
- **Why**: LLMs frequently skip diagnostic phases, leak full solutions when asked nicely, or award mastery when a student says "Got it!" without proving transfer. Keeping transitions (`DIAGNOSING` -> `GUIDED_LEARNING` -> `PREREQUISITE_REPAIR` -> `INDEPENDENT_CORRECTION` -> `TRANSFER_CHECK` -> `UNDERSTANDING_DEMONSTRATED` / `NEEDS_ADDITIONAL_SUPPORT`) in Python makes behavior testable, auditable, and immune to prompt drift.
- **Alternative Considered**: LangGraph / external agent framework or single-prompt system instructions. Rejected to keep dependencies minimal, transparent, and strictly deterministic.

## 2. Restricted SymPy Verification vs. LLM Self-Grading
- **Decision**: Implement an independent symbolic math verifier (`backend/app/verifier.py`) with strict character, length, and identifier allowlists (`global_dict={"__builtins__": {}, ...}`), completely banning `eval()` and unrestricted `sympify()`.
- **Why**: Vision-language models can misjudge algebraic equivalence or miss lost solutions (e.g., dividing `x^2 = 5x` by `x` loses `x = 0`). SymPy verifies step equivalence, checks domain restrictions, and validates transfer questions *before* presenting them.
- **Alternative Considered**: Passing raw strings to `sympify()` or relying solely on Gemini's step status. Rejected due to arbitrary code execution risk in `sympify`/`eval` and hallucinated math checks.
- **Honest Limitation**: Geometry proofs, multi-step word problems without equations, and trigonometry/calculus fall outside Class 10 algebra scope and are explicitly marked `unavailable` rather than falsely verified.

## 3. Editable Transcription Review Before Tutoring
- **Decision**: Insert an `AWAITING_TRANSCRIPTION_CONFIRMATION` phase (`UploadReviewView`) where students inspect and correct extracted steps and re-run SymPy before tutoring starts.
- **Why**: Handwritten superscripts (`x^2` vs `2x`) and minus signs (`-` vs `=`) are common OCR failure modes. Never silently inventing illegible symbols avoids tutoring a student on a hallucinated transcription.

## 4. In-Memory Session Store for MVP
- **Decision**: Use a thread-safe in-memory store (`backend/app/session_store.py`) and never write uploaded images to disk.
- **Why**: Aligns with privacy minimization (no PII, no persistent image retention) and keeps the MVP self-contained without database setup.
- **Trade-off**: Sessions reset on server restart and do not scale across multiple worker processes without an external store like Redis.

## 5. Safe KaTeX Rendering & Parameterized SVG Visuals
- **Decision**: Parse isolated math spans in `MathText.tsx` with `katex.render` into DOM refs, and render visual analogies via React SVG components (`BalanceScaleSVG.tsx`, `ConcreteObjectsSVG.tsx`) driven by a typed `VisualizationSpec` schema.
- **Why**: Prevents XSS or arbitrary executable HTML from LLM outputs while providing crisp mathematical typesetting and concrete visual analogies.

## 6. Explicit Offline Scripted Demo Mode Alongside Real AI Mode
- **Decision**: Provide both Real AI Mode (prefilled inputs processed live by Gemini + SymPy) and an explicitly badged `OFFLINE SCRIPTED DEMO — Not Live AI` mode.
- **Why**: Reviewers without a working Gemini API key can still inspect the full adaptive flow without confusing deterministic scripts for live LLM inference.
