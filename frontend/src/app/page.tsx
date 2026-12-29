"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useUiState } from "@/components/AppShell";
import { EcosystemHub } from "@/components/EcosystemHub";
import { RunForm, type LauncherMode } from "@/components/RunForm";
import { StatePanel } from "@/components/StatePanel";
import { StatusPill, runStatusLabel } from "@/components/StatusPill";
import { StorySection } from "@/components/StorySection";
import { StudioWorkflows, type StudioTab } from "@/components/StudioWorkflows";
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
  const [showEcosystem, setShowEcosystem] = useState(false);
  const [launcherMode, setLauncherMode] = useState<LauncherMode>("custom");
  const [studioTab, setStudioTab] = useState<StudioTab>("translate");

  useEffect(() => {
    const applyRouteHash = (rawTarget: string) => {
      const hashIdx = rawTarget.indexOf("#");
      const hash = hashIdx >= 0 ? rawTarget.slice(hashIdx + 1) : rawTarget.replace(/^#/, "");
      if (!hash) return;

      const scrollToId = (id: string, delayMs = 0) => {
        const run = () => {
          document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
        };
        if (delayMs > 0) {
          window.setTimeout(run, delayMs);
        } else {
          window.requestAnimationFrame(run);
        }
      };

      if (hash === "custom-sentence") {
        setLauncherMode("custom");
        scrollToId("run-launcher");
      } else if (hash === "external-agent") {
        setLauncherMode("external");
        scrollToId("run-launcher");
      } else if (hash === "benchmark-packs") {
        setLauncherMode("packs");
        scrollToId("run-launcher");
      } else if (hash === "run-launcher") {
        scrollToId("run-launcher");
      } else if (hash === "prama-5l") {
        scrollToId("prama-5l");
      } else if (hash === "Work") {
        scrollToId("Work");
      } else if (hash === "FAQ") {
        scrollToId("FAQ");
      } else if (hash === "workflow-translate") {
        setStudioTab("translate");
        scrollToId("workflows");
      } else if (hash === "workflow-doc") {
        setStudioTab("doc");
        scrollToId("workflows");
      } else if (hash === "workflow-dictate") {
        setStudioTab("dictate");
        scrollToId("workflows");
      } else if (hash === "workflow-studio") {
        setStudioTab("studio");
        scrollToId("workflows");
      } else if (hash === "ecosystem") {
        setShowEcosystem(true);
        scrollToId("ecosystem", 40);
      }
    };

    if (window.location.hash) {
      applyRouteHash(window.location.hash);
    }

    const onCustomNav = (e: Event) => {
      const detail = (e as CustomEvent<string>).detail;
      if (typeof detail === "string") applyRouteHash(detail);
    };
    const onHashChange = () => applyRouteHash(window.location.hash);

    window.addEventListener("toneops:nav", onCustomNav);
    window.addEventListener("hashchange", onHashChange);
    return () => {
      window.removeEventListener("toneops:nav", onCustomNav);
      window.removeEventListener("hashchange", onHashChange);
    };
  }, []);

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

  const effectiveState = loading ? "loading" : viewState;
  const liveHasZeroRuns = dataMode === "live" && runs.length === 0;
  const displaySource = liveHasZeroRuns ? samplePreviewRuns : runs;
  const visibleRuns = effectiveState === "partial" ? displaySource.slice(0, 1) : displaySource;

  return (
    <div className="space-y-12">
      <StorySection />

      {/* Dedicated calm editorial highlight for our original PRAMA-5L method */}
      <section id="prama-5l" className="scroll-mt-24 pt-8 border-t border-[var(--border)] space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#6750B9]/15 border border-[#6750B9]/35 text-[11px] font-bold tracking-wide text-[#593DB8] dark:text-[#C4B5FD]">
              <span>INVENTED IN TONEOPS</span>
              <span>·</span>
              <span>ORIGINAL SAFETY INFRASTRUCTURE</span>
            </div>
            <h2 className="font-display text-2xl md:text-3xl font-semibold text-[var(--text)]">
              PRAMA-5L: Our 5-Step Voice Safety Check
            </h2>
            <p className="text-sm text-[var(--text-muted)] leading-relaxed">
              <strong className="text-[var(--text)]">Probabilistic &amp; Rule-Anchored Multimodal Audit.</strong>{" "}
              Standard voice tests rely on a single word score, hide silent errors in money or codes, and blame the voice model when speech-to-text mishears.
              PRAMA-5L inspects every audio clip across 5 weighted layers and outputs one plain verdict: <strong className="text-[var(--text)]">Safe to Ship</strong>, <strong className="text-[var(--text)]">Review</strong>, or <strong className="text-[var(--text)]">Block</strong>.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/runs/run-sample-001"
              className="pixgro-cta inline-flex items-center justify-center px-5 py-2.5 rounded-full text-white text-xs sm:text-sm font-semibold whitespace-nowrap"
            >
              Open Diagnostics
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {[
            {
              n: "1",
              w: "20%",
              title: "Script Check",
              note: "Catches hidden tag typos, slash dates like 3/11, and formatting traps before speaking.",
            },
            {
              n: "2",
              w: "30%",
              title: "Money & Codes",
              note: "Verifies exact ₹ amounts, PNR/IFSC/OTP digits, and dosages across 9 Indian scripts.",
            },
            {
              n: "3",
              w: "20%",
              title: "Two-Ear STT",
              note: "Compares two separate transcripts to tell a real voice bug from a listener slip.",
            },
            {
              n: "4",
              w: "15%",
              title: "Speed & Pauses",
              note: "Flags slow responses, rushed delivery, cut-off endings, and awkward silence gaps.",
            },
            {
              n: "5",
              w: "15%",
              title: "Stress Test",
              note: "Checks harmless rewrites (commas, tags, dates) keep meaning intact for the final score.",
            },
          ].map((step) => (
            <div
              key={step.n}
              className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 flex flex-col gap-2"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex w-7 h-7 items-center justify-center rounded-full bg-[#6750B9]/20 border border-[#6750B9]/40 text-[#593DB8] dark:text-[#C4B5FD] text-xs font-bold">
                  {step.n}
                </span>
                <span className="text-[11px] font-mono-tech text-[var(--text-muted)]">
                  {step.w}
                </span>
              </div>
              <div className="text-sm font-semibold text-[var(--text)]">{step.title}</div>
              <p className="text-xs text-[var(--text-muted)] leading-relaxed">{step.note}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="run-launcher" className="scroll-mt-24 pt-8 border-t border-[var(--border)] space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="space-y-1">
            <h2 className="font-display text-2xl md:text-3xl font-semibold text-[var(--text)]">
              Test your voice agent
            </h2>
            <p className="text-sm text-[var(--text-muted)]">
              Run a custom sentence, curated benchmark pack, or audit your own external agent webhook/audio.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
              <span
                className={`w-2 h-2 rounded-full ${
                  dataMode === "live" && health?.sarvamKeyConfigured
                    ? "bg-[var(--pass)]"
                    : dataMode === "live"
                      ? "bg-[var(--fail)]"
                      : "bg-[var(--review)]"
                }`}
              />
              <span>
                {dataMode === "live"
                  ? health?.sarvamKeyConfigured
                    ? "Live API ready"
                    : "Live API unavailable"
                  : "Showcase preview"}
              </span>
            </span>
            <div
              role="group"
              aria-label="Data mode"
              className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-0.5 text-xs"
            >
              <button
                type="button"
                aria-pressed={dataMode === "live"}
                onClick={() => void switchMode("live")}
                className={`px-3.5 py-1 rounded-full font-medium transition-colors duration-150 cursor-pointer ${
                  dataMode === "live"
                    ? "bg-[var(--accent)] text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                Live
              </button>
              <button
                type="button"
                aria-pressed={dataMode === "sample"}
                onClick={() => void switchMode("sample")}
                className={`px-3.5 py-1 rounded-full font-medium transition-colors duration-150 cursor-pointer ${
                  dataMode === "sample"
                    ? "bg-[var(--accent)] text-white"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                Showcase
              </button>
            </div>
          </div>
        </div>

        <RunForm
          onSubmit={handleCreateRun}
          disabled={effectiveState === "loading"}
          dataMode={dataMode}
          liveAvailable={dataMode === "live" && Boolean(health?.sarvamKeyConfigured)}
          hackathonDay={health?.hackathonDay ?? 2}
          maxCreditCap={health?.sessionCreditCap ?? 160}
          betaVoiceConfigured={Boolean(health?.betaVoiceConfigured)}
          mode={launcherMode}
          onModeChange={setLauncherMode}
          onSwitchToLive={() => void switchMode("live")}
        />

        {runActionNote ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent)]/30 bg-[var(--accent)]/5 px-4 py-2.5 text-xs text-[var(--text)]">
            <span>{runActionNote}</span>
            {lastCompletedRunId ? (
              <Link
                href={`/runs/${lastCompletedRunId}`}
                className="px-3.5 py-1.5 rounded-full bg-[var(--accent)] text-white font-medium hover:opacity-90"
              >
                Open Diagnostics
              </Link>
            ) : null}
          </div>
        ) : null}
        {runActionError ? (
          <div className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-4 py-2.5 text-xs text-[var(--fail)]">
            {runActionError}
          </div>
        ) : null}

        {liveHasZeroRuns && !loading ? (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-xs text-[var(--text-muted)]">
            No live runs saved yet. Showing the pinned Showcase run below until you launch your first live test.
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

                  <div className="pt-2 border-t border-[var(--border)] flex justify-end">
                    <Link
                      href={`/runs/${run.id}`}
                      className="inline-flex items-center px-3.5 py-1.5 text-xs font-semibold rounded-full bg-[var(--accent-soft)] text-[var(--accent)] dark:text-[#C4B5FD] hover:opacity-90 transition-opacity"
                    >
                      Inspect run
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Desktop table */}
          <div className="hidden md:block rounded-2xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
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
                    <th className="py-3 px-3 text-right">Action</th>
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
                        <td className="py-3 px-3 align-top text-right whitespace-nowrap">
                          <Link
                            href={`/runs/${run.id}`}
                            className="inline-flex items-center px-3 py-1 text-xs font-semibold rounded-full border border-[var(--accent)]/35 bg-[var(--accent-soft)] text-[#593DB8] dark:text-[#C4B5FD] hover:opacity-90 transition-opacity"
                          >
                            Inspect
                          </Link>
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
        dataMode={dataMode}
        liveAvailable={dataMode === "live" && Boolean(health?.sarvamKeyConfigured)}
        betaVoiceConfigured={Boolean(health?.betaVoiceConfigured)}
        activeTab={studioTab}
        onTabChange={setStudioTab}
        onSwitchToLive={() => void switchMode("live")}
        onRunCreated={() => {
          void listRuns(false).then((res) => {
            if (!res.isSampleData) setRuns(res.data);
          });
        }}
      />

      <section
        id="ecosystem"
        className="scroll-mt-24 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6 space-y-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5">
            <h3 className="font-display text-lg font-semibold text-[var(--text)]">
              Sarvam platform integrations
            </h3>
            <p className="text-xs text-[var(--text-muted)]">
              Inspect all 11 integrated products and run quick Translate, Language ID, or Document AI checks.
            </p>
          </div>
          <button
            type="button"
            aria-expanded={showEcosystem}
            onClick={() => setShowEcosystem((v) => !v)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-xs font-semibold text-[var(--text)] hover:border-[var(--accent)] transition-colors cursor-pointer"
          >
            <span>{showEcosystem ? "Hide integrations" : "Show all 11 integrations"}</span>
            <span aria-hidden="true">{showEcosystem ? "−" : "+"}</span>
          </button>
        </div>
        {showEcosystem ? (
          <EcosystemHub
            dataMode={dataMode}
            liveAvailable={dataMode === "live" && Boolean(health?.sarvamKeyConfigured)}
            onSwitchToLive={() => void switchMode("live")}
          />
        ) : null}
      </section>
    </div>
  );
}
