# 06. Hero Loop Video, Live API Client, and Backend Deployment

## 1. The problem it solves, in plain words

The frontend needed two things to feel finished and ready for live evaluations: an atmospheric, on-brand looping background video inside the hero showcase card, and an exact API client + Docker container so the FastAPI backend can be deployed to Hugging Face Spaces or Render and connected to `https://toneops.vercel.app/`.

---

## 2. How data flows through it, with one real example from input to output

1. Browser loads `/`, playing `/videos/toneops-hero-bg.mp4` (`muted`, `autoPlay`, `loop`, `playsInline`) with `art-hero-prism.jpg` as poster and reduced-motion fallback.
2. When `TONEOPS_API_ORIGIN` is configured on Vercel, `frontend/next.config.ts` proxies `/api/v1/*` straight to FastAPI (`Dockerfile` serving on port `7860` / `$PORT`).
3. Calling `executeRun(runId)` hits `POST /api/v1/runs/{runId}/execute`, `submitHumanReview` hits `POST /api/v1/runs/{runId}/cases/{evalId}/review`, and `triggerFixRetest` hits `POST /api/v1/runs/{runId}/cases/{evalId}/retest`.
4. If the backend is offline or `useSampleOnly` is `true`, reads cleanly fall back to `SAMPLE_RUNS`.

---

## 3. Walkthrough of each file and the important functions

- `frontend/public/videos/toneops-hero-bg.mp4`: 8-second, 24fps seamless H.264 loop (`1.2 MB`) rendered procedurally with `numpy` + `ffmpeg` using ToneOps' obsidian/violet/emerald palette and harmonic acoustic waves.
- `frontend/src/components/StorySection.tsx`: Displays the looping `<video>` inside the notched hero card with `motion-reduce:hidden` fallback to `art-hero-prism.jpg`.
- `frontend/src/lib/api.ts`: Aligns client paths with FastAPI (`executeRun`, `listPacks`, `submitHumanReview`, `triggerFixRetest`).
- `Dockerfile` & `.dockerignore`: Minimal Python 3.12 + `uv` container image running `uvicorn toneops.main:app` on `${PORT:-7860}`, compatible with Hugging Face Spaces Docker and Render.

---

## 4. Why this design and library, what else we could have used, and the trade-off

- **Procedural `numpy` + `ffmpeg` loop video:** Zero licensing issues, exact brand colors, seamless loop math via integer wave harmonics, and tiny `1.2 MB` payload. Alternative: large stock MP4 (generic look, heavy bundle).
- **Single `Dockerfile` for both HF Spaces and Render:** Uses `${PORT:-7860}` so the exact same image deploys to either platform without edits.

---

## 5. What can fail and how we handle it

- **Reduced motion preference:** Users with `prefers-reduced-motion: reduce` automatically see the static `art-hero-prism.jpg` instead of the looping video.
- **Backend cold start or missing `SARVAM_API_KEY`:** Keep secrets in the backend host's **Secrets** (`SARVAM_API_KEY`), never inside `NEXT_PUBLIC_*` on Vercel.
- **Unfinished items:** Live mode toggle in the UI header (`Live API` vs `Sample data`) will be switched on once you deploy the Docker backend and share its URL for `TONEOPS_API_ORIGIN`.

---

## 6. A 60 second spoken explanation you can use in interviews

"To prepare ToneOps for live judge demos, I aligned the typed Next.js API client directly with our FastAPI execute, review, and retest routes, while keeping graceful sample-data fallback when offline. I also packaged the Python 3.12 backend with `uv sync --frozen --no-dev` into a lean Dockerfile configured for `${PORT:-7860}` so the same container deploys cleanly to Hugging Face Spaces or Render, keeping `SARVAM_API_KEY` strictly server-side. On the UI side, I generated a seamless 1.2 MB harmonic wave background video in ToneOps' exact palette with reduced-motion fallback so the landing hero feels alive without hurting load speed."

---

## 7. Five likely interview questions with answers

1. **Why use `NEXT_PUBLIC_*` for API keys never?**
   Anything prefixed with `NEXT_PUBLIC_` is bundled into client-side JavaScript and visible to every visitor. Keeping `SARVAM_API_KEY` on FastAPI behind Vercel rewrites protects the credential.
2. **Why `uv sync --frozen --no-dev` inside Docker?**
   `--frozen` installs the exact locked versions in `uv.lock` for reproducible builds, and `--no-dev` skips test/lint tools to keep the image smaller.
3. **Why respect `motion-reduce:hidden` on a hero background video?**
   Accessibility: users who configure reduced motion at the OS level get a static poster image automatically.
4. **How does the hero video loop without a visible jump?**
   Every wave phase uses integer multiples of `2 * pi` across the 8-second cycle so the last frame meets the first frame smoothly.
5. **What happens if Vercel deploys without `TONEOPS_API_ORIGIN` set?**
   Sample mode continues to work cleanly with no broken UI or 500 pages.

---

## 8. One small change you can try, to check you understand it

Deploy the repo root to a free Hugging Face Space (Docker SDK) or Render Web Service, add `SARVAM_API_KEY` in Secrets, set `TONEOPS_API_ORIGIN` in Vercel, and call `curl https://<your-backend>/health` to confirm `sarvamKeyConfigured: true`.
