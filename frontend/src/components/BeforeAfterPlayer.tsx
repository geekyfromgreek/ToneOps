"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { fixOutcomeBadge } from "@/components/StatusPill";
import type { FixAttempt } from "@/lib/types";

interface BeforeAfterPlayerProps {
  fixAttempt: FixAttempt;
  beforeWer: number;
  activeTrack: "before" | "after";
  onSelectTrack: (track: "before" | "after") => void;
}

export function BeforeAfterPlayer({
  fixAttempt,
  beforeWer,
  activeTrack,
  onSelectTrack,
}: BeforeAfterPlayerProps) {
  const [showMethodNote, setShowMethodNote] = useState(true);
  const badge = fixOutcomeBadge(fixAttempt.outcome);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
      className="border border-[var(--border)] bg-[var(--surface)] rounded-[26px] p-4 sm:p-6 space-y-4 min-w-0"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="font-display text-base font-semibold text-[var(--text)]">
            Before and after fix comparison
          </h2>
          <span
            className={`inline-flex items-center px-2.5 py-0.5 text-xs font-mono-tech font-medium rounded-full border ${
              badge.kind === "pass"
                ? "text-[var(--pass)] bg-[var(--pass-bg)] border-[var(--pass)]/30"
                : badge.kind === "fail"
                  ? "text-[var(--fail)] bg-[var(--fail-bg)] border-[var(--fail)]/30"
                  : "text-[var(--review)] bg-[var(--review-bg)] border-[var(--review)]/30"
            }`}
          >
            {badge.text}
          </span>
          <span className="text-xs font-mono-tech text-[var(--text-muted)]">
            WER: {beforeWer.toFixed(2)} to {fixAttempt.afterWer.toFixed(2)}
          </span>
        </div>

        <div
          role="group"
          aria-label="Select before or after fix audio"
          className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5"
        >
          <button
            type="button"
            aria-pressed={activeTrack === "before"}
            onClick={() => onSelectTrack("before")}
            className={`px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 cursor-pointer ${
              activeTrack === "before"
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-muted)] hover:text-[var(--text)]"
            }`}
          >
            Before fix
          </button>
          <button
            type="button"
            aria-pressed={activeTrack === "after"}
            onClick={() => onSelectTrack("after")}
            className={`px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 cursor-pointer ${
              activeTrack === "after"
                ? "bg-[var(--accent)] text-white"
                : "text-[var(--text-muted)] hover:text-[var(--text)]"
            }`}
          >
            After fix
          </button>
        </div>
      </div>

      {showMethodNote ? (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)] bg-[var(--surface-subtle)] px-3.5 py-2.5 rounded-xl">
          <span>
            Method: <strong className="text-[var(--text)]">{fixAttempt.method}</strong>. {fixAttempt.proposalNote}
          </span>
          <button
            type="button"
            onClick={() => setShowMethodNote(false)}
            className="text-xs font-medium underline hover:text-[var(--text)] cursor-pointer"
          >
            Hide note
          </button>
        </div>
      ) : (
        <div>
          <button
            type="button"
            onClick={() => setShowMethodNote(true)}
            className="text-xs font-medium text-[var(--accent)] dark:text-[#C4B5FD] hover:underline cursor-pointer"
          >
            Show method note
          </button>
        </div>
      )}

      <AnimatePresence mode="wait">
        {activeTrack === "before" ? (
          <motion.div
            key="before"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="border border-[var(--border)] bg-[var(--bg)] rounded-xl p-3.5 space-y-1.5"
          >
            <div className="text-xs text-[var(--text-muted)]">Original input sent to TTS</div>
            <p className="text-sm text-[var(--text)]">{fixAttempt.beforeText}</p>
          </motion.div>
        ) : (
          <motion.div
            key="after"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="border border-[var(--pass)]/40 bg-[var(--pass-bg)] rounded-xl p-3.5 space-y-2"
          >
            <div>
              <div className="text-xs text-[var(--text-muted)]">Rewritten input sent on retest</div>
              <p className="text-sm font-medium text-[var(--text)]">{fixAttempt.afterText}</p>
            </div>
            <div>
              <div className="text-xs text-[var(--text-muted)]">Heard after fix (saaras:v4 verbatim)</div>
              <p className="text-sm text-[var(--pass)] font-medium">{fixAttempt.afterHeardTranscript}</p>
            </div>
            <p className="text-[11px] text-[var(--text-muted)] pt-1 border-t border-[var(--pass)]/20">
              Need a durable system fix? Use <strong className="text-[var(--text)]">Get Remediation Plan</strong> below to copy or download the implementation-ready <code className="font-mono">.md</code> playbook and internal model-level RFC.
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
