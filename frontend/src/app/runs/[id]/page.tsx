"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { BeforeAfterPlayer } from "@/components/BeforeAfterPlayer";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill, evalStatusLabel, humanLabelText } from "@/components/StatusPill";
import { WaveformInspector } from "@/components/WaveformInspector";
import { WordDiffAligner } from "@/components/WordDiffAligner";
import { getRun, submitHumanReview, triggerFixRetest } from "@/lib/api";
import type { BenchmarkRun, CaseEvaluation, HumanLabel } from "@/lib/types";

export default function InspectorPage() {
  const params = useParams<{ id: string }>();
  const runId = params?.id ?? "run-sample-001";
  const { viewState, setViewState } = useUiState();

  const [run, setRun] = useState<BenchmarkRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [filterMode, setFilterMode] = useState<"all" | "flagged">("all");
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [selectedFieldId, setSelectedFieldId] = useState<string | null>(null);
  const [activeTrack, setActiveTrack] = useState<"before" | "after">("before");
  const [seekRequest, setSeekRequest] = useState<{ sec: number; seq: number } | null>(null);
  const [playToggleSeq, setPlayToggleSeq] = useState(0);
  const [currentSec, setCurrentSec] = useState(0);
  const [retestingId, setRetestingId] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getRun(runId, true).then((res) => {
      if (!active) return;
      setRun(res.data);
      const firstFlagged = res.data?.items.find((item) => item.status !== "pass") ?? res.data?.items[0];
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
        idx === -1
          ? 0
          : (idx + direction + flaggedItems.length) % flaggedItems.length;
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
    await submitHumanReview(evalId, label, true);
    setRun((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        items: prev.items.map((item) =>
          item.id === evalId ? { ...item, humanLabel: label } : item,
        ),
      };
    });
  };

  const handleRetest = async (evalId: string) => {
    setRetestingId(evalId);
    try {
      const res = await triggerFixRetest(evalId, true);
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
    } finally {
      setRetestingId(null);
    }
  };

  const effectiveState = loading
    ? "loading"
    : viewState === "ready" && (!run || items.length === 0)
      ? "empty"
      : viewState;

  const activeAudioUrl =
    activeTrack === "after" && selectedItem?.fixAttempt
      ? selectedItem.fixAttempt.afterAudioUrl
      : selectedItem?.audioUrl ?? "";

  const activeAlignedWords =
    activeTrack === "after" && selectedItem?.fixAttempt
      ? selectedItem.fixAttempt.afterAlignedWords
      : selectedItem?.alignedWords ?? [];

  return (
    <div className="space-y-6">
      <div className="pb-4 border-b border-[var(--border)] flex flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
            <Link href="/" className="hover:text-[var(--accent)] transition-colors duration-150">
              Overview
            </Link>
            <span> / {run?.title ?? runId}</span>
          </div>
          <h1 className="font-display text-3xl md:text-4xl font-semibold text-[var(--text)]">
            Failure inspector
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-0.5">
            <button
              type="button"
              onClick={() => setFilterMode("all")}
              className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                filterMode === "all" ? "text-[var(--text)]" : "text-[var(--text-muted)]"
              }`}
            >
              {filterMode === "all" ? (
                <motion.span
                  layoutId="inspector-filter-pill"
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                />
              ) : null}
              <span className="relative z-10">All cases</span>
            </button>
            <button
              type="button"
              onClick={() => setFilterMode("flagged")}
              className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                filterMode === "flagged" ? "text-[var(--text)]" : "text-[var(--text-muted)]"
              }`}
            >
              {filterMode === "flagged" ? (
                <motion.span
                  layoutId="inspector-filter-pill"
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                />
              ) : null}
              <span className="relative z-10">Failures and review</span>
            </button>
          </div>
          <button
            type="button"
            onClick={() => moveFailure(-1)}
            disabled={flaggedItems.length === 0}
            className="px-3 py-1.5 text-xs font-mono-tech rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--border-strong)] disabled:opacity-40 transition-colors duration-150"
          >
            Prev (K)
          </button>
          <button
            type="button"
            onClick={() => moveFailure(1)}
            disabled={flaggedItems.length === 0}
            className="px-3 py-1.5 text-xs font-mono-tech rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--border-strong)] disabled:opacity-40 transition-colors duration-150"
          >
            Next (J)
          </button>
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
        {selectedItem ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <aside className="lg:col-span-3 lg:sticky lg:top-20 border border-[var(--border)] bg-[var(--surface)] rounded-md overflow-hidden">
              <div className="px-3.5 py-2.5 border-b border-[var(--border)] bg-[var(--surface-subtle)] text-xs font-mono-tech text-[var(--text-muted)]">
                Cases ({items.length})
              </div>
              <div className="divide-y divide-[var(--border)]">
                {items.map((item) => {
                  const statusMeta = evalStatusLabel(item.status);
                  const active = item.id === selectedItem.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => selectCase(item)}
                      className={`w-full text-left px-3.5 py-3 transition-colors duration-150 ${
                        active
                          ? "bg-[var(--surface-subtle)] border-l-2 border-l-[var(--accent)]"
                          : "hover:bg-[var(--bg)]/60"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium font-mono-tech text-[var(--text)] truncate">
                          {item.caseId}
                        </span>
                        <StatusPill kind={statusMeta.kind} label={statusMeta.text} />
                      </div>
                      <div className="mt-1 flex items-center justify-between text-xs font-mono-tech text-[var(--text-muted)]">
                        <span>
                          {item.language} | {item.model}
                        </span>
                        <span>WER {item.wer.toFixed(2)}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </aside>

            <section className="lg:col-span-9 space-y-4 min-w-0">
              <div className="border border-[var(--border)] bg-[var(--surface)] rounded-md p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-display text-lg font-semibold text-[var(--text)]">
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
                  <div className="text-xs font-mono-tech text-[var(--text-muted)]">
                    {selectedItem.pack} | {selectedItem.language} | {selectedItem.model} |{" "}
                    {selectedItem.speaker}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-4 text-xs font-mono-tech">
                  <div>
                    <div className="text-[var(--text-muted)]">WER</div>
                    <div className="text-sm font-semibold text-[var(--text)]">
                      {selectedItem.wer.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[var(--text-muted)]">Entity F1</div>
                    <div className="text-sm font-semibold text-[var(--text)]">
                      {selectedItem.entityF1.toFixed(2)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[var(--text-muted)]">TTFA</div>
                    <div className="text-sm font-semibold text-[var(--text)]">
                      {selectedItem.ttfaMs} ms
                    </div>
                  </div>
                  <div>
                    <div className="text-[var(--text-muted)]">Cost</div>
                    <div className="text-sm font-semibold text-[var(--text)]">
                      {selectedItem.costCredits.toFixed(1)} cr
                    </div>
                  </div>
                </div>
              </div>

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

              {selectedItem.fixAttempt ? (
                <BeforeAfterPlayer
                  fixAttempt={selectedItem.fixAttempt}
                  beforeWer={selectedItem.wer}
                  activeTrack={activeTrack}
                  onSelectTrack={setActiveTrack}
                />
              ) : null}

              <div className="border border-[var(--border)] bg-[var(--surface)] rounded-md p-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleLabelChange(selectedItem.id, "confirmed_bug")}
                    className={`px-3.5 py-1.5 text-xs md:text-sm font-medium rounded-full border transition-colors duration-150 ${
                      selectedItem.humanLabel === "confirmed_bug"
                        ? "border-[var(--fail)] bg-[var(--fail-bg)] text-[var(--fail)]"
                        : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    Mark as bug
                  </button>
                  <button
                    type="button"
                    onClick={() => handleLabelChange(selectedItem.id, "stt_error")}
                    className={`px-3.5 py-1.5 text-xs md:text-sm font-medium rounded-full border transition-colors duration-150 ${
                      selectedItem.humanLabel === "stt_error"
                        ? "border-[var(--review)] bg-[var(--review-bg)] text-[var(--review)]"
                        : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    STT misheard
                  </button>
                  <button
                    type="button"
                    onClick={() => handleLabelChange(selectedItem.id, "valid_variant")}
                    className={`px-3.5 py-1.5 text-xs md:text-sm font-medium rounded-full border transition-colors duration-150 ${
                      selectedItem.humanLabel === "valid_variant"
                        ? "border-[var(--pass)] bg-[var(--pass-bg)] text-[var(--pass)]"
                        : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    Valid spoken form
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => handleRetest(selectedItem.id)}
                  disabled={retestingId === selectedItem.id}
                  className="px-4 py-1.5 text-xs md:text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] disabled:opacity-50 transition-colors duration-150"
                >
                  {retestingId === selectedItem.id ? "Retesting..." : "Retest with fix"}
                </button>
              </div>
            </section>
          </div>
        ) : null}
      </StatePanel>
    </div>
  );
}
