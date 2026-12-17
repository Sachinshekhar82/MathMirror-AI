# MathMirror AI — QA Test Report

**Audit Date:** 2026-12-16  
**Scope:** Functional, Integration, Mathematical Correctness, Educational Reasoning, Usability/Build, Security, and Failure-Handling Verification  
**Test Environments:**
- Automated Backend & Integration Suite: `backend\.venv\Scripts\python.exe -m pytest tests -v` (`46 passed, 0 failed` in `8.10s`, using deterministic mocked Gemini responses for AI unit/failure tests and live SymPy + FastAPI `TestClient`).
- Frontend TypeScript & Vite Build: `npm --prefix frontend run build` (`tsc && vite build`, exit code `0`, `dist/assets/index-D7CNPp11.js` built in `2.70s`).
- Live Local HTTP Server E2E Probe: `uvicorn` (`127.0.0.1:8000`) + `vite preview` (`127.0.0.1:5173`).
- Live Gemini Multimodal API Probe (`gemini-2.5-flash`): Direct call against Google GenAI endpoint with configured `backend/.env` key.

---

## 1. Test Cases & Observed Results

| Test ID | Category | Inputs | Expected Behaviour | Actual Behaviour | Status |
|---|---|---|---|---|---|
| `QA-01` | Functional / E2E (Scenario A) | `GET /api/demo/scenario_a`, `POST /api/session` (`offline_demo`), Turn 1: `"I removed x from the left side without dividing -6 by x on both sides."`, Turn 2: `"(x - 2)(x - 3) = 0, so x = 2 or x = 3"`, Turn 3: `"x = 3 or x = 4"` + factoring reasoning | Advances `DIAGNOSING -> INDEPENDENT_CORRECTION -> TRANSFER_CHECK -> UNDERSTANDING_DEMONSTRATED`; SymPy verifies original & transfer solutions; summary reports `understanding_demonstrated: true`. | Passed both in Pytest (`test_qa_01_scenario_a_quick_learner_offline_demo_e2e`) and live HTTP probe (`DIAGNOSING -> INDEPENDENT_CORRECTION -> TRANSFER_CHECK -> UNDERSTANDING_DEMONSTRATED`). | **PASS** |
| `QA-02` | Functional / E2E (Scenario B) | `GET /api/demo/scenario_b`, `POST /api/session` (`offline_demo`), Turn 1: `"I cancelled x because x is outside the bracket."`, Turn 2: `"x = 20 because we multiply 10 by 2."`, Turn 3-4: `is_confused=true` | Switches strategies without repeating; shows `balance_scale` SVG; routes to `PREREQUISITE_REPAIR` (`2x = 10`); escalates to `NEEDS_ADDITIONAL_SUPPORT` with worked example; never forces mastery. | Passed in Pytest (`test_qa_02_scenario_b_persistent_confusion_offline_demo_e2e`) and live HTTP probe (`DIAGNOSING -> GUIDED_LEARNING -> PREREQUISITE_REPAIR -> PREREQUISITE_REPAIR -> NEEDS_ADDITIONAL_SUPPORT`). | **PASS** |
| `QA-03` | Educational / State Machine | Same breakdown (`x(x-5)=-6 -> x-5=-6`) across 3 student responses: calculation slip vs. zero-product misuse vs. invalid cancellation | Produces 3 distinct learning paths (`INDEPENDENT_CORRECTION` + `hyp-slip` confirmed vs. `COUNTEREXAMPLES` + `concrete_groups` vs. `VISUAL_EXPLANATIONS` + `balance_scale`). | Verified in `test_same_mistake_produces_three_different_learning_paths`; all 3 paths diverged as expected. | **PASS** |
| `QA-04` | Educational / Anti-Loop & Anti-Leak | Repeated `is_confused=true` (4 turns); mocked LLM leaking `x = 2` / `x = 3`; `"Oh, I get it now!"`; `"I understand how to do it now"` in `TRANSFER_CHECK` | Strategy never repeats consecutively; leaked roots intercepted by `_discloses_answer_prematurely`; self-reported mastery never advances to `INDEPENDENT_CORRECTION` or `UNDERSTANDING_DEMONSTRATED`. | Verified in `test_prevents_premature_answer_disclosure_and_repetitive_explanations`, `test_prevents_unsupported_mastery_claims`, and `test_persistent_confusion_and_strategy_switching`. | **PASS** |
| `QA-05` | Mathematical Correctness | `x^2 - 5x + 6 = 0` steps; `x^2 = 5*x -> x = 5`; `(x^2 - 4)/(x - 2) = 0` with `x = 2`; `2(x - 3) = 10 -> 2x - 3 = 10`; `x^2 - 5x + 6` vs `(x - 1)(x - 6)` | Detects first invalid step (Step 3), lost root `x = 0`, domain restriction excluding `x = 2`, sign error at Step 1, and incorrect factorisation; Hint L3 counterexample avoids leaking roots. | Verified across 10 tests in `tests/test_verifier.py` and `test_verified_dynamic_hints_never_reference_wrong_problem_or_leak_roots`. | **PASS** |
| `QA-06` | Failure / Invalid Inputs | Whitespace-only `"    "` to `/respond`; `"banana"` in `INDEPENDENT_CORRECTION`; wrong transfer answer `"x = 1 or x = 12"`; transfer answer without reasoning | Whitespace returns HTTP `422`; `"banana"` fails SymPy check and stays out of `TRANSFER_CHECK`; wrong transfer returns to `GUIDED_LEARNING`; missing reasoning stays in `TRANSFER_CHECK`. | Verified in `test_qa_03_whitespace_and_invalid_student_inputs` and `test_incorrect_and_reasoningless_transfer_response`. | **PASS** |
| `QA-07` | Scope / Unsupported Equations | `"Prove sin(x)^2 + cos(x)^2 = 1"` via `POST /api/verify` and `POST /api/session` | Explicitly sets `sympy_report.overall_status = "unavailable"` and `verification_status = "unavailable"`; tutoring explains symbolic verification is unavailable. | Verified in `test_qa_04_unsupported_equation_marked_unavailable` and `test_unsupported_maths_problem_marked_unavailable`. | **PASS** |
| `QA-08` | OCR / Blurry & Incorrect Transcription | Blurred PIL PNG + mocked Gemini returning `has_uncertainty=true`, `[illegible]` step; student edits step and calls `POST /api/verify` | Flags `transcription_uncertainty`, marks illegible step `uncertain`, SymPy reports `unavailable`; after manual edit, `POST /api/verify` updates `first_breakdown_step = 3`. | Verified in `test_qa_05_blurry_image_and_incorrect_transcription_manual_correction`. | **PASS** |
| `QA-09` | Failure / LLM & API Errors | Mocked `GeminiTimeoutError`, `GeminiQuotaError`, `GeminiConfigError`, and malformed JSON (`"NOT JSON AT ALL"`) on `/api/analyze` and `/respond` | Maps deterministically to HTTP `504`, `429`, `503`, and `502` with descriptive error payloads. | Verified in `test_qa_06_api_failure_modes_on_analyze_and_respond`, `test_invalid_llm_json_raises_controlled_error`, and `test_api_timeout_raises_gemini_timeout_error`. | **PASS** |
| `QA-10` | Mode Distinction | Compare `mode="real_ai"` vs `mode="offline_demo"` sessions across `/api/session`, `/respond`, `/hint` | Real AI returns `is_offline_demo: false`, `demo_banner: null`; Offline Demo returns `is_offline_demo: true`, `demo_banner: "OFFLINE SCRIPTED DEMO — Not Live AI"`. | Verified in `test_qa_07_real_ai_vs_offline_demo_distinction` and `test_offline_demo_mode_works_without_gemini_key`. | **PASS** |
| `QA-11` | Security & Upload Validation | `text/plain`, spoofed PNG bytes, empty file, `> 10 MB` file; `__import__('os')` / `eval(...)` in SymPy; prompt injection in image & student text | Rejects invalid uploads with `400`/`413`; blocks unsafe SymPy tokens; flags `prompt_injection_detected=true` and overrides compromised step grades via SymPy. | Verified in `tests/test_security_privacy.py` (3/3 passed) and `test_restricted_parser_blocks_unsafe_eval_input`. | **PASS** |
| `QA-12` | Usability / Build & Live Serve | `npm --prefix frontend run build`; live `uvicorn` + `vite preview` HTTP probe (`GET /`, `GET /demo-assets/scenario_quadratic_cancellation.png`) | TypeScript compiles cleanly, Vite bundles KaTeX/UI, local servers return HTTP `200` for app shell and synthetic demo image. | `tsc && vite build` exited `0`; live HTTP probe returned `FE: 200`, `IMG: 200`. | **PASS** |
| `QA-13` | Live Gemini Multimodal API | Live `POST /api/analyze` (`combined` mode on `scenario_quadratic_cancellation.png`, `separate` mode with mismatched `scenario_sign_error.png`), plus `POST /api/session` + `/respond` (`real_ai`) against `gemini-2.5-flash` | Extracts question & steps, detects Step 3 breakdown + SymPy `verified_invalid`, flags unrelated separate images (`unrelated`, `clarification_needed=true`), and generates live adaptive tutoring turn. | Combined `/api/analyze` returned `200` (`first_breakdown_step: 3`, SymPy `verified_invalid`); separate mismatched images returned `200` (`question_solution_match: "unrelated"`, `clarification_needed: true`); live `/respond` returned `200` (`GUIDED_LEARNING`, `visual_explanations`). | **PASS** |
| `QA-14` | Multi-Mode Upload Workflow | `tests/test_upload_modes.py`: Mode A (`separate`), Mode B (`combined`), Mode C (`typed_question`), missing question/solution (`400`), blurry question/solution, unrelated question–solution (`clarification_needed=true`, SymPy `unavailable`), separate invalid MIME/oversized (`400`/`413`), transcription re-verify & Gemini failures | All 3 upload modes validated; separate photos sent together with distinct labels; missing/invalid inputs rejected; unrelated/blurry inputs request confirmation without fabricating steps. | All 8 tests in `tests/test_upload_modes.py` passed (`46 passed` total). | **PASS** |

---

## 2. Critical Defects Found & Fixed During QA

1. **Mixed Prose + Math Answer Extraction Failure (`demo_service.py`)**:
   - *Defect*: When a student submitted `" (x - 2)(x - 3) = 0, so x = 2 or x = 3"` in `INDEPENDENT_CORRECTION`, passing the raw string to SymPy caused a parse error (`Unsupported identifier: so`), falling back to `unavailable`.
   - *Fix*: Added `_extract_math_candidate` in `backend/app/demo_service.py` to isolate equations/roots before SymPy verification.
2. **Whitespace-Only Student Messages Accepted (`schemas.py`)**:
   - *Defect*: `RespondRequest.student_message` used `min_length=1` without stripping whitespace, allowing `"    "` through to the state machine.
   - *Fix*: Applied `StringConstraints(strip_whitespace=True, min_length=1)` in `backend/app/schemas.py`, returning HTTP `422` on blank input.
3. **Scenario B Turn 1 Classification Overlap (`demo_service.py`)**:
   - *Defect*: `"I cancelled x because x is outside the bracket."` matched the generic `"cancelled"` partial-clarification branch instead of `INVALID_CANCELLATION`, keeping the session in `DIAGNOSING`.
   - *Fix*: Scoped the partial-clarification branch to descriptions lacking causal rule phrases (`because`, `outside`, `rule`, `allowed`, `so `).
4. **Educational Audit Fixes (Completed Prior to Final QA Run)**:
   - Separated observed error from competing unconfirmed hypotheses (`calculation_slip` included), replaced hardcoded `x(x - 5) = -6` hints with SymPy-verified `find_verified_counterexample`, removed `x = 5` leak in `demo_service.py` prerequisite repair, and added `_discloses_answer_prematurely` and `_is_repetitive_reply` guards.

---

## 3. Unresolved Defects & Remaining Limitations

1. **No Automated Browser-DOM / Visual Regression Runner**:
   - Frontend layout, KaTeX rendering, and SVG responsiveness were verified via `tsc && vite build`, `modern-web-guidance` static audits, and live HTTP serving (`vite preview` `200`), rather than an automated headless browser (Playwright/Cypress) click-through.
2. **Symbolic Scope & Session Persistence**:
   - SymPy verification supports single-variable Class 10 arithmetic, algebraic expressions, linear equations, quadratic equations, and factorisation; other topics are explicitly marked `unavailable`. Sessions are in-memory only and reset on backend restart.
