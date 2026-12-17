# MathMirror AI — Demo Walkthrough Script (Under 5 Minutes)

**Target Runtime:** ~4 minutes 20 seconds  
**Shared Problem Across Both Scenarios:** `x² − 5x + 6 = 0` with synthetic handwritten attempt (`x² − 5x = −6` -> `x(x − 5) = −6` -> `x − 5 = −6` -> `x = −1`).

---

## 0:00 – 0:45 | Problem & First-Principles Philosophy (Landing View)
- Open MathMirror AI at `http://localhost:5173`.
- Contrast MathMirror AI with a conventional maths chatbot: printing `x = 2, 3` skips diagnosis and rewards passive reading.
- Highlight the live **Reasoning X-Ray Preview** on the landing page and the 4-stage pipeline: *Reasoning X-Ray -> SymPy Equivalence Gate -> Adaptive Strategy Switching -> Transfer Verification*.

## 0:45 – 1:40 | Upload, Editable Transcription Review & Reasoning X-Ray
- Click **Try Interactive Demo Scenarios** -> choose **Scenario A (Quick Learner)** (note **Real AI Mode** vs explicitly badged **Offline Scripted Demo**).
- Show the synthetic notebook image (`demo-assets/scenario_quadratic_cancellation.png`), the privacy notice (images processed in-memory, never permanently stored), and live KaTeX previews next to each editable step.
- Click **Inspect Reasoning X-Ray**:
  - Point out the connected equivalence trace: Steps 1 & 2 are valid (`≡`), while **Step 3** (`x - 5 = -6`) is flagged as the **First Reasoning Breakdown** (`≠`), losing roots `2` and `3`.
  - Emphasize that **Candidate Misconception Hypotheses** (invalid cancellation, zero-product misuse, calculation slip) are explicitly marked **Unconfirmed** until the student responds.

## 1:40 – 2:50 | Scenario A: Quick Learner (`UNDERSTANDING_DEMONSTRATED`)
- Click **Start Diagnostic Tutoring**.
- Show the 3-panel workspace: Left (image + X-Ray steps), Center (diagnostic question + 5-level Hint Ladder bar), Right (mini state stepper, hypotheses, strategy timeline).
- Use Demo Quick-Fill **1. Spot cancellation error** (`"I removed x from the left side without dividing -6 by x on both sides."`) -> state advances to `INDEPENDENT_CORRECTION`.
- Use Demo Quick-Fill **2. Fix original quadratic** (`x = 2 or x = 3` + factoring reasoning) -> SymPy verifies and issues a fresh **Transfer Question** (`x² − 7x + 12 = 0`).
- Use Demo Quick-Fill **3. Solve transfer question** (`x = 3 or x = 4` + factoring reasoning) -> reaches `UNDERSTANDING_DEMONSTRATED`.

## 2:50 – 4:20 | Scenario B: Persistent Confusion (`NEEDS_ADDITIONAL_SUPPORT`)
- Click **Demo Scenarios -> Scenario B (Persistent Confusion)** using the **same problem** (`x² − 5x + 6 = 0`).
- Submit **1. Misconception answer** (`"I cancelled x because x is outside the bracket."`) -> tutor detects `invalid_cancellation`, switches strategy to **Visual Explanations**, and renders the interactive **Balance Scale SVG** (toggle *"Change left side only"* vs *"Apply same op to BOTH sides"*).
- Submit **2. Fail balancing check** (`x = 20`) -> state routes to `PREREQUISITE_REPAIR` with a simpler micro-exercise (`2x = 10`), never leaking `x = 5`.
- Click **"I am confused"** twice -> strategy switches without repetition, delivers a **Scaffolded Worked Example**, and terminates honestly at `NEEDS_ADDITIONAL_SUPPORT` with a recommendation for teacher/human follow-up.
- Open **Learning Journey** and **Session Summary** to show the complete strategy-switch timeline.
