"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  type DocTestCandidate,
  createRun,
  executeRun,
  resolveAudioUrl,
  runDictateToTest,
  runDocFileToTests,
  runDocToTests,
  runTranslateAndAudit,
} from "@/lib/api";
import { SAMPLE_RUNS } from "@/lib/fixtures";
import type { ModelId } from "@/lib/types";

export type StudioTab = "translate" | "doc" | "dictate" | "studio";

interface StudioAsset {
  assetId: string;
  runId: string;
  caseId: string;
  language: string;
  pack: string;
  model: string;
  durationSec: number;
  audioUrl: string;
  qaStatus: "pass" | "review" | "fail";
  humanLabel: string;
}

const LOCALES = [
  { code: "hi-IN", label: "Hindi (hi-IN)" },
  { code: "mr-IN", label: "Marathi (mr-IN)" },
  { code: "bn-IN", label: "Bengali (bn-IN)" },
  { code: "gu-IN", label: "Gujarati (gu-IN)" },
  { code: "kn-IN", label: "Kannada (kn-IN)" },
  { code: "ml-IN", label: "Malayalam (ml-IN)" },
  { code: "od-IN", label: "Odia (od-IN)" },
  { code: "pa-IN", label: "Punjabi (pa-IN)" },
  { code: "ta-IN", label: "Tamil (ta-IN)" },
  { code: "te-IN", label: "Telugu (te-IN)" },
  { code: "en-IN", label: "Indian English (en-IN)" },
];

const STUDIO_TABS: Array<{ id: StudioTab; label: string }> = [
  { id: "translate", label: "Translate + Audit" },
  { id: "doc", label: "Doc to Tests" },
  { id: "dictate", label: "Dictate to Test" },
  { id: "studio", label: "Content Studio" },
];

export function StudioWorkflows({
  dataMode = "sample",
  liveAvailable,
  betaVoiceConfigured,
  onRunCreated,
  activeTab,
  onTabChange,
  onSwitchToLive,
}: {
  dataMode?: "live" | "sample";
  liveAvailable: boolean;
  betaVoiceConfigured: boolean;
  onRunCreated?: (runId: string) => void;
  activeTab?: StudioTab;
  onTabChange?: (next: StudioTab) => void;
  onSwitchToLive?: () => void;
}) {
  const [internalTab, setInternalTab] = useState<StudioTab>("translate");
  const tab = activeTab ?? internalTab;
  const setTab = (next: StudioTab) => {
    setError(null);
    if (onTabChange) {
      onTabChange(next);
    } else {
      setInternalTab(next);
    }
  };

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Tab 1: Translate -> Audit
  const [srcText, setSrcText] = useState("Your EMI of Rs. 1,840 is due on the 5th of next month.");
  const [targetLang, setTargetLang] = useState("mr-IN");
  const [useBeta, setUseBeta] = useState(true);
  const [lastRunId, setLastRunId] = useState<string | null>(null);
  const [lastSummary, setLastSummary] = useState<string | null>(null);
  const [lastSummaryTab, setLastSummaryTab] = useState<StudioTab | null>(null);

  // Tab 2: Doc -> Test Suite (text + file upload)
  const [docText, setDocText] = useState(
    "Invoice #482190: Total payable amount is ₹2,450 by 10 Jan.\nPrescription: Take 2.5 mg tablet twice daily after food.",
  );
  const [docLang, setDocLang] = useState("en-IN");
  const [docFilename, setDocFilename] = useState<string | null>(null);
  const [docCandidates, setDocCandidates] = useState<DocTestCandidate[]>([]);
  const [docAiJobResult, setDocAiJobResult] = useState<string | null>(null);

  // Tab 4: Content Studio (QA Asset Catalog)
  const [assets, setAssets] = useState<StudioAsset[]>([]);
  const [assetFilter, setAssetFilter] = useState<"all" | "fail" | "review" | "pass">("all");
  const [assetsSource, setAssetsSource] = useState<"live" | "showcase">("showcase");

  useEffect(() => {
    if (tab !== "studio") return;
    let active = true;
    const showcaseFallback: StudioAsset[] = (SAMPLE_RUNS[0]?.items ?? []).map((item) => ({
      assetId: item.id,
      runId: SAMPLE_RUNS[0].id,
      caseId: item.caseId,
      language: item.language,
      pack: item.pack,
      model: item.model,
      durationSec: item.durationSec,
      audioUrl: item.audioUrl,
      qaStatus: item.status,
      humanLabel: item.humanLabel,
    }));

    fetch("/api/v1/platform/assets")
      .then((r) => (r.ok ? r.json() : null))
      .then((body: { count?: number; assets?: StudioAsset[] } | null) => {
        if (!active) return;
        if (body && Array.isArray(body.assets) && body.assets.length > 0) {
          setAssets(body.assets);
          setAssetsSource("live");
        } else {
          setAssets(showcaseFallback);
          setAssetsSource("showcase");
        }
      })
      .catch(() => {
        if (active) {
          setAssets(showcaseFallback);
          setAssetsSource("showcase");
        }
      });
    return () => {
      active = false;
    };
  }, [tab]);

  // Tab 3: Dictate -> Test (mic + file)
  const [recording, setRecording] = useState(false);
  const [dictateOut, setDictateOut] = useState<{
    transcript: string;
    languageCode: string;
    scriptCode?: string | null;
    detectedEntities: Array<{ fieldName: string; fieldType: string; expectedValue: string }>;
  } | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const selectedModel = (): ModelId =>
    useBeta && betaVoiceConfigured ? "beta-voice" : "bulbul:v4-flash";

  const runCasesDirect = async (
    title: string,
    cases: Array<{ text: string; language: string; pack: string }>,
  ) => {
    setError(null);
    setLastSummary(null);
    setBusy(true);
    try {
      const model = selectedModel();
      const created = await createRun(
        {
          title,
          packs: [],
          models: [model],
          speaker: "ishita_hi_banking",
          creditCap: Math.max(5, cases.length * 2),
          languages: [cases[0]?.language || "hi-IN"],
          maxCases: cases.length,
          customCases: cases,
        },
        false,
      );
      const executed = await executeRun(created.data.id);
      setLastRunId(executed.data.id);
      setLastSummaryTab(tab);
      setLastSummary(
        `Audited ${executed.data.completedCases} case(s) with ${model} | ${executed.data.failedCount} fail · ${executed.data.reviewCount} review · ${executed.data.passCount} pass | ${executed.data.creditsUsed.toFixed(2)} cr`,
      );
      onRunCreated?.(executed.data.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Live test & audit failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleTranslateAudit = async () => {
    setError(null);
    setLastSummary(null);
    setBusy(true);
    try {
      const model = selectedModel();
      const run = await runTranslateAndAudit({
        text: srcText,
        sourceLanguageCode: "en-IN",
        targetLanguageCode: targetLang,
        pack: "banking",
        models: [model],
        speaker: "ishita_hi_banking",
        translateModel: "mayura:v1",
      });
      setLastRunId(run.id);
      setLastSummaryTab("translate");
      const first = run.items[0];
      setLastSummary(
        first
          ? `Translated & audited: "${first.inputText}" | ${first.status.toUpperCase()} | WER ${first.wer.toFixed(2)} | ${run.creditsUsed.toFixed(2)} cr`
          : `Run ${run.id} completed.`,
      );
      onRunCreated?.(run.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Translate & Audit failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDocExtract = async () => {
    setError(null);
    setDocFilename(null);
    setBusy(true);
    try {
      const res = await runDocToTests({
        text: docText,
        language: docLang,
        pack: "banking",
      });
      setDocCandidates(res.candidates);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document extraction failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDocFileUpload = async (file: File) => {
    setError(null);
    setDocAiJobResult(null);
    setBusy(true);
    try {
      const res = await runDocFileToTests(file, docLang, "banking");
      setDocFilename(res.filename);
      setDocCandidates(res.candidates);
      if (res.extractedPreview) setDocText(res.extractedPreview);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document file upload failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDocAiParse = async (file: File) => {
    setError(null);
    setDocAiJobResult(null);
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("language", docLang);
      fd.append("output_format", "md");
      const res = await fetch("/api/v1/tools/doc-ai/parse", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data?.detail || `Document AI parse failed (${res.status})`);
      }
      setDocFilename(file.name);
      const jobId = data?.job_id ?? data?.jobId ?? data?.request_id ?? "started";
      setDocAiJobResult(`Document AI parse job submitted for ${file.name} (ID: ${String(jobId)}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document AI parse failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDictateBlob = async (blob: Blob, filename: string) => {
    setError(null);
    setBusy(true);
    try {
      const res = await runDictateToTest(blob, filename);
      setDictateOut(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dictate transcription failed.");
    } finally {
      setBusy(false);
    }
  };

  const toggleMic = async () => {
    if (recording && mediaRef.current) {
      mediaRef.current.stop();
      setRecording(false);
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        void handleDictateBlob(blob, "mic-note.webm");
      };
      mediaRef.current = rec;
      rec.start();
      setRecording(true);
    } catch {
      setError("Microphone access unavailable. You can upload a WAV or WebM file instead.");
    }
  };

  const betaToggle = betaVoiceConfigured ? (
    <label className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)] cursor-pointer">
      <input
        type="checkbox"
        checked={useBeta}
        onChange={(e) => setUseBeta(e.target.checked)}
        className="accent-[var(--accent)]"
      />
      <span>Use Beta Voice (Early Access)</span>
    </label>
  ) : null;

  const liveNotice =
    !liveAvailable && tab !== "studio" ? (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2 text-xs text-[var(--text-muted)]">
        <span>
          {dataMode === "live"
            ? "Live backend Sarvam API key is not configured on this server."
            : "Requires a connected Live Sarvam backend to run this workflow."}
        </span>
        {dataMode === "sample" && onSwitchToLive ? (
          <button
            type="button"
            onClick={onSwitchToLive}
            className="font-semibold text-[#593DB8] dark:text-[#C4B5FD] hover:underline cursor-pointer"
          >
            Switch to Live
          </button>
        ) : null}
      </div>
    ) : null;

  return (
    <section
      id="workflows"
      className="scroll-mt-24 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:p-6 space-y-5 shadow-sm"
    >
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 pb-4 border-b border-[var(--border)]">
        <div className="space-y-0.5">
          <h3 className="font-display text-lg font-semibold text-[var(--text)]">
            Sarvam Studio workflows
          </h3>
          <p className="text-xs text-[var(--text-muted)]">
            Prepare and inspect tests with Mayura, Document AI, Dictate, and Content Studio.
          </p>
        </div>

        <div
          role="tablist"
          aria-label="Sarvam studio workflow"
          className="inline-flex flex-wrap items-center gap-1 rounded-2xl sm:rounded-full border border-[var(--border)] bg-[var(--bg)] p-1 text-xs"
        >
          {STUDIO_TABS.map((item) => {
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                id={`studio-tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`studio-panel-${item.id}`}
                onClick={() => setTab(item.id)}
                className={`px-3.5 py-1.5 rounded-full font-medium transition-colors whitespace-nowrap cursor-pointer ${
                  active
                    ? "bg-[var(--accent)] text-white shadow-sm"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      {liveNotice}

      {tab === "translate" ? (
        <div
          id="studio-panel-translate"
          role="tabpanel"
          aria-labelledby="studio-tab-translate"
          className="space-y-3"
        >
          <textarea
            rows={2}
            value={srcText}
            onChange={(e) => setSrcText(e.target.value)}
            aria-label="English script to translate and audit"
            placeholder="Paste an English banking, travel, or health script..."
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/40"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={targetLang}
                onChange={(e) => setTargetLang(e.target.value)}
                aria-label="Target language"
                className="px-3 py-2 text-xs sm:text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
              >
                {LOCALES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
              {betaToggle}
            </div>
            <button
              type="button"
              disabled={!liveAvailable || busy || !srcText.trim()}
              onClick={handleTranslateAudit}
              className="pixgro-cta px-5 py-2 text-xs font-semibold rounded-full text-white disabled:opacity-50 disabled:shadow-none disabled:transform-none cursor-pointer disabled:cursor-not-allowed"
            >
              {busy ? "Running..." : "Translate, Speak & Audit"}
            </button>
          </div>
        </div>
      ) : null}

      {tab === "doc" ? (
        <div
          id="studio-panel-doc"
          role="tabpanel"
          aria-labelledby="studio-tab-doc"
          className="space-y-3"
        >
          <textarea
            rows={3}
            value={docText}
            onChange={(e) => setDocText(e.target.value)}
            aria-label="Document text to extract voice test cases from"
            placeholder="Paste invoice, ticket, or prescription text, or upload a file below..."
            className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/40"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={docLang}
                onChange={(e) => setDocLang(e.target.value)}
                aria-label="Document language"
                className="px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
              >
                {LOCALES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>

              <label
                className={`px-3.5 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] transition-colors focus-within:ring-2 focus-within:ring-[var(--accent)] focus-within:ring-offset-2 ${
                  !liveAvailable || busy
                    ? "opacity-50 cursor-not-allowed"
                    : "cursor-pointer hover:border-[var(--accent)]"
                }`}
              >
                Upload .txt / .csv / .pdf
                <input
                  type="file"
                  accept=".txt,.csv,.md,.json,.pdf,text/plain,application/pdf"
                  disabled={!liveAvailable || busy}
                  className="sr-only"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) void handleDocFileUpload(f);
                  }}
                />
              </label>

              <label
                className={`px-3.5 py-2 text-xs font-medium rounded-full border border-[var(--accent)]/45 bg-[var(--accent-soft)] text-[#593DB8] dark:text-[#C4B5FD] transition-opacity focus-within:ring-2 focus-within:ring-[var(--accent)] focus-within:ring-offset-2 ${
                  !liveAvailable || busy ? "opacity-50 cursor-not-allowed" : "cursor-pointer hover:opacity-90"
                }`}
              >
                Parse with Document AI
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp"
                  disabled={!liveAvailable || busy}
                  className="sr-only"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) void handleDocAiParse(f);
                  }}
                />
              </label>
            </div>

            <button
              type="button"
              disabled={!liveAvailable || busy || !docText.trim()}
              onClick={handleDocExtract}
              className="pixgro-cta px-5 py-2 text-xs font-semibold rounded-full text-white disabled:opacity-50 disabled:shadow-none disabled:transform-none cursor-pointer disabled:cursor-not-allowed"
            >
              {busy ? "Extracting..." : "Extract voice test cases"}
            </button>
          </div>

          {betaToggle ? <div className="pt-0.5">{betaToggle}</div> : null}

          {docFilename ? (
            <div className="text-xs text-[var(--text-muted)]">Loaded file: {docFilename}</div>
          ) : null}

          {docAiJobResult ? (
            <div className="rounded-xl border border-[var(--pass)]/40 bg-[var(--pass-bg)] px-3.5 py-2.5 text-xs text-[var(--pass)]">
              {docAiJobResult}
            </div>
          ) : null}

          {docCandidates.length > 0 ? (
            <div className="space-y-2.5 pt-2 border-t border-[var(--border)]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-[var(--text)]">
                  Extracted candidates ({docCandidates.length})
                </span>
                <button
                  type="button"
                  disabled={!liveAvailable || busy}
                  onClick={() =>
                    void runCasesDirect(
                      `Doc audit (${docFilename || "pasted text"})`,
                      docCandidates.map((c) => ({
                        text: c.text,
                        language: c.language,
                        pack: c.pack,
                      })),
                    )
                  }
                  className="px-4 py-1.5 text-xs font-semibold rounded-full bg-[var(--pass)] text-white disabled:opacity-50 cursor-pointer"
                >
                  Test &amp; Audit all ({docCandidates.length})
                </button>
              </div>
              {docCandidates.map((c) => (
                <div
                  key={c.id}
                  className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs flex flex-wrap items-center justify-between gap-2"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="font-semibold text-[var(--text)]">
                      {c.id}: {c.text}
                    </div>
                    <div className="text-[var(--text-muted)]">
                      Detected entities:{" "}
                      {c.entities.length > 0
                        ? c.entities.map((e) => `${e.fieldType}=${e.expectedValue}`).join(", ")
                        : "none"}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={!liveAvailable || busy}
                    onClick={() =>
                      void runCasesDirect(`Doc case ${c.id}`, [
                        { text: c.text, language: c.language, pack: c.pack },
                      ])
                    }
                    className="shrink-0 px-3.5 py-1.5 rounded-full bg-[var(--accent)] text-white font-medium disabled:opacity-50 cursor-pointer"
                  >
                    Test &amp; Audit
                  </button>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {tab === "dictate" ? (
        <div
          id="studio-panel-dictate"
          role="tabpanel"
          aria-labelledby="studio-tab-dictate"
          className="space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                disabled={!liveAvailable || busy}
                onClick={toggleMic}
                className={`px-5 py-2 text-xs font-semibold rounded-full transition-colors cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${
                  recording
                    ? "bg-[var(--fail)] text-white"
                    : "pixgro-cta text-white"
                }`}
              >
                {recording ? "Stop & Transcribe" : "Record voice note"}
              </button>
              <label
                className={`px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] transition-colors focus-within:ring-2 focus-within:ring-[var(--accent)] focus-within:ring-offset-2 ${
                  !liveAvailable || busy
                    ? "opacity-50 cursor-not-allowed"
                    : "cursor-pointer hover:border-[var(--accent)]"
                }`}
              >
                Upload WAV / WebM
                <input
                  type="file"
                  accept="audio/*"
                  disabled={!liveAvailable || busy}
                  className="sr-only"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = "";
                    if (f) void handleDictateBlob(f, f.name);
                  }}
                />
              </label>
            </div>
            {betaToggle}
          </div>
          {recording ? (
            <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--fail)]">
              <span className="w-2 h-2 rounded-full bg-[var(--fail)] animate-pulse" />
              <span>Recording microphone input... click Stop &amp; Transcribe when done.</span>
            </div>
          ) : null}
          {dictateOut ? (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-xs space-y-2">
              <div className="font-medium text-[var(--text)]">
                Transcript ({dictateOut.languageCode}
                {dictateOut.scriptCode ? ` · ${dictateOut.scriptCode}` : ""}):{" "}
                {dictateOut.transcript}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[var(--text-muted)]">
                  Entities:{" "}
                  {dictateOut.detectedEntities.length > 0
                    ? dictateOut.detectedEntities
                        .map((e) => `${e.fieldType}=${e.expectedValue}`)
                        .join(", ")
                    : "none detected"}
                </span>
                <button
                  type="button"
                  disabled={!liveAvailable || busy || !dictateOut.transcript.trim()}
                  onClick={() =>
                    void runCasesDirect("Dictated voice audit", [
                      {
                        text: dictateOut.transcript.trim(),
                        language: dictateOut.languageCode || "hi-IN",
                        pack: "banking",
                      },
                    ])
                  }
                  className="px-4 py-1.5 rounded-full bg-[var(--accent)] text-white font-semibold disabled:opacity-50 cursor-pointer"
                >
                  Test &amp; Audit transcript
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {tab !== "studio" && lastSummary && lastSummaryTab === tab ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--accent)]/30 bg-[var(--accent-soft)] px-3.5 py-2.5 text-xs text-[var(--text)]">
          <span>{lastSummary}</span>
          {lastRunId ? (
            <Link
              href={`/runs/${lastRunId}`}
              className="px-3 py-1 rounded-full bg-[var(--accent)] text-white font-semibold hover:opacity-90"
            >
              Open Diagnostics
            </Link>
          ) : null}
        </div>
      ) : null}

      {tab === "studio" ? (
        <div
          id="studio-panel-studio"
          role="tabpanel"
          aria-labelledby="studio-tab-studio"
          className="space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs text-[var(--text-muted)]">
              QA gate catalog for generated multilingual WAV assets ({assets.length}{" "}
              {assetsSource === "live" ? "live" : "showcase"} clips).
            </div>
            <div
              role="group"
              aria-label="Filter studio assets by QA status"
              className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5 text-[11px]"
            >
              {(["all", "fail", "review", "pass"] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  aria-pressed={assetFilter === status}
                  onClick={() => setAssetFilter(status)}
                  className={`px-2.5 py-1 rounded-full font-medium capitalize cursor-pointer ${
                    assetFilter === status
                      ? "bg-[var(--accent)] text-white"
                      : "text-[var(--text-muted)] hover:text-[var(--text)]"
                  }`}
                >
                  {status}
                </button>
              ))}
            </div>
          </div>

          {(() => {
            const filteredAssets = assets.filter((a) =>
              assetFilter === "all" ? true : a.qaStatus === assetFilter,
            );
            if (filteredAssets.length === 0) {
              return (
                <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-4 py-6 text-center text-xs text-[var(--text-muted)] space-y-2">
                  <p>No clips match the &ldquo;{assetFilter}&rdquo; filter.</p>
                  {assetFilter !== "all" ? (
                    <button
                      type="button"
                      onClick={() => setAssetFilter("all")}
                      className="font-semibold text-[#593DB8] dark:text-[#C4B5FD] hover:underline cursor-pointer"
                    >
                      Show all clips
                    </button>
                  ) : null}
                </div>
              );
            }
            return (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-[420px] overflow-y-auto pr-1">
                {filteredAssets.map((asset) => {
                  const badgeClass =
                    asset.qaStatus === "pass"
                      ? "bg-[var(--pass-bg)] text-[var(--pass)]"
                      : asset.qaStatus === "review"
                        ? "bg-[var(--review-bg)] text-[var(--review)]"
                        : "bg-[var(--fail-bg)] text-[var(--fail)]";
                  return (
                    <div
                      key={asset.assetId}
                      className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[var(--text)] truncate">
                          {asset.caseId}
                        </span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${badgeClass}`}
                        >
                          {asset.qaStatus}
                        </span>
                      </div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        {asset.model} · {asset.language} · {asset.pack} ·{" "}
                        {asset.durationSec.toFixed(1)}s
                      </div>
                      <audio
                        controls
                        preload="none"
                        src={resolveAudioUrl(asset.audioUrl)}
                        className="w-full h-8"
                      />
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-[var(--text-muted)]">
                          Human: {asset.humanLabel.replace("_", " ")}
                        </span>
                        <Link
                          href={`/runs/${asset.runId}`}
                          className="text-[#593DB8] dark:text-[#C4B5FD] hover:underline font-semibold"
                        >
                          Inspect
                        </Link>
                      </div>
                    </div>
                  );
                })}
              </div>
            );
          })()}
        </div>
      ) : null}

      {error ? (
        <div
          role="alert"
          className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3.5 py-2.5 text-xs text-[var(--fail)]"
        >
          {error}
        </div>
      ) : null}
    </section>
  );
}
