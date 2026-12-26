"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { RunForm } from "@/components/RunForm";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill, runStatusLabel } from "@/components/StatusPill";
import { StorySection } from "@/components/StorySection";
import { createRun, listRuns } from "@/lib/api";
import type { BenchmarkRun, CreateRunPayload } from "@/lib/types";

export default function RunsPage() {
  const { viewState, setViewState } = useUiState();
  const [runs, setRuns] = useState<BenchmarkRun[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    listRuns(true).then((res) => {
      if (!active) return;
      setRuns(res.data);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const handleCreateRun = async (payload: CreateRunPayload) => {
    const res = await createRun(payload, true);
    setRuns((prev) => [res.data, ...prev]);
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
  const visibleRuns = effectiveState === "partial" ? runs.slice(0, 1) : runs;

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
          {runs.some((r) => r.status === "running") && effectiveState === "ready" ? (
            <button
              type="button"
              onClick={advanceRunningSample}
              className="px-3.5 py-1.5 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] hover:border-[var(--text)] transition-colors duration-150"
            >
              Simulate case completion
            </button>
          ) : null}
        </div>

        <RunForm onSubmit={handleCreateRun} disabled={effectiveState === "loading"} />

        <StatePanel
          state={effectiveState}
          loadingText="Loading benchmark runs..."
          emptyTitle="No benchmark runs yet"
          emptyDetail="Use the form above to start your first Hindi or Marathi voice suite."
          errorText="Failed to fetch runs from the backend. Check that FastAPI is running on port 8000."
          partialBannerText="Showing completed fixture runs only. Live Sarvam runs and Supabase persistence start in Step 3."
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
    </div>
  );
}
