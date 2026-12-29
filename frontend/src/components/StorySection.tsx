"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";
import { ToneOpsRobot3D } from "@/components/ToneOpsRobot3D";
import { ScrollProductStage } from "@/components/VisualClips";

const SERVICE_ROWS = [
  {
    title: "Evaluation Harness",
    summary: "Stress-tests Hindi-English and Marathi-English prompts on currency, codes, and doses.",
    image: "/images/showcase-hero-poster.jpg",
  },
  {
    title: "PRAMA-5L Safety Check",
    summary: "Original 5-layer voice audit scoring script hygiene, money/codes, two-ear STT, timing, and stress tests.",
    image: "/images/showcase-entity-audit.jpg",
  },
  {
    title: "Dual-Transcript Audit",
    summary: "Captures saaras:v4 verbatim and codemix outputs with real word-level timestamps.",
    image: "/images/showcase-dual-stt.jpg",
  },
  {
    title: "One-Retry Repair Loop",
    summary: "Proposes a Sarvam 105B or dict_id fix, retests once, and keeps before/after audio.",
    image: "/images/showcase-entity-audit.jpg",
  },
  {
    title: "Release Guardrail",
    summary: "Calibrates judge accuracy against human labels and blocks regressions before launch.",
    image: "/images/showcase-repair-gate.jpg",
  },
];

const WORK_CARDS = [
  {
    index: "01",
    title: "Slash Date & Tag Audit",
    summary: "Catches numeric dates read as fractions and leaked markup tags hidden inside smooth spoken audio.",
    image: "/images/showcase-entity-audit.jpg",
    alt: "ToneOps audio diagnostics catching a real synthesis failure with WER and entity metrics",
    tags: ["Banking", "en-IN", "DD/MM Guard"],
    metricALabel: "Input",
    metricAValue: "3/11",
    metricBLabel: "Heard",
    metricBValue: "3 by 11",
  },
  {
    index: "02",
    title: "Sequence Drift Check",
    summary: "Isolates skipped digits and misread dates across dual verbatim and codemix transcripts.",
    image: "/images/showcase-dual-stt.jpg",
    alt: "ToneOps dual-STT word alignment highlighting 3/11 spoken as three by eleven",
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
    image: "/images/showcase-repair-gate.jpg",
    alt: "ToneOps multi-product workflows and one-retry release guardrail interface",
    tags: ["Sarvam 105B", "dict_id", "CI Gate"],
    metricALabel: "Before WER",
    metricAValue: "1.18",
    metricBLabel: "After WER",
    metricBValue: "0.10",
  },
];

const EVIDENCE_CARDS = [
  {
    caseId: "ADV-TAG-LEAK-HI → BANK-HI-01",
    domain: "Banking · hi-IN",
    quote:
      "Markup tags <happy> and [LAUGH] leaked into Hindi speech as 'Less than happy, greater than ... LAH' (WER 1.18). Stripping control tags verified a clean ₹1,840 EMI pass at WER 0.10.",
    image: "/images/showcase-entity-audit.jpg",
    alt: "ToneOps audio diagnostics view showing real failure queue and metrics",
  },
  {
    caseId: "RAIL-MR-02",
    domain: "Railways · mr-IN",
    quote:
      "Unspaced 10-digit PNR 4821950317 dropped digit 5 during fast speech. Dual saaras:v4 verbatim and codemix transcripts pinned the exact millisecond span for human sign-off.",
    image: "/images/showcase-dual-stt.jpg",
    alt: "ToneOps dual transcript alignment panel showing word-level comparison",
  },
];

const TILTED_PILLS = [
  { label: "Entity Audit", rotate: "-10deg" },
  { label: "Credit Breaker", rotate: "8deg" },
  { label: "Human Review", rotate: "0deg" },
  { label: "Dict ID", rotate: "11deg" },
  { label: "CI Regression Gate", rotate: "-7deg" },
];

const FAQ_ITEMS = [
  {
    q: "Why treat transcript mismatches as suspects?",
    a: "Speech-to-text models can mishear accents or code-mixed words too. ToneOps runs both verbatim and codemix STT and keeps human confirmation in the loop so judge precision is measured honestly.",
  },
  {
    q: "How does the one-retry repair loop work?",
    a: "When a critical entity like an amount, PNR, or dose fails, Sarvam 105B rewrites the ambiguous span into explicit spoken form or applies a dictionary override, resynthesizes once, and compares before/after WER.",
  },
  {
    q: "Does ToneOps prevent runaway API spending?",
    a: "Yes. Every run enforces a strict per-run credit cap and credit breaker before synthesis starts, tracking estimated and actual credit usage on every case.",
  },
  {
    q: "When are red regions drawn on the waveform?",
    a: "Only when real word-level STT timestamps exist. If a case lacks verified timestamps, ToneOps hides waveform markers rather than guessing positions.",
  },
  {
    q: "What languages and packs are covered first?",
    a: "Day 1 ships Hindi-English and Marathi-English packs across banking amounts, railway PNR codes, and clinical dosage instructions.",
  },
  {
    q: "Can teams use this as a release guardrail?",
    a: "Yes. Confirmed bugs and repaired prompts export cleanly into regression suites so voice releases cannot silently reintroduce numeric or code errors.",
  },
];

function IntroStatement() {
  const ref = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start 0.85", "end 0.45"],
  });
  const opacity = useTransform(scrollYProgress, [0, 1], [0.45, 1]);

  return (
    <div ref={ref} className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-16 items-start">
      <div className="lg:col-span-3 text-base font-medium text-[#3d4048] dark:text-white flex items-center gap-2.5">
        <span
          className="inline-block w-3 h-3 rounded-full shrink-0"
          style={{ background: "linear-gradient(270deg, #7d64c5 10%, #5a4b99 86%)" }}
        />
        <span>Introduction</span>
      </div>

      <div className="lg:col-span-9 space-y-12">
        <motion.p
          style={{ opacity }}
          className="font-display text-2xl sm:text-3xl md:text-[36px] font-semibold text-[#3d4048] dark:text-white leading-[1.45] tracking-[-0.03em]"
        >
          A synthetic voice clip can sound smooth while reading 3/11 as &ldquo;three by eleven,&rdquo;
          speaking &lt;hapyp&gt; aloud, or adding an extra zero to SBIN0001234. ToneOps catches
          spoken mistakes across 5 safety layers and proves every fix in one retry.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
          className="grid grid-cols-2 md:grid-cols-4 gap-6 lg:gap-8"
        >
          <div>
            <div className="font-display text-2xl sm:text-3xl lg:text-[36px] font-semibold text-[#3d4048] dark:text-white tabular-nums tracking-tight">
              0.27→0.08
            </div>
            <div className="mt-2 text-xs sm:text-sm text-[#57576b] dark:text-white/65">
              WER After One Retry
            </div>
          </div>
          <div>
            <div className="font-display text-2xl sm:text-3xl lg:text-[36px] font-semibold text-[#3d4048] dark:text-white tabular-nums tracking-tight">
              78%→90%
            </div>
            <div className="mt-2 text-xs sm:text-sm text-[#57576b] dark:text-white/65">
              Judge Precision Target
            </div>
          </div>
          <div>
            <div className="font-display text-2xl sm:text-3xl lg:text-[36px] font-semibold text-[#3d4048] dark:text-white tabular-nums tracking-tight">
              140ms
            </div>
            <div className="mt-2 text-xs sm:text-sm text-[#57576b] dark:text-white/65">
              Guardrail Overhead
            </div>
          </div>
          <div>
            <div className="font-display text-2xl sm:text-3xl lg:text-[36px] font-semibold text-[#3d4048] dark:text-white tabular-nums tracking-tight">
              5 Packs
            </div>
            <div className="mt-2 text-xs sm:text-sm text-[#57576b] dark:text-white/65">
              11 Indian Locales
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}

function StickyWorkCard({
  card,
  index,
}: {
  card: (typeof WORK_CARDS)[number];
  index: number;
}) {
  const ref = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const scale = useTransform(scrollYProgress, [0, 0.45, 1], [0.95, 1, 0.96]);
  const rotate = useTransform(
    scrollYProgress,
    [0, 0.5, 1],
    [index % 2 === 0 ? -1.2 : 1.2, 0, index % 2 === 0 ? 1 : -1],
  );
  const imgScale = useTransform(scrollYProgress, [0, 0.5, 1], [1.08, 1, 1.04]);

  return (
    <motion.article
      ref={ref}
      style={{ scale, rotate }}
      className="lg:sticky lg:top-8 rounded-[36px] sm:rounded-[48px] bg-[#1c1b22] text-white p-6 sm:p-10 md:p-12 relative overflow-hidden shadow-2xl border border-white/[0.06]"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-24 -bottom-24 w-80 h-80 rounded-full bg-[#6958cc]/25 blur-3xl"
      />

      <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        <div className="lg:col-span-4 flex flex-col justify-between space-y-6 lg:min-h-[340px]">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-white/75">
              <span
                className="w-2.5 h-2.5 rounded-full"
                style={{ background: "linear-gradient(135deg, #9ec3f6, #6958cc)" }}
              />
              <span>{card.index}</span>
            </div>
            <h3 className="font-display text-2xl sm:text-3xl font-semibold text-white">
              {card.title}
            </h3>
          </div>

          <p className="text-sm sm:text-base text-white/75 leading-relaxed max-w-xs">
            {card.summary}
          </p>
        </div>

        <div className="lg:col-span-4 flex justify-center">
          <div className="w-full max-w-[340px] aspect-square rounded-[24px] overflow-hidden border border-white/10">
            <motion.img
              style={{ scale: imgScale }}
              src={card.image}
              alt={card.alt}
              className="w-full h-full object-cover"
            />
          </div>
        </div>

        <div className="lg:col-span-4 flex flex-col justify-between space-y-8 lg:min-h-[340px]">
          <div className="space-y-3">
            <div className="text-xs font-medium text-white/60">Guardrails Applied</div>
            <div className="flex flex-wrap gap-2">
              {card.tags.map((tag) => (
                <span
                  key={tag}
                  className="px-3.5 py-1.5 text-xs sm:text-sm rounded-full bg-white/[0.08] border border-white/25 text-white"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-x-6 gap-y-4 pt-4 border-t border-white/10">
            <div>
              <div className="text-xs text-white/60">{card.metricALabel}</div>
              <div className="font-display text-xl sm:text-3xl font-semibold text-white tabular-nums mt-1 break-all">
                {card.metricAValue}
              </div>
            </div>
            <div>
              <div className="text-xs text-white/60">{card.metricBLabel}</div>
              <div className="font-display text-xl sm:text-3xl font-semibold text-[#9B8AFB] tabular-nums mt-1">
                {card.metricBValue}
              </div>
            </div>
          </div>
        </div>
      </div>
    </motion.article>
  );
}

function CrossedMarquee() {
  const ref = useRef<HTMLElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const shiftRight = useTransform(scrollYProgress, [0, 1], ["-6%", "6%"]);
  const shiftLeft = useTransform(scrollYProgress, [0, 1], ["6%", "-6%"]);

  return (
    <section
      ref={ref}
      aria-label="Guardrail capabilities marquee"
      className="relative py-14 sm:py-20 overflow-x-clip"
    >
      <div className="relative -mx-6 sm:-mx-16">
        <div className="rotate-[2deg] sm:rotate-[3deg] bg-[#1c1b22] text-white py-4 sm:py-5 border-y border-white/10 overflow-hidden">
          <motion.div
            style={{ x: shiftRight }}
            className="flex items-center gap-6 sm:gap-8 text-lg sm:text-2xl font-display font-semibold whitespace-nowrap w-max"
          >
            {[
              "Dual STT Audit",
              "Real Word Timestamps",
              "One-Retry Fix",
              "Credit Breaker",
              "Human Sign-Off",
              "Dual STT Audit",
              "Real Word Timestamps",
              "One-Retry Fix",
              "Credit Breaker",
              "Human Sign-Off",
            ].map((item, i) => (
              <span key={`dark-${item}-${i}`} className="inline-flex items-center gap-6 sm:gap-8">
                <span>{item}</span>
                <span className="text-[#8C7AE6]" aria-hidden="true">
                  ✦
                </span>
              </span>
            ))}
          </motion.div>
        </div>

        <div
          className="-mt-4 sm:-mt-6 -rotate-[2deg] sm:-rotate-[3deg] text-white py-4 sm:py-5 shadow-lg overflow-hidden"
          style={{ background: "linear-gradient(299deg, #7d64c5 10%, #5a4b99 86%)" }}
        >
          <motion.div
            style={{ x: shiftLeft }}
            className="flex items-center gap-6 sm:gap-8 text-lg sm:text-2xl font-display font-semibold whitespace-nowrap w-max"
          >
            {[
              "AI Voice Harness",
              "Multilingual Guardrail",
              "Sarvam 105B Repair",
              "Release Gate",
              "AI Voice Harness",
              "Multilingual Guardrail",
              "Sarvam 105B Repair",
              "Release Gate",
            ].map((item, i) => (
              <span key={`purple-${item}-${i}`} className="inline-flex items-center gap-6 sm:gap-8">
                <span>{item}</span>
                <span className="text-white/75" aria-hidden="true">
                  ✦
                </span>
              </span>
            ))}
          </motion.div>
        </div>
      </div>
    </section>
  );
}

export function StorySection() {
  const [hoveredService, setHoveredService] = useState<number | null>(null);
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [isPlayingReel, setIsPlayingReel] = useState(false);
  const heroVideoRef = useRef<HTMLVideoElement | null>(null);
  const heroRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress: heroScroll } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const watermarkY = useTransform(heroScroll, [0, 1], ["0%", "-24%"]);
  const badgeRotate = useTransform(heroScroll, [0, 1], [0, 180]);

  function handlePlayReel() {
    const vid = heroVideoRef.current;
    if (!vid) return;
    vid.currentTime = 0;
    vid.muted = false;
    setIsPlayingReel(true);
    void vid.play().catch(() => {
      // Fallback for strict autoplay policies
      vid.muted = true;
      void vid.play();
    });
  }

  return (
    <div className="space-y-24 pb-8">
      {/* 1. PIXGRO HERO + INTEGRATED DARK HARNESS BLOCK */}
      <section ref={heroRef} className="relative pt-8 sm:pt-12">
        {/* Full-bleed subtle kinetic frosted-glass video behind the big light hero background */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[100vw] h-[720px] sm:h-[780px] overflow-hidden z-0"
        >
          <video
            src="/videos/toneops-hero-bg.mp4"
            autoPlay
            loop
            muted
            playsInline
            className="w-full h-full object-cover opacity-40 dark:opacity-15 motion-reduce:hidden"
          />
          <div
            className="absolute inset-0 dark:hidden"
            style={{
              background:
                "linear-gradient(180deg, rgba(239,239,246,0.55) 0%, rgba(239,239,246,0.18) 38%, rgba(239,239,246,0.28) 72%, var(--bg) 100%)",
            }}
          />
          <div
            className="hidden dark:block absolute inset-0"
            style={{
              background:
                "linear-gradient(180deg, rgba(16,16,21,0.75) 0%, rgba(16,16,21,0.45) 45%, var(--bg) 100%)",
            }}
          />
        </div>

        {/* Subtle vertical guide lines matching Pixgro */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 h-[760px] flex justify-center overflow-hidden z-[1]"
        >
          <div className="w-full max-w-[950px] flex justify-between px-4 sm:px-24">
            <div className="w-px h-full bg-[#d1d1e3] dark:bg-white/10" />
            <div className="w-px h-full bg-[#d1d1e3] dark:bg-white/10" />
          </div>
        </div>

        <div className="relative z-10 max-w-5xl mx-auto text-center space-y-6">
          {/* Top trust / status row */}
          <div className="inline-flex flex-wrap items-center justify-center gap-2.5 text-sm">
            <span className="font-semibold text-[#3d4048] dark:text-white tabular-nums">5 Packs</span>
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-[#E5A93B]" aria-hidden="true" />
            <span className="inline-flex items-center -space-x-2">
              <span className="w-7 h-7 rounded-full bg-[#1b1a21] text-white text-[10px] font-semibold flex items-center justify-center border-2 border-[#EFEFF6]">
                HI
              </span>
              <span className="w-7 h-7 rounded-full bg-[#6958cc] text-white text-[10px] font-semibold flex items-center justify-center border-2 border-[#EFEFF6]">
                MR
              </span>
              <span className="w-7 h-7 rounded-full bg-[#3d4048] text-white text-[10px] font-semibold flex items-center justify-center border-2 border-[#EFEFF6]">
                TA
              </span>
            </span>
            <span className="font-semibold text-[#593DB8] dark:text-[#C4B5FD]">11</span>
            <span className="text-[#57576b] dark:text-white/70">Indian Locales Guarded</span>
            <span className="hidden sm:inline text-[#d1d1e3] dark:text-white/25" aria-hidden="true">
              ·
            </span>
            <Link
              href="/#prama-5l"
              className="px-3 py-1 rounded-full bg-[#6750B9]/15 border border-[#6750B9]/40 text-xs font-semibold text-[#593DB8] dark:text-[#D5CAFF] hover:bg-[#6750B9]/25 transition-colors"
            >
              PRAMA-5L · 5-Layer Safety Infra
            </Link>
          </div>

          {/* 2-line Display H1 */}
          <h1 className="font-display text-4xl sm:text-6xl lg:text-[78px] font-semibold text-[#3d4048] dark:text-white leading-[1.03] tracking-[-0.04em]">
            Catch Errors Before Release.
            <br />
            Fix &amp; Ship Your Agents.
          </h1>

          {/* Subtitle */}
          <p className="mx-auto max-w-[680px] text-sm sm:text-[17px] font-medium text-[#57576b] dark:text-white/75 leading-[1.5]">
            5-layer voice safety harness for Indian multilingual voice agents, powered by Sarvam.
            Stress-test models, catch spoken errors before release, and verify every fix.
          </p>

          {/* Center glowing CTA pill ALWAYS in front (z-30) with robot layer strictly behind (z-12) */}
          <div className="pt-14 sm:pt-16 relative flex justify-center">
            <div className="relative inline-flex flex-col items-center">
              <ToneOpsRobot3D anchorId="test-agent-anchor" />
              <Link
                id="test-agent-anchor"
                href="/#run-launcher"
                className="pixgro-cta cta-glow-pulse relative z-30 inline-flex items-center justify-center px-9 py-4 text-sm sm:text-base font-semibold rounded-full text-white"
              >
                Test Your Agent
              </Link>
            </div>
          </div>
        </div>

        {/* Giant faint watermark behind bottom of hero */}
        <motion.div
          style={{ y: watermarkY }}
          aria-hidden="true"
          className="pointer-events-none select-none text-center -mt-2 sm:-mt-8 -mb-5 sm:-mb-16 overflow-hidden px-1"
        >
          <span className="font-display font-bold text-[17vw] sm:text-[18vw] lg:text-[240px] leading-[0.84] tracking-[-0.05em] text-[#d7d7e6] dark:text-white/[0.06]">
            ToneOps
          </span>
        </motion.div>

        {/* Integrated Rounded Hero Media + Dark #Service Container */}
        <div
          className="relative z-10 rounded-[36px] sm:rounded-[52px] overflow-visible"
          style={{
            backgroundImage: "linear-gradient(223deg, #1b1a21 66.8%, #5a4b99 100%)",
          }}
        >
          {/* Top-center concave notch + rotating circular badge */}
          <div className="relative">
            <div
              aria-hidden="true"
              className="hidden sm:flex absolute left-1/2 -top-[2px] -translate-x-1/2 z-20 w-[236px] h-[74px] items-start justify-center pointer-events-none"
            >
              <svg viewBox="0 0 240 76" className="w-full h-full fill-[var(--bg)]">
                <path d="M0,0 L240,0 C205,0 192,74 120,74 C48,74 35,0 0,0 Z" />
              </svg>
            </div>

            <Link
              href="/runs/run-sample-001"
              title="Open Audio Diagnostics"
              aria-label="Open Audio Diagnostics for flagged BANK-HI-01 failure"
              className="hidden sm:flex absolute left-1/2 -top-[58px] -translate-x-1/2 z-30 w-[124px] h-[124px] rounded-full bg-[#1b1a21] border-4 border-[var(--bg)] items-center justify-center shadow-lg group"
            >
              <motion.svg
                style={{ rotate: badgeRotate }}
                viewBox="0 0 120 120"
                className="w-[106px] h-[106px] text-white/90"
                aria-hidden="true"
              >
                <defs>
                  <path
                    id="toneops-badge-circle"
                    d="M 60, 60 m -42, 0 a 42,42 0 1,1 84,0 a 42,42 0 1,1 -84,0"
                  />
                </defs>
                <text className="fill-current text-[8.4px] font-semibold tracking-[1.4px] uppercase">
                  <textPath href="#toneops-badge-circle">
                    OPEN DIAGNOSTICS • VERIFY BEFORE RELEASE •
                  </textPath>
                </text>
              </motion.svg>
              <span className="absolute w-10 h-10 rounded-full border border-white/25 flex items-center justify-center text-white group-hover:bg-[#6958cc] transition-colors">
                <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                  <path d="M7 17L17 7M9 7h8v8" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
            </Link>

            {/* Hero Media Card (inline <20s real-audio catch & repair reel) */}
            <div className="relative rounded-t-[36px] sm:rounded-t-[52px] overflow-hidden aspect-[16/9] max-h-[540px] w-full bg-[#0d0b1c]">
              <video
                ref={heroVideoRef}
                src="/videos/toneops-catch-repair.mp4"
                poster="/images/showcase-hero-poster.jpg"
                playsInline
                preload="metadata"
                controls={isPlayingReel}
                onEnded={() => setIsPlayingReel(false)}
                className="w-full h-full object-cover"
              />
              {!isPlayingReel && (
                <>
                  <div
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-x-0 bottom-0 h-28 bg-gradient-to-b from-transparent to-[#1b1a21]"
                  />
                  <button
                    type="button"
                    onClick={handlePlayReel}
                    aria-label="Play 18-second real audio catch and repair demo"
                    className="absolute inset-0 flex items-center justify-center group cursor-pointer"
                  >
                    <span className="w-20 h-20 rounded-full bg-white/20 backdrop-blur-sm flex items-center justify-center">
                      <span className="w-14 h-14 rounded-full bg-white text-[#6958cc] flex items-center justify-center shadow-xl group-hover:scale-105 transition-transform duration-150">
                        <svg className="w-5 h-5 fill-current ml-0.5" viewBox="0 0 24 24" aria-hidden="true">
                          <path d="M8 5v14l11-7z" />
                        </svg>
                      </span>
                    </span>
                  </button>
                  <div className="absolute bottom-5 left-6 right-6 flex flex-wrap items-center justify-between gap-2 text-xs text-white/90">
                    <span className="px-3.5 py-1.5 rounded-full bg-black/55 backdrop-blur-sm">
                      Real audio: ADV-TAG-LEAK-HI caught, BANK-HI-01 verified (18.6s)
                    </span>
                    <Link
                      href="/runs/run-sample-001"
                      className="sm:hidden px-3.5 py-1.5 rounded-full bg-white/15 hover:bg-white/25 backdrop-blur-sm border border-white/20 transition-colors"
                    >
                      Open Diagnostics →
                    </Link>
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Integrated #Service Rows inside the same dark rounded container */}
          <div id="Service" className="px-6 sm:px-12 md:px-16 pt-8 pb-12 sm:pb-16">
            <div className="divide-y divide-white/15">
              {SERVICE_ROWS.map((row, idx) => {
                const active = hoveredService === idx;
                return (
                  <div
                    key={row.title}
                    onMouseEnter={() => setHoveredService(idx)}
                    onMouseLeave={() => setHoveredService(null)}
                    className="relative py-8 sm:py-10 flex flex-col md:flex-row md:items-center justify-between gap-4 cursor-default"
                  >
                    <div className="space-y-2 max-w-2xl">
                      <h2
                        className={`font-display text-2xl sm:text-4xl md:text-[46px] font-semibold tracking-[-0.03em] transition-colors duration-200 ${
                          active ? "text-[#8C7AE6]" : "text-white"
                        }`}
                      >
                        {row.title}
                      </h2>
                      <p className="text-sm sm:text-base text-white/65">{row.summary}</p>
                    </div>

                    {/* Floating square hover preview matching Pixgro */}
                    <div className="hidden md:flex items-center justify-end relative w-48 h-24 shrink-0">
                      {active ? (
                        <motion.div
                          initial={{ opacity: 0, scale: 0.92, y: 6 }}
                          animate={{ opacity: 1, scale: 1, y: 0 }}
                          exit={{ opacity: 0 }}
                          transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                          className="relative w-32 h-32"
                        >
                          <div className="absolute inset-0 rounded-2xl bg-[#6958cc] -rotate-6 translate-x-2 translate-y-1" />
                          <img
                            src={row.image}
                            alt={row.title}
                            className="relative w-32 h-32 rounded-2xl object-cover shadow-2xl border border-white/15"
                          />
                        </motion.div>
                      ) : (
                        <span className="text-xs font-medium text-white/35">0{idx + 1}</span>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 2. #About - INTRODUCTION & 4-COLUMN METRICS */}
      <section id="About" className="pt-4">
        <IntroStatement />
      </section>

      {/* 3. CROSSED DIAGONAL MARQUEE BANDS */}
      <CrossedMarquee />

      {/* 4. #Work - RECENT AUDITS (3-COLUMN DARK #1c1b22 CARDS WITH 1:1 SQUARES) */}
      <section id="Work" className="scroll-mt-24 space-y-10">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
          className="text-center space-y-3"
        >
          <h2 className="font-display text-4xl sm:text-6xl lg:text-[72px] font-semibold text-[#3d4048] dark:text-white tracking-[-0.04em]">
            Recent Audits
          </h2>
          <p className="text-sm sm:text-base text-[#57576b] dark:text-white/70">
            Three hard multilingual speech failure modes caught and guarded by ToneOps.
          </p>
          <div className="pt-1">
            <Link
              href="/runs/run-sample-001"
              className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--accent)] transition-colors"
            >
              Inspect real clips in Diagnostics
            </Link>
          </div>
        </motion.div>

        <div className="space-y-8">
          {WORK_CARDS.map((card, idx) => (
            <StickyWorkCard key={card.index} card={card} index={idx} />
          ))}
        </div>
      </section>

      {/* 5. OUR SPECIALITIES - 2x2 ASYMMETRIC BENTO GRID */}
      <section className="space-y-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-3 text-base font-medium text-[#3d4048] dark:text-white flex items-center gap-2.5">
            <span
              className="inline-block w-3 h-3 rounded-full shrink-0"
              style={{ background: "linear-gradient(270deg, #7d64c5 10%, #5a4b99 86%)" }}
            />
            <span>Our Specialities</span>
          </div>
          <p className="lg:col-span-9 font-display text-2xl sm:text-3xl md:text-[36px] font-semibold text-[#3d4048] dark:text-white leading-[1.4]">
            Interactive proof and measured gains across every repair cycle.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Top-left wide white card: live Before/After comparison */}
          <div className="lg:col-span-7 rounded-[36px] bg-[var(--surface)] border border-[var(--border)] p-6 sm:p-8 flex flex-col justify-between">
            <ScrollProductStage />
          </div>

          {/* Top-right purple gradient card */}
          <div
            className="lg:col-span-5 rounded-[36px] text-white p-8 sm:p-10 flex flex-col justify-between min-h-[300px]"
            style={{ background: "linear-gradient(249deg, #7d64c5 10%, #5a4b99 86%)" }}
          >
            <div>
              <div className="font-display text-4xl sm:text-5xl font-semibold tabular-nums">
                0.27 to 0.08
              </div>
              <div className="mt-2 text-base font-medium text-white/90">
                Word Error Rate Drop
              </div>
            </div>
            <p className="text-sm text-white/85 leading-relaxed mt-8">
              Sarvam 105B rewrites ambiguous comma-formatted INR currency into explicit spoken
              Hindi on BANK-HI-01, verified in a single retest.
            </p>
          </div>

          {/* Bottom-left purple gradient card */}
          <div
            className="lg:col-span-6 rounded-[36px] text-white p-8 sm:p-10 flex flex-col justify-between min-h-[260px]"
            style={{ background: "linear-gradient(249deg, #7d64c5 10%, #5a4b99 86%)" }}
          >
            <div>
              <div className="font-display text-4xl sm:text-5xl font-semibold tabular-nums">
                78% to 90%
              </div>
              <div className="mt-2 text-base font-medium text-white/90">
                Judge Calibration Target
              </div>
            </div>
            <p className="text-sm text-white/85 leading-relaxed mt-8">
              Automated flags are audited against human labels so speech-to-text noise never
              inflates bug counts.
            </p>
          </div>

          {/* Bottom-right white card: tilted purple guardrail pills */}
          <div className="lg:col-span-6 rounded-[36px] bg-[var(--surface)] border border-[var(--border)] p-8 sm:p-10 flex flex-col justify-between min-h-[260px]">
            <div className="flex items-center justify-between gap-2 pb-4 border-b border-[var(--border)]">
              <div className="text-base font-semibold text-[#3d4048] dark:text-white flex items-center gap-2">
                <span className="text-[#6958cc]" aria-hidden="true">
                  ✦
                </span>
                <span>A variety of guardrails</span>
              </div>
              <span className="text-xs text-[#57576b] dark:text-white/60">Built in</span>
            </div>

            <div className="pt-8 flex flex-wrap items-center gap-3">
              {TILTED_PILLS.map((pill) => (
                <span
                  key={pill.label}
                  style={{ transform: `rotate(${pill.rotate})` }}
                  className="inline-flex items-center px-5 py-2.5 rounded-full bg-[#6958cc] text-white text-sm font-medium shadow-md"
                >
                  {pill.label}
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 6. #Testimonial - AUDIT EVIDENCE DARK SECTION */}
      <section
        id="Testimonial"
        className="relative rounded-[40px] sm:rounded-[56px] bg-[#1b1a21] text-white px-6 sm:px-10 md:px-14 py-14 sm:py-20 overflow-hidden"
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute left-1/2 -top-24 -translate-x-1/2 w-[520px] h-72 rounded-full bg-[#6958cc]/35 blur-3xl"
        />

        <div className="relative z-10 max-w-5xl mx-auto space-y-12">
          <h2 className="font-display text-4xl sm:text-6xl lg:text-[82px] font-semibold text-center text-white tracking-[-0.04em]">
            Audit Evidence
          </h2>

          <div className="space-y-6">
            {EVIDENCE_CARDS.map((ev) => (
              <div
                key={ev.caseId}
                className="rounded-[32px] bg-white/[0.09] border border-[#434247] p-6 sm:p-8 grid grid-cols-1 md:grid-cols-12 gap-8 items-center"
              >
                <div className="md:col-span-7 space-y-6">
                  <p className="font-display text-lg sm:text-2xl font-medium text-white/95 leading-relaxed">
                    “{ev.quote}”
                  </p>
                  <div className="flex items-center gap-3">
                    <span className="w-11 h-11 rounded-full bg-[#6958cc] text-white text-xs font-bold flex items-center justify-center">
                      {ev.caseId.slice(0, 2)}
                    </span>
                    <div>
                      <div className="text-sm font-semibold text-white">{ev.caseId}</div>
                      <div className="text-xs text-white/65">{ev.domain}</div>
                    </div>
                  </div>
                </div>

                <div className="md:col-span-5">
                  <div className="aspect-[4/3] rounded-[20px] overflow-hidden border border-white/10">
                    <img
                      src={ev.image}
                      alt={ev.alt}
                      className="w-full h-full object-cover"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 7. #FAQ - 2-COLUMN ACCORDION */}
      <section id="FAQ" className="scroll-mt-24 space-y-10">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-3 text-base font-medium text-[#3d4048] dark:text-white flex items-center gap-2.5">
            <span
              className="inline-block w-3 h-3 rounded-full shrink-0"
              style={{ background: "linear-gradient(270deg, #7d64c5 10%, #5a4b99 86%)" }}
            />
            <span>FAQ</span>
          </div>
          <h2 className="lg:col-span-9 font-display text-2xl sm:text-3xl md:text-[36px] font-semibold text-[#3d4048] dark:text-white leading-[1.35]">
            Got Questions? Frequently Asked Questions
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
          {FAQ_ITEMS.map((item, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div
                key={item.q}
                className={`rounded-[20px] bg-[var(--surface)] border transition-colors duration-150 ${
                  isOpen ? "border-[#6958cc]/50" : "border-[var(--border)]"
                }`}
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`faq-panel-${idx}`}
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full px-6 py-5 flex items-center justify-between gap-4 text-left cursor-pointer"
                >
                  <span className="text-base sm:text-lg font-semibold text-[#3d4048] dark:text-white">
                    {item.q}
                  </span>
                  <span
                    className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center text-white transition-transform duration-200"
                    style={{
                      background: "linear-gradient(249deg, #7d64c5 10%, #5a4b99 86%)",
                      transform: isOpen ? "rotate(180deg)" : "rotate(0deg)",
                    }}
                    aria-hidden="true"
                  >
                    <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                      <path d="M6 9l6 6 6-6" />
                    </svg>
                  </span>
                </button>
                <AnimatePresence initial={false}>
                  {isOpen ? (
                    <motion.div
                      id={`faq-panel-${idx}`}
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.2, ease: "easeOut" }}
                      className="overflow-hidden"
                    >
                      <p className="px-6 pb-5 text-sm text-[#57576b] dark:text-white/75 leading-relaxed">
                        {item.a}
                      </p>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
