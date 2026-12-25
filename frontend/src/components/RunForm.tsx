"use client";

import { useState } from "react";
import { SAMPLE_SPEAKERS_BY_MODEL } from "@/lib/fixtures";
import type { CreateRunPayload, ModelId } from "@/lib/types";

const PACK_OPTIONS = [
  { id: "banking", label: "Banking" },
  { id: "railways", label: "Railways" },
  { id: "health", label: "Health" },
  { id: "code_switching", label: "Code switching" },
  { id: "expressive", label: "Expressive" },
];

const MODEL_OPTIONS: ModelId[] = ["bulbul:v4-flash", "bulbul:v3"];

export function RunForm({
  onSubmit,
  disabled,
}: {
  onSubmit: (payload: CreateRunPayload) => Promise<void>;
  disabled?: boolean;
}) {
  const [title, setTitle] = useState("Day 1 Hindi and Marathi parity check");
  const [packs, setPacks] = useState<string[]>(["banking", "railways"]);
  const [models, setModels] = useState<ModelId[]>(["bulbul:v4-flash", "bulbul:v3"]);
  const primaryModel = models[0] ?? "bulbul:v4-flash";
  const speakerOptions = SAMPLE_SPEAKERS_BY_MODEL[primaryModel];
  const [speaker, setSpeaker] = useState<string>(speakerOptions[0]);
  const [creditCap, setCreditCap] = useState<number>(80);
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
    if (packs.length === 0) {
      setFormError("Select at least one test pack.");
      return;
    }
    if (models.length === 0) {
      setFormError("Select at least one TTS model.");
      return;
    }
    if (creditCap <= 0 || creditCap > 1000) {
      setFormError("Credit cap must be between 1 and 1,000.");
      return;
    }

    setSubmitting(true);
    try {
      await onSubmit({
        title,
        packs,
        models,
        speaker,
        creditCap,
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="border border-[var(--border)] bg-[var(--surface)] rounded-md p-5 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-[var(--border)]">
        <h3 className="font-display text-base font-semibold text-[var(--text)]">
          Start benchmark run
        </h3>
        <span className="text-xs font-mono-tech text-[var(--text-muted)]">
          Validates model and speaker pair before dispatching
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <label className="block space-y-1 text-sm">
          <span className="text-xs text-[var(--text-muted)]">Run label</span>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-2 text-sm rounded border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          />
        </label>

        <label className="block space-y-1 text-sm">
          <span className="text-xs text-[var(--text-muted)]">
            Speaker ({primaryModel})
          </span>
          <select
            value={speaker}
            onChange={(e) => setSpeaker(e.target.value)}
            className="w-full px-3 py-2 leading-normal text-sm rounded border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
          >
            {speakerOptions.map((sp) => (
              <option key={sp} value={sp}>
                {sp}
              </option>
            ))}
          </select>
        </label>

        <label className="block space-y-1 text-sm">
          <span className="text-xs text-[var(--text-muted)]">Session credit cap</span>
          <input
            type="number"
            min={1}
            max={1000}
            value={creditCap}
            onChange={(e) => setCreditCap(Number(e.target.value))}
            className="w-full px-3 py-2 text-sm rounded border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] font-mono-tech"
          />
        </label>
      </div>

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

        <fieldset className="space-y-1.5">
          <legend className="text-xs text-[var(--text-muted)]">Models</legend>
          <div className="flex flex-wrap gap-2">
            {MODEL_OPTIONS.map((modelId) => (
              <label
                key={modelId}
                className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-mono-tech rounded-full border border-[var(--border)] bg-[var(--bg)] cursor-pointer hover:border-[var(--border-strong)] transition-colors duration-150"
              >
                <input
                  type="checkbox"
                  checked={models.includes(modelId)}
                  onChange={() => toggleModel(modelId)}
                />
                <span>{modelId}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>

      {formError ? (
        <p role="alert" className="text-xs text-[var(--fail)]">
          {formError}
        </p>
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border)]">
        <span className="text-xs text-[var(--text-muted)]">
          Creates a local sample run in Day 1 UI mode.
        </span>
        <button
          type="submit"
          disabled={disabled || submitting}
          className="px-5 py-2 text-sm font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] disabled:opacity-50 transition-colors duration-150"
        >
          {submitting ? "Starting..." : "Run tests"}
        </button>
      </div>
    </form>
  );
}
