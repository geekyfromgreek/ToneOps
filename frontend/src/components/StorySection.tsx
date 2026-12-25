"use client";

import { motion, useScroll, useTransform } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";
import { ScrollProductStage } from "@/components/VisualClips";

const CORE_CAPABILITIES = [
  {
    title: "AI Evaluation Harness",
    summary: "Stress-tests Hindi-English and Marathi-English prompts on currency, codes, and doses.",
    image: "/images/art-hero-prism.jpg",
  },
  {
    title: "Dual-Transcript Audit",
    summary: "Captures saaras:v4 verbatim and codemix outputs with real word-level timestamps.",
    image: "/images/art-railways-rhythm.jpg",
  },
  {
    title: "One-Retry Repair Loop",
    summary: "Proposes a Sarvam 105B or dict_id fix, retests once, and keeps before/after audio.",
    image: "/images/art-banking-balance.jpg",
  },
  {
    title: "Release Guardrail",
    summary: "Calibrates judge accuracy against human labels and blocks regressions before launch.",
    image: "/images/art-repair-arc.jpg",
  },
];

const SHOWCASE_WORKS = [
  {
    index: "01",
    title: "Silent Numeric Audit",
    summary: "Catches trailing-zero currency drops hidden inside smooth spoken audio.",
    image: "/images/art-banking-balance.jpg",
    alt: "Misaligned copper cube in an ordered stone grid showing a silent numeric error",
    tags: ["Banking", "hi-IN", "Entity Audit"],
    metricALabel: "Expected",
    metricAValue: "₹1,840",
    metricBLabel: "Heard",
    metricBValue: "184",
  },
  {
    index: "02",
    title: "Sequence Drift Check",
    summary: "Isolates skipped digits across unspaced 10-digit railway PNR codes.",
    image: "/images/art-railways-rhythm.jpg",
    alt: "Curved steel and warm light threads representing sequential code rhythm",
    tags: ["Railways", "mr-IN", "Dual STT"],
    metricALabel: "Expected",
    metricAValue: "4821950317",
    metricBLabel: "Skipped",
    metricBValue: "Digit 5",
  },
  {
    index: "03",
    title: "Verified Fix Guardrail",
    summary: "Repairs broken spans with Sarvam 105B and proves improvement in one retest.",
    image: "/images/art-repair-arc.jpg",
    alt: "Balanced copper arc resting across two basalt stone pillars",
    tags: ["Sarvam 105B", "dict_id", "CI Gate"],
    metricALabel: "Before WER",
    metricAValue: "0.27",
    metricBLabel: "After WER",
    metricBValue: "0.08",
  },
];

const GALLERY_SCENARIOS = [
  {
    title: "Numeric Precision",
    subtitle: "Currency and decimal audit",
    image: "/images/art-banking-balance.jpg",
    alt: "Matte obsidian and copper grid with one rotated block",
  },
  {
    title: "Sequence Rhythm",
    subtitle: "PNR and OTP digit integrity",
    image: "/images/art-railways-rhythm.jpg",
    alt: "Curving warm light threads across dark brushed steel",
  },
  {
    title: "Guardrail Loop",
    subtitle: "Repair, retest, and release gate",
    image: "/images/art-repair-arc.jpg",
    alt: "Copper arc spanning two dark basalt pillars",
  },
];

const GUARDRAIL_PILLS = [
  "Entity Audit",
  "Credit Breaker",
  "Human Review",
  "Dict ID",
  "CI Regression Gate",
];

function IntroStatement() {
  const ref = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start 0.85", "end 0.45"],
  });
  const opacity = useTransform(scrollYProgress, [0, 1], [0.4, 1]);

  return (
    <div ref={ref} className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start py-6">
      <div className="lg:col-span-3 text-sm font-medium text-[var(--accent)] flex items-center gap-2">
        <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)]" />
        <span>Why ToneOps</span>
      </div>

      <div className="lg:col-span-9 space-y-8">
        <motion.p
          style={{ opacity }}
          className="font-display text-2xl sm:text-3xl md:text-4xl font-semibold text-[var(--text)] leading-snug"
        >
          A synthetic voice clip can sound smooth while reading ₹1,840 as 184 or dropping a digit in
          a 10-digit PNR. ToneOps acts as both an AI evaluation harness and a guardrail, closing the
          fix-and-retest loop before callers hear the mistake.
        </motion.p>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-6 pt-4 border-t border-[var(--border)] tabular-nums">
          <div>
            <div className="font-display text-3xl md:text-4xl font-bold text-[var(--text)]">
              50+
            </div>
            <div className="mt-1 text-xs text-[var(--text-muted)]">Multilingual cases</div>
          </div>
          <div>
            <div className="font-display text-3xl md:text-4xl font-bold text-[var(--accent)]">
              2x
            </div>
            <div className="mt-1 text-xs text-[var(--text-muted)]">Dual STT cross-check</div>
          </div>
          <div>
            <div className="font-display text-3xl md:text-4xl font-bold text-[var(--text)]">
              1-Retry
            </div>
            <div className="mt-1 text-xs text-[var(--text-muted)]">Fix-and-retest loop</div>
          </div>
          <div>
            <div className="font-display text-3xl md:text-4xl font-bold text-[var(--accent)]">
              100%
            </div>
            <div className="mt-1 text-xs text-[var(--text-muted)]">Credit-capped guard</div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function StorySection() {
  const [hoveredCapability, setHoveredCapability] = useState<number>(0);

  return (
    <section className="space-y-14 md:space-y-18">
      <div className="pixgro-grid-bg rounded-[32px] pt-6 pb-2 px-2 sm:px-6 space-y-8">
        <div className="max-w-3xl mx-auto text-center space-y-4">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-[var(--border)] bg-[var(--surface)] text-xs font-medium text-[var(--text-muted)]">
            <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)]" />
            <span>AI Voice Evaluation Harness and Guardrail</span>
          </div>

          <h1 className="font-display text-4xl sm:text-5xl md:text-6xl font-bold text-[var(--text)]">
            Catch spoken mistakes and prove the fix before release.
          </h1>

          <p className="text-sm md:text-base text-[var(--text-muted)] max-w-2xl mx-auto">
            Audits Indian multilingual speech on critical amounts, booking codes, and doses, runs a
            one-retry repair loop, and guards production releases against regressions.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
            <Link
              href="/runs/run-sample-001"
              className="px-6 py-2.5 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150"
            >
              Open inspector
            </Link>
            <a
              href="#run-launcher"
              className="px-6 py-2.5 text-sm font-medium rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
            >
              Run tests
            </a>
          </div>
        </div>

        <div className="relative rounded-[28px] overflow-hidden border border-[var(--border)] bg-[#14141A]">
          <img
            src="/images/art-hero-prism.jpg"
            alt="Translucent smoked glass prism filtering amber light onto basalt stone, representing speech verification"
            className="w-full h-64 sm:h-80 md:h-[420px] object-cover"
          />
          <div className="absolute inset-0 bg-black/25 flex items-center justify-center">
            <Link
              href="/runs/run-sample-001"
              aria-label="Open Failure Inspector"
              className="w-16 h-16 rounded-full bg-white text-[#644CE0] flex items-center justify-center shadow-lg hover:scale-105 transition-transform duration-150"
            >
              <svg width="20" height="20" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                <polygon points="4.5,2.5 13.5,8 4.5,13.5" />
              </svg>
            </Link>
          </div>
          <div className="absolute bottom-4 left-4 right-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-[#14141A]/85 border border-white/15 px-4 py-2.5 text-xs text-white">
            <span>Inspect sample clip BANK-HI-01 (₹1,840 caught and fixed)</span>
            <span className="text-white/70 tabular-nums">Sample data</span>
          </div>
        </div>
      </div>

      <div className="rounded-[28px] bg-[#14141A] text-white px-5 sm:px-8 py-8 space-y-2 border border-white/10">
        <div className="pb-4 flex flex-wrap items-center justify-between gap-2 border-b border-white/10">
          <h2 className="font-display text-xl sm:text-2xl font-semibold text-white">
            Harness and guardrail pipeline
          </h2>
          <span className="text-xs text-white/60">Hover any stage to preview scenario art</span>
        </div>

        <div className="divide-y divide-white/10">
          {CORE_CAPABILITIES.map((cap, idx) => {
            const active = hoveredCapability === idx;
            return (
              <button
                key={cap.title}
                type="button"
                onMouseEnter={() => setHoveredCapability(idx)}
                onClick={() => setHoveredCapability(idx)}
                className="w-full text-left py-5 px-2 flex flex-wrap md:flex-nowrap items-center justify-between gap-4 transition-colors duration-150"
              >
                <div className="space-y-1 max-w-xl">
                  <div
                    className={`font-display text-2xl sm:text-3xl font-semibold transition-colors duration-150 ${
                      active ? "text-[#7B64F0]" : "text-white"
                    }`}
                  >
                    {cap.title}
                  </div>
                  <p className="text-sm text-white/65">{cap.summary}</p>
                </div>

                <div className="relative shrink-0">
                  {active ? (
                    <motion.div
                      layoutId="pixgro-service-preview"
                      transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                      className="relative w-28 h-28 sm:w-32 sm:h-32"
                    >
                      <div className="absolute inset-0 translate-x-2 -translate-y-2 rounded-2xl bg-[#644CE0]/35 border border-white/15" />
                      <img
                        src={cap.image}
                        alt={cap.title}
                        className="relative w-full h-full object-cover rounded-2xl border border-white/20"
                      />
                    </motion.div>
                  ) : (
                    <div className="w-12 h-12 rounded-full border border-white/20 flex items-center justify-center text-xs text-white/60 tabular-nums">
                      0{idx + 1}
                    </div>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <IntroStatement />

      <div className="py-2 overflow-hidden space-y-2">
        <div className="bg-[#1C1C24] text-white py-3 overflow-hidden rounded-full border border-white/10">
          <div className="marquee-track items-center gap-8 text-sm font-medium">
            {[
              "AI Voice Harness",
              "Pronunciation Guardrail",
              "Entity Verification",
              "One-Retry Repair",
              "Judge Calibration",
              "AI Voice Harness",
              "Pronunciation Guardrail",
              "Entity Verification",
              "One-Retry Repair",
              "Judge Calibration",
            ].map((item, idx) => (
              <span key={`${item}-${idx}`} className="inline-flex items-center gap-8 whitespace-nowrap">
                <span>{item}</span>
                <span className="inline-block w-1.5 h-1.5 rounded-full bg-[#7B64F0]" />
              </span>
            ))}
          </div>
        </div>
        <div className="bg-[#644CE0] text-white py-3 overflow-hidden rounded-full">
          <div className="marquee-track-reverse items-center gap-8 text-sm font-medium">
            {[
              "Bulbul v4 Flash",
              "Bulbul v3",
              "Saaras v4 Verbatim",
              "Saaras v4 Codemix",
              "Sarvam 105B",
              "Bulbul v4 Flash",
              "Bulbul v3",
              "Saaras v4 Verbatim",
              "Saaras v4 Codemix",
              "Sarvam 105B",
            ].map((item, idx) => (
              <span key={`${item}-${idx}`} className="inline-flex items-center gap-8 whitespace-nowrap">
                <span>{item}</span>
                <span className="inline-block w-1.5 h-1.5 rounded-full bg-white/80" />
              </span>
            ))}
          </div>
        </div>
      </div>

      <div className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <div className="text-xs font-medium text-[var(--accent)] flex items-center gap-2">
              <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)]" />
              <span>Scenario breakdown</span>
            </div>
            <h2 className="font-display text-3xl md:text-4xl font-bold text-[var(--text)] mt-1">
              How each square explains the audit loop
            </h2>
          </div>
          <Link
            href="/runs/run-sample-001"
            className="text-sm font-medium text-[var(--accent)] hover:underline"
          >
            Inspect all clips
          </Link>
        </div>

        <div className="space-y-5">
          {SHOWCASE_WORKS.map((work, idx) => (
            <motion.div
              key={work.index}
              initial={{ opacity: 0.92, y: 10 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.05 }}
              transition={{ duration: 0.22, delay: idx * 0.04, ease: "easeOut" }}
              className="rounded-[28px] bg-[#16161E] text-white p-6 md:p-8 border border-white/10 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center"
            >
              <div className="lg:col-span-4 space-y-4">
                <div className="inline-flex items-center gap-2 text-xs text-white/60 tabular-nums">
                  <span className="w-2 h-2 rounded-full bg-[#7B64F0]" />
                  <span>{work.index}</span>
                </div>
                <h3 className="font-display text-2xl sm:text-3xl font-semibold text-white">
                  {work.title}
                </h3>
                <p className="text-sm text-white/70 leading-relaxed">{work.summary}</p>
              </div>

              <div className="lg:col-span-4 flex justify-center">
                <img
                  src={work.image}
                  alt={work.alt}
                  className="w-full max-w-[300px] aspect-square object-cover rounded-[22px] border border-white/15"
                />
              </div>

              <div className="lg:col-span-4 space-y-5">
                <div className="space-y-2">
                  <div className="text-xs text-white/60">Capabilities applied</div>
                  <div className="flex flex-wrap gap-2">
                    {work.tags.map((tag) => (
                      <span
                        key={tag}
                        className="px-3 py-1 text-xs rounded-full border border-white/20 bg-white/5 text-white/85"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-4 pt-4 border-t border-white/10 tabular-nums">
                  <div>
                    <div className="text-xs text-white/55">{work.metricALabel}</div>
                    <div className="mt-1 font-display text-xl font-bold text-white">
                      {work.metricAValue}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-white/55">{work.metricBLabel}</div>
                    <div className="mt-1 font-display text-xl font-bold text-[#9F8CFF]">
                      {work.metricBValue}
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>
          ))}
        </div>
      </div>

      <div className="space-y-5">
        <div>
          <div className="text-xs font-medium text-[var(--accent)] flex items-center gap-2">
            <span className="inline-block w-2 h-2 rounded-full bg-[var(--accent)]" />
            <span>Inside the guardrail</span>
          </div>
          <h2 className="font-display text-3xl md:text-4xl font-bold text-[var(--text)] mt-1">
            Interactive proof and measured gains
          </h2>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-7 rounded-[24px] bg-[var(--surface)] border border-[var(--border)] p-6 space-y-4">
            <h3 className="font-display text-xl font-semibold text-[var(--text)]">
              Compare failing output against the repaired loop
            </h3>
            <ScrollProductStage />
          </div>

          <div className="lg:col-span-5 rounded-[24px] bg-[#644CE0] text-white p-6 md:p-8 flex flex-col justify-between space-y-6">
            <div className="text-xs font-medium text-white/80">One-retry repair outcome</div>
            <div>
              <div className="font-display text-4xl sm:text-5xl font-bold tabular-nums">
                0.27 to 0.08
              </div>
              <div className="mt-2 text-sm text-white/85">
                Word Error Rate drop after Sarvam 105B expands ₹1,840 cleanly on BANK-HI-01.
              </div>
            </div>
            <Link
              href="/runs/run-sample-001"
              className="inline-flex self-start px-4 py-2 text-xs font-medium rounded-full bg-white text-[#644CE0] hover:bg-white/90 transition-colors duration-150"
            >
              Inspect audio
            </Link>
          </div>

          <div className="lg:col-span-6 rounded-[24px] bg-[#4D38BD] text-white p-6 md:p-8 flex flex-col justify-between space-y-5">
            <div className="text-xs font-medium text-white/80">Judge calibration target</div>
            <div>
              <div className="font-display text-4xl sm:text-5xl font-bold tabular-nums">
                78% to 90%
              </div>
              <div className="mt-2 text-sm text-white/85">
                Automated flags are audited against human labels so STT noise never inflates bugs.
              </div>
            </div>
          </div>

          <div className="lg:col-span-6 rounded-[24px] bg-[var(--surface)] border border-[var(--border)] p-6 flex flex-col justify-between space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-[var(--border)]">
              <span className="font-display text-lg font-semibold text-[var(--text)]">
                Guardrail layers
              </span>
              <span className="text-xs text-[var(--text-muted)]">Built in</span>
            </div>
            <div className="flex flex-wrap gap-2.5">
              {GUARDRAIL_PILLS.map((pill) => (
                <span
                  key={pill}
                  className="px-4 py-2 text-xs font-medium rounded-full bg-[#644CE0] text-white"
                >
                  {pill}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-6">
        <div className="text-center space-y-2">
          <h2 className="font-display text-3xl md:text-4xl font-bold text-[var(--text)]">
            Visualizing every voice failure mode
          </h2>
          <p className="text-sm text-[var(--text-muted)]">
            Each square represents one class of spoken error guarded by ToneOps.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
          {GALLERY_SCENARIOS.map((card) => (
            <div key={card.title} className="space-y-3">
              <div className="relative rounded-[24px] overflow-hidden border border-[var(--border)] bg-[#14141A] aspect-square">
                <img
                  src={card.image}
                  alt={card.alt}
                  className="w-full h-full object-cover hover:scale-[1.03] transition-transform duration-300"
                />
              </div>
              <div className="text-center space-y-0.5">
                <div className="font-display text-lg font-semibold text-[var(--text)]">
                  {card.title}
                </div>
                <div className="text-xs text-[var(--text-muted)]">{card.subtitle}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
