"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";
import {
  RepairConvergenceClip,
  ScrollExpandingStage,
  WaveformScanClip,
} from "@/components/VisualClips";

const WORKFLOW_STEPS = [
  {
    index: "01",
    title: "Acoustic & Multilingual Synthesis",
    detail: "Generates Hindi-English and Marathi-English speech across Bulbul v4 Flash and v3.",
    example: "Prompt: \"आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।\"",
    previewImg: "/images/hero-wave-sculpture.svg",
    tag: "Bulbul TTS",
  },
  {
    index: "02",
    title: "Dual-Script STT Cross-Audit",
    detail: "Captures saaras:v4 verbatim and codemix transcripts with exact word timestamps.",
    example: "Verbatim: \"एक सौ चौरासी रुपये\" | Codemix: \"184 rupees\"",
    previewImg: "/images/feature-audit-prism.svg",
    tag: "Saaras v4",
  },
  {
    index: "03",
    title: "Entity Guard & Judge Calibration",
    detail: "Flags numeric/code slips as suspected errors and measures judge precision vs humans.",
    example: "Metformin -> मेटफॉर्मिन flagged for review, human labels it STT misheard",
    previewImg: "/images/toneops-logo.svg",
    tag: "Entity + WER",
  },
  {
    index: "04",
    title: "One-Retry Pronunciation Repair",
    detail: "Sarvam 105B or dict_id patches the failing span and proves the fix with before/after audio.",
    example: "₹1,840 rewritten to \"एक हज़ार आठ सौ चालीस रुपये\" (WER 0.27 to 0.08)",
    previewImg: "/images/feature-repair-loop.svg",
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
    image: "/images/feature-audit-prism.svg",
  },
  {
    index: "02",
    pack: "Railways",
    language: "mr-IN",
    headline: "Unspaced 10-digit PNR codes merge middle digits",
    expected: "4821950317",
    heard: "482190317",
    image: "/images/hero-wave-sculpture.svg",
  },
  {
    index: "03",
    pack: "Health",
    language: "hi-IN",
    headline: "Script switches spike WER even when spoken cleanly",
    expected: "Metformin 500 mg",
    heard: "मेटफॉर्मिन पाँच सौ एमजी",
    image: "/images/feature-repair-loop.svg",
  },
];

const MARQUEE_ITEMS = [
  "Voice Reliability Platform",
  "Bulbul v4 Flash",
  "Bulbul v3",
  "Saaras v4 Verbatim",
  "Saaras v4 Codemix",
  "Sarvam 105B",
  "Pronunciation Guard",
  "Zero-Regression Gate",
];

function ScrollNarrativeBand() {
  const bandRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: bandRef,
    offset: ["start 0.85", "end 0.45"],
  });
  const textOpacity = useTransform(scrollYProgress, [0, 1], [0.35, 1]);
  const textY = useTransform(scrollYProgress, [0, 1], [10, 0]);

  return (
    <div ref={bandRef} className="py-10 md:py-14 border-y border-[var(--border)] space-y-8">
      <div className="max-w-4xl mx-auto text-center space-y-4">
        <div className="text-xs font-mono-tech text-[var(--accent)]">
          [01 / Zero-defect voice verification]
        </div>
        <motion.p
          style={{ opacity: textOpacity, y: textY }}
          className="font-display text-2xl sm:text-3xl md:text-4xl font-semibold leading-snug text-[var(--text)]"
        >
          Fluent speech can still fail a caller{" "}
          <img
            src="/images/toneops-logo.svg"
            alt="ToneOps acoustic mark"
            width={36}
            height={36}
            className="inline-block w-8 h-8 rounded-full align-middle mx-1 border border-[var(--border)]"
          />{" "}
          when ₹1,840 sounds like 184{" "}
          <img
            src="/images/feature-audit-prism.svg"
            alt="Acoustic anomaly prism"
            width={56}
            height={36}
            className="inline-block w-14 h-8 object-cover rounded-full align-middle mx-1 border border-[var(--border)]"
          />{" "}
          or a PNR skips a digit.
        </motion.p>
      </div>

      <ScrollExpandingStage />
    </div>
  );
}

export function StorySection() {
  const [previewMode, setPreviewMode] = useState<"before" | "after">("before");
  const [activeStep, setActiveStep] = useState<string>("01");

  return (
    <section className="space-y-14 md:space-y-18">
      <div className="pt-2 md:pt-4 space-y-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          <motion.div
            initial={{ opacity: 0.92, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="lg:col-span-7 space-y-5"
          >
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono-tech text-[var(--text-muted)]">
              <img
                src="/images/toneops-logo.svg"
                alt="ToneOps logo"
                width={18}
                height={18}
                className="w-4.5 h-4.5 rounded shrink-0"
              />
              <span>Voice Reliability & Pronunciation Guard</span>
              <span className="px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--surface)] whitespace-nowrap shrink-0">
                Sample data
              </span>
            </div>

            <h1 className="font-display text-4xl sm:text-5xl md:text-6xl font-bold text-[var(--text)]">
              Zero-defect Indian voice output, verified before callers hear it.
            </h1>

            <p className="text-sm md:text-base text-[var(--text-muted)] max-w-xl leading-relaxed">
              ToneOps audits multilingual TTS on critical numbers, booking codes, and dosages,
              repairs pronunciation faults in one loop, and blocks speech regressions before launch.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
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

          <motion.div
            initial={{ opacity: 0.92, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.25, delay: 0.06, ease: "easeOut" }}
            className="lg:col-span-5 relative"
          >
            <div className="grid grid-cols-12 gap-3 items-end">
              <div className="col-span-8">
                <img
                  src="/images/hero-wave-sculpture.svg"
                  alt="Acoustic speech waveform sculpture"
                  className="w-full h-auto rounded-lg border border-[var(--border)]"
                />
              </div>
              <div className="col-span-4 space-y-3">
                <img
                  src="/images/feature-audit-prism.svg"
                  alt="Speech prism visual"
                  className="w-full h-24 object-cover rounded-md border border-[var(--border)]"
                />
                <img
                  src="/images/feature-repair-loop.svg"
                  alt="Waveform convergence visual"
                  className="w-full h-24 object-cover rounded-md border border-[var(--border)]"
                />
              </div>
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

      <div className="grid grid-cols-2 md:grid-cols-4 border-y border-[var(--border)] bg-[var(--border)] gap-px">
        <div className="bg-[var(--bg)] p-5 space-y-1">
          <div className="font-display text-3xl md:text-4xl font-bold text-[var(--text)]">50+</div>
          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
            Curated multilingual prompts
          </div>
        </div>
        <div className="bg-[var(--bg)] p-5 space-y-1">
          <div className="font-display text-3xl md:text-4xl font-bold text-[var(--accent)]">2x</div>
          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
            Dual-mode Saaras v4 audit
          </div>
        </div>
        <div className="bg-[var(--bg)] p-5 space-y-1">
          <div className="font-display text-3xl md:text-4xl font-bold text-[var(--text)]">
            1-Retry
          </div>
          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
            Verified pronunciation fix loop
          </div>
        </div>
        <div className="bg-[var(--bg)] p-5 space-y-1">
          <div className="font-display text-3xl md:text-4xl font-bold text-[var(--pass)]">
            100%
          </div>
          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
            Credit-capped execution guard
          </div>
        </div>
      </div>

      <div className="space-y-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-6 space-y-3">
            <img
              src="/images/feature-audit-prism.svg"
              alt="Acoustic anomaly localization visual"
              className="w-full h-48 object-cover rounded-md border border-[var(--border)]"
            />
            <WaveformScanClip />
          </div>

          <div className="lg:col-span-6 p-2 md:p-4 space-y-4">
            <div className="flex flex-wrap gap-2 text-xs font-mono-tech">
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                Audio-to-Word
              </span>
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                hi-IN & mr-IN
              </span>
            </div>
            <h2 className="font-display text-3xl font-semibold text-[var(--text)]">
              Pinpoint the broken millisecond visually.
            </h2>
            <div className="border-t border-[var(--border)] pt-3 text-sm text-[var(--text-muted)]">
              Word-aligned Expected vs Heard diffs pair directly with real waveform timestamps so QA
              reviewers jump straight to the misread amount or PNR digit.
            </div>
            <Link
              href="/runs/run-sample-001"
              className="inline-flex items-center px-4 py-2 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150"
            >
              Inspect BANK-HI-01
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center pt-6 border-t border-[var(--border)]">
          <div className="lg:col-span-6 border border-[var(--border)] bg-[var(--surface)] rounded-md p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
              <span className="text-xs font-mono-tech text-[var(--accent)]">
                BANK-HI-01 live proof
              </span>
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
                  className="space-y-3"
                >
                  <div className="p-3 rounded border border-[var(--border)] bg-[var(--bg)] text-sm">
                    आपका EMI{" "}
                    <span className="px-1.5 py-0.5 rounded bg-[var(--fail-bg)] text-[var(--fail)]">
                      ₹1,840
                    </span>{" "}
                    है, कृपया 5 तारीख तक जमा करें।
                  </div>
                  <div className="p-3 rounded border border-[var(--fail)]/40 bg-[var(--fail-bg)] text-sm font-medium text-[var(--fail)]">
                    Heard: आपका ईएमआई एक सौ चौरासी रुपये (184) है
                  </div>
                </motion.div>
              ) : (
                <motion.div
                  key="split-after"
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: "easeOut" }}
                  className="space-y-3"
                >
                  <div className="p-3 rounded border border-[var(--border)] bg-[var(--bg)] text-sm">
                    Rewrite: आपका EMI एक हज़ार आठ सौ चालीस रुपये है
                  </div>
                  <div className="p-3 rounded border border-[var(--pass)]/40 bg-[var(--pass-bg)] text-sm font-medium text-[var(--pass)]">
                    Heard: आपका ईएमआई एक हज़ार आठ सौ चालीस रुपये है (Fixed)
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <RepairConvergenceClip />
          </div>

          <div className="lg:col-span-6 p-2 md:p-4 space-y-4">
            <div className="flex flex-wrap gap-2 text-xs font-mono-tech">
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                Sarvam 105B
              </span>
              <span className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                dict_id & Rewrite
              </span>
            </div>
            <h2 className="font-display text-3xl font-semibold text-[var(--text)]">
              Prove every pronunciation fix with before-and-after audio.
            </h2>
            <div className="border-t border-[var(--border)] pt-3 text-sm text-[var(--text-muted)]">
              When an entity check fails, Sarvam 105B proposes a targeted repair, retests once,
              and verifies whether WER and spoken entities improved.
            </div>
            <img
              src="/images/feature-repair-loop.svg"
              alt="Signal repair convergence graphic"
              className="w-full h-36 object-cover rounded-md border border-[var(--border)]"
            />
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap items-end justify-between gap-2 pb-2">
          <div>
            <div className="text-xs font-mono-tech text-[var(--accent)]">
              [02 / Verification engine]
            </div>
            <h2 className="font-display text-2xl md:text-3xl font-semibold text-[var(--text)]">
              Four steps from prompt to proof
            </h2>
          </div>
          <span className="text-xs text-[var(--text-muted)]">
            Hover or click any row to preview stage media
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
                initial={{ opacity: 0.92, y: 6 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.05 }}
                transition={{ duration: 0.2, delay: i * 0.03, ease: "easeOut" }}
                className={`w-full text-left px-3 md:px-4 py-4 transition-colors duration-200 ${
                  expanded ? "bg-[var(--surface)]" : "hover:bg-[var(--surface)]/60"
                }`}
              >
                <div className="grid grid-cols-1 md:grid-cols-12 gap-3 md:gap-4 items-center">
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
                  <div className="md:col-span-2 md:text-right flex md:justify-end items-center gap-2">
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
                      <div className="mt-3 pt-3 border-t border-[var(--border)] md:ml-[8.333%] flex flex-wrap items-center justify-between gap-4">
                        <span className="text-xs font-mono-tech text-[var(--text)]">
                          {step.example}
                        </span>
                        <img
                          src={step.previewImg}
                          alt={step.title}
                          className="w-24 h-12 object-cover rounded border border-[var(--border)] -rotate-2"
                        />
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </motion.button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start py-2">
        <div className="lg:col-span-5 lg:sticky lg:top-24 space-y-3">
          <div className="text-xs font-mono-tech text-[var(--accent)]">
            [03 / High-risk spoken fields]
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-semibold text-[var(--text)]">
            Three voice failures ToneOps isolates first.
          </h2>
          <p className="text-sm text-[var(--text-muted)] leading-relaxed">
            Fluency scores miss numeric and code-mixed slips. Each pack targets critical entities.
          </p>
          <div className="pt-2">
            <Link
              href="/scorecard"
              className="inline-flex items-center px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
            >
              View scorecard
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
              transition={{ duration: 0.22, delay: idx * 0.04, ease: "easeOut" }}
              className="border border-[var(--border)] bg-[var(--surface)] rounded-md p-4 grid grid-cols-1 sm:grid-cols-12 gap-4 items-center"
            >
              <div className="sm:col-span-4">
                <img
                  src={item.image}
                  alt={item.headline}
                  className="w-full h-24 object-cover rounded border border-[var(--border)]"
                />
              </div>
              <div className="sm:col-span-8 space-y-2">
                <div className="flex items-center justify-between text-xs font-mono-tech text-[var(--text-muted)]">
                  <span>
                    {item.index} | {item.pack}
                  </span>
                  <span className="px-2 py-0.5 rounded-full border border-[var(--border)]">
                    {item.language}
                  </span>
                </div>
                <h3 className="font-display text-lg font-semibold text-[var(--text)]">
                  {item.headline}
                </h3>
                <div className="flex flex-wrap gap-3 text-xs font-mono-tech">
                  <span className="text-[var(--text)]">Expected: {item.expected}</span>
                  <span className="text-[var(--fail)]">Heard: {item.heard}</span>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
