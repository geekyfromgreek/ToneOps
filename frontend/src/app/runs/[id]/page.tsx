"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { BeforeAfterPlayer } from "@/components/BeforeAfterPlayer";
import { Prama5LCard } from "@/components/Prama5LCard";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill, evalStatusLabel, humanLabelText } from "@/components/StatusPill";
import { WaveformInspector } from "@/components/WaveformInspector";
import { WordDiffAligner } from "@/components/WordDiffAligner";
import { getRun, submitHumanReview, triggerFixRetest } from "@/lib/api";
import { getCaseDisplayName } from "@/lib/caseLabels";
import type { BenchmarkRun, CaseEvaluation, HumanLabel } from "@/lib/types";

export default function InspectorPage() {
  const params = useParams<{ id: string }>();
  const runId = params?.id ?? "run-sample-001";
  const { viewState, setViewState } = useUiState();

  const [run, setRun] = useState<BenchmarkRun | null>(null);
  const [isSampleData, setIsSampleData] = useState(true);
  const [loading, setLoading] = useState(true);
  const [filterMode, setFilterMode] = useState<"all" | "flagged">("all");
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [activeTrack, setActiveTrack] = useState<"before" | "after">("before");
  const [seekRequest, setSeekRequest] = useState<{ sec: number; seq: number } | null>(null);
  const [playToggleSeq, setPlayToggleSeq] = useState(0);
  const [currentSec, setCurrentSec] = useState(0);
  const [retestingId, setRetestingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [exported, setExported] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const useSampleOnly = runId.startsWith("run-sample-");
    getRun(runId, useSampleOnly).then((res) => {
      if (!active) return;
      setRun(res.data);
      setIsSampleData(res.isSampleData);
      const firstFlagged =
        res.data?.items.find((item) => item.status !== "pass") ?? res.data?.items[0];
      if (firstFlagged) {
        setSelectedCaseId(firstFlagged.id);
        setSelectedFieldId(firstFlagged.failedFields[0]?.id ?? null);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [runId]);

  const allItems = useMemo(() => run?.items ?? [], [run]);
  const counts = useMemo(() => {
    const fail = allItems.filter((i) => i.status === "fail").length;
    const review = allItems.filter((i) => i.status === "review").length;
    const pass = allItems.filter((i) => i.status === "pass").length;
    return { fail, review, pass, total: allItems.length };
  }, [allItems]);

  const items: CaseEvaluation[] = useMemo(() => {
    if (!run) return [];
    const base = viewState === "partial" ? run.items.slice(0, 2) : run.items;
    if (filterMode === "flagged") {
      return base.filter((item) => item.status !== "pass");
    }
    return base;
  }, [run, filterMode, viewState]);

  const selectedItem = useMemo(
    () => items.find((item) => item.id === selectedCaseId) ?? items[0] ?? null,
    [items, selectedCaseId],
  );

  const selectCase = useCallback((item: CaseEvaluation) => {
    setSelectedCaseId(item.id);
    setSelectedFieldId(item.failedFields[0]?.id ?? null);
    setActiveTrack("before");
    setCurrentSec(0);
    setSeekRequest(null);
    setActionError(null);
  }, []);

  const flaggedItems = useMemo(
    () => items.filter((item) => item.status !== "pass"),
    [items],
  );

  const moveFailure = useCallback(
    (direction: 1 | -1) => {
      if (flaggedItems.length === 0) return;
      const idx = flaggedItems.findIndex((item) => item.id === selectedItem?.id);
      const nextIdx =
        idx === -1 ? 0 : (idx + direction + flaggedItems.length) % flaggedItems.length;
      selectCase(flaggedItems[nextIdx]);
    },
    [flaggedItems, selectedItem, selectCase],
  );

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const tag = (event.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (event.code === "Space") {
        event.preventDefault();
        setPlayToggleSeq((n) => n + 1);
      } else if (event.key === "j" || event.key === "J") {
        event.preventDefault();
        moveFailure(1);
      } else if (event.key === "k" || event.key === "K") {
        event.preventDefault();
        moveFailure(-1);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [moveFailure]);

  const handleLabelChange = async (evalId: string, label: HumanLabel) => {
    setActionError(null);
    try {
      await submitHumanReview(evalId, label, isSampleData, run?.id);
      setRun((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          items: prev.items.map((item) =>
            item.id === evalId ? { ...item, humanLabel: label } : item,
          ),
        };
      });
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not save human verdict. Please retry.",
      );
    }
  };

  const handleRetest = async (evalId: string) => {
    setActionError(null);
    setRetestingId(evalId);
    try {
      const targetItem = run?.items.find((i) => i.id === evalId);
      const res = await triggerFixRetest(evalId, isSampleData, run?.id, targetItem);
      if (res.data) {
        setRun((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            items: prev.items.map((item) =>
              item.id === evalId ? { ...item, fixAttempt: res.data } : item,
            ),
          };
        });
        setActiveTrack("after");
      }
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Retest with fix failed. Please check the backend.",
      );
    } finally {
      setRetestingId(null);
    }
  };

  const handleExportReport = () => {
    if (!run) return;
    const lines = [
      `# ToneOps Diagnostics Report: ${run.title}`,
      `- Run ID: ${run.id}`,
      `- Status: ${run.status}`,
      `- Breakdown: ${counts.fail} fail, ${counts.review} review, ${counts.pass} pass`,
      "",
      "## Cases",
      ...run.items.map(
        (i) =>
          `- **${i.caseId}** (${i.language}, ${i.model}) | status: ${i.status} | human: ${i.humanLabel} | WER: ${i.wer.toFixed(2)}`,
      ),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${run.id}-diagnostics-report.md`;
    a.click();
    URL.revokeObjectURL(url);
    setExported(true);
    window.setTimeout(() => setExported(false), 2000);
  };

  const effectiveState = loading ? "loading" : viewState;
  const activeAudioUrl =
    activeTrack === "after" && selectedItem?.fixAttempt?.afterAudioUrl
      ? selectedItem.fixAttempt.afterAudioUrl
      : (selectedItem?.audioUrl ?? "");
  const activeAlignedWords =
    activeTrack === "after" && selectedItem?.fixAttempt?.afterAlignedWords
      ? selectedItem.fixAttempt.afterAlignedWords
      : (selectedItem?.alignedWords ?? []);

  const failPct = counts.total > 0 ? (counts.fail / counts.total) * 100 : 0;
  const revPct = counts.total > 0 ? (counts.review / counts.total) * 100 : 0;
  const passPct = counts.total > 0 ? (counts.pass / counts.total) * 100 : 0;

  return (
    <div className="space-y-6 pt-2">
      {/* Studio Command Header */}
      <div
        className="rounded-[28px] sm:rounded-[34px] text-white px-5 sm:px-8 py-6 space-y-5 relative overflow-hidden"
        style={{ background: "linear-gradient(225deg, #1b1a21 58%, #4d3e9b 100%)" }}
      >
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4">
          <div className="space-y-1.5">
            <div className="text-xs font-medium text-white/70 flex flex-wrap items-center gap-1.5">
              <Link href="/#run-launcher" className="hover:text-white transition-colors">
                ← Back to Runs
              </Link>
              <span>/</span>
              <span>{run?.title ?? runId}</span>
            </div>
            <h1 className="font-display text-3xl sm:text-4xl font-semibold tracking-tight">
              Audio diagnostics
            </h1>
            <p className="text-xs sm:text-sm text-white/70">
              Audit waveforms, align word-level diffs, confirm real bugs, and verify one-retry fixes.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => moveFailure(-1)}
              disabled={flaggedItems.length === 0}
              className="px-3.5 py-1.5 text-xs font-medium rounded-full border border-white/20 bg-white/[0.06] text-white hover:bg-white/15 disabled:opacity-40 transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              Prev (K)
            </button>
            <button
              type="button"
              onClick={() => moveFailure(1)}
              disabled={flaggedItems.length === 0}
              className="px-3.5 py-1.5 text-xs font-medium rounded-full border border-white/20 bg-white/[0.06] text-white hover:bg-white/15 disabled:opacity-40 transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              Next (J)
            </button>
            <button
              type="button"
              onClick={handleExportReport}
              disabled={!run}
              className="px-4 py-1.5 text-xs font-semibold rounded-full bg-white text-[#1b1a21] hover:bg-white/90 disabled:opacity-50 transition-colors cursor-pointer"
            >
              {exported ? "Report saved" : "Export report"}
            </button>
          </div>
        </div>

        {/* Suite health progress bar */}
        <div className="space-y-1.5">
          <div className="h-2 w-full rounded-full bg-white/10 overflow-hidden flex">
            <div style={{ width: `${failPct}%` }} className="bg-[#FF6B63] transition-all duration-300" />
            <div style={{ width: `${revPct}%` }} className="bg-[#FBBF24] transition-all duration-300" />
            <div style={{ width: `${passPct}%` }} className="bg-[#34D399] transition-all duration-300" />
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs text-white/75 tabular-nums">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#FF6B63]" />
              {counts.fail} fail
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#FBBF24]" />
              {counts.review} review
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#34D399]" />
              {counts.pass} pass
            </span>
            <span className="ml-auto hidden sm:inline text-white/55">
              Space: Play / Pause · J / K: Next / Prev failure
            </span>
          </div>
        </div>
      </div>

      <StatePanel
        state={effectiveState}
        loadingText="Loading audio waveform and transcript alignments..."
        emptyTitle="No clips in this run yet"
        emptyDetail="Run a test suite or clear the filter to inspect synthesized clips."
        errorText="Failed to load clip evaluation details from the backend."
        partialBannerText="Some clips are missing word-level timestamps or pending retest."
        onRetry={() => setViewState("ready")}
      >
        {allItems.length > 0 ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Queue Rail */}
            <aside className="lg:col-span-3 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:flex lg:flex-col rounded-[26px] border border-[var(--border)] bg-[var(--surface)] overflow-hidden shadow-sm">
              <div className="shrink-0 px-4 py-3 border-b border-[var(--border)] space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[var(--text)]">Case queue</span>
                  <span className="text-xs text-[var(--text-muted)] tabular-nums">
                    {items.length} / {counts.total}
                  </span>
                </div>
                <div
                  role="tablist"
                  aria-label="Filter case queue"
                  className="grid grid-cols-2 rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5 text-[11px]"
                >
                  <button
                    id="queue-tab-all"
                    type="button"
                    role="tab"
                    aria-selected={filterMode === "all"}
                    aria-controls="case-queue-list"
                    onClick={() => setFilterMode("all")}
                    className={`relative px-2.5 py-1 font-medium rounded-full transition-colors cursor-pointer ${
                      filterMode === "all"
                        ? "text-white"
                        : "text-[var(--text-muted)] hover:text-[var(--text)]"
                    }`}
                  >
                    {filterMode === "all" ? (
                      <motion.span
                        layoutId="diag-filter-pill"
                        transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                        className="absolute inset-0 rounded-full bg-[var(--accent)]"
                      />
                    ) : null}
                    <span className="relative z-10">All ({counts.total})</span>
                  </button>
                  <button
                    id="queue-tab-flagged"
                    type="button"
                    role="tab"
                    aria-selected={filterMode === "flagged"}
                    aria-controls="case-queue-list"
                    onClick={() => setFilterMode("flagged")}
                    className={`relative px-2.5 py-1 font-medium rounded-full transition-colors cursor-pointer ${
                      filterMode === "flagged"
                        ? "text-white"
                        : "text-[var(--text-muted)] hover:text-[var(--text)]"
                    }`}
                  >
                    {filterMode === "flagged" ? (
                      <motion.span
                        layoutId="diag-filter-pill"
                        transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                        className="absolute inset-0 rounded-full bg-[var(--accent)]"
                      />
                    ) : null}
                    <span className="relative z-10">Flagged ({counts.fail + counts.review})</span>
                  </button>
                </div>
              </div>
              <div
                id="case-queue-list"
                role="tabpanel"
                aria-labelledby={`queue-tab-${filterMode}`}
                className="divide-y divide-[var(--border)] lg:overflow-y-auto flex-1"
              >
                {items.length === 0 ? (
                  <div className="px-4 py-6 text-xs text-[var(--text-muted)] text-center space-y-2">
                    <p>No flagged clips in this run.</p>
                    <button
                      type="button"
                      onClick={() => setFilterMode("all")}
                      className="text-[#593DB8] dark:text-[#C4B5FD] font-semibold hover:underline cursor-pointer"
                    >
                      Show all clips
                    </button>
                  </div>
                ) : (
                  items.map((item) => {
                  const statusMeta = evalStatusLabel(item.status);
                  const active = item.id === selectedItem?.id;
                  const werPct = Math.min(100, Math.round(item.wer * 100));
                  return (
                    <button
                      key={item.id}
                      type="button"
                      aria-current={active ? "true" : undefined}
                      onClick={() => selectCase(item)}
                      className={`w-full text-left px-4 py-3.5 transition-colors duration-150 space-y-2 cursor-pointer ${
                        active
                          ? "bg-[var(--accent-soft)] border-l-[3px] border-l-[var(--accent)]"
                          : "hover:bg-[var(--bg)]/60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[var(--text)] truncate">
                          {getCaseDisplayName(item.caseId, item.pack, item.language)}
                        </span>
                        <StatusPill kind={statusMeta.kind} label={statusMeta.text} />
                      </div>
                      <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                        <span>
                          {item.caseId} · {item.language}
                        </span>
                        <span className="tabular-nums font-medium">WER {item.wer.toFixed(2)}</span>
                      </div>
                      <div className="h-1 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                        <div
                          style={{ width: `${Math.max(6, werPct)}%` }}
                          className={`h-full rounded-full ${
                            item.status === "fail"
                              ? "bg-[var(--fail)]"
                              : item.status === "review"
                                ? "bg-[var(--review)]"
                                : "bg-[var(--pass)]"
                          }`}
                        />
                      </div>
                    </button>
                  );
                  })
                )}
              </div>
            </aside>

            {/* Main Diagnostic Canvas */}
            <section className="lg:col-span-9 space-y-4 min-w-0">
              {selectedItem ? (
              <>
              {/* Case Telemetry Strip */}
              <div className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-display text-2xl font-semibold text-[var(--text)]">
                      {getCaseDisplayName(selectedItem.caseId, selectedItem.pack, selectedItem.language)}
                    </span>
                    <span className="text-xs font-mono-tech text-[var(--text-muted)]">
                      {selectedItem.caseId}
                    </span>
                    <StatusPill
                      kind={evalStatusLabel(selectedItem.status).kind}
                      label={evalStatusLabel(selectedItem.status).text}
                    />
                    <StatusPill
                      kind="neutral"
                      label={`Human: ${humanLabelText(selectedItem.humanLabel)}`}
                    />
                  </div>
                  <div className="text-xs text-[var(--text-muted)]">
                    {selectedItem.pack} · {selectedItem.language} · {selectedItem.model} ·{" "}
                    {selectedItem.speaker}
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 sm:gap-4 text-xs tabular-nums">
                  <div className="rounded-xl bg-[var(--bg)] px-3 py-2 text-center">
                    <div className="text-[var(--text-muted)]">WER</div>
                    <div className="text-sm font-bold text-[var(--text)] mt-0.5">
                      {selectedItem.wer.toFixed(2)}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg)] px-3 py-2 text-center">
                    <div className="text-[var(--text-muted)]">Entity F1</div>
                    <div className="text-sm font-bold text-[var(--text)] mt-0.5">
                      {selectedItem.entityF1.toFixed(2)}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg)] px-3 py-2 text-center">
                    <div className="text-[var(--text-muted)]">TTFA</div>
                    <div className="text-sm font-bold text-[var(--text)] mt-0.5">
                      {selectedItem.ttfaMs}ms
                    </div>
                  </div>
                  <div className="rounded-xl bg-[var(--bg)] px-3 py-2 text-center">
                    <div className="text-[var(--text-muted)]">Cost</div>
                    <div className="text-sm font-bold text-[var(--text)] mt-0.5">
                      {selectedItem.costCredits.toFixed(1)}cr
                    </div>
                  </div>
                </div>
              </div>

              {/* 1. Progressive 5-Step Safety Check first */}
              <Prama5LCard item={selectedItem} />

              {/* 2. Waveform Stage */}
              <div className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] overflow-hidden shadow-sm">
                <WaveformInspector
                  audioUrl={activeAudioUrl}
                  label={
                    activeTrack === "after" && selectedItem.fixAttempt
                      ? `${selectedItem.caseId} (after fix)`
                      : `${selectedItem.caseId} (original)`
                  }
                  hasRealTimestamps={selectedItem.hasRealTimestamps}
                  wordTimestamps={selectedItem.wordTimestamps}
                  alignedWords={activeAlignedWords}
                  activeFieldId={selectedFieldId}
                  seekRequest={seekRequest}
                  playToggleSeq={playToggleSeq}
                  onTimeChange={setCurrentSec}
                />
              </div>

              {/* Word Diff Alignment */}
              <div className="rounded-[26px] overflow-hidden shadow-sm">
                <WordDiffAligner
                  alignedWords={activeAlignedWords}
                  failedFields={selectedItem.failedFields}
                  selectedFieldId={selectedFieldId}
                  onSelectField={(fieldId, seekSec) => {
                    setSelectedFieldId(fieldId);
                    if (seekSec != null) {
                      setSeekRequest((prev) => ({ sec: seekSec, seq: (prev?.seq ?? 0) + 1 }));
                    }
                  }}
                  hasRealTimestamps={selectedItem.hasRealTimestamps}
                  currentSec={currentSec}
                  verbatimTranscript={
                    activeTrack === "after" && selectedItem.fixAttempt
                      ? selectedItem.fixAttempt.afterHeardTranscript
                      : selectedItem.verbatimTranscript
                  }
                  codemixTranscript={
                    activeTrack === "after" && selectedItem.fixAttempt
                      ? selectedItem.fixAttempt.afterCodemixTranscript
                      : selectedItem.codemixTranscript
                  }
                  isAfterFix={activeTrack === "after"}
                />
              </div>

              {/* Before / After Repair Comparison */}
              {selectedItem.fixAttempt ? (
                <div className="rounded-[26px] overflow-hidden shadow-sm">
                  <BeforeAfterPlayer
                    fixAttempt={selectedItem.fixAttempt}
                    beforeWer={selectedItem.wer}
                    activeTrack={activeTrack}
                    onSelectTrack={setActiveTrack}
                  />
                </div>
              ) : null}

              {/* Human Verdict & Repair Action Dock */}
              <div className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-medium text-[var(--text-muted)] mr-1 w-full sm:w-auto">
                      Human verdict:
                    </span>
                    <button
                      type="button"
                      aria-pressed={selectedItem.humanLabel === "confirmed_bug"}
                      onClick={() => handleLabelChange(selectedItem.id, "confirmed_bug")}
                      className={`px-3.5 py-1.5 text-xs sm:text-sm font-medium rounded-full border transition-colors cursor-pointer ${
                        selectedItem.humanLabel === "confirmed_bug"
                          ? "border-[var(--fail)] bg-[var(--fail-bg)] text-[var(--fail)]"
                          : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                      }`}
                    >
                      Mark as bug
                    </button>
                    <button
                      type="button"
                      aria-pressed={selectedItem.humanLabel === "stt_error"}
                      onClick={() => handleLabelChange(selectedItem.id, "stt_error")}
                      className={`px-3.5 py-1.5 text-xs sm:text-sm font-medium rounded-full border transition-colors cursor-pointer ${
                        selectedItem.humanLabel === "stt_error"
                          ? "border-[var(--review)] bg-[var(--review-bg)] text-[var(--review)]"
                          : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                      }`}
                    >
                      STT misheard
                    </button>
                    <button
                      type="button"
                      aria-pressed={selectedItem.humanLabel === "valid_variant"}
                      onClick={() => handleLabelChange(selectedItem.id, "valid_variant")}
                      className={`px-3.5 py-1.5 text-xs sm:text-sm font-medium rounded-full border transition-colors cursor-pointer ${
                        selectedItem.humanLabel === "valid_variant"
                          ? "border-[var(--pass)] bg-[var(--pass-bg)] text-[var(--pass)]"
                          : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                      }`}
                    >
                      Valid spoken form
                    </button>
                  </div>

                  <div className="pt-3 border-t border-[var(--border)] sm:pt-0 sm:border-t-0 shrink-0">
                    <button
                      type="button"
                      onClick={() => handleRetest(selectedItem.id)}
                      disabled={retestingId === selectedItem.id}
                      className="pixgro-cta w-full sm:w-auto px-5 py-2 text-xs sm:text-sm font-semibold rounded-full text-white disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
                    >
                      {retestingId === selectedItem.id ? "Retesting..." : "Retest with fix"}
                    </button>
                  </div>
                </div>
                {actionError ? (
                  <div
                    role="alert"
                    className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3.5 py-2 text-xs text-[var(--fail)]"
                  >
                    {actionError}
                  </div>
                ) : null}
              </div>
              </>
              ) : (
                <div className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center space-y-3">
                  <h2 className="font-display text-xl font-semibold text-[var(--text)]">
                    All clips passed
                  </h2>
                  <p className="text-sm text-[var(--text-muted)]">
                    There are no fail or review clips matching the Flagged filter.
                  </p>
                  <button
                    type="button"
                    onClick={() => setFilterMode("all")}
                    className="pixgro-cta px-5 py-2 text-xs font-semibold rounded-full text-white cursor-pointer"
                  >
                    Show all clips ({counts.total})
                  </button>
                </div>
              )}
            </section>
          </div>
        ) : null}
      </StatePanel>
    </div>
  );
}
