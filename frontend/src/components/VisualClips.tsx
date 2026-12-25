"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

export function ScrollProductStage() {
  const [mode, setMode] = useState<"before" | "after">("before");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-medium text-[var(--text-muted)]">
          Live case: BANK-HI-01 (bulbul:v4-flash)
        </span>

        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5">
          <button
            type="button"
            onClick={() => setMode("before")}
            className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
              mode === "before" ? "text-white" : "text-[var(--text-muted)]"
            }`}
          >
            {mode === "before" ? (
              <motion.span
                layoutId="bento-toggle-pill"
                transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                className="absolute inset-0 rounded-full bg-[var(--accent)]"
              />
            ) : null}
            <span className="relative z-10">Before fix</span>
          </button>
          <button
            type="button"
            onClick={() => setMode("after")}
            className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
              mode === "after" ? "text-white" : "text-[var(--text-muted)]"
            }`}
          >
            {mode === "after" ? (
              <motion.span
                layoutId="bento-toggle-pill"
                transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                className="absolute inset-0 rounded-full bg-[var(--accent)]"
              />
            ) : null}
            <span className="relative z-10">After fix</span>
          </button>
        </div>
      </div>

      <AnimatePresence mode="wait">
        {mode === "before" ? (
          <motion.div
            key="bento-before"
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
            className="space-y-3"
          >
            <div className="p-3.5 rounded-xl border border-[var(--border)] bg-[var(--bg)] text-sm">
              Expected: आपका EMI{" "}
              <span className="px-1.5 py-0.5 rounded bg-[var(--fail-bg)] text-[var(--fail)] font-medium">
                ₹1,840
              </span>{" "}
              है, कृपया 5 तारीख तक जमा करें।
            </div>
            <div className="p-3.5 rounded-xl border border-[var(--fail)]/40 bg-[var(--fail-bg)] text-sm font-semibold text-[var(--fail)]">
              Heard (saaras:v4): आपका ईएमआई एक सौ चौरासी रुपये (184) है
            </div>
          </motion.div>
        ) : (
          <motion.div
            key="bento-after"
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
            className="space-y-3"
          >
            <div className="p-3.5 rounded-xl border border-[var(--border)] bg-[var(--bg)] text-sm">
              Sarvam 105B fix: आपका EMI एक हज़ार आठ सौ चालीस रुपये है
            </div>
            <div className="p-3.5 rounded-xl border border-[var(--pass)]/40 bg-[var(--pass-bg)] text-sm font-semibold text-[var(--pass)]">
              Retest heard: आपका ईएमआई एक हज़ार आठ सौ चालीस रुपये है
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-[var(--text-muted)]">
        <span className="tabular-nums">
          {mode === "before" ? "WER 0.27 · Failed entity: emi_amount" : "WER 0.08 · Verified fixed"}
        </span>
        <Link
          href="/runs/run-sample-001"
          className="font-medium text-[var(--accent)] hover:underline"
        >
          Open waveform
        </Link>
      </div>
    </div>
  );
}
