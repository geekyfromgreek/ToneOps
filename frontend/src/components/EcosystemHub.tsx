"use client";

import { useEffect, useState } from "react";
import {
  type EcosystemProduct,
  getDocAiCapabilities,
  identifyLanguage,
  listEcosystem,
  translatePrompt,
} from "@/lib/api";

const FALLBACK_PRODUCTS: EcosystemProduct[] = [
  {
    id: "bulbul",
    name: "Bulbul",
    category: "Speech Synthesis",
    status: "live_api",
    sdkSurface: "client.text_to_speech + pronunciation_dictionary",
    roleInToneops: "Synthesizes multilingual test packs and applies dict_id overrides.",
  },
  {
    id: "saaras",
    name: "Saaras",
    category: "Speech Recognition",
    status: "live_api",
    sdkSurface: "client.speech_to_text (verbatim + codemix)",
    roleInToneops: "Dual STT audit with verified word timestamps and INR normalization.",
  },
  {
    id: "sarvam_105b",
    name: "Sarvam 105B",
    category: "Reasoning LLM",
    status: "live_api",
    sdkSurface: "client.chat_completion",
    roleInToneops: "Proposes spoken rewrites and repair notes inside a 1-retry cap.",
  },
  {
    id: "mayura_translate",
    name: "Mayura / Sarvam Translate",
    category: "Translation",
    status: "live_api",
    sdkSurface: "client.text.translate (mayura:v1 / sarvam-translate:v1)",
    roleInToneops: "Converts prompts across 11 Indian locales in code-mixed spoken form.",
  },
  {
    id: "dictate",
    name: "Dictate",
    category: "Voice Input",
    status: "live_api",
    sdkSurface: "client.dictate.transcribe",
    roleInToneops: "Transcribes spoken reviewer prompts and voice bug notes.",
  },
  {
    id: "document_ai",
    name: "Document AI",
    category: "Document Parsing",
    status: "live_api",
    sdkSurface: "client.doc_ai.get_capabilities / parse / extract",
    roleInToneops: "Extracts amounts, PNRs, and dosages from invoices or prescriptions.",
  },
  {
    id: "voice_agents",
    name: "Voice Agents",
    category: "Target System",
    status: "target_audited",
    sdkSurface: "Evaluated through ToneOps guardrail harness",
    roleInToneops: "Primary production system guarded by entity checks before release.",
  },
  {
    id: "token_factory",
    name: "Token Factory",
    category: "Inference Platform",
    status: "live_api",
    sdkSurface: "GET /v1/platform/token-telemetry",
    roleInToneops: "Live batch eval throughput, daily cap headroom, and cost/case telemetry.",
  },
  {
    id: "sarvam_prism",
    name: "Sarvam Prism",
    category: "Observability",
    status: "live_api",
    sdkSurface: "GET /v1/platform/traces",
    roleInToneops: "Exports structured per-case traces with latency, WER, F1, and verdicts.",
  },
  {
    id: "content_studio",
    name: "Content Studio",
    category: "Media Workflows",
    status: "live_api",
    sdkSurface: "GET /v1/platform/assets",
    roleInToneops: "Live QA gate catalog over all synthesized multilingual WAV assets.",
  },
  {
    id: "cowork",
    name: "Cowork",
    category: "Collaboration",
    status: "live_api",
    sdkSurface: "GET /v1/platform/triage-queue",
    roleInToneops: "Live team review queue surfacing flagged and unreviewed voice bugs.",
  },
];

const LOCALE_OPTIONS = [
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

function statusStyle(status: EcosystemProduct["status"]) {
  if (status === "live_api") {
    return {
      label: "Active",
      cls: "bg-[var(--pass)]/12 text-[var(--pass)] border-[var(--pass)]/30",
    };
  }
  if (status === "target_audited") {
    return {
      label: "Guarded",
      cls: "bg-[var(--accent)]/12 text-[var(--accent)] border-[var(--accent)]/30",
    };
  }
  return {
    label: "Planned",
    cls: "bg-[var(--surface-subtle)] text-[var(--text-muted)] border-[var(--border)]",
  };
}

export function EcosystemHub({
  dataMode = "sample",
  liveAvailable,
  onSwitchToLive,
}: {
  dataMode?: "live" | "sample";
  liveAvailable: boolean;
  onSwitchToLive?: () => void;
}) {
  const [products, setProducts] = useState<EcosystemProduct[]>(FALLBACK_PRODUCTS);
  const [prompt, setPrompt] = useState("Your EMI of Rs 1,840 is due on the 5th.");
  const [targetLang, setTargetLang] = useState("hi-IN");
  const [model, setModel] = useState<"mayura:v1" | "sarvam-translate:v1">("mayura:v1");
  const [translateOut, setTranslateOut] = useState<string | null>(null);
  const [idOut, setIdOut] = useState<string | null>(null);
  const [docAiOut, setDocAiOut] = useState<string | null>(null);
  const [toolError, setToolError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"translate" | "id" | "docai" | null>(null);

  useEffect(() => {
    if (!liveAvailable) return;
    let active = true;
    listEcosystem()
      .then((res) => {
        if (active && res.length > 0) setProducts(res);
      })
      .catch(() => {
        // Keep fallback catalog visible
      });
    return () => {
      active = false;
    };
  }, [liveAvailable]);

  const handleTranslate = async () => {
    setToolError(null);
    setBusy("translate");
    try {
      const res = await translatePrompt({
        text: prompt,
        sourceLanguageCode: "en-IN",
        targetLanguageCode: targetLang,
        model,
        mode: "code-mixed",
        outputScript: "spoken-form-in-native",
        numeralsFormat: "international",
      });
      setTranslateOut(`${res.translatedText} (${res.model}, ~${res.estimatedCredits.toFixed(2)} cr)`);
    } catch (err) {
      setToolError(err instanceof Error ? err.message : "Translation request failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleIdentify = async () => {
    setToolError(null);
    setBusy("id");
    try {
      const res = await identifyLanguage(prompt);
      setIdOut(`Detected: ${res.languageCode}${res.scriptCode ? ` (${res.scriptCode})` : ""}`);
    } catch (err) {
      setToolError(err instanceof Error ? err.message : "Language ID request failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleDocAi = async () => {
    setToolError(null);
    setBusy("docai");
    try {
      const res = await getDocAiCapabilities();
      setDocAiOut(JSON.stringify(res, null, 2));
    } catch (err) {
      setToolError(err instanceof Error ? err.message : "Document AI check failed.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="pt-4 border-t border-[var(--border)] space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {products.map((item) => {
          const badge = statusStyle(item.status);
          return (
            <div
              key={item.id}
              className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 flex flex-col gap-2"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-sm text-[var(--text)]">{item.name}</div>
                  <div className="text-xs text-[var(--text-muted)]">{item.category}</div>
                </div>
                <span
                  className={`shrink-0 px-2 py-0.5 text-[11px] font-medium rounded-full border ${badge.cls}`}
                >
                  {badge.label}
                </span>
              </div>
              <p className="text-xs text-[var(--text-muted)] leading-relaxed">
                {item.roleInToneops}
              </p>
              <div className="mt-auto pt-1 text-[11px] font-mono-tech text-[var(--text-muted)] truncate">
                {item.sdkSurface}
              </div>
            </div>
          );
        })}
      </div>

      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[var(--border)]">
          <h3 className="font-display text-base font-semibold text-[var(--text)]">
            Live utility console (Mayura, Language ID, Document AI)
          </h3>
          {liveAvailable ? (
            <span className="text-xs font-mono-tech text-[var(--pass)]">
              Connected to live backend
            </span>
          ) : dataMode === "sample" && onSwitchToLive ? (
            <button
              type="button"
              onClick={onSwitchToLive}
              className="text-xs font-semibold text-[#593DB8] dark:text-[#C4B5FD] hover:underline cursor-pointer"
            >
              Switch to Live API to run
            </button>
          ) : (
            <span className="text-xs font-mono-tech text-[var(--fail)]">
              Backend Sarvam key not configured
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
          <input
            type="text"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            aria-label="Test prompt to translate or identify"
            placeholder="Enter a test prompt to translate or identify"
            className="md:col-span-6 px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
          <select
            value={targetLang}
            onChange={(e) => setTargetLang(e.target.value)}
            aria-label="Target language"
            className="md:col-span-3 px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          >
            {LOCALE_OPTIONS.map((loc) => (
              <option key={loc.code} value={loc.code}>
                {loc.label}
              </option>
            ))}
          </select>
          <select
            value={model}
            onChange={(e) => setModel(e.target.value as "mayura:v1" | "sarvam-translate:v1")}
            aria-label="Translation model"
            className="md:col-span-3 px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          >
            <option value="mayura:v1">mayura:v1</option>
            <option value="sarvam-translate:v1">sarvam-translate:v1</option>
          </select>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!liveAvailable || busy !== null}
            onClick={handleTranslate}
            className="px-4 py-2 text-xs font-medium rounded-full bg-[var(--accent)] text-white disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {busy === "translate" ? "Translating..." : "Translate to spoken form"}
          </button>
          <button
            type="button"
            disabled={!liveAvailable || busy !== null}
            onClick={handleIdentify}
            className="px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {busy === "id" ? "Checking..." : "Detect language"}
          </button>
          <button
            type="button"
            disabled={!liveAvailable || busy !== null}
            onClick={handleDocAi}
            className="px-4 py-2 text-xs font-medium rounded-full border border-[var(--border-strong)] bg-[var(--bg)] text-[var(--text)] disabled:opacity-50 cursor-pointer disabled:cursor-not-allowed"
          >
            {busy === "docai" ? "Loading..." : "Check Document AI"}
          </button>
        </div>

        {toolError ? (
          <div
            role="alert"
            className="rounded-lg border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3 py-2 text-xs text-[var(--fail)]"
          >
            {toolError}
          </div>
        ) : null}
        {translateOut ? (
          <div className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text)]">
            <span className="font-medium text-[var(--accent)]">Translated: </span>
            {translateOut}
          </div>
        ) : null}
        {idOut ? (
          <div className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text)]">
            {idOut}
          </div>
        ) : null}
        {docAiOut ? (
          <pre className="rounded-lg border border-[var(--border)] bg-[var(--bg)] p-3 text-[11px] font-mono-tech text-[var(--text)] overflow-x-auto max-h-48">
            {docAiOut}
          </pre>
        ) : null}
      </div>
    </div>
  );
}
