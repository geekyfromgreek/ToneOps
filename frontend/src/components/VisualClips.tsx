"use client";

import { motion, useScroll, useTransform } from "motion/react";
import { useEffect, useRef, useState } from "react";

const BAR_HEIGHTS = [
  24, 42, 68, 34, 52, 86, 94, 48, 32, 62, 74, 40, 28, 56, 70, 38, 64, 46, 26, 52, 68, 36, 22, 44,
];

const PIPELINE_NODES = [
  { id: "01", label: "Prompt", sub: "₹1,840 | hi-IN" },
  { id: "02", label: "Bulbul TTS", sub: "Speech wave" },
  { id: "03", label: "Saaras v4", sub: "Verbatim + Codemix" },
  { id: "04", label: "Entity Guard", sub: "184 != 1,840" },
  { id: "05", label: "Sarvam 105B", sub: "Repair + Proof" },
];

export function WaveformScanClip() {
  const [scanIndex, setScanIndex] = useState(0);

  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;
    const id = window.setInterval(() => {
      setScanIndex((prev) => (prev + 1) % BAR_HEIGHTS.length);
    }, 170);
    return () => window.clearInterval(id);
  }, []);

  const inFailureZone = scanIndex >= 5 && scanIndex <= 8;

  return (
    <div className="border border-[var(--border)] bg-[#0E0E12] rounded-md p-4 space-y-3 text-[#F2F4F8]">
      <div className="flex items-center justify-between gap-2 text-xs font-mono-tech text-[#9BA3B4]">
        <span>Live acoustic audit clip</span>
        <span className={inFailureZone ? "text-[#FF6B63]" : "text-[#34D399]"}>
          {inFailureZone ? "Mismatch at 0.85s: ₹1,840 -> 184" : "Auditing speech frames"}
        </span>
      </div>

      <div className="relative h-20 flex items-end justify-between gap-1 px-2 py-2 rounded bg-[#09090B] border border-white/10">
        {BAR_HEIGHTS.map((height, idx) => {
          const isFault = idx >= 5 && idx <= 8;
          const isActive = idx === scanIndex;
          return (
            <motion.div
              key={idx}
              animate={{
                height: `${isActive ? Math.min(100, height + 10) : height}%`,
                opacity: isActive ? 1 : isFault ? 0.88 : 0.42,
              }}
              transition={{ duration: 0.15, ease: "easeOut" }}
              className={`flex-1 rounded-xs ${
                isFault ? "bg-[#FF6B63]" : isActive ? "bg-[#FF5E00]" : "bg-white/40"
              }`}
            />
          );
        })}
      </div>

      <div className="flex items-center justify-between text-xs font-mono-tech">
        <span className="text-[#9BA3B4]">Expected: ₹1,840</span>
        <span className="text-[#FF6B63]">Heard: 184 रुपये</span>
      </div>
    </div>
  );
}

export function RepairConvergenceClip() {
  const [phase, setPhase] = useState<"before" | "after">("before");

  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;
    const id = window.setInterval(() => {
      setPhase((p) => (p === "before" ? "after" : "before"));
    }, 2300);
    return () => window.clearInterval(id);
  }, []);

  const beforeHeights = [30, 88, 20, 92, 24, 78, 18, 95, 22, 64, 34, 82, 26, 70, 22, 54];
  const afterHeights = [38, 52, 66, 74, 68, 54, 46, 58, 70, 76, 68, 56, 48, 54, 44, 36];
  const heights = phase === "before" ? beforeHeights : afterHeights;

  return (
    <div className="border border-[var(--border)] bg-[#0E0E12] rounded-md p-4 space-y-3 text-[#F2F4F8]">
      <div className="flex items-center justify-between gap-2 text-xs font-mono-tech">
        <span className="text-[#9BA3B4]">Pronunciation repair loop</span>
        <span className={phase === "before" ? "text-[#FF6B63]" : "text-[#34D399]"}>
          {phase === "before" ? "Before fix | WER 0.27" : "After 105B fix | WER 0.08"}
        </span>
      </div>

      <div className="h-20 flex items-center justify-between gap-1.5 px-3 rounded bg-[#09090B] border border-white/10">
        {heights.map((h, idx) => (
          <motion.div
            key={idx}
            animate={{ height: `${h}%` }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className={`flex-1 rounded-full ${
              phase === "before" ? "bg-[#FF6B63]/85" : "bg-[#FF5E00]"
            }`}
          />
        ))}
      </div>

      <div className="flex items-center justify-between gap-2 text-xs font-mono-tech text-[#9BA3B4]">
        <span className="truncate">
          {phase === "before"
            ? "Input: ₹1,840"
            : "Rewrite: एक हज़ार आठ सौ चालीस रुपये"}
        </span>
        <span className="text-white shrink-0">{phase === "before" ? "Failed" : "Verified"}</span>
      </div>
    </div>
  );
}

export function ScrollExpandingStage() {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: stageRef,
    offset: ["start 0.9", "center 0.5"],
  });
  const scale = useTransform(scrollYProgress, [0, 1], [0.92, 1]);
  const [activeNode, setActiveNode] = useState(0);

  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;
    const id = window.setInterval(() => {
      setActiveNode((n) => (n + 1) % PIPELINE_NODES.length);
    }, 1400);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div ref={stageRef} className="py-2">
      <motion.div
        style={{ scale }}
        className="border border-[var(--border)] bg-[#0E0E12] rounded-xl p-5 md:p-8 text-[#F2F4F8] space-y-6"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-white/10">
          <div className="flex items-center gap-2.5">
            <img
              src="/images/toneops-logo.svg"
              alt="ToneOps emblem"
              width={22}
              height={22}
              className="w-5 h-5 rounded"
            />
            <span className="font-display text-base md:text-lg font-semibold">
              Live Verification Pipeline
            </span>
          </div>
          <span className="text-xs font-mono-tech text-[#FF5E00]">
            Continuous signal-to-entity loop
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {PIPELINE_NODES.map((node, idx) => {
            const active = idx === activeNode;
            return (
              <div
                key={node.id}
                className={`rounded-md p-3.5 border transition-colors duration-200 ${
                  active
                    ? "border-[#FF5E00] bg-[#FF5E00]/12"
                    : "border-white/10 bg-[#14151B]"
                }`}
              >
                <div className="flex items-center justify-between text-xs font-mono-tech">
                  <span className={active ? "text-[#FF5E00]" : "text-[#9BA3B4]"}>{node.id}</span>
                  <span
                    className={`w-2 h-2 rounded-full ${
                      active ? "bg-[#FF5E00]" : "bg-white/20"
                    }`}
                  />
                </div>
                <div className="mt-2 font-display text-base font-semibold text-white">
                  {node.label}
                </div>
                <div className="mt-1 text-xs font-mono-tech text-[#9BA3B4]">{node.sub}</div>
              </div>
            );
          })}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <WaveformScanClip />
          <RepairConvergenceClip />
        </div>
      </motion.div>
    </div>
  );
}
