"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import type { CaseEvaluation } from "@/lib/types";

interface LayerResult {
  layer: number;
  name: string;
  status: "pass" | "review" | "fail";
  score: number;
  findings: string[];
  attribution: string;
}

interface MultiLayerReport {
  method: string;
  verdict: "ship" | "review" | "block";
  trustScore: number;
  primaryAttribution: string;
  durationMs: number;
  layers: LayerResult[];
  repairsSuggested: string[];
}

interface CacheStats {
  backend: "redis" | "memory";
  hits: number;
  misses: number;
  hitRate: number;
  entries: number;
  estimatedCreditsSaved: number;
}

const LAYER_GUIDE: Record<
  number,
  { title: string; subtitle: string; weight: string }
> = {
  1: {
    title: "Script Check (Before Speaking)",
    subtitle: "Catches typos in emotion tags, confusing dates like 3/11, and formatting traps.",
    weight: "20%",
  },
  2: {
    title: "Numbers, Money & Codes",
    subtitle: "Verifies exact ₹ amounts, PNR/IFSC/OTP digits, and medical doses across 9 Indian scripts.",
    weight: "30%",
  },
  3: {
    title: "Two-Ear Listening Check",
    subtitle: "Compares two separate transcripts to tell if the voice erred or the listener misheard.",
    weight: "20%",
  },
  4: {
    title: "Speed, Pauses & Latency",
    subtitle: "Checks response delay, speaking speed, cut-off endings, and awkward silences.",
    weight: "15%",
  },
  5: {
    title: "Stress-Test & Final Score",
    subtitle: "Tests whether harmless rewrites (like removing commas) change the extracted meaning.",
    weight: "15%",
  },
};

const ATTRIBUTION_LABELS: Record<string, { label: string; help: string }> = {
  none: {
    label: "All Clear",
    help: "No voice, transcript, or formatting risk detected.",
  },
  tts_bug: {
    label: "Voice Model Error",
    help: "The spoken audio likely read a critical detail wrong.",
  },
  stt_slip: {
    label: "Listener (STT) Slip",
    help: "The voice sounded fine, but speech-to-text likely misheard a character.",
  },
  valid_variant: {
    label: "Valid Spoken Style",
    help: "Different wording that means the exact same thing to callers.",
  },
  markup_leak: {
    label: "Tag Read Aloud",
    help: "A hidden control tag (like <happy>) was spoken literally to the user.",
  },
  template_ambiguity: {
    label: "Confusing Input Text",
    help: "The input script format (like 3/11 or comma grouping) can confuse voice models.",
  },
  acoustic_anomaly: {
    label: "Timing / Audio Glitch",
    help: "Unusual speaking speed, silence gap, or response delay.",
  },
};

const VERDICT_META = {
  ship: {
    label: "Safe to Ship",
    summary: "All checks look clean for callers.",
    className: "bg-[var(--pass-bg)] text-[var(--pass)] border-[var(--pass)]/40",
  },
  review: {
    label: "Needs Quick Review",
    summary: "Worth a human listen before release.",
    className: "bg-[var(--review-bg)] text-[var(--review)] border-[var(--review)]/40",
  },
  block: {
    label: "Fix Before Release",
    summary: "High-risk spoken error caught.",
    className: "bg-[var(--fail-bg)] text-[var(--fail)] border-[var(--fail)]/40",
  },
};

function humanizeFinding(text: string): string {
  return text
    .replace(/\bMR-1\b/g, "Comma test")
    .replace(/\bMR-2\b/g, "Tag-cleanup test")
    .replace(/\bMR-3\b/g, "Date-format test")
    .replace(/\bMR-4\b/g, "Indic-digit test")
    .replace(/\bTTFA\b/g, "Response time")
    .replace(/\bDual-STT\b/gi, "Two-ear transcripts")
    .replace(/\bcanonical entity extraction\b/gi, "detected numbers/codes");
}

export function Prama5LCard({ item }: { item: CaseEvaluation }) {
  const [report, setReport] = useState<MultiLayerReport | null>(null);
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    fetch("/api/v1/eval/multilayer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        inputText: item.inputText,
        verbatimTranscript: item.verbatimTranscript,
        codemixTranscript: item.codemixTranscript,
        ttfaMs: item.ttfaMs,
        durationSec: item.durationSec,
        language: item.language,
        pack: item.pack,
      }),
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(`Audit unavailable (${res.status})`);
        return (await res.json()) as MultiLayerReport;
      })
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Could not load PRAMA-5L");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    fetch("/api/v1/cache/stats")
      .then((r) => (r.ok ? (r.json() as Promise<CacheStats>) : null))
      .then((data) => {
        if (active && data) setCacheStats(data);
      })
      .catch(() => {});

    return () => {
      active = false;
    };
  }, [
    item.id,
    item.inputText,
    item.verbatimTranscript,
    item.codemixTranscript,
    item.ttfaMs,
    item.durationSec,
    item.language,
    item.pack,
  ]);

  const verdict = report ? VERDICT_META[report.verdict] : null;
  const attribution = report
    ? ATTRIBUTION_LABELS[report.primaryAttribution] ?? {
        label: report.primaryAttribution,
        help: "",
      }
    : null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22, ease: "easeOut" }}
      className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6 shadow-sm space-y-5"
    >
      {/* Top header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wide bg-[#6750B9]/20 text-[#B9A8FF] border border-[#6750B9]/40">
              PRAMA-5L · Built in ToneOps
            </span>
            <span className="text-xs text-[var(--text-muted)]">
              Based on 31 speech-AI research papers
            </span>
          </div>
          <h3 className="font-display text-xl font-semibold text-[var(--text)]">
            5-Step Safety Check
          </h3>
          <p className="text-xs sm:text-sm text-[var(--text-muted)]">
            Instead of checking one simple score, we inspect this audio clip from five angles before callers hear it.
          </p>
        </div>

        {/* Big easy-to-read Trust Score & Verdict */}
        {report && verdict ? (
          <div className="flex items-center gap-3 shrink-0 rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3">
            <div className="text-center pr-3 border-r border-[var(--border)]">
              <div className="text-[11px] text-[var(--text-muted)] uppercase tracking-wide">
                Trust Score
              </div>
              <div className="text-2xl font-bold tabular-nums text-[var(--text)] leading-tight">
                {report.trustScore.toFixed(0)}
                <span className="text-xs font-medium text-[var(--text-muted)]">/100</span>
              </div>
            </div>
            <div className="space-y-0.5">
              <span
                className={`inline-flex px-2.5 py-0.5 rounded-full text-xs font-bold border ${verdict.className}`}
              >
                {verdict.label}
              </span>
              <div className="text-[11px] text-[var(--text-muted)]">{verdict.summary}</div>
            </div>
          </div>
        ) : null}
      </div>

      {loading ? (
        <div className="text-xs text-[var(--text-muted)] py-3">
          Checking this clip across all 5 safety steps...
        </div>
      ) : error ? (
        <div className="text-xs text-[var(--text-muted)] py-2">
          {error}. Refresh once the backend finishes deploying.
        </div>
      ) : report && attribution ? (
        <>
          {/* Plain-English takeaway bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[var(--text-muted)]">Main finding:</span>
              <strong className="text-[var(--text)]">{attribution.label}</strong>
              {attribution.help ? (
                <span className="text-[var(--text-muted)]">· {attribution.help}</span>
              ) : null}
            </div>
            <div className="flex items-center gap-3 text-[11px] text-[var(--text-muted)] tabular-nums">
              <span>Checked in {report.durationMs.toFixed(1)} ms</span>
              {cacheStats ? (
                <span>
                  Cache: <strong className="text-[var(--text)] uppercase">{cacheStats.backend}</strong>{" "}
                  ({cacheStats.hits} hits)
                </span>
              ) : null}
            </div>
          </div>

          {/* Spacious 5-step horizontal rows */}
          <div className="space-y-2.5">
            {report.layers.map((layer) => {
              const guide = LAYER_GUIDE[layer.layer] ?? {
                title: layer.name,
                subtitle: "",
                weight: "",
              };
              const isPass = layer.status === "pass";
              const isReview = layer.status === "review";
              const barColor = isPass
                ? "bg-[var(--pass)]"
                : isReview
                  ? "bg-[var(--review)]"
                  : "bg-[var(--fail)]";
              const badgeClass = isPass
                ? "bg-[var(--pass-bg)] text-[var(--pass)]"
                : isReview
                  ? "bg-[var(--review-bg)] text-[var(--review)]"
                  : "bg-[var(--fail-bg)] text-[var(--fail)]";
              const statusText = isPass ? "Pass" : isReview ? "Review" : "Fail";

              return (
                <div
                  key={layer.layer}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3.5 grid grid-cols-1 md:grid-cols-12 gap-3 md:items-center"
                >
                  {/* Step number + friendly title */}
                  <div className="md:col-span-5 flex items-start gap-3 min-w-0">
                    <span className="shrink-0 w-7 h-7 rounded-full bg-[#6750B9]/20 border border-[#6750B9]/40 text-[#B9A8FF] text-xs font-bold inline-flex items-center justify-center mt-0.5">
                      {layer.layer}
                    </span>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-[var(--text)]">
                          {guide.title}
                        </span>
                        {guide.weight ? (
                          <span className="text-[10.5px] text-[var(--text-muted)]">
                            {guide.weight} weight
                          </span>
                        ) : null}
                      </div>
                      <p className="text-xs text-[var(--text-muted)] leading-snug mt-0.5">
                        {guide.subtitle}
                      </p>
                    </div>
                  </div>

                  {/* Plain-English result */}
                  <div className="md:col-span-5 text-xs text-[var(--text-muted)] space-y-1 min-w-0">
                    {layer.findings.length > 0 ? (
                      layer.findings.slice(0, 2).map((f, idx) => (
                        <div key={idx} className="leading-snug break-words">
                          · {humanizeFinding(f)}
                        </div>
                      ))
                    ) : (
                      <div className="text-[var(--pass)] font-medium">
                        Everything looks good in this step.
                      </div>
                    )}
                  </div>

                  {/* Score bar + status badge */}
                  <div className="md:col-span-2 flex md:flex-col items-center md:items-end justify-between gap-1.5">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold tabular-nums ${badgeClass}`}
                    >
                      {layer.score.toFixed(0)} · {statusText}
                    </span>
                    <div className="h-1.5 w-24 rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                      <div
                        style={{ width: `${Math.max(5, layer.score)}%` }}
                        className={`h-full rounded-full ${barColor}`}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {report.repairsSuggested.length > 0 ? (
            <div className="rounded-2xl border border-[#6750B9]/35 bg-[#6750B9]/10 px-4 py-3 text-xs sm:text-sm text-[var(--text)]">
              <strong className="text-[#B9A8FF]">How to fix: </strong>
              {report.repairsSuggested.map(humanizeFinding).join(" · ")}
            </div>
          ) : null}
        </>
      ) : null}
    </motion.div>
  );
}
