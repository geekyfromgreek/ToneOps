"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { EcosystemHub } from "@/components/EcosystemHub";
import { RunForm } from "@/components/RunForm";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill, runStatusLabel } from "@/components/StatusPill";
import { StorySection } from "@/components/StorySection";
import { StudioWorkflows } from "@/components/StudioWorkflows";
import {
  type BackendHealth,
  checkBackendHealth,
  createRun,
  executeRun,
  listRuns,
} from "@/lib/api";
import type { BenchmarkRun, CreateRunPayload } from "@/lib/types";

export default function RunsPage() {
  const { viewState, setViewState } = useUiState();
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [samplePreviewRuns, setSamplePreviewRuns] = useState<BenchmarkRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [dataMode, setDataMode] = useState<"live" | "sample">("sample");
  const [runActionNote, setRunActionNote] = useState<string | null>(null);
  const [runActionError, setRunActionError] = useState<string | null>(null);
  const [lastCompletedRunId, setLastCompletedRunId] = useState<string | null>(null);
  const [showSampleFallback, setShowSampleFallback] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([checkBackendHealth(), listRuns(true)]).then(async ([healthRes, sampleRes]) => {
      if (!active) return;
      setHealth(healthRes);
      setSamplePreviewRuns(sampleRes.data);
      const liveReady = Boolean(healthRes?.status === "ok" && healthRes.sarvamKeyConfigured);
      if (liveReady) {
        const liveRes = await listRuns(false);
        if (!active) return;
        setDataMode("live");
        setRuns(liveRes.isSampleData ? [] : liveRes.data);
      } else {
        setDataMode("sample");
        setRuns(sampleRes.data);
      }
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const switchMode = async (nextMode: "live" | "sample") => {
    setRunActionError(null);
    setRunActionNote(null);
    setDataMode(nextMode);
    if (nextMode === "sample") {
      setRuns(samplePreviewRuns);
      return;
    }
    setLoading(true);
    const [healthRes, liveRes] = await Promise.all([checkBackendHealth(), listRuns(false)]);
    setHealth(healthRes);
    setRuns(liveRes.isSampleData ? [] : liveRes.data);
    setLoading(false);
  };

  const handleCreateRun = async (payload: CreateRunPayload) => {
    setRunActionError(null);
    if (dataMode === "sample") {
      const res = await createRun(payload, true);
      setRuns((prev) => [res.data, ...prev]);
      return;
    }
    setRunActionNote("Creating run on live backend...");
    try {
      const created = await createRun(payload, false);
      setRuns((prev) => [created.data, ...prev]);
      setRunActionNote(
        `Executing ${created.data.title} via live Sarvam TTS and STT pipeline...`,
      );
      const executed = await executeRun(created.data.id);
      setRuns((prev) => prev.map((r) => (r.id === executed.data.id ? executed.data : r)));
      setLastCompletedRunId(executed.data.id);
      const updatedHealth = await checkBackendHealth();
      if (updatedHealth) setHealth(updatedHealth);
      setRunActionNote(
        `Completed live run ${executed.data.id}. Credits used: ${executed.data.creditsUsed.toFixed(2)}.`,
      );
    } catch (err) {
      setRunActionNote(null);
      setRunActionError(
        err instanceof Error ? err.message : "Live run execution failed. Check backend logs.",
      );
    }
  };

  const advanceRunningSample = () => {
    setRuns((prev) =>
      prev.map((run) => {
        if (run.status !== "running") return run;
        const nextCompleted = Math.min(run.totalCases, run.completedCases + 1);
        const done = nextCompleted >= run.totalCases;
        return {
          ...run,
          completedCases: nextCompleted,
          creditsUsed: Number((run.creditsUsed + 2.3).toFixed(1)),
          passCount: run.passCount + 1,
          status: done ? "completed" : "running",
        };
      }),
    );
  };

  const effectiveState = loading ? "loading" : viewState;
  const liveHasZeroRuns = dataMode === "live" && runs.length === 0;
  const displaySource =
    liveHasZeroRuns && showSampleFallback ? samplePreviewRuns : runs;
  const visibleRuns = effectiveState === "partial" ? displaySource.slice(0, 1) : displaySource;

  return (
    <div className="space-y-12">
      <StorySection />

      <section id="run-launcher" className="pt-8 border-t border-[var(--border)] space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <div className="text-xs font-medium text-[var(--accent)]">
              Test your agent
            </div>
            <h2 className="font-display text-2xl md:text-3xl font-semibold text-[var(--text)]">
              Is your voice agent India-ready?
            </h2>
            <p className="text-sm text-[var(--text-muted)]">
              Run multilingual speech suites across Indian locales, inspect word-level failures, and verify each pronunciation fix before shipping.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-0.5 text-xs">
              <button
                type="button"
                onClick={() => switchMode("live")}
                className={`px-3 py-1 rounded-full font-medium transition-colors duration-150 ${
                  dataMode === "live"
                    ? "bg-[var(--accent)] text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                Live Suite
              </button>
              <button
                type="button"
                onClick={() => switchMode("sample")}
                className={`px-3 py-1 rounded-full font-medium transition-colors duration-150 ${
                  dataMode === "sample"
                    ? "bg-[var(--text)] text-[var(--bg)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                Showcase
              </button>
            </div>
            {health ? (
              <span className="px-3 py-1 text-xs font-mono-tech tabular-nums rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)]">
                Day {health.hackathonDay ?? 1} · {health.sessionCreditsUsed.toFixed(1)} / {health.sessionCreditCap} cr
              </span>
            ) : null}
            {dataMode === "sample" &&
            runs.some((r) => r.status === "running") &&
            effectiveState === "ready" ? (
              <button
                type="button"
                onClick={advanceRunningSample}
                className="px-3.5 py-1.5 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
              >
                Simulate case completion
              </button>
            ) : null}
          </div>
        </div>

        <RunForm
          onSubmit={handleCreateRun}
          disabled={effectiveState === "loading"}
          dataMode={dataMode}
          hackathonDay={health?.hackathonDay ?? 2}
          maxCreditCap={health?.sessionCreditCap ?? 160}
          betaVoiceConfigured={Boolean(health?.betaVoiceConfigured)}
        />

        {runActionNote ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent)]/30 bg-[var(--accent)]/5 px-4 py-2.5 text-xs text-[var(--text)]">
            <span>{runActionNote}</span>
            {lastCompletedRunId ? (
              <Link
                href={`/runs/${lastCompletedRunId}`}
                className="px-3.5 py-1.5 rounded-full bg-[var(--accent)] text-white font-medium hover:opacity-90"
              >
                Listen & inspect
              </Link>
            ) : null}
          </div>
        ) : null}
        {runActionError ? (
          <div className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-4 py-2.5 text-xs text-[var(--fail)]">
            {runActionError}
          </div>
        ) : null}

        {/* PRAMA-5L original research protocol callout */}
        <div className="rounded-[24px] border border-[#6750B9]/35 bg-[#6750B9]/10 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#6750B9] text-white">
                NEW · INVENTED IN TONEOPS
              </span>
              <span className="text-xs font-medium text-[#B9A8FF]">
                31-paper speech evaluation synthesis
              </span>
            </div>
            <h3 className="font-display text-lg font-semibold text-[var(--text)]">
              PRAMA-5L: Five-Layer Voice Verification Protocol
            </h3>
            <p className="text-xs sm:text-sm text-[var(--text-muted)] max-w-3xl leading-relaxed">
              Standard WER and single-ASR checks miss silent entity drops and blame TTS for STT slips.
              Our original 5-layer stack audits markup hygiene, cross-script entities (9 Indic scripts),
              dual-STT attribution, acoustic speaking-rate anomalies, and metamorphic invariants before shipping.
            </p>
          </div>
          <Link
            href="/runs/run-sample-001"
            className="shrink-0 inline-flex items-center justify-center px-5 py-2.5 rounded-full bg-[#6750B9] hover:bg-[#7761c9] text-white text-xs sm:text-sm font-semibold transition-colors whitespace-nowrap"
          >
            Inspect 5-Layer Audit
          </Link>
        </div>
        {liveHasZeroRuns && !loading ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-xs text-[var(--text-muted)]">
            <span>
              Ready to audit. Enter any sentence above to synthesize real speech and inspect results.
            </span>
            <button
              type="button"
              onClick={() => setShowSampleFallback((v) => !v)}
              className="text-[var(--accent)] font-medium hover:underline"
            >
              {showSampleFallback ? "Hide sample walkthrough" : "View sample walkthrough"}
            </button>
          </div>
        ) : null}

        <StatePanel
          state={effectiveState}
          loadingText="Loading benchmark runs..."
          emptyTitle="No benchmark runs yet"
          emptyDetail="Use the form above to start your first Hindi or Marathi voice suite."
          errorText="Failed to fetch runs from the backend. Check that the API server is reachable."
          partialBannerText="Showing partial runs preview."
          onRetry={() => setViewState("ready")}
        >
          {/* Mobile card list */}
          <div className="md:hidden space-y-3">
            {visibleRuns.map((run) => {
              const statusMeta = runStatusLabel(run.status);
              const pct =
                run.totalCases > 0
                  ? Math.round((run.completedCases / run.totalCases) * 100)
                  : 0;
              return (
                <div
                  key={`mobile-${run.id}`}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <Link
                        href={`/runs/${run.id}`}
                        className="font-semibold text-sm text-[var(--text)] hover:text-[var(--accent)] leading-snug block"
                      >
                        {run.title}
                      </Link>
                      <div className="mt-0.5 text-xs text-[var(--text-muted)] tabular-nums">
                        {run.id} · {run.createdAt}
                      </div>
                    </div>
                    <StatusPill kind={statusMeta.kind} label={statusMeta.text} />
                  </div>

                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-xs text-[var(--text)] tabular-nums">
                      <span>
                        Progress {run.completedCases}/{run.totalCases}
                      </span>
                      <span className="text-[var(--text-muted)]">{pct}%</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                      <div
                        className="h-full bg-[var(--accent)]"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-[var(--border)]">
                    <div>
                      <span className="text-[var(--text-muted)] block">Packs</span>
                      <span className="text-[var(--text)] font-medium">{run.packs.join(", ")}</span>
                    </div>
                    <div>
                      <span className="text-[var(--text-muted)] block">Models</span>
                      <span className="text-[var(--text)] font-medium">{run.models.join(", ")}</span>
                    </div>
                    <div>
                      <span className="text-[var(--text-muted)] block">Flags</span>
                      <span className="tabular-nums">
                        <span className="text-[var(--fail)] font-medium">{run.failedCount} fail</span>
                        <span className="text-[var(--text-muted)]"> · </span>
                        <span className="text-[var(--review)] font-medium">{run.reviewCount} rev</span>
                        <span className="text-[var(--text-muted)]"> · </span>
                        <span className="text-[var(--pass)]">{run.passCount} pass</span>
                      </span>
                    </div>
                    <div>
                      <span className="text-[var(--text-muted)] block">Credits</span>
                      <span className="tabular-nums font-medium text-[var(--text)]">
                        {run.creditsUsed.toFixed(1)}{" "}
                        <span className="text-[var(--text-muted)] font-normal">/ {run.creditCap}</span>
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Desktop table */}
          <div className="hidden md:block border-y border-[var(--border)] bg-[var(--surface)] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-xs font-mono-tech text-[var(--text-muted)]">
                    <th className="py-3 px-3">Run</th>
                    <th className="py-3 px-3">Packs</th>
                    <th className="py-3 px-3">Models</th>
                    <th className="py-3 px-3">Progress</th>
                    <th className="py-3 px-3">Flags</th>
                    <th className="py-3 px-3 text-right">Credits</th>
                    <th className="py-3 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {visibleRuns.map((run) => {
                    const statusMeta = runStatusLabel(run.status);
                    const pct =
                      run.totalCases > 0
                        ? Math.round((run.completedCases / run.totalCases) * 100)
                        : 0;
                    return (
                      <motion.tr
                        key={run.id}
                        layout
                        transition={{ duration: 0.2, ease: "easeOut" }}
                        className="hairline-row"
                      >
                        <td className="py-3 px-3 align-top">
                          <Link
                            href={`/runs/${run.id}`}
                            className="font-medium text-[var(--text)] hover:text-[var(--accent)] transition-colors duration-150"
                          >
                            {run.title}
                          </Link>
                          <div className="text-xs font-mono-tech text-[var(--text-muted)]">
                            {run.id} | {run.createdAt}
                          </div>
                        </td>
                        <td className="py-3 px-3 align-top text-xs text-[var(--text-muted)]">
                          {run.packs.join(", ")}
                        </td>
                        <td className="py-3 px-3 align-top text-xs font-mono-tech text-[var(--text)]">
                          {run.models.join(", ")}
                        </td>
                        <td className="py-3 px-3 align-top min-w-[140px]">
                          <div className="flex items-center justify-between text-xs font-mono-tech text-[var(--text)]">
                            <span>
                              {run.completedCases}/{run.totalCases}
                            </span>
                            <span className="text-[var(--text-muted)]">{pct}%</span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full rounded-full bg-[var(--surface-subtle)] overflow-hidden">
                            <motion.div
                              className="h-full bg-[var(--accent)]"
                              initial={false}
                              animate={{ width: `${pct}%` }}
                              transition={{ duration: 0.22, ease: "easeOut" }}
                            />
                          </div>
                        </td>
                        <td className="py-3 px-3 align-top text-xs font-mono-tech whitespace-nowrap">
                          <span className="text-[var(--fail)] font-medium">
                            {run.failedCount} fail
                          </span>
                          <span className="text-[var(--text-muted)]"> | </span>
                          <span className="text-[var(--review)] font-medium">
                            {run.reviewCount} review
                          </span>
                          <span className="text-[var(--text-muted)]"> | </span>
                          <span className="text-[var(--pass)]">{run.passCount} pass</span>
                        </td>
                        <td className="py-3 px-3 align-top text-right text-xs font-mono-tech whitespace-nowrap">
                          <span className="font-medium text-[var(--text)]">
                            {run.creditsUsed.toFixed(1)}
                          </span>
                          <span className="text-[var(--text-muted)]"> / {run.creditCap}</span>
                        </td>
                        <td className="py-3 px-3 align-top">
                          <StatusPill kind={statusMeta.kind} label={statusMeta.text} />
                        </td>
                      </motion.tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </StatePanel>
      </section>

      <StudioWorkflows
        liveAvailable={dataMode === "live" && Boolean(health?.sarvamKeyConfigured)}
        betaVoiceConfigured={Boolean(health?.betaVoiceConfigured)}
        onRunCreated={() => {
          void listRuns(false).then((res) => {
            if (!res.isSampleData) setRuns(res.data);
          });
        }}
      />

      <EcosystemHub liveAvailable={dataMode === "live" && Boolean(health?.sarvamKeyConfigured)} />
    </div>
  );
}
