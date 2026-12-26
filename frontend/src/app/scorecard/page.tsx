"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { StatePanel } from "@/components/StatePanel";
import { getScorecard } from "@/lib/api";
import type { ScorecardSummary } from "@/lib/types";

export default function ScorecardPage() {
  const { viewState, setViewState } = useUiState();
  const [scorecard, setScorecard] = useState<ScorecardSummary | null>(null);
  const [isSampleData, setIsSampleData] = useState(true);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    getScorecard(false).then(async (liveRes) => {
      if (!active) return;
      const hasLiveData =
        !liveRes.isSampleData &&
        (liveRes.data.creditsUsed > 0 || liveRes.data.humanLabelledClips > 0);
      if (hasLiveData) {
        setScorecard(liveRes.data);
        setIsSampleData(false);
        setLoading(false);
        return;
      }
      const sampleRes = await getScorecard(true);
      if (!active) return;
      setScorecard(sampleRes.data);
      setIsSampleData(true);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const effectiveState = loading ? "loading" : viewState;

  return (
    <div className="space-y-8">
      <div className="pb-6 border-b border-[var(--border)] flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2 max-w-2xl">
          <div className="text-xs font-medium text-[var(--accent)]">
            Judge calibration and model audit
          </div>
          <h1 className="font-display text-3xl md:text-5xl font-semibold text-[var(--text)]">
            Measured accuracy across models and fixes.
          </h1>
          <p className="text-sm text-[var(--text-muted)]">
            Compares automated entity checks against human-labelled clips alongside time to first
            audio and credit spend per case.
          </p>
        </div>
        <span className="px-3 py-1 text-xs font-mono-tech rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)]">
          {isSampleData ? "Showcase Suite" : "Live Results"}
        </span>
      </div>

      <StatePanel
        state={effectiveState}
        loadingText="Loading scorecard metrics..."
        emptyTitle="No scorecard metrics yet"
        emptyDetail="Run at least one benchmark and label clips to compute judge precision and recall."
        errorText="Failed to compute scorecard from backend storage."
        partialBannerText="Judge precision and recall are provisional until 30 human-labelled clips are recorded on Day 2."
        onRetry={() => setViewState("ready")}
      >
        {scorecard ? (
          <div className="space-y-8">
            <div className="border border-[var(--border)] bg-[var(--surface)] rounded-md px-4 py-2.5 text-xs text-[var(--text-muted)]">
              {scorecard.sampleNotice}
            </div>

            <motion.div
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.22, ease: "easeOut" }}
              className="border-y border-[var(--border)] bg-[var(--border)] grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-px"
            >
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Credits used</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--text)] tabular-nums">
                  {scorecard.creditsUsed.toFixed(1)}
                  <span className="text-xs font-mono-tech text-[var(--text-muted)]">
                    {" "}
                    / {scorecard.creditBudget}
                  </span>
                </div>
              </div>
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Human-labelled</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--text)] tabular-nums">
                  {scorecard.humanLabelledClips} clips
                </div>
              </div>
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Judge precision</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--text)] tabular-nums">
                  {Math.round(scorecard.judgePrecision * 100)}%
                </div>
              </div>
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Judge recall</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--text)] tabular-nums">
                  {Math.round(scorecard.judgeRecall * 100)}%
                </div>
              </div>
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Fix recovery</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--pass)] tabular-nums">
                  {Math.round(scorecard.fixRecoveryRate * 100)}%
                </div>
              </div>
              <div className="bg-[var(--bg)] p-4">
                <div className="text-xs text-[var(--text-muted)]">Worse after fix</div>
                <div className="mt-1.5 font-display text-2xl font-semibold text-[var(--text)] tabular-nums">
                  {scorecard.worseAfterFixCount}
                </div>
              </div>
            </motion.div>

            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-xl font-semibold text-[var(--text)]">
                  Model comparison
                </h2>
                <span className="text-xs text-[var(--text-muted)]">
                  {isSampleData ? "Showcase Suite" : "Live Results"}
                </span>
              </div>
              {/* Mobile card list */}
              <div className="md:hidden space-y-3">
                {(effectiveState === "partial"
                  ? scorecard.modelRows.slice(0, 2)
                  : scorecard.modelRows
                ).map((row) => (
                  <div
                    key={`mobile-${row.model}`}
                    className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2 pb-2 border-b border-[var(--border)]">
                      <span className="font-semibold text-sm text-[var(--text)]">{row.model}</span>
                      <span className="text-xs text-[var(--text-muted)] tabular-nums">
                        {row.casesRun} cases
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-3 text-xs tabular-nums">
                      <div>
                        <div className="text-[var(--text-muted)]">Entity pass</div>
                        <div className="mt-0.5 text-sm font-semibold text-[var(--text)]">
                          {Math.round(row.entityPassRate * 100)}%
                        </div>
                      </div>
                      <div>
                        <div className="text-[var(--text-muted)]">Mean WER</div>
                        <div className="mt-0.5 text-sm font-semibold text-[var(--text)]">
                          {row.meanWer.toFixed(2)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[var(--text-muted)]">p50 TTFA</div>
                        <div className="mt-0.5 text-sm font-semibold text-[var(--text)]">
                          {row.p50TtfaMs} ms
                        </div>
                      </div>
                      <div>
                        <div className="text-[var(--text-muted)]">p95 TTFA</div>
                        <div className="mt-0.5 text-sm font-semibold text-[var(--text)]">
                          {row.p95TtfaMs} ms
                        </div>
                      </div>
                      <div className="col-span-2 pt-2 border-t border-[var(--border)] flex items-center justify-between">
                        <span className="text-[var(--text-muted)]">Credits / case</span>
                        <span className="text-sm font-semibold text-[var(--text)]">
                          {row.creditsPerCase.toFixed(2)}
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Desktop table */}
              <div className="hidden md:block border-y border-[var(--border)] bg-[var(--surface)] overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-sm">
                    <thead>
                      <tr className="border-b border-[var(--border)] text-xs font-mono-tech text-[var(--text-muted)]">
                        <th className="py-3 px-3">Model</th>
                        <th className="py-3 px-3 text-right">Cases run</th>
                        <th className="py-3 px-3 text-right">Entity pass</th>
                        <th className="py-3 px-3 text-right">Mean WER</th>
                        <th className="py-3 px-3 text-right">p50 TTFA</th>
                        <th className="py-3 px-3 text-right">p95 TTFA</th>
                        <th className="py-3 px-3 text-right">Credits / case</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)] font-mono-tech">
                      {(effectiveState === "partial"
                        ? scorecard.modelRows.slice(0, 2)
                        : scorecard.modelRows
                      ).map((row) => (
                        <tr key={row.model} className="hairline-row">
                          <td className="py-3 px-3 font-medium text-[var(--text)]">{row.model}</td>
                          <td className="py-3 px-3 text-right">{row.casesRun}</td>
                          <td className="py-3 px-3 text-right">
                            {Math.round(row.entityPassRate * 100)}%
                          </td>
                          <td className="py-3 px-3 text-right">{row.meanWer.toFixed(2)}</td>
                          <td className="py-3 px-3 text-right">{row.p50TtfaMs} ms</td>
                          <td className="py-3 px-3 text-right">{row.p95TtfaMs} ms</td>
                          <td className="py-3 px-3 text-right">{row.creditsPerCase.toFixed(2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            <div className="border border-[var(--fail)]/40 bg-[var(--fail-bg)] rounded-md p-5 grid grid-cols-1 md:grid-cols-12 gap-3 items-start">
              <div className="md:col-span-3 font-display text-base font-semibold text-[var(--fail)]">
                Unsolved failure note
              </div>
              <p className="md:col-span-9 text-sm text-[var(--text)] leading-relaxed">
                {scorecard.honestFailureNote}
              </p>
            </div>
          </div>
        ) : null}
      </StatePanel>
    </div>
  );
}
