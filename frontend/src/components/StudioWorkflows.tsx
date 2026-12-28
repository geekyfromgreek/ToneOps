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

export function StudioWorkflows({
  liveAvailable,
  betaVoiceConfigured,
  onRunCreated,
}: {
  liveAvailable: boolean;
  betaVoiceConfigured: boolean;
  onRunCreated?: (runId: string) => void;
}) {
  const [tab, setTab] = useState<"translate" | "doc" | "dictate" | "studio" | "external">("translate");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Tab 1: Translate -> Audit
  const [srcText, setSrcText] = useState("Your EMI of Rs. 1,840 is due on the 5th of next month.");
  const [targetLang, setTargetLang] = useState("mr-IN");
  const [useBeta, setUseBeta] = useState(true);
  const [lastRunId, setLastRunId] = useState<string | null>(null);
  const [lastSummary, setLastSummary] = useState<string | null>(null);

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
  // Tab 5: External Agent (BYO API webhook or audio upload)
  const [extExpected, setExtExpected] = useState("Your appointment is scheduled for 3/11 at 10:05 AM.");
  const [extLang, setExtLang] = useState("en-IN");
  const [extUrl, setExtUrl] = useState("");
  const [extToken, setExtToken] = useState("");
  const [extResult, setExtResult] = useState<{
    source: string;
    audioUrl: string;
    verbatimTranscript: string;
    codemixTranscript: string;
    prama5l: { verdict: string; trustScore: number; primaryAttribution: string };
  } | null>(null);

  const handleExternalWebhook = async () => {
    setError(null);
    setExtResult(null);
    setBusy(true);
    try {
      const res = await fetch("/api/v1/audit-webhook", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: extUrl,
          expectedText: extExpected,
          language: extLang,
          pack: "banking",
          authToken: extToken || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `Webhook audit failed (${res.status})`);
      setExtResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Webhook audit failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleExternalAudioUpload = async (file: File) => {
    setError(null);
    setExtResult(null);
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("expectedText", extExpected);
      fd.append("language", extLang);
      fd.append("pack", "banking");
      const res = await fetch("/api/v1/audit-audio", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `Audio audit failed (${res.status})`);
      setExtResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audio audit failed.");
    } finally {
      setBusy(false);
    }
  };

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

  return (
    <div id="workflows" className="scroll-mt-24 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[var(--border)]">
        <div>
          <h3 className="font-display text-base font-semibold text-[var(--text)]">
            Multi-product Sarvam workflows
          </h3>
          <p className="text-xs text-[var(--text-muted)]">
            Combine Mayura, Document AI, Dictate, Content Studio, Bulbul, and Saaras in one flow.
          </p>
        </div>
        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setTab("translate")}
            className={`px-3 py-1 rounded-full font-medium ${
              tab === "translate" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
            }`}
          >
            Translate + Audit
          </button>
          <button
            type="button"
            onClick={() => setTab("doc")}
            className={`px-3 py-1 rounded-full font-medium ${
              tab === "doc" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
            }`}
          >
            Doc to Tests
          </button>
          <button
            type="button"
            onClick={() => setTab("dictate")}
            className={`px-3 py-1 rounded-full font-medium ${
              tab === "dictate" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
            }`}
          >
            Dictate to Test
          </button>
          <button
            type="button"
            onClick={() => setTab("studio")}
            className={`px-3 py-1 rounded-full font-medium ${
              tab === "studio" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
            }`}
          >
            Content Studio
          </button>
          <button
            type="button"
            onClick={() => setTab("external")}
            className={`px-3 py-1 rounded-full font-medium ${
              tab === "external" ? "bg-[var(--accent)] text-white" : "text-[var(--text-muted)]"
            }`}
          >
            External Agent
          </button>
        </div>
      </div>

      {betaVoiceConfigured ? (
        <label className="inline-flex items-center gap-1.5 text-xs text-[var(--text)]">
          <input
            type="checkbox"
            checked={useBeta}
            onChange={(e) => setUseBeta(e.target.checked)}
          />
          Use Beta Voice (Early Access) for workflow audits
        </label>
      ) : null}

      {tab === "translate" ? (
        <div className="space-y-3">
          <textarea
            rows={2}
            value={srcText}
            onChange={(e) => setSrcText(e.target.value)}
            placeholder="Paste an English banking, travel, or health script..."
            className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={targetLang}
              onChange={(e) => setTargetLang(e.target.value)}
              className="px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
            >
              {LOCALES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!liveAvailable || busy}
              onClick={handleTranslateAudit}
              className="px-4 py-2 text-xs font-medium rounded-full bg-[var(--action)] text-white disabled:opacity-50"
            >
              {busy ? "Running..." : "Translate, Speak & Audit"}
            </button>
          </div>
        </div>
      ) : null}

      {tab === "doc" ? (
        <div className="space-y-3">
          <textarea
            rows={3}
            value={docText}
            onChange={(e) => setDocText(e.target.value)}
            placeholder="Paste invoice, ticket, or prescription text, or upload a file below..."
            className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={docLang}
              onChange={(e) => setDocLang(e.target.value)}
              className="px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
            >
              {LOCALES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={!liveAvailable || busy}
              onClick={handleDocExtract}
              className="px-4 py-2 text-xs font-medium rounded-full bg-[var(--action)] text-white disabled:opacity-50"
            >
              {busy ? "Extracting..." : "Extract voice test cases"}
            </button>
            <label className="px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] cursor-pointer">
              Upload file (.txt/.csv/.pdf)
              <input
                type="file"
                accept=".txt,.csv,.md,.json,.pdf,text/plain,application/pdf"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleDocFileUpload(f);
                }}
              />
            </label>
            <label className="px-4 py-2 text-xs font-medium rounded-full border border-[#6750B9]/50 bg-[#6750B9]/10 text-[#B9A8FF] cursor-pointer hover:bg-[#6750B9]/20">
              Parse with Document AI
              <input
                type="file"
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleDocAiParse(f);
                }}
              />
            </label>
            {docCandidates.length > 0 ? (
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
                className="px-4 py-2 text-xs font-medium rounded-full bg-[var(--pass)] text-white disabled:opacity-50"
              >
                Test & Audit all ({docCandidates.length})
              </button>
            ) : null}
          </div>
          {docFilename ? (
            <div className="text-xs text-[var(--text-muted)]">Loaded file: {docFilename}</div>
          ) : null}
          {docAiJobResult ? (
            <div className="rounded-lg border border-[var(--pass)]/40 bg-[var(--pass-bg)] px-3 py-2 text-xs text-[var(--pass)]">
              {docAiJobResult}
            </div>
          ) : null}
          {docCandidates.length > 0 ? (
            <div className="space-y-2">
              {docCandidates.map((c) => (
                <div
                  key={c.id}
                  className="rounded-lg border border-[var(--border)] bg-[var(--bg)] p-3 text-xs flex flex-wrap items-center justify-between gap-2"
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
                    className="shrink-0 px-3 py-1.5 rounded-full bg-[var(--accent)] text-white font-medium disabled:opacity-50"
                  >
                    Test & Audit
                  </button>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {tab === "dictate" ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={!liveAvailable || busy}
              onClick={toggleMic}
              className={`px-4 py-2 text-xs font-medium rounded-full ${
                recording ? "bg-[var(--fail)] text-white" : "bg-[var(--action)] text-white"
              } disabled:opacity-50`}
            >
              {recording ? "Stop & Transcribe" : "Record voice note"}
            </button>
            <label className="px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] cursor-pointer">
              Upload WAV / WebM
              <input
                type="file"
                accept="audio/*"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleDictateBlob(f, f.name);
                }}
              />
            </label>
          </div>
          {dictateOut ? (
            <div className="rounded-lg border border-[var(--border)] bg-[var(--bg)] p-3 text-xs space-y-2">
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
                  className="px-3.5 py-1.5 rounded-full bg-[var(--accent)] text-white font-medium disabled:opacity-50"
                >
                  Test & Audit transcript
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {lastSummary ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text)]">
          <span>{lastSummary}</span>
          {lastRunId ? (
            <Link
              href={`/runs/${lastRunId}`}
              className="text-[var(--accent)] font-semibold hover:underline"
            >
              Open audio
            </Link>
          ) : null}
        </div>
      ) : null}

      {tab === "studio" ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs text-[var(--text-muted)]">
              QA gate catalog for generated multilingual WAV assets ({assets.length}{" "}
              {assetsSource === "live" ? "live" : "showcase"} clips).
            </div>
            <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5 text-[11px]">
              {(["all", "fail", "review", "pass"] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  onClick={() => setAssetFilter(status)}
                  className={`px-2.5 py-1 rounded-full font-medium capitalize ${
                    assetFilter === status
                      ? "bg-[var(--accent)] text-white"
                      : "text-[var(--text-muted)]"
                  }`}
                >
                  {status}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-[420px] overflow-y-auto pr-1">
            {assets
              .filter((a) => (assetFilter === "all" ? true : a.qaStatus === assetFilter))
              .map((asset) => {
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
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${badgeClass}`}>
                        {asset.qaStatus}
                      </span>
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)]">
                      {asset.model} · {asset.language} · {asset.pack} · {asset.durationSec.toFixed(1)}s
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
                        className="text-[#B9A8FF] hover:underline font-medium"
                      >
                        Inspect
                      </Link>
                    </div>
                  </div>
                );
              })}
          </div>
        </div>
      ) : null}

      {tab === "external" ? (
        <div className="space-y-3">
          <p className="text-xs text-[var(--text-muted)]">
            Audit any voice agent via HTTPS webhook or uploaded audio. Credentials stay memory-only,
            never logged or stored, with strict SSRF protection and a 10 MB cap.
          </p>
          <textarea
            rows={2}
            value={extExpected}
            onChange={(e) => setExtExpected(e.target.value)}
            placeholder="Expected sentence the agent should speak..."
            className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            <input
              type="url"
              value={extUrl}
              onChange={(e) => setExtUrl(e.target.value)}
              placeholder="https://your-agent.example.com/tts"
              className="md:col-span-2 px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
            />
            <select
              value={extLang}
              onChange={(e) => setExtLang(e.target.value)}
              className="px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
            >
              {LOCALES.map((loc) => (
                <option key={loc.code} value={loc.code}>
                  {loc.label}
                </option>
              ))}
            </select>
          </div>
          <input
            type="password"
            value={extToken}
            onChange={(e) => setExtToken(e.target.value)}
            placeholder="Optional Bearer / API key (memory-only, never saved)"
            className="w-full px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={!liveAvailable || busy || !extUrl.trim() || !extExpected.trim()}
              onClick={() => void handleExternalWebhook()}
              className="px-4 py-2 text-xs font-semibold rounded-full bg-[var(--action)] text-white disabled:opacity-50"
            >
              {busy ? "Auditing..." : "Test External API"}
            </button>
            <label className="px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] cursor-pointer">
              Upload WAV / MP3 / WebM
              <input
                type="file"
                accept="audio/*"
                className="sr-only"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void handleExternalAudioUpload(f);
                }}
              />
            </label>
          </div>
          {extResult ? (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4 space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-[var(--text)]">
                  Source: {extResult.source} · Attribution: {extResult.prama5l.primaryAttribution}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full font-bold uppercase ${
                    extResult.prama5l.verdict === "ship"
                      ? "bg-[var(--pass-bg)] text-[var(--pass)]"
                      : extResult.prama5l.verdict === "review"
                        ? "bg-[var(--review-bg)] text-[var(--review)]"
                        : "bg-[var(--fail-bg)] text-[var(--fail)]"
                  }`}
                >
                  {extResult.prama5l.verdict} · {extResult.prama5l.trustScore.toFixed(1)}/100
                </span>
              </div>
              <audio controls src={resolveAudioUrl(extResult.audioUrl)} className="w-full h-8" />
              <div className="text-[var(--text-muted)]">
                <strong className="text-[var(--text)]">Verbatim:</strong> {extResult.verbatimTranscript}
              </div>
              <div className="text-[var(--text-muted)]">
                <strong className="text-[var(--text)]">Codemix:</strong> {extResult.codemixTranscript}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      {error ? (
        <div className="rounded-lg border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3 py-2 text-xs text-[var(--fail)]">
          {error}
        </div>
      ) : null}
    </div>
  );
}
