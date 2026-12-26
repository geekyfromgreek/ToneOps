"use client";

import { useEffect, useState } from "react";
import { SAMPLE_SPEAKERS_BY_MODEL } from "@/lib/fixtures";
import type { CreateRunPayload, ModelId } from "@/lib/types";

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

export function RunForm({
  onSubmit,
  disabled,
  dataMode = "live",
  hackathonDay = 2,
  maxCreditCap = 160,
  betaVoiceConfigured = false,
}: {
  onSubmit: (payload: CreateRunPayload) => Promise<void>;
  disabled?: boolean;
  dataMode?: "live" | "sample";
  hackathonDay?: number;
  maxCreditCap?: number;
  betaVoiceConfigured?: boolean;
}) {
  const [inputMode, setInputMode] = useState<"custom" | "packs">("custom");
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
  const [creditCap, setCreditCap] = useState<number>(Math.min(40, maxCreditCap));
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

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

  return (
    <form
      onSubmit={handleSubmit}
      className="border border-[var(--border)] bg-[var(--surface)] rounded-2xl p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border)]">
        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setInputMode("custom")}
            className={`px-3.5 py-1 rounded-full font-medium transition-colors duration-150 ${
              inputMode === "custom"
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-muted)] hover:text-[var(--text)]"
            }`}
          >
            Custom sentence
          </button>
          <button
            type="button"
            onClick={() => setInputMode("packs")}
            className={`px-3.5 py-1 rounded-full font-medium transition-colors duration-150 ${
              inputMode === "packs"
                ? "bg-[var(--text)] text-[var(--bg)]"
                : "text-[var(--text-muted)] hover:text-[var(--text)]"
            }`}
          >
            Benchmark packs
          </button>
        </div>
        <span className="text-xs font-mono-tech text-[var(--text-muted)]">
          {dataMode === "live"
            ? `Live Sarvam API · Day ${hackathonDay} cap ${maxCreditCap} cr`
            : "Sample preview mode"}
        </span>
      </div>

      {inputMode === "custom" ? (
        <div className="space-y-3">
          <label className="block space-y-1.5 text-sm">
            <div className="flex items-center justify-between text-xs text-[var(--text-muted)]">
              <span>Sentence to speak and audit (auto-checks ₹ amounts, PNRs, and dosages)</span>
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
              {PACK_OPTIONS.map((pack) => (
                <label
                  key={pack.id}
                  className="inline-flex items-center gap-1.5 px-3 py-1 text-xs rounded-full border border-[var(--border)] bg-[var(--bg)] cursor-pointer hover:border-[var(--border-strong)] transition-colors duration-150"
                >
                  <input
                    type="checkbox"
                    checked={packs.includes(pack.id)}
                    onChange={() => togglePack(pack.id)}
                  />
                  <span>{pack.label}</span>
                </label>
              ))}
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

      <fieldset className="space-y-1.5">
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
            className="text-xs font-medium text-[var(--accent)] hover:underline"
          >
            {betaVoiceConfigured
              ? "A/B preset: Beta Voice vs v4-flash"
              : "A/B preset: v4-flash vs v3"}
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          {MODEL_OPTIONS.map((opt) => {
            const lockedBeta = opt.id === "beta-voice" && dataMode === "live" && !betaVoiceConfigured;
            return (
              <label
                key={opt.id}
                title={
                  lockedBeta
                    ? "Set TONEOPS_BETA_TTS_MODEL on the backend to enable Beta Voice."
                    : undefined
                }
                className={`inline-flex items-center gap-1.5 px-3 py-1 text-xs font-mono-tech rounded-full border border-[var(--border)] bg-[var(--bg)] transition-colors duration-150 ${
                  lockedBeta
                    ? "opacity-55 cursor-not-allowed"
                    : "cursor-pointer hover:border-[var(--border-strong)]"
                }`}
              >
                <input
                  type="checkbox"
                  disabled={lockedBeta}
                  checked={models.includes(opt.id)}
                  onChange={() => toggleModel(opt.id)}
                />
                <span>{opt.label}</span>
              </label>
            );
          })}
        </div>
        {dataMode === "live" && !betaVoiceConfigured ? (
          <p className="text-[11px] text-[var(--text-muted)]">
            Beta Voice is unlocked automatically once TONEOPS_BETA_TTS_MODEL is set on the backend.
          </p>
        ) : null}
      </fieldset>

      {formError ? (
        <p role="alert" className="text-xs text-[var(--fail)]">
          {formError}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border)]">
        <span className="text-xs text-[var(--text-muted)]">
          {inputMode === "custom"
            ? "Estimated spend: ~0.25 cr (1 Bulbul TTS + 2 Saaras STT passes)."
            : "Runs up to 3 cases from selected packs under your credit cap."}
        </span>
        <button
          type="submit"
          disabled={disabled || submitting}
          className="px-5 py-2 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] disabled:opacity-50 transition-colors duration-150"
        >
          {submitting
            ? "Synthesizing..."
            : inputMode === "custom"
              ? "Synthesize & Audit"
              : "Run tests"}
        </button>
      </div>
    </form>
  );
}
