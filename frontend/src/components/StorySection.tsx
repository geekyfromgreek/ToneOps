"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";

const WORKFLOW_STEPS = [
  {
    index: "01",
    title: "Synthesize hard multilingual prompts",
    detail:
      "Runs Hindi-English and Marathi-English sentences with INR amounts, 10-digit PNRs, dosages, and expressive tags across Bulbul v4 Flash and v3.",
    example: "Prompt: \"आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।\"",
    tag: "Bulbul TTS",
  },
  {
    index: "02",
    title: "Transcribe in verbatim and codemix",
    detail:
      "Captures both saaras:v4 modes with word-level timestamps so errors localize to exact milliseconds on the waveform.",
    example: "Verbatim: \"एक सौ चौरासी रुपये\" | Codemix: \"184 rupees\"",
    tag: "Saaras v4",
  },
  {
    index: "03",
    title: "Flag suspected failures and measure judge accuracy",
    detail:
      "Speech-to-text can mishear a valid clip too. ToneOps marks mismatches as suspected failures and scores precision and recall against human labels.",
    example: "Metformin -> मेटफॉर्मिन flagged for review, human confirms STT misheard",
    tag: "Entity + WER",
  },
  {
    index: "04",
    title: "Repair pronunciation and retest once",
    detail:
      "Sarvam 105B or dict_id applies a targeted fix, retests once within the credit cap, and places before-and-after audio side by side.",
    example: "₹1,840 expanded to \"एक हज़ार आठ सौ चालीस रुपये\" (WER 0.27 to 0.08)",
    tag: "Sarvam 105B",
  },
];

const FAILURE_MODES = [
  {
    index: "01",
    pack: "Banking",
    language: "hi-IN",
    headline: "Comma-formatted amounts drop a trailing digit",
    expected: "₹1,840",
    heard: "184 रुपये",
    detail:
      "A 10x currency error sounds fluent to a listener if they are not reading the script. ToneOps aligns every token against accepted spoken forms.",
  },
  {
    index: "02",
    pack: "Railways",
    language: "mr-IN",
    headline: "Unspaced 10-digit PNR codes merge middle digits",
    expected: "4821950317",
    heard: "482190317",
    detail:
      "Digit 5 disappeared in fast delivery on RAIL-MR-02. Unsolved cases stay visible on the Scorecard instead of being hidden.",
  },
  {
    index: "03",
    pack: "Health",
    language: "hi-IN",
    headline: "Script switches confuse naive WER checks",
    expected: "Metformin 500 mg",
    heard: "मेटफॉर्मिन पाँच सौ एमजी",
    detail:
      "A Devanagari transcription of an English drug name spikes raw WER to 0.28 even when spoken cleanly. Human review prevents false alarms.",
  },
];

const MARQUEE_ITEMS = [
  "Bulbul v4 Flash",
  "Bulbul v3",
  "Saaras v4 verbatim",
  "Saaras v4 codemix",
  "Sarvam 105B",
  "Hindi-English",
  "Marathi-English",
  "Entity guard",
  "Credit breaker",
];

function ScrollNarrativeBand() {
  const bandRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: bandRef,
    offset: ["start 0.85", "end 0.45"],
  });
  const textOpacity = useTransform(scrollYProgress, [0, 1], [0.28, 1]);
  const textY = useTransform(scrollYProgress, [0, 1], [12, 0]);

  return (
    <div
      ref={bandRef}
      className="py-10 md:py-14 border-y border-[var(--border)]"
    >
      <div className="max-w-4xl mx-auto space-y-4">
        <div className="text-xs font-mono-tech text-[var(--accent)]">
          [01 / Why voice testing breaks]
        </div>
        <motion.p
          style={{ opacity: textOpacity, y: textY }}
          className="font-display text-2xl sm:text-3xl md:text-4xl font-semibold leading-snug text-[var(--text)]"
        >
          A synthetic voice can sound natural while reading ₹1,840 as 184 or skipping a digit in a
          railway PNR. Because speech-to-text can also mishear, ToneOps treats every mismatch as a
          suspected failure until verified, then measures how accurate its own judge is.
        </motion.p>
      </div>
    </div>
  );
}

export function StorySection() {
  const [previewMode, setPreviewMode] = useState<"before" | "after">("before");
  const [activeStep, setActiveStep] = useState<string>("01");

  return (
    <section className="space-y-12 md:space-y-16">
      <div className="pt-2 md:pt-4 space-y-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-end">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="lg:col-span-8 space-y-4"
          >
            <div className="inline-flex items-center gap-2 text-xs font-mono-tech text-[var(--text-muted)]">
              <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)]" />
              <span>Voice Reliability & Pronunciation Guard</span>
              <span className="px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--surface)]">
                Sample data
              </span>
            </div>

            <h1 className="font-display text-4xl sm:text-5xl md:text-6xl font-bold text-[var(--text)]">
              Find spoken errors before callers hear them, and prove the fix.
            </h1>
          </motion.div>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, delay: 0.07, ease: "easeOut" }}
            className="lg:col-span-4 space-y-4 pb-1"
          >
            <p className="text-sm text-[var(--text-muted)] leading-relaxed">
              Tests Indian multilingual voice output on critical amounts, codes, and dosages,
              proposes one-retry repairs, and blocks regressions before release.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Link
                href="/runs/run-sample-001"
                className="px-5 py-2.5 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150"
              >
                Open inspector
              </Link>
              <a
                href="#run-launcher"
                className="px-5 py-2.5 text-sm font-medium rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
              >
                Run tests
              </a>
            </div>
          </motion.div>
        </div>

        <div className="border-y border-[var(--border)] py-3 overflow-hidden bg-[var(--surface)]/60">
          <div className="marquee-track items-center gap-8 text-xs font-mono-tech text-[var(--text-muted)]">
            {[...MARQUEE_ITEMS, ...MARQUEE_ITEMS].map((item, idx) => (
              <span key={`${item}-${idx}`} className="inline-flex items-center gap-8 whitespace-nowrap">
                <span>{item}</span>
                <span className="inline-block w-1.5 h-1.5 rounded-full bg-[var(--accent)]/70" />
              </span>
            ))}
          </div>
        </div>
      </div>

      <ScrollNarrativeBand />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <motion.div
          initial={{ opacity: 0.92, y: 6 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.05 }}
          transition={{ duration: 0.22, ease: "easeOut" }}
          className="lg:col-span-6 border border-[var(--border)] bg-[var(--surface)] rounded-md p-5 md:p-6 flex flex-col justify-between space-y-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
            <div>
              <div className="text-xs font-mono-tech text-[var(--accent)]">
                Live case walkthrough
              </div>
              <div className="text-sm font-semibold text-[var(--text)]">
                BANK-HI-01 | Hindi-English EMI prompt
              </div>
            </div>

            <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5">
              <button
                type="button"
                onClick={() => setPreviewMode("before")}
                className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                  previewMode === "before"
                    ? "text-[var(--text)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                {previewMode === "before" ? (
                  <motion.span
                    layoutId="story-split-pill"
                    transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                    className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                  />
                ) : null}
                <span className="relative z-10">Before fix</span>
              </button>
              <button
                type="button"
                onClick={() => setPreviewMode("after")}
                className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                  previewMode === "after"
                    ? "text-[var(--text)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                {previewMode === "after" ? (
                  <motion.span
                    layoutId="story-split-pill"
                    transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                    className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                  />
                ) : null}
                <span className="relative z-10">After fix</span>
              </button>
            </div>
          </div>

          <AnimatePresence mode="wait">
            {previewMode === "before" ? (
              <motion.div
                key="split-before"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: "easeOut" }}
                className="space-y-4"
              >
                <div className="p-3.5 rounded border border-[var(--border)] bg-[var(--bg)] space-y-1">
                  <div className="text-xs text-[var(--text-muted)]">Expected input</div>
                  <div className="text-base font-medium text-[var(--text)]">
                    आपका EMI{" "}
                    <span className="px-1.5 py-0.5 rounded bg-[var(--fail-bg)] text-[var(--fail)]">
                      ₹1,840
                    </span>{" "}
                    है, कृपया 5 तारीख तक जमा करें।
                  </div>
                </div>
                <div className="p-3.5 rounded border border-[var(--fail)]/40 bg-[var(--fail-bg)] space-y-1">
                  <div className="text-xs text-[var(--fail)]">Heard by saaras:v4 verbatim</div>
                  <div className="text-base font-semibold text-[var(--fail)]">
                    आपका ईएमआई एक सौ चौरासी रुपये (184) है
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono-tech text-[var(--text-muted)]">
                  <span>Failed field: emi_amount</span>
                  <span className="text-[var(--fail)]">WER 0.27 | Confirmed bug</span>
                </div>
              </motion.div>
            ) : (
              <motion.div
                key="split-after"
                initial={{ opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.18, ease: "easeOut" }}
                className="space-y-4"
              >
                <div className="p-3.5 rounded border border-[var(--border)] bg-[var(--bg)] space-y-1">
                  <div className="text-xs text-[var(--text-muted)]">Rewritten by Sarvam 105B</div>
                  <div className="text-base font-medium text-[var(--text)]">
                    आपका EMI एक हज़ार आठ सौ चालीस रुपये है, कृपया 5 तारीख तक जमा करें।
                  </div>
                </div>
                <div className="p-3.5 rounded border border-[var(--pass)]/40 bg-[var(--pass-bg)] space-y-1">
                  <div className="text-xs text-[var(--pass)]">Retest heard by saaras:v4</div>
                  <div className="text-base font-semibold text-[var(--pass)]">
                    आपका ईएमआई एक हज़ार आठ सौ चालीस रुपये है
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono-tech text-[var(--text-muted)]">
                  <span>Method: text_rewrite</span>
                  <span className="text-[var(--pass)]">WER 0.08 | Fixed</span>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>

        <motion.div
          initial={{ opacity: 0.92, y: 6 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.05 }}
          transition={{ duration: 0.22, delay: 0.06, ease: "easeOut" }}
          className="lg:col-span-6 flex flex-col justify-between p-2 md:p-4 space-y-5"
        >
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2 text-xs font-mono-tech">
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                banking
              </span>
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                hi-IN
              </span>
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                bulbul:v4-flash
              </span>
            </div>

            <h2 className="font-display text-3xl md:text-4xl font-semibold text-[var(--text)]">
              Aligned word by word, linked to exact timestamps.
            </h2>

            <div className="border-t border-[var(--border)] pt-4 text-sm text-[var(--text-muted)] leading-relaxed">
              The Failure Inspector aligns what you sent against what speech-to-text heard, highlights
              the broken entity directly on the audio waveform when real timestamps exist, and lets QA
              reviewers confirm bugs with one keystroke.
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border)]">
            <span className="text-xs font-mono-tech text-[var(--text-muted)]">
              Shortcuts: Space, J, K
            </span>
            <Link
              href="/runs/run-sample-001"
              className="px-4 py-2 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150"
            >
              Inspect BANK-HI-01
            </Link>
          </div>
        </motion.div>
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap items-end justify-between gap-2 pb-2">
          <div>
            <div className="text-xs font-mono-tech text-[var(--accent)]">
              [02 / Verification pipeline]
            </div>
            <h2 className="font-display text-2xl md:text-3xl font-semibold text-[var(--text)]">
              Four steps from prompt to proof
            </h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            Hover or click any row to inspect an example
          </span>
        </div>

        <div className="border-y border-[var(--border)] divide-y divide-[var(--border)]">
          {WORKFLOW_STEPS.map((step, i) => {
            const expanded = activeStep === step.index;
            return (
              <motion.button
                key={step.index}
                type="button"
                onClick={() => setActiveStep(step.index)}
                onMouseEnter={() => setActiveStep(step.index)}
                initial={{ opacity: 0.35, y: 8 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.3 }}
                transition={{ duration: 0.2, delay: i * 0.04, ease: "easeOut" }}
                className={`w-full text-left px-3 md:px-4 py-4 transition-colors duration-200 ${
                  expanded ? "bg-[var(--surface)]" : "hover:bg-[var(--surface)]/60"
                }`}
              >
                <div className="grid grid-cols-1 md:grid-cols-12 gap-2 md:gap-4 items-center">
                  <div
                    className={`md:col-span-1 text-xs font-mono-tech font-semibold transition-colors duration-150 ${
                      expanded ? "text-[var(--accent)]" : "text-[var(--text-muted)]"
                    }`}
                  >
                    #{step.index}
                  </div>
                  <div className="md:col-span-5 font-display text-lg md:text-xl font-semibold text-[var(--text)]">
                    {step.title}
                  </div>
                  <div className="md:col-span-4 text-xs text-[var(--text-muted)]">{step.detail}</div>
                  <div className="md:col-span-2 md:text-right">
                    <span
                      className={`inline-flex items-center px-3 py-1 text-xs font-mono-tech rounded-full border transition-colors duration-150 ${
                        expanded
                          ? "border-[var(--accent)] bg-[var(--accent)] text-white"
                          : "border-[var(--border)] text-[var(--text-muted)]"
                      }`}
                    >
                      {step.tag}
                    </span>
                  </div>
                </div>

                <AnimatePresence initial={false}>
                  {expanded ? (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.18, ease: "easeOut" }}
                      className="overflow-hidden"
                    >
                      <div className="mt-3 pt-3 border-t border-[var(--border)] md:ml-[8.333%] text-xs font-mono-tech text-[var(--text)]">
                        {step.example}
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </motion.button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start py-4">
        <div className="lg:col-span-5 lg:sticky lg:top-24 space-y-3">
          <div className="text-xs font-mono-tech text-[var(--accent)]">
            [03 / What breaks in real speech]
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-semibold text-[var(--text)]">
            Three failure modes ToneOps catches first.
          </h2>
          <p className="text-sm text-[var(--text-muted)] leading-relaxed">
            General fluency scores miss numeric and code-mixed slips. Each test pack isolates
            high-risk spoken fields across Hindi-English and Marathi-English prompts.
          </p>
          <div className="pt-2">
            <Link
              href="/scorecard"
              className="inline-flex items-center px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
            >
              Read sample scorecard
            </Link>
          </div>
        </div>

        <div className="lg:col-span-7 space-y-4">
          {FAILURE_MODES.map((item, idx) => (
            <motion.div
              key={item.index}
              initial={{ opacity: 0.92, y: 8 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.05 }}
              transition={{ duration: 0.22, delay: idx * 0.05, ease: "easeOut" }}
              className="border border-[var(--border)] bg-[var(--surface)] rounded-md p-5 space-y-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono-tech text-[var(--text-muted)]">
                <span>
                  {item.index} | {item.pack}
                </span>
                <span className="px-2.5 py-0.5 rounded-full border border-[var(--border)]">
                  {item.language}
                </span>
              </div>
              <h3 className="font-display text-xl font-semibold text-[var(--text)]">
                {item.headline}
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs border-y border-[var(--border)] py-2.5 font-mono-tech">
                <div>
                  <span className="text-[var(--text-muted)]">Expected: </span>
                  <span className="text-[var(--text)] font-medium">{item.expected}</span>
                </div>
                <div>
                  <span className="text-[var(--text-muted)]">Heard: </span>
                  <span className="text-[var(--fail)] font-medium">{item.heard}</span>
                </div>
              </div>
              <p className="text-sm text-[var(--text-muted)]">{item.detail}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
