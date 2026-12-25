"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";

export function ScrollProductStage() {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start 0.9", "center 0.55"],
  });
  const scale = useTransform(scrollYProgress, [0, 1], [0.94, 1]);
  const [mode, setMode] = useState<"before" | "after">("before");

  return (
    <div ref={stageRef} className="py-2">
      <motion.div
        style={{ scale }}
        className="border border-[var(--border)] bg-[var(--surface)] rounded-xl overflow-hidden shadow-2xl"
      >
        <div className="px-4 py-3 border-b border-[var(--border)] bg-[var(--surface-subtle)] flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <img
              src="/images/toneops-logo.svg"
              alt="ToneOps logo"
              width={20}
              height={20}
              className="w-5 h-5 rounded"
            />
            <span className="text-xs font-mono-tech text-[var(--text)]">
              Inspector preview | BANK-HI-01
            </span>
          </div>

          <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--bg)] p-0.5">
            <button
              type="button"
              onClick={() => setMode("before")}
              className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                mode === "before" ? "text-[var(--text)]" : "text-[var(--text-muted)]"
              }`}
            >
              {mode === "before" ? (
                <motion.span
                  layoutId="stage-toggle-pill"
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                />
              ) : null}
              <span className="relative z-10">Before fix</span>
            </button>
            <button
              type="button"
              onClick={() => setMode("after")}
              className={`relative px-3 py-1 text-xs font-medium rounded-full transition-colors duration-150 ${
                mode === "after" ? "text-[var(--text)]" : "text-[var(--text-muted)]"
              }`}
            >
              {mode === "after" ? (
                <motion.span
                  layoutId="stage-toggle-pill"
                  transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                  className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                />
              ) : null}
              <span className="relative z-10">After fix</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12">
          <div className="lg:col-span-5 relative min-h-[220px] border-b lg:border-b-0 lg:border-r border-[var(--border)] overflow-hidden">
            <img
              src={mode === "before" ? "/images/feature-mic.jpg" : "/images/feature-console.jpg"}
              alt="Voice recording and calibration studio"
              className="w-full h-full object-cover"
            />
            <div className="absolute bottom-3 left-3 right-3 rounded border border-white/15 bg-[#0B0B0D]/90 px-3 py-2 flex items-center justify-between text-xs font-mono-tech text-[#F2F4F8]">
              <span>bulbul:v4-flash | hi-IN</span>
              <span className={mode === "before" ? "text-[#FF6B63]" : "text-[#34D399]"}>
                {mode === "before" ? "WER 0.27" : "WER 0.08"}
              </span>
            </div>
          </div>

          <div className="lg:col-span-7 p-5 md:p-6 flex flex-col justify-between space-y-5">
            <AnimatePresence mode="wait">
              {mode === "before" ? (
                <motion.div
                  key="stage-before"
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: "easeOut" }}
                  className="space-y-4"
                >
                  <div className="space-y-1">
                    <div className="text-xs font-mono-tech text-[var(--text-muted)]">
                      Expected text
                    </div>
                    <div className="text-lg font-medium text-[var(--text)]">
                      आपका EMI{" "}
                      <span className="px-2 py-0.5 rounded bg-[var(--fail-bg)] text-[var(--fail)]">
                        ₹1,840
                      </span>{" "}
                      है, कृपया 5 तारीख तक जमा करें।
                    </div>
                  </div>

                  <div className="p-3.5 rounded border border-[var(--fail)]/40 bg-[var(--fail-bg)] space-y-1">
                    <div className="text-xs font-mono-tech text-[var(--fail)]">
                      Heard by saaras:v4 verbatim (0.85s - 1.58s)
                    </div>
                    <div className="text-base font-semibold text-[var(--fail)]">
                      आपका ईएमआई एक सौ चौरासी रुपये (184) है
                    </div>
                  </div>
                </motion.div>
              ) : (
                <motion.div
                  key="stage-after"
                  initial={{ opacity: 0, y: 4 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -4 }}
                  transition={{ duration: 0.18, ease: "easeOut" }}
                  className="space-y-4"
                >
                  <div className="space-y-1">
                    <div className="text-xs font-mono-tech text-[var(--text-muted)]">
                      Repaired by Sarvam 105B
                    </div>
                    <div className="text-lg font-medium text-[var(--text)]">
                      आपका EMI एक हज़ार आठ सौ चालीस रुपये है, कृपया 5 तारीख तक जमा करें।
                    </div>
                  </div>

                  <div className="p-3.5 rounded border border-[var(--pass)]/40 bg-[var(--pass-bg)] space-y-1">
                    <div className="text-xs font-mono-tech text-[var(--pass)]">
                      Retest heard by saaras:v4 verbatim
                    </div>
                    <div className="text-base font-semibold text-[var(--pass)]">
                      आपका ईएमआई एक हज़ार आठ सौ चालीस रुपये है
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            <div className="pt-3 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs font-mono-tech text-[var(--text-muted)]">
                {mode === "before"
                  ? "Failed field: emi_amount | Trailing zero dropped"
                  : "Outcome: Fixed | 1 retry within credit cap"}
              </span>
              <Link
                href="/runs/run-sample-001"
                className="px-4 py-1.5 text-xs font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150"
              >
                Open full waveform
              </Link>
            </div>
          </div>
        </div>
      </motion.div>
    </div>
  );
}
