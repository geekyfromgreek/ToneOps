"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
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

type RemediationStrategy =
  | "keyterms_stt"
  | "pronunciation_dict"
  | "model_voice_fallback"
  | "middleware_policy"
  | "none";

interface RelatedModelRfc {
  rfcId: string;
  targetComponent: string;
  summary: string;
}

interface InternalModelRfc {
  rfcId?: string;
  targetComponent?: string;
  problemStatement?: string;
  architecturalProposal?: string[];
  researchCitations?: string[];
  acceptanceMetrics?: string[];
  relatedRfcs?: RelatedModelRfc[];
}

interface RemediationPlan {
  caseId: string;
  language: string;
  model: string;
  attribution: string;
  strategy: RemediationStrategy;
  headline: string;
  summary: string;
  whyNotSimpleRewrite: string;
  preservesOriginalInput: boolean;
  beforeVerdict: "ship" | "review" | "block";
  beforeTrustScore: number;
  projectedVerdict: "ship" | "review" | "block";
  projectedTrustScore: number;
  trustScoreDelta: number;
  suggestedRewrite: string | null;
  actionPayload: Record<string, unknown>;
  upstreamModelRecommendation: string;
  internalModelRfc?: InternalModelRfc;
  implementationMarkdown?: string;
  policyExport: Record<string, unknown>;
}

const STRATEGY_META: Record<
  RemediationStrategy,
  { label: string; className: string }
> = {
  keyterms_stt: {
    label: "STT Keyterms Injection",
    className: "bg-[#6750B9]/20 text-[#593DB8] dark:text-[#C4B5FD] border-[#6750B9]/40",
  },
  pronunciation_dict: {
    label: "Pronunciation Dictionary",
    className: "bg-[var(--review-bg)] text-[var(--review)] border-[var(--review)]/40",
  },
  model_voice_fallback: {
    label: "Model / Voice Fallback",
    className: "bg-[var(--review-bg)] text-[var(--review)] border-[var(--review)]/40",
  },
  middleware_policy: {
    label: "Pre-Flight Middleware Policy",
    className: "bg-[var(--fail-bg)] text-[var(--fail)] border-[var(--fail)]/40",
  },
  none: {
    label: "Safe to Ship As-Is",
    className: "bg-[var(--pass-bg)] text-[var(--pass)] border-[var(--pass)]/40",
  },
};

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
  const [expandedLayer, setExpandedLayer] = useState<number | null>(null);
  const [plan, setPlan] = useState<RemediationPlan | null>(null);
  const [remediating, setRemediating] = useState(false);
  const [remediateError, setRemediateError] = useState<string | null>(null);
  const [showPlaybookMd, setShowPlaybookMd] = useState(true);
  const [showPolicyJson, setShowPolicyJson] = useState(false);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied_md" | "copied_json" | "error">("idle");
  const remediateReqId = useRef(0);
  const clipVersionRef = useRef(0);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let active = true;
    remediateReqId.current += 1;
    clipVersionRef.current += 1;
    setLoading(true);
    setError(null);
    setPlan(null);
    setRemediating(false);
    setRemediateError(null);
    setShowPlaybookMd(true);
    setShowPolicyJson(false);
    setCopyStatus("idle");
    if (copyTimerRef.current) {
      clearTimeout(copyTimerRef.current);
      copyTimerRef.current = null;
    }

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
      remediateReqId.current += 1;
      clipVersionRef.current += 1;
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
        copyTimerRef.current = null;
      }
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
    item.model,
    item.caseId,
  ]);

  async function handleRemediate() {
    const reqId = ++remediateReqId.current;
    setRemediating(true);
    setRemediateError(null);
    setCopyStatus("idle");

    try {
      const res = await fetch("/api/v1/remediate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          caseId: item.caseId,
          inputText: item.inputText,
          verbatimTranscript: item.verbatimTranscript,
          codemixTranscript: item.codemixTranscript,
          language: item.language,
          pack: item.pack,
          model: item.model,
          ttfaMs: item.ttfaMs,
          durationSec: item.durationSec,
        }),
      });
      if (!res.ok) {
        throw new Error(`Remediation unavailable (${res.status})`);
      }
      const data = (await res.json()) as RemediationPlan;
      if (remediateReqId.current === reqId) {
        setPlan(data);
      }
    } catch (err) {
      if (remediateReqId.current === reqId) {
        setRemediateError(
          err instanceof Error ? err.message : "Could not generate remediation plan",
        );
      }
    } finally {
      if (remediateReqId.current === reqId) {
        setRemediating(false);
      }
    }
  }

  async function copyText(text: string, mode: "copied_md" | "copied_json") {
    const clipVersion = clipVersionRef.current;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        const ok = document.execCommand("copy");
        document.body.removeChild(ta);
        if (!ok) throw new Error("Copy unsupported");
      }
      if (clipVersionRef.current !== clipVersion) return;
      setCopyStatus(mode);
    } catch {
      if (clipVersionRef.current !== clipVersion) return;
      setCopyStatus("error");
    }
    if (copyTimerRef.current) clearTimeout(copyTimerRef.current);
    copyTimerRef.current = setTimeout(() => {
      if (clipVersionRef.current === clipVersion) {
        setCopyStatus("idle");
      }
      copyTimerRef.current = null;
    }, 2200);
  }

  function safePlanSlug(p: RemediationPlan): string {
    return (
      (p.caseId || item.caseId || "case")
        .toLowerCase()
        .replace(/[^a-z0-9_-]+/g, "-")
        .replace(/^-+|-+$/g, "") || "case"
    );
  }

  async function handleCopyPlaybook() {
    if (!plan) return;
    const text = plan.implementationMarkdown || JSON.stringify(plan.policyExport, null, 2);
    await copyText(text, "copied_md");
  }

  function handleDownloadPlaybook() {
    if (!plan) return;
    const text = plan.implementationMarkdown || JSON.stringify(plan.policyExport, null, 2);
    const filename = `toneops-playbook-${safePlanSlug(plan)}-${plan.strategy}.md`;
    const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function handleCopyPolicy() {
    if (!plan) return;
    await copyText(JSON.stringify(plan.policyExport, null, 2), "copied_json");
  }

  function handleDownloadPolicy() {
    if (!plan) return;
    const text = JSON.stringify(plan.policyExport, null, 2);
    const filename = `toneops-policy-${safePlanSlug(plan)}-${plan.strategy}.json`;
    const blob = new Blob([text], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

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
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wide bg-[#6750B9]/20 text-[#593DB8] dark:text-[#C4B5FD] border border-[#6750B9]/40">
              PRAMA-5L · Built in ToneOps
            </span>
            <span className="text-xs text-[var(--text-muted)]">
              Original Safety Infrastructure
            </span>
          </div>
          <h3 className="font-display text-xl font-semibold text-[var(--text)]">
            5-Step Safety Check
          </h3>
          <p className="text-xs sm:text-sm text-[var(--text-muted)]">
            Click any step below to see what was checked and why.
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

          {/* Expandable 5-step progressive rows */}
          <div className="space-y-2">
            {report.layers.map((layer) => {
              const guide = LAYER_GUIDE[layer.layer] ?? {
                title: layer.name,
                subtitle: "",
                weight: "",
              };
              const isOpen = expandedLayer === layer.layer;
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
                  className={`rounded-2xl border transition-colors bg-[var(--bg)] ${
                    isOpen ? "border-[#6750B9]/50" : "border-[var(--border)] hover:border-[var(--border-strong)]"
                  }`}
                >
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={`prama-layer-${layer.layer}`}
                    onClick={() => setExpandedLayer(isOpen ? null : layer.layer)}
                    className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left cursor-pointer"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span className="shrink-0 w-7 h-7 rounded-full bg-[#6750B9]/20 border border-[#6750B9]/40 text-[#593DB8] dark:text-[#C4B5FD] text-xs font-bold inline-flex items-center justify-center">
                        {layer.layer}
                      </span>
                      <span className="text-sm font-semibold text-[var(--text)] truncate">
                        {guide.title}
                      </span>
                      {guide.weight ? (
                        <span className="hidden sm:inline text-[11px] text-[var(--text-muted)] shrink-0">
                          {guide.weight}
                        </span>
                      ) : null}
                    </div>

                    <div className="flex items-center gap-3 shrink-0">
                      <div className="hidden sm:block h-1.5 w-20 rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                        <div
                          style={{ width: `${Math.max(5, layer.score)}%` }}
                          className={`h-full rounded-full ${barColor}`}
                        />
                      </div>
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold tabular-nums ${badgeClass}`}
                      >
                        {layer.score.toFixed(0)} · {statusText}
                      </span>
                      <svg
                        className={`w-4 h-4 text-[var(--text-muted)] transition-transform duration-150 ${
                          isOpen ? "rotate-180" : ""
                        }`}
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                      >
                        <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    </div>
                  </button>

                  <AnimatePresence initial={false}>
                    {isOpen ? (
                      <motion.div
                        id={`prama-layer-${layer.layer}`}
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: 0.18, ease: "easeOut" }}
                        className="overflow-hidden"
                      >
                        <div className="px-4 pb-3.5 pt-2 border-t border-[var(--border)] space-y-2 text-xs">
                          <p className="text-[var(--text-muted)] leading-relaxed">
                            <strong className="text-[var(--text)]">What this checks: </strong>
                            {guide.subtitle}
                          </p>
                          {layer.findings.length > 0 ? (
                            <ul className="space-y-1 text-[var(--text-muted)]">
                              {layer.findings.map((f, idx) => (
                                <li key={idx} className="leading-snug break-words">
                                  · {humanizeFinding(f)}
                                </li>
                              ))}
                            </ul>
                          ) : (
                            <div className="text-[var(--pass)] font-medium">
                              Everything looks good in this step.
                            </div>
                          )}
                        </div>
                      </motion.div>
                    ) : null}
                  </AnimatePresence>
                </div>
              );
            })}
          </div>

          {report.repairsSuggested.length > 0 ? (
            <div className="rounded-2xl border border-[#6750B9]/35 bg-[#6750B9]/10 px-4 py-3 text-xs sm:text-sm text-[var(--text)]">
              <strong className="text-[#593DB8] dark:text-[#C4B5FD]">How to fix: </strong>
              {report.repairsSuggested.map(humanizeFinding).join(" · ")}
            </div>
          ) : null}

          {/* One-click Root-Cause Remediation */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-0.5">
                <div className="text-sm font-semibold text-[var(--text)]">
                  Root-Cause Remediation
                </div>
                <p className="text-xs text-[var(--text-muted)]">
                  Generate a copy-paste Markdown playbook (`.md`) with SDK/middleware code, CI gate, and internal model-level RFC guidance (zero credits).
                </p>
              </div>
              <button
                type="button"
                onClick={handleRemediate}
                disabled={remediating}
                className="shrink-0 inline-flex items-center justify-center gap-2 rounded-full border border-[#6750B9]/60 bg-[#6750B9] px-4 py-2 text-xs font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-60 cursor-pointer disabled:cursor-wait"
              >
                {remediating
                  ? "Building Plan..."
                  : plan
                    ? "Recompute Plan"
                    : "Get Remediation Plan"}
              </button>
            </div>

            {remediateError ? (
              <div
                role="alert"
                className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3 py-2 text-xs text-[var(--fail)]"
              >
                {remediateError}
              </div>
            ) : null}

            <AnimatePresence initial={false}>
              {plan ? (
                <motion.div
                  key={`${plan.caseId}-${plan.strategy}`}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: "easeOut" }}
                  className="space-y-3 pt-3 border-t border-[var(--border)]"
                >
                  {(() => {
                    const stratMeta = STRATEGY_META[plan.strategy] ?? STRATEGY_META.none;
                    const projectedVerdictMeta = VERDICT_META[plan.projectedVerdict];
                    const deltaFormatted =
                      plan.trustScoreDelta > 0
                        ? `+${plan.trustScoreDelta.toFixed(1)}`
                        : plan.trustScoreDelta.toFixed(1);
                    const deltaClass =
                      plan.trustScoreDelta > 0
                        ? "text-[var(--pass)]"
                        : plan.trustScoreDelta < 0
                          ? "text-[var(--fail)]"
                          : "text-[var(--text-muted)]";

                    return (
                      <>
                        {/* Strategy + Score Lift Header */}
                        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                          <div className="space-y-1.5 min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold border font-mono ${stratMeta.className}`}
                              >
                                {plan.strategy}
                              </span>
                              <span className="text-xs font-medium text-[var(--text-muted)]">
                                {stratMeta.label}
                              </span>
                              <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)]">
                                {plan.preservesOriginalInput
                                  ? "Preserves original input"
                                  : "Applies pre-TTS rewrite"}
                              </span>
                            </div>
                            <h4 className="text-sm font-semibold text-[var(--text)]">
                              {plan.headline}
                            </h4>
                            <p className="text-xs text-[var(--text-muted)] leading-relaxed">
                              {plan.summary}
                            </p>
                          </div>

                          <div className="shrink-0 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 flex items-center gap-3 tabular-nums">
                            <div>
                              <div className="text-[10px] uppercase tracking-wide text-[var(--text-muted)]">
                                Projected Lift
                              </div>
                              <div className="flex items-baseline gap-1.5 mt-0.5">
                                <span className="text-xs text-[var(--text-muted)]">
                                  {plan.beforeTrustScore.toFixed(1)}
                                </span>
                                <span className="text-xs text-[var(--text-muted)]">→</span>
                                <span className="text-base font-bold text-[var(--text)]">
                                  {plan.projectedTrustScore.toFixed(1)}
                                </span>
                                <span className={`text-xs font-bold ${deltaClass}`}>
                                  ({deltaFormatted})
                                </span>
                              </div>
                            </div>
                            {projectedVerdictMeta ? (
                              <span
                                className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-bold border ${projectedVerdictMeta.className}`}
                              >
                                {projectedVerdictMeta.label}
                              </span>
                            ) : null}
                          </div>
                        </div>

                        {/* Why not simple rewrite */}
                        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-xs">
                          <span className="font-semibold text-[var(--text)]">
                            Why not a simple rewrite:{" "}
                          </span>
                          <span className="text-[var(--text-muted)]">
                            {plan.whyNotSimpleRewrite}
                          </span>
                        </div>

                        {/* Optional suggested rewrite */}
                        {plan.suggestedRewrite ? (
                          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-xs space-y-1">
                            <div className="font-semibold text-[var(--text)]">
                              Suggested Pre-TTS Text
                            </div>
                            <div className="font-mono text-[11px] text-[var(--text-muted)] break-words">
                              {plan.suggestedRewrite}
                            </div>
                          </div>
                        ) : null}

                        {/* Upstream Sarvam model recommendation + Internal Model RFC */}
                        <div className="rounded-xl border border-[#6750B9]/35 bg-[#6750B9]/10 px-3.5 py-3 text-xs space-y-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-[#593DB8] dark:text-[#C4B5FD]">
                              Internal Model-Level RFC Suggestion
                            </span>
                            {plan.internalModelRfc?.rfcId ? (
                              <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded-full border border-[#6750B9]/40 bg-[var(--surface)] text-[#593DB8] dark:text-[#C4B5FD]">
                                {plan.internalModelRfc.rfcId}
                              </span>
                            ) : null}
                          </div>
                          <p className="text-[var(--text)] leading-relaxed">
                            {plan.upstreamModelRecommendation}
                          </p>
                          {plan.internalModelRfc?.targetComponent ? (
                            <div className="text-[11px] text-[var(--text-muted)]">
                              <strong className="text-[var(--text)]">Target component: </strong>
                              <span className="font-mono">{plan.internalModelRfc.targetComponent}</span>
                            </div>
                          ) : null}
                          {plan.internalModelRfc?.architecturalProposal &&
                          plan.internalModelRfc.architecturalProposal.length > 0 ? (
                            <ul className="space-y-1 text-[11px] text-[var(--text)] list-disc pl-4">
                              {plan.internalModelRfc.architecturalProposal.map((line, i) => (
                                <li key={i} className="leading-snug">
                                  {line}
                                </li>
                              ))}
                            </ul>
                          ) : null}
                          {plan.internalModelRfc?.relatedRfcs &&
                          plan.internalModelRfc.relatedRfcs.length > 0 ? (
                            <div className="text-[11px] text-[var(--text)] pt-1 border-t border-[#6750B9]/20 space-y-1">
                              <strong className="text-[#593DB8] dark:text-[#C4B5FD]">
                                Co-occurring RFCs:
                              </strong>
                              {plan.internalModelRfc.relatedRfcs.map((rel) => (
                                <div key={rel.rfcId} className="leading-snug">
                                  <span className="font-mono text-[10px] font-bold px-1.5 py-0.5 mr-1.5 rounded border border-[#6750B9]/40 bg-[var(--surface)] text-[#593DB8] dark:text-[#C4B5FD]">
                                    {rel.rfcId}
                                  </span>
                                  <span className="text-[var(--text-muted)]">{rel.summary}</span>
                                </div>
                              ))}
                            </div>
                          ) : null}
                          {plan.internalModelRfc?.researchCitations &&
                          plan.internalModelRfc.researchCitations.length > 0 ? (
                            <div className="text-[10px] text-[var(--text-muted)] pt-1 border-t border-[#6750B9]/20">
                              <strong className="text-[var(--text)]">Research basis: </strong>
                              {plan.internalModelRfc.researchCitations.join(" | ")}
                            </div>
                          ) : null}
                        </div>

                        {/* Primary Playbook (.md) Actions */}
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={handleDownloadPlaybook}
                              className="inline-flex items-center gap-1.5 rounded-full border border-[#6750B9]/60 bg-[#6750B9] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 transition-opacity cursor-pointer"
                            >
                              Download .md Playbook
                            </button>
                            <button
                              type="button"
                              onClick={handleCopyPlaybook}
                              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent)]/45 bg-[var(--accent-soft)] px-4 py-1.5 text-xs font-semibold text-[#593DB8] dark:text-[#C4B5FD] hover:opacity-90 transition-opacity cursor-pointer"
                            >
                              {copyStatus === "copied_md"
                                ? "Copied .md Playbook"
                                : copyStatus === "error"
                                  ? "Copy Failed"
                                  : "Copy .md Playbook"}
                            </button>
                          </div>
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              aria-expanded={showPlaybookMd}
                              onClick={() => setShowPlaybookMd((prev) => !prev)}
                              className="inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text)] transition-colors cursor-pointer"
                            >
                              {showPlaybookMd ? "Hide Playbook" : "View Playbook"}
                            </button>
                            <button
                              type="button"
                              aria-expanded={showPolicyJson}
                              onClick={() => setShowPolicyJson((prev) => !prev)}
                              className="inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text)] transition-colors cursor-pointer"
                            >
                              {showPolicyJson ? "Hide JSON" : "JSON"}
                            </button>
                          </div>
                        </div>

                        {showPlaybookMd && plan.implementationMarkdown ? (
                          <pre className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-[11px] font-mono text-[var(--text)] leading-relaxed overflow-x-auto max-h-96 whitespace-pre-wrap break-words">
                            {plan.implementationMarkdown}
                          </pre>
                        ) : null}

                        {showPolicyJson ? (
                          <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-[11px] font-semibold text-[var(--text-muted)]">
                                Secondary Policy Export (JSON)
                              </span>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={handleCopyPolicy}
                                  className="rounded-full border border-[var(--border-strong)] px-3 py-1 text-[11px] font-medium text-[var(--text)] hover:border-[#6750B9]/60 cursor-pointer"
                                >
                                  {copyStatus === "copied_json" ? "Copied JSON" : "Copy JSON"}
                                </button>
                                <button
                                  type="button"
                                  onClick={handleDownloadPolicy}
                                  className="rounded-full border border-[var(--border-strong)] px-3 py-1 text-[11px] font-medium text-[var(--text)] hover:border-[#6750B9]/60 cursor-pointer"
                                >
                                  Download JSON
                                </button>
                              </div>
                            </div>
                            <pre className="text-[11px] font-mono text-[var(--text-muted)] overflow-x-auto max-h-64">
                              {JSON.stringify(plan.policyExport, null, 2)}
                            </pre>
                          </div>
                        ) : null}
                      </>
                    );
                  })()}
                </motion.div>
              ) : null}
            </AnimatePresence>
          </div>
        </>
      ) : null}
    </motion.div>
  );
}
