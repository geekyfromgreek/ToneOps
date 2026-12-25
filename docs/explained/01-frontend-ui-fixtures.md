# Module 01: Frontend UI with Fixture Data

## 1. The problem it solves, in plain words

When a text-to-speech (TTS) model reads an Indian multilingual sentence out loud, a clip can sound smooth while still getting a critical number, booking code, or medicine dose wrong. Listening to hundreds of audio clips manually is slow, and staring at raw JSON logs makes it hard to tell *where* the voice went wrong.

This module builds the browser interface for ToneOps using static fixture data ("Sample data"). It gives a developer or QA reviewer three views:
- **Runs** (`/`): launch a test run with valid model/speaker combinations and watch case progress.
- **Inspector** (`/runs/[id]`): listen to the audio waveform, read the expected text aligned word by word against what speech-to-text (STT) heard, click a wrong token to inspect the failed field, switch between before and after fix clips, and label whether the flag is a real bug or an STT mistake.
- **Scorecard** (`/scorecard`): view model pass rates, latency, credit spend, judge accuracy, and unsolved failures.

No Sarvam API keys live in the browser, and no live Sarvam credits are spent in this step.

---

## 2. How data flows through it, with one real example from input to output

Trace case `BANK-HI-01` in `frontend/src/lib/fixtures.ts`:
1. **Fixture source (`frontend/src/lib/fixtures.ts`):** `SAMPLE_RUNS[0].items[0]` stores the input sentence (`"आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।"`), the two `saaras:v4` transcripts (`verbatim` and `codemix`), the audio URL (`/samples/case-bank-01-before.wav`), real word timestamps (`wordTimestamps`), pre-aligned word pairs (`alignedWords`), failed field details (`failedFields`), and an optional `fixAttempt`.
2. **Typed API layer (`frontend/src/lib/api.ts`):** `getRun("run-sample-001", true)` returns a cloned `BenchmarkRun` object typed against `frontend/src/lib/types.ts`. Later in Step 3, setting `useSampleOnly = false` switches `fetchJson` to call `/api/v1/runs/...`, which `frontend/next.config.ts` proxies to FastAPI.
3. **Inspector state (`frontend/src/app/runs/[id]/page.tsx`):** The page selects the first flagged case (`BANK-HI-01`) and pre-selects `field-emi-amount`.
4. **Waveform rendering (`frontend/src/components/WaveformInspector.tsx`):** `WaveSurfer.create` fetches `/samples/case-bank-01-before.wav`, decodes it in the browser, renders the waveform bars, and uses `RegionsPlugin` to draw a red region between `0.85s` and `1.58s` only because `hasRealTimestamps` is `true`.
5. **Word alignment and click-to-inspect (`frontend/src/components/WordDiffAligner.tsx`):** Each token renders expected text on top and heard text underneath. Token 2 (`₹1,840` vs `एक सौ चौरासी रुपये`) is marked as a mismatch. Clicking it toggles `selectedFieldId` and triggers `seekRequest` to `0.85s` on the waveform, expanding the `Failed field: emi_amount` panel.
6. **Before/after fix and human review (`BeforeAfterPlayer.tsx`, `runs/[id]/page.tsx`):** Toggling `After fix` switches `activeAudioUrl` to `/samples/case-bank-01-after.wav` and crossfades to the rewritten input (`"एक हज़ार आठ सौ चालीस रुपये"`), dropping WER from `0.27` to `0.08`. Clicking `Mark as bug` calls `submitHumanReview` and updates the local human label badge.

---

## 3. Walkthrough of each file and the important functions

- `frontend/src/lib/types.ts`: Defines TypeScript interfaces (`BenchmarkRun`, `CaseEvaluation`, `AlignedWord`, `FailedField`, `FixAttempt`, `ScorecardSummary`, `ViewState`) matching the backend data model.
  - *Term:* **TypeScript interface** - a compile-time contract describing the exact shape and field types of an object so typos or missing properties fail during `tsc --noEmit` instead of in the browser.
- `frontend/src/lib/fixtures.ts`: Single source of sample runs (`SAMPLE_RUNS`), model-to-speaker mappings (`SAMPLE_SPEAKERS_BY_MODEL`), and scorecard metrics (`SAMPLE_SCORECARD`), plus four locally generated `.wav` files in `frontend/public/samples/`.
- `frontend/src/lib/api.ts`: Typed client functions (`listRuns`, `getRun`, `createRun`, `submitHumanReview`, `triggerFixRetest`, `getScorecard`). Each returns `{ data, isSampleData }`.
- `frontend/src/app/globals.css` & `frontend/src/app/layout.tsx`: Loads Google Fonts `Plus_Jakarta_Sans`, `Anek_Latin`, and `Anek_Devanagari`, configures the light gallery canvas (`#EFEFF6`), crisp white card surfaces (`#FFFFFF`), rounded dark charcoal panels (`#14141A`), and violet primary accent (`#644CE0`) with an accessible `Dark mode` toggle, `tabular-nums`, `.pixgro-grid-bg`, and `prefers-reduced-motion` guards.
- `frontend/src/components/AppShell.tsx`: Provides `UiContext` (sharing `viewState` and `isDark`), initializes `Lenis` smooth scrolling with reduced-motion fallback, renders the top `scrollYProgress` bar, the 3-part header (`ToneOps` logo left, dark `#24242C` nav pill with `#644CE0` active indicator center, `"Sample data"` badge, `State` switcher, and theme toggle right), and the rounded `#14141A` footer with harness and guardrail summary.
- `frontend/src/components/StorySection.tsx` & `frontend/src/components/VisualClips.tsx`: Visual storytelling layout built around artistic gallery imagery (`art-hero-prism.jpg`, `art-banking-balance.jpg`, `art-railways-rhythm.jpg`, `art-repair-arc.jpg`), a wide rounded hero banner with a play-to-inspect action, dark `#14141A` pipeline rows with stacked square hover previews, a scroll-darkening `Why ToneOps` statement, dual marquees, 3-column `01` to `03` square-framed dark cards, 2x2 white and violet bento cards, a 3-column 1:1 scenario gallery, and `ScrollProductStage` showing `BANK-HI-01` in `Before fix` and `After fix` modes.
- `frontend/src/components/StatePanel.tsx`: Shared wrapper rendering accessible loading skeletons, empty guidance, error alert with retry button, or a partial-data warning banner across all three screens.
- `frontend/src/components/StatusPill.tsx`: Maps run statuses, evaluation statuses (`fail`, `review`, `pass`), human labels, and fix outcomes (`fixed`, `unchanged`, `worse`) to consistent labels and color tokens.
- `frontend/src/components/RunForm.tsx`: Form for launching runs. Updates the speaker `<select>` whenever the primary selected model changes so invalid `(model, speaker)` pairs cannot be submitted, and validates credit cap bounds (`1` to `1000`).
- `frontend/src/components/WaveformInspector.tsx`: Wraps `wavesurfer.js` (with `backend: "WebAudio"`, explicit `AudioContext.resume()` on user interaction, mute/volume controls, and placeholder clip labelling) and `RegionsPlugin`.
  - *Term:* **Waveform** - a visual graph of audio amplitude over time.
  - *Term:* **RegionsPlugin** - a `wavesurfer.js` extension that draws shaded time intervals over the waveform.
  - Key rule: regions are cleared and only added when `hasRealTimestamps` is `true` and `wordTimestamps` is non-empty (`HLTH-HI-03` has `hasRealTimestamps: false`, so zero markers are drawn).
- `frontend/src/components/WordDiffAligner.tsx`: Renders aligned expected/heard word chips and an animated expandable panel (`AnimatePresence`) showing accepted spoken forms, heard value, and failure reason, plus raw `saaras:v4` `verbatim` and `codemix` transcripts.
- `frontend/src/components/BeforeAfterPlayer.tsx`: Crossfades between original and rewritten TTS text/transcripts and reports WER change.
- `frontend/src/app/page.tsx`, `frontend/src/app/runs/[id]/page.tsx`, `frontend/src/app/scorecard/page.tsx`: The three Day 1 pages. `runs/[id]/page.tsx` also registers global keyboard listeners for `Space` (play/pause), `J` (next flagged case), and `K` (previous flagged case), ignoring keystrokes when focus is inside form controls.

---

## 4. Why this design and library, what else we could have used, and the trade-off

- **Next.js (App Router) + TypeScript:** Gives file-based routing (`/`, `/runs/[id]`, `/scorecard`), font optimization (`next/font/google`), and server-side `/api/v1/*` rewrites via `next.config.ts` so the browser never calls Sarvam directly. Alternative: plain Vite + React Router (simpler bundle, but requires manual proxy config and font setup). Trade-off: Next.js adds a build step and `node_modules` weight in exchange for built-in routing, font loading, and API proxying.
- **wavesurfer.js + RegionsPlugin:** Renders interactive waveforms, supports seeking by seconds, and highlights exact timestamp spans. Alternative: a plain `<audio>` element or custom `<canvas>` decoder (much lighter, but lacks clickable waveform scrubbing and region overlays). Trade-off: `wavesurfer.js` relies on Web Audio decoding in the browser, so headless or offline clips need fallback handling if decoding fails.
- **Motion (`motion/react`):** Used strictly for purposeful state transitions (`150` to `250 ms`), wrapped in `<MotionConfig reducedMotion="user">`. Alternative: raw CSS transitions (zero extra JS, but harder to animate unmounting panels like `AnimatePresence`).

---

## 5. What can fail and how we handle it

1. **Missing word timestamps:** STT responses without `word` timestamps must not show guessed marker positions. `WaveformInspector` checks `hasRealTimestamps && wordTimestamps?.length` and disables regions while stating `"No word timestamps available for this clip. Waveform markers disabled."`
2. **Audio load or decode failure:** If a `.wav` URL returns 404 or fails `AudioContext` decoding, `ws.on("error")` disables the play button and displays `"Audio could not be decoded for this clip."`
3. **Keyboard shortcut interference:** Pressing `Space`, `J`, or `K` while typing a run title or credit cap would disrupt input. The `keydown` handler returns early when `event.target` is an `INPUT`, `TEXTAREA`, or `SELECT`.
4. **Mobile overflow at 375px:** Long tables and word grids can push the viewport wide. Tables sit inside `overflow-x-auto` containers, and word tokens wrap cleanly inside `flex-wrap`.
5. **Backend unavailable:** Every `api.ts` read function is typed and currently runs in `useSampleOnly = true` mode with explicit `"Sample data"` badges so UI work never presents sample figures as live test results.

---

## 6. A 60 second spoken explanation for interviews

"For ToneOps, the core UI question is simple: how can a reviewer see what a voice model said wrong in under five seconds? Instead of building generic dashboard cards, I made the Failure Inspector the centerpiece. On top is a `wavesurfer.js` waveform that only renders failure regions when we have real word-level timestamps from `saaras:v4` speech-to-text, never guessed positions. Below it, the expected sentence and heard transcript are aligned word by word so mismatches like dropping a digit in ₹1,840 stand out immediately. Clicking the bad word jumps the playhead to that timestamp and expands the failed field details, including accepted spoken forms and both `verbatim` and `codemix` transcripts. Reviewers can toggle before-and-after fix audio, mark bugs with one click, and move between failures with `J`, `K`, and `Space`. All components sit behind a typed API client and explicit loading, empty, error, and partial states."

---

## 7. Five likely interview questions with answers

1. **Why did you avoid marking waveform regions when word timestamps are missing?**
   Guessing word positions by dividing audio duration evenly by word count misleads reviewers on pauses, numbers, and mixed scripts. Only marking regions when `saaras:v4` returns real timestamps keeps the visual evidence trustworthy.
2. **How do you ensure keyboard shortcuts (`Space`, `J`, `K`) do not break forms or accessibility?**
   The global `keydown` handler checks `event.target.tagName` and ignores events inside `INPUT`, `TEXTAREA`, and `SELECT`, while `preventDefault()` on `Space` prevents unwanted page scrolling during audio playback.
3. **Why keep `useSampleOnly` and `"Sample data"` badges inside `api.ts` instead of hardcoding values inside components?**
   Centralizing fixtures in `fixtures.ts` behind `api.ts` keeps components decoupled from data origin. Switching to FastAPI in Step 3 requires changing the flag and endpoint wiring rather than rewriting UI components.
4. **How did you handle light and dark mode contrast for status colors like fail and review?**
   Instead of reusing light-mode hex values on dark surfaces, `globals.css` defines separate CSS custom properties under `html.dark` (`#F2746B` fail, `#42C890` pass, `#F0B042` review on `#18233A` surfaces) so text stays readable in both themes.
5. **Why wrap the app in `<MotionConfig reducedMotion="user">`?**
   It reads the user's operating system `prefers-reduced-motion` setting and disables non-essential transform/fade animations globally, matching our CSS `@media (prefers-reduced-motion: reduce)` rule.

---

## 8. One small change you can try, to check you understand it

Open `frontend/src/lib/fixtures.ts`, find `eval-health-03` (`HLTH-HI-03`), and change `hasRealTimestamps` to `true` while adding a `wordTimestamps` array and `startSec`/`endSec` on token 4 (`Metformin`). Reload `/runs/run-sample-001`, select `HLTH-HI-03`, and verify that the waveform red region and `"Jump to ..."` button appear automatically without touching any React component.

---

## Untested / Unfinished in This Module

- **Live backend integration:** `api.ts` currently uses `useSampleOnly = true` fixture responses; real FastAPI persistence and Sarvam synthesis start in Steps 3 and 4.
- **Playground and Report screens:** Deferred past Day 1 per the Day 1 order.
- **Automated frontend unit/E2E tests:** TypeScript typechecking (`tsc --noEmit`), Next.js production build (`next build`), and live Chromium browser inspection (desktop `1280x800` and mobile `375x812`, light/dark modes, `wavesurfer.js` decoding and region rendering, `After fix` toggle, and missing-timestamp clip handling) have been verified. Automated Playwright/Vitest specs are not added yet.
