"use client";

import { useEffect, useState } from "react";
import { resolveAudioUrl } from "@/lib/api";
import { SAMPLE_SPEAKERS_BY_MODEL } from "@/lib/fixtures";
import type { CreateRunPayload, ModelId } from "@/lib/types";

export type LauncherMode = "custom" | "packs" | "external";

const PACK_OPTIONS = [
  { id: "banking", label: "Banking" },
  { id: "railways", label: "Railways" },
  { id: "health", label: "Health" },
  { id: "code_switching", label: "Code switching" },
  { id: "expressive", label: "Expressive" },
];

const LOCALE_OPTIONS = [
  { code: "hi-IN", label: "Hindi (hi-IN)" },
  { code: "mr-IN", label: "Marathi (mr-IN)" },
  { code: "en-IN", label: "Indian English (en-IN)" },
  { code: "bn-IN", label: "Bengali (bn-IN)" },
  { code: "gu-IN", label: "Gujarati (gu-IN)" },
  { code: "kn-IN", label: "Kannada (kn-IN)" },
  { code: "ml-IN", label: "Malayalam (ml-IN)" },
  { code: "od-IN", label: "Odia (od-IN)" },
  { code: "pa-IN", label: "Punjabi (pa-IN)" },
  { code: "ta-IN", label: "Tamil (ta-IN)" },
  { code: "te-IN", label: "Telugu (te-IN)" },
];

const MODEL_OPTIONS: Array<{ id: ModelId; label: string }> = [
  { id: "beta-voice", label: "Beta Voice (Early Access)" },
  { id: "bulbul:v4-flash", label: "bulbul:v4-flash" },
  { id: "bulbul:v3", label: "bulbul:v3" },
];

interface ExternalAuditResult {
  source: string;
  audioUrl: string;
  verbatimTranscript: string;
  codemixTranscript: string;
  prama5l: { verdict: string; trustScore: number; primaryAttribution: string };
}

export function RunForm({
  onSubmit,
  disabled,
  dataMode = "live",
  liveAvailable = false,
  hackathonDay = 2,
  maxCreditCap = 160,
  betaVoiceConfigured = false,
  mode,
  onModeChange,
  onSwitchToLive,
}: {
  onSubmit: (payload: CreateRunPayload) => Promise<void>;
  disabled?: boolean;
  dataMode?: "live" | "sample";
  liveAvailable?: boolean;
  hackathonDay?: number;
  maxCreditCap?: number;
  betaVoiceConfigured?: boolean;
  mode?: LauncherMode;
  onModeChange?: (next: LauncherMode) => void;
  onSwitchToLive?: () => void;
}) {
  const [internalMode, setInternalMode] = useState<LauncherMode>("custom");
  const inputMode = mode ?? internalMode;
  const setInputMode = (next: LauncherMode) => {
    setFormError(null);
    setExtError(null);
    if (onModeChange) {
      onModeChange(next);
    } else {
      setInternalMode(next);
    }
  };

  // Custom sentence / packs state
  const [customText, setCustomText] = useState(
    "आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
  );
  const [customLanguage, setCustomLanguage] = useState("hi-IN");
  const [customPack, setCustomPack] = useState("banking");

  const [title, setTitle] = useState("Live custom voice check");
  const [packs, setPacks] = useState<string[]>(["banking"]);
  const [models, setModels] = useState<ModelId[]>(
    betaVoiceConfigured ? ["beta-voice"] : ["bulbul:v4-flash"],
  );
  useEffect(() => {
    if (betaVoiceConfigured) {
      setModels((prev) => (prev.includes("beta-voice") ? prev : ["beta-voice"]));
    }
  }, [betaVoiceConfigured]);
  const primaryModel = models[0] ?? "bulbul:v4-flash";
  const speakerOptions = SAMPLE_SPEAKERS_BY_MODEL[primaryModel];
  const [speaker, setSpeaker] = useState<string>(speakerOptions[0]);
  useEffect(() => {
    if (!speakerOptions.includes(speaker as never)) {
      setSpeaker(speakerOptions[0]);
    }
  }, [speakerOptions, speaker]);
  const [creditCap, setCreditCap] = useState<number>(Math.min(40, maxCreditCap));
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  // External / Custom Agent state
  const [extExpected, setExtExpected] = useState(
    "Your appointment is scheduled for 3/11 at 10:05 AM.",
  );
  const [extLang, setExtLang] = useState("en-IN");
  const [extPack, setExtPack] = useState("banking");
  const [extUrl, setExtUrl] = useState("");
  const [extToken, setExtToken] = useState("");
  const [extBusy, setExtBusy] = useState<"webhook" | "upload" | null>(null);
  const [extError, setExtError] = useState<string | null>(null);
  const [extResult, setExtResult] = useState<ExternalAuditResult | null>(null);

  const togglePack = (packId: string) => {
    setPacks((prev) =>
      prev.includes(packId) ? prev.filter((p) => p !== packId) : [...prev, packId],
    );
  };

  const toggleModel = (modelId: ModelId) => {
    setModels((prev) => {
      const next = prev.includes(modelId)
        ? prev.filter((m) => m !== modelId)
        : [...prev, modelId];
      if (next.length > 0) {
        const allowed = SAMPLE_SPEAKERS_BY_MODEL[next[0]];
        if (!allowed.includes(speaker as never)) {
          setSpeaker(allowed[0]);
        }
      }
      return next;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inputMode === "external") return;
    setFormError(null);
    if (models.length === 0) {
      setFormError("Select at least one TTS model.");
      return;
    }
    if (creditCap <= 0 || creditCap > maxCreditCap) {
      setFormError(`Credit cap must be between 1 and ${maxCreditCap}.`);
      return;
    }
    if (inputMode === "custom") {
      if (!customText.trim()) {
        setFormError("Enter a sentence to synthesize and audit.");
        return;
      }
    } else if (packs.length === 0) {
      setFormError("Select at least one test pack.");
      return;
    }

    setSubmitting(true);
    try {
      if (inputMode === "custom") {
        await onSubmit({
          title: title.trim() || `Custom ${customLanguage} check`,
          packs: [],
          models,
          speaker,
          creditCap,
          languages: [customLanguage],
          maxCases: 1,
          customCases: [
            {
              text: customText.trim(),
              language: customLanguage,
              pack: customPack,
            },
          ],
        });
      } else {
        await onSubmit({
          title: title.trim() || "Benchmark pack check",
          packs,
          models,
          speaker,
          creditCap,
          languages: [customLanguage],
          maxCases: 3,
        });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleExternalWebhook = async () => {
    setExtError(null);
    setExtResult(null);
    setExtBusy("webhook");
    try {
      const res = await fetch("/api/v1/audit-webhook", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          url: extUrl.trim(),
          expectedText: extExpected.trim(),
          language: extLang,
          pack: extPack,
          authToken: extToken || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `Webhook audit failed (${res.status})`);
      setExtResult(data as ExternalAuditResult);
    } catch (err) {
      setExtError(err instanceof Error ? err.message : "Webhook audit failed.");
    } finally {
      setExtBusy(null);
    }
  };

  const handleExternalAudioUpload = async (file: File) => {
    setExtError(null);
    setExtResult(null);
    setExtBusy("upload");
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("expectedText", extExpected.trim());
      fd.append("language", extLang);
      fd.append("pack", extPack);
      const res = await fetch("/api/v1/audit-audio", { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `Audio audit failed (${res.status})`);
      setExtResult(data as ExternalAuditResult);
    } catch (err) {
      setExtError(err instanceof Error ? err.message : "Audio audit failed.");
    } finally {
      setExtBusy(null);
    }
  };

  const modeTabs: Array<{ id: LauncherMode; label: string }> = [
    { id: "custom", label: "Custom sentence" },
    { id: "packs", label: "Benchmark packs" },
    { id: "external", label: "External / Custom Agent" },
  ];

  const externalReady = liveAvailable;

  return (
    <div className="border border-[var(--border)] bg-[var(--surface)] rounded-2xl p-5 sm:p-6 space-y-5 shadow-sm">
      {/* Unified 3-way test mode selector */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border)]">
        <div
          role="tablist"
          aria-label="Voice test mode"
          className="inline-flex flex-wrap items-center gap-1 rounded-2xl sm:rounded-full border border-[var(--border)] bg-[var(--bg)] p-1 text-xs"
        >
          {modeTabs.map((tabItem) => {
            const active = inputMode === tabItem.id;
            return (
              <button
                key={tabItem.id}
                id={`launcher-tab-${tabItem.id}`}
                type="button"
                role="tab"
                aria-selected={active}
                aria-controls={`launcher-panel-${tabItem.id}`}
                onClick={() => setInputMode(tabItem.id)}
                className={`px-3.5 py-1.5 rounded-full font-medium transition-colors duration-150 whitespace-nowrap cursor-pointer ${
                  active
                    ? "bg-[var(--accent)] text-white shadow-sm"
                    : "text-[var(--text-muted)] hover:text-[var(--text)]"
                }`}
              >
                {tabItem.label}
              </button>
            );
          })}
        </div>

        <span className="text-xs font-mono-tech text-[var(--text-muted)]">
          {dataMode === "live"
            ? liveAvailable
              ? `Live Sarvam API · Day ${hackathonDay} cap ${maxCreditCap} cr`
              : "Live backend key not configured"
            : "Showcase preview mode"}
        </span>
      </div>

      {inputMode === "external" ? (
        <div
          id="launcher-panel-external"
          role="tabpanel"
          aria-labelledby="launcher-tab-external"
          className="space-y-4"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1 max-w-2xl">
              <h3 className="text-sm font-semibold text-[var(--text)]">
                Audit your own voice agent (BYO webhook or audio)
              </h3>
              <p className="text-xs text-[var(--text-muted)] leading-relaxed">
                Send your expected script to any HTTPS TTS webhook or upload a recorded clip to run
                dual STT transcription and the PRAMA-5L safety check. Credentials stay memory-only,
                with SSRF protection and a 10 MB upload cap.
              </p>
            </div>
            {!externalReady && dataMode === "sample" && onSwitchToLive ? (
              <button
                type="button"
                onClick={onSwitchToLive}
                className="shrink-0 px-3.5 py-1.5 text-xs font-semibold rounded-full border border-[var(--accent)]/50 bg-[var(--accent-soft)] text-[#593DB8] dark:text-[#C4B5FD] hover:opacity-90 transition-opacity cursor-pointer"
              >
                Switch to Live API
              </button>
            ) : !externalReady && dataMode === "live" ? (
              <span className="shrink-0 px-3 py-1 text-[11px] font-medium rounded-full border border-[var(--fail)]/35 bg-[var(--fail-bg)] text-[var(--fail)]">
                Server API key missing
              </span>
            ) : null}
          </div>

          <div className="space-y-3">
            <label className="block space-y-1.5 text-sm">
              <span className="text-xs text-[var(--text-muted)]">
                Expected sentence the agent should speak
              </span>
              <textarea
                rows={2}
                value={extExpected}
                onChange={(e) => setExtExpected(e.target.value)}
                placeholder="Expected sentence the agent should speak..."
                className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/40"
              />
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <label className="block space-y-1 text-sm">
                <span className="text-xs text-[var(--text-muted)]">Language</span>
                <select
                  value={extLang}
                  onChange={(e) => setExtLang(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                >
                  {LOCALE_OPTIONS.map((loc) => (
                    <option key={loc.code} value={loc.code}>
                      {loc.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="block space-y-1 text-sm">
                <span className="text-xs text-[var(--text-muted)]">Domain pack</span>
                <select
                  value={extPack}
                  onChange={(e) => setExtPack(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                >
                  {PACK_OPTIONS.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 pt-1">
            {/* Path A: HTTPS Webhook */}
            <div className="lg:col-span-7 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 flex flex-col gap-3">
              <div className="text-xs font-semibold text-[var(--text)]">
                Option A · Test HTTPS webhook
              </div>
              <input
                type="url"
                value={extUrl}
                onChange={(e) => setExtUrl(e.target.value)}
                aria-label="External agent HTTPS webhook URL"
                placeholder="https://your-agent.example.com/tts"
                className="w-full px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              />
              <input
                type="password"
                value={extToken}
                onChange={(e) => setExtToken(e.target.value)}
                aria-label="Optional Bearer token or API key"
                placeholder="Optional Bearer / API key (memory-only, never saved)"
                className="w-full px-3 py-2 text-xs rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--text)]"
              />
              <div className="mt-auto pt-1 flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] text-[var(--text-muted)]">
                  {externalReady
                    ? "SSRF-guarded POST to your endpoint."
                    : dataMode === "live"
                      ? "Backend Sarvam key required."
                      : "Requires Live API backend."}
                </span>
                <button
                  type="button"
                  disabled={!externalReady || extBusy !== null || !extUrl.trim() || !extExpected.trim()}
                  onClick={() => void handleExternalWebhook()}
                  className="pixgro-cta px-4 py-2 text-xs font-semibold rounded-full text-white disabled:opacity-50 disabled:shadow-none disabled:transform-none cursor-pointer disabled:cursor-not-allowed"
                >
                  {extBusy === "webhook" ? "Auditing..." : "Test External API"}
                </button>
              </div>
            </div>

            {/* Path B: Upload Audio */}
            <div className="lg:col-span-5 rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg)] p-4 flex flex-col justify-between gap-3">
              <div className="space-y-1">
                <div className="text-xs font-semibold text-[var(--text)]">
                  Option B · Upload agent audio
                </div>
                <p className="text-[11px] text-[var(--text-muted)] leading-relaxed">
                  Already have a clip from Twilio, LiveKit, ElevenLabs, or any custom stack? Drop a
                  WAV, MP3, or WebM file (max 10 MB) to audit it directly.
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <span className="text-[11px] text-[var(--text-muted)]">
                  {extBusy === "upload"
                    ? "Uploading and auditing..."
                    : externalReady
                      ? "WAV / MP3 / WebM"
                      : dataMode === "live"
                        ? "Backend Sarvam key required."
                        : "Requires Live API backend."}
                </span>
                <label
                  className={`inline-flex items-center justify-center px-4 py-2 text-xs font-semibold rounded-full border border-[var(--border-strong)] bg-[var(--surface)] text-[var(--text)] transition-colors focus-within:ring-2 focus-within:ring-[var(--accent)] focus-within:ring-offset-2 ${
                    !externalReady || extBusy !== null || !extExpected.trim()
                      ? "opacity-50 cursor-not-allowed"
                      : "cursor-pointer hover:border-[var(--accent)]"
                  }`}
                >
                  {extBusy === "upload" ? "Auditing..." : "Upload Audio File"}
                  <input
                    type="file"
                    accept="audio/*"
                    disabled={!externalReady || extBusy !== null || !extExpected.trim()}
                    className="sr-only"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      e.target.value = "";
                      if (f) void handleExternalAudioUpload(f);
                    }}
                  />
                </label>
              </div>
            </div>
          </div>

          {extError ? (
            <div
              role="alert"
              className="rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] px-3.5 py-2.5 text-xs text-[var(--fail)]"
            >
              {extError}
            </div>
          ) : null}

          {extResult ? (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 space-y-2.5 text-xs">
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
                <strong className="text-[var(--text)]">Verbatim:</strong>{" "}
                {extResult.verbatimTranscript}
              </div>
              <div className="text-[var(--text-muted)]">
                <strong className="text-[var(--text)]">Codemix:</strong>{" "}
                {extResult.codemixTranscript}
              </div>
            </div>
          ) : null}
        </div>
      ) : (
        <form
          id={`launcher-panel-${inputMode}`}
          role="tabpanel"
          aria-labelledby={`launcher-tab-${inputMode}`}
          onSubmit={handleSubmit}
          className="space-y-4"
        >
          {inputMode === "custom" ? (
            <div className="space-y-3">
              <label className="block space-y-1.5 text-sm">
                <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
                  <span>
                    Sentence to speak and audit (auto-checks ₹ amounts, PNRs, and dosages)
                  </span>
                  <span className="font-mono-tech tabular-nums">{customText.length}/500</span>
                </div>
                <textarea
                  rows={3}
                  maxLength={500}
                  value={customText}
                  onChange={(e) => setCustomText(e.target.value)}
                  placeholder="Type any Hindi, Marathi, English, or code-mixed sentence..."
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]/40"
                />
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block space-y-1 text-sm">
                  <span className="text-xs text-[var(--text-muted)]">Language</span>
                  <select
                    value={customLanguage}
                    onChange={(e) => setCustomLanguage(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                  >
                    {LOCALE_OPTIONS.map((loc) => (
                      <option key={loc.code} value={loc.code}>
                        {loc.label}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="block space-y-1 text-sm">
                  <span className="text-xs text-[var(--text-muted)]">Domain tag</span>
                  <select
                    value={customPack}
                    onChange={(e) => setCustomPack(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                  >
                    {PACK_OPTIONS.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <fieldset className="space-y-1.5">
                <legend className="text-xs text-[var(--text-muted)]">Test packs</legend>
                <div className="flex flex-wrap gap-2">
                  {PACK_OPTIONS.map((pack) => {
                    const checked = packs.includes(pack.id);
                    return (
                      <label
                        key={pack.id}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-full border cursor-pointer transition-colors duration-150 ${
                          checked
                            ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--text)] font-medium"
                            : "border-[var(--border)] bg-[var(--bg)] text-[var(--text-muted)] hover:border-[var(--border-strong)]"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => togglePack(pack.id)}
                          className="accent-[var(--accent)]"
                        />
                        <span>{pack.label}</span>
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              <label className="block space-y-1 text-sm">
                <span className="text-xs text-[var(--text-muted)]">Target locale</span>
                <select
                  value={customLanguage}
                  onChange={(e) => setCustomLanguage(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                >
                  {LOCALE_OPTIONS.map((loc) => (
                    <option key={loc.code} value={loc.code}>
                      {loc.label}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-1">
            <label className="block space-y-1 text-sm">
              <span className="text-xs text-[var(--text-muted)]">Run label</span>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
              />
            </label>

            <label className="block space-y-1 text-sm">
              <span className="text-xs text-[var(--text-muted)]">
                Speaker ({primaryModel})
              </span>
              <select
                value={speaker}
                onChange={(e) => setSpeaker(e.target.value)}
                className="w-full px-3 py-2 leading-normal text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
              >
                {speakerOptions.map((sp) => (
                  <option key={sp} value={sp}>
                    {sp}
                  </option>
                ))}
              </select>
            </label>

            <label className="block space-y-1 text-sm">
              <span className="text-xs text-[var(--text-muted)]">Run credit cap</span>
              <input
                type="number"
                min={1}
                max={maxCreditCap}
                value={creditCap}
                onChange={(e) => setCreditCap(Number(e.target.value))}
                className="w-full px-3 py-2 text-sm rounded-lg border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] font-mono-tech"
              />
            </label>
          </div>

          <fieldset className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <legend className="text-xs text-[var(--text-muted)]">TTS Model</legend>
              <button
                type="button"
                onClick={() =>
                  setModels(
                    betaVoiceConfigured
                      ? ["beta-voice", "bulbul:v4-flash"]
                      : ["bulbul:v4-flash", "bulbul:v3"],
                  )
                }
                className="px-3 py-1 rounded-full text-[11px] font-medium border border-[var(--accent)]/35 bg-[var(--accent-soft)] text-[var(--accent)] dark:text-[#C4B5FD] hover:opacity-90 transition-opacity cursor-pointer"
              >
                {betaVoiceConfigured
                  ? "A/B preset: Beta Voice vs v4-flash"
                  : "A/B preset: v4-flash vs v3"}
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {MODEL_OPTIONS.map((opt) => {
                const lockedBeta =
                  opt.id === "beta-voice" && dataMode === "live" && !betaVoiceConfigured;
                const checked = models.includes(opt.id);
                return (
                  <label
                    key={opt.id}
                    title={
                      lockedBeta
                        ? "Set TONEOPS_BETA_TTS_MODEL on the backend to enable Beta Voice."
                        : undefined
                    }
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-mono-tech rounded-full border transition-colors duration-150 ${
                      lockedBeta
                        ? "opacity-55 cursor-not-allowed border-[var(--border)] bg-[var(--bg)] text-[var(--text-muted)]"
                        : checked
                          ? "cursor-pointer border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--text)] font-medium"
                          : "cursor-pointer border-[var(--border)] bg-[var(--bg)] text-[var(--text-muted)] hover:border-[var(--border-strong)]"
                    }`}
                  >
                    <input
                      type="checkbox"
                      disabled={lockedBeta}
                      checked={checked}
                      onChange={() => toggleModel(opt.id)}
                      className="accent-[var(--accent)]"
                    />
                    <span>{opt.label}</span>
                  </label>
                );
              })}
            </div>
            {dataMode === "live" && !betaVoiceConfigured ? (
              <p className="text-[11px] text-[var(--text-muted)]">
                Beta Voice is unlocked automatically once TONEOPS_BETA_TTS_MODEL is set on the
                backend.
              </p>
            ) : null}
          </fieldset>

          {formError ? (
            <p role="alert" className="text-xs text-[var(--fail)]">
              {formError}
            </p>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-[var(--border)]">
            <span className="text-xs text-[var(--text-muted)]">
              {inputMode === "custom"
                ? "Estimated spend: ~0.25 cr (1 Bulbul TTS + 2 Saaras STT passes)."
                : "Runs up to 3 cases from selected packs under your credit cap."}
            </span>
            <button
              type="submit"
              disabled={disabled || submitting}
              className="pixgro-cta px-6 py-2.5 text-sm font-semibold rounded-full text-white disabled:opacity-50 disabled:shadow-none disabled:transform-none cursor-pointer"
            >
              {submitting
                ? "Synthesizing..."
                : inputMode === "custom"
                  ? "Synthesize & Audit"
                  : "Run Benchmark Pack"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
