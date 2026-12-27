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

const ATTRIBUTION_LABELS: Record<string, string> = {
  none: "Clean",
  tts_bug: "TTS Synthesis Bug",
  stt_slip: "STT Transcription Slip",
  valid_variant: "Valid Spoken Variant",
  markup_leak: "Markup Tag Leakage",
  template_ambiguity: "Template Ambiguity",
  acoustic_anomaly: "Acoustic / Rate Anomaly",
};

const VERDICT_META = {
  ship: {
    label: "SHIP",
    className: "bg-[var(--pass-bg)] text-[var(--pass)] border-[var(--pass)]/40",
  },
  review: {
    label: "REVIEW",
    className: "bg-[var(--review-bg)] text-[var(--review)] border-[var(--review)]/40",
  },
  block: {
    label: "BLOCK",
    className: "bg-[var(--fail-bg)] text-[var(--fail)] border-[var(--fail)]/40",
  },
};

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

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22, ease: "easeOut" }}
      className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wide bg-[#6750B9]/20 text-[#B9A8FF] border border-[#6750B9]/40">
              PRAMA-5L · INVENTED IN TONEOPS
            </span>
            <span className="text-[11px] text-[var(--text-muted)]">
              31-paper synthesis · 5 verification layers
            </span>
          </div>
          <h3 className="font-display text-lg font-semibold text-[var(--text)]">
            Deep Multi-Layer Evaluation
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {cacheStats ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-[var(--bg)] border border-[var(--border)] text-[var(--text-muted)]">
              Cache: <strong className="text-[var(--text)] uppercase">{cacheStats.backend}</strong>
              · {cacheStats.hits} hits · {cacheStats.estimatedCreditsSaved.toFixed(2)} cr saved
            </span>
          ) : null}
          {report && verdict ? (
            <>
              <span className="px-3 py-1 rounded-full text-xs font-bold tabular-nums bg-[var(--bg)] border border-[var(--border)] text-[var(--text)]">
                Trust {report.trustScore.toFixed(1)}/100
              </span>
              <span
                className={`px-3 py-1 rounded-full text-xs font-bold border ${verdict.className}`}
              >
                {verdict.label}
              </span>
            </>
          ) : null}
        </div>
      </div>

      {loading ? (
        <div className="text-xs text-[var(--text-muted)] py-3">
          Running 5-layer PRAMA-5L audit...
        </div>
      ) : error ? (
        <div className="text-xs text-[var(--text-muted)] py-2">
          {error}. Refresh once the backend finishes deploying.
        </div>
      ) : report ? (
        <>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[var(--text-muted)]">
            <span>
              Primary attribution:{" "}
              <strong className="text-[var(--text)]">
                {ATTRIBUTION_LABELS[report.primaryAttribution] ?? report.primaryAttribution}
              </strong>
            </span>
            <span className="tabular-nums">Audit time: {report.durationMs.toFixed(1)} ms</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-5 gap-2.5">
            {report.layers.map((layer) => {
              const barColor =
                layer.status === "pass"
                  ? "bg-[var(--pass)]"
                  : layer.status === "review"
                    ? "bg-[var(--review)]"
                    : "bg-[var(--fail)]";
              const badgeColor =
                layer.status === "pass"
                  ? "text-[var(--pass)]"
                  : layer.status === "review"
                    ? "text-[var(--review)]"
                    : "text-[var(--fail)]";
              return (
                <div
                  key={layer.layer}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3 flex flex-col gap-2"
                >
                  <div className="flex items-center justify-between text-[11px] font-bold">
                    <span className="text-[var(--text)]">L{layer.layer}</span>
                    <span className={`tabular-nums uppercase ${badgeColor}`}>
                      {layer.score.toFixed(0)} · {layer.status}
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                    <div
                      style={{ width: `${Math.max(4, layer.score)}%` }}
                      className={`h-full rounded-full ${barColor}`}
                    />
                  </div>
                  <div className="text-[11px] font-medium text-[var(--text)] leading-snug">
                    {layer.name.replace(/^L\d+:\s*/, "")}
                  </div>
                  {layer.findings.length > 0 ? (
                    <ul className="space-y-1 text-[10.5px] text-[var(--text-muted)] leading-snug">
                      {layer.findings.slice(0, 2).map((f, idx) => (
                        <li key={idx} className="break-words">
                          · {f}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <div className="text-[10.5px] text-[var(--pass)]">No issues detected</div>
                  )}
                </div>
              );
            })}
          </div>

          {report.repairsSuggested.length > 0 ? (
            <div className="rounded-2xl border border-[#6750B9]/30 bg-[#6750B9]/10 px-3.5 py-2.5 text-xs text-[var(--text)]">
              <strong className="text-[#B9A8FF]">Suggested repairs: </strong>
              {report.repairsSuggested.join(" | ")}
            </div>
          ) : null}
        </>
      ) : null}
    </motion.div>
  );
}
