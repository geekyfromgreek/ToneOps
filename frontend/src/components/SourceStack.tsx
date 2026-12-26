"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

export interface SourceStackItem {
  id: string;
  label: string;
  shortCode: string;
  accent: string;
  excerpt: string;
  href: string;
  external?: boolean;
}

export interface SourceStackProps {
  sources: SourceStackItem[];
  label?: string;
  defaultOpen?: boolean;
  defaultIndex?: number;
  iconSize?: number;
  overlap?: number;
  showExcerpt?: boolean;
  newTab?: boolean;
  surfaceColor?: string;
  color?: string;
  duration?: number;
  width?: number;
  radius?: number;
  onSourceChange?: (index: number, source: SourceStackItem) => void;
}

export default function SourceStack({
  sources,
  label = "Tools",
  defaultOpen = false,
  defaultIndex = 0,
  iconSize = 30,
  overlap = 9,
  showExcerpt = true,
  newTab = true,
  surfaceColor = "#19191b",
  color = "#fafafa",
  duration = 340,
  width = 332,
  radius = 22,
  onSourceChange,
}: SourceStackProps) {
  const [open, setOpen] = useState(defaultOpen);
  const [activeIndex, setActiveIndex] = useState(
    Math.min(Math.max(defaultIndex, 0), Math.max(sources.length - 1, 0)),
  );
  const rootRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onPointerDown = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  if (sources.length === 0) return null;

  const active = sources[activeIndex];
  const visibleIcons = sources.slice(0, 5);
  const extraCount = Math.max(0, sources.length - visibleIcons.length);
  const animSec = duration / 1000;

  const selectIndex = (next: number) => {
    const clamped = ((next % sources.length) + sources.length) % sources.length;
    setActiveIndex(clamped);
    onSourceChange?.(clamped, sources[clamped]);
  };

  return (
    <div ref={rootRef} className="relative inline-flex items-center">
      <button
        type="button"
        aria-expanded={open}
        aria-label={`Open ${label} stack`}
        onClick={() => setOpen((v) => !v)}
        style={{ backgroundColor: surfaceColor, color }}
        className="inline-flex items-center gap-2 rounded-full border border-white/15 pl-1.5 pr-3 py-1 shadow-[0_8px_24px_rgba(0,0,0,0.28)] hover:border-[#B9A8FF]/60 transition-colors whitespace-nowrap"
      >
        <span className="inline-flex items-center">
          {visibleIcons.map((src, i) => (
            <span
              key={src.id}
              style={{
                width: iconSize,
                height: iconSize,
                marginLeft: i === 0 ? 0 : -overlap,
                backgroundColor: src.accent,
                zIndex: visibleIcons.length - i,
              }}
              className="inline-flex items-center justify-center rounded-full border-2 border-[#19191b] text-[10px] font-bold text-white shadow-sm"
            >
              {src.shortCode}
            </span>
          ))}
          {extraCount > 0 ? (
            <span
              style={{
                width: iconSize,
                height: iconSize,
                marginLeft: -overlap,
                zIndex: 0,
              }}
              className="inline-flex items-center justify-center rounded-full border-2 border-[#19191b] bg-[#2a2936] text-[10px] font-semibold text-white/90"
            >
              +{extraCount}
            </span>
          ) : null}
        </span>
        <span className="text-xs font-medium tracking-tight">{label}</span>
      </button>

      <AnimatePresence>
        {open ? (
          <motion.div
            initial={{ opacity: 0, y: 10, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.96 }}
            transition={{ duration: animSec * 0.72, ease: [0.22, 1, 0.36, 1] }}
            style={{
              width,
              borderRadius: radius,
              backgroundColor: surfaceColor,
              color,
            }}
            className="absolute right-0 top-full mt-3 border border-white/12 p-4 shadow-2xl z-50 backdrop-blur-xl"
          >
            {/* Active source chip selector */}
            <div className="flex items-center justify-between gap-2 pb-3 mb-3 border-b border-white/10">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-white/60">
                {label} · {activeIndex + 1}/{sources.length}
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  aria-label="Previous tool"
                  onClick={() => selectIndex(activeIndex - 1)}
                  className="w-6 h-6 rounded-full bg-white/10 hover:bg-white/20 inline-flex items-center justify-center text-xs transition-colors"
                >
                  ‹
                </button>
                <button
                  type="button"
                  aria-label="Next tool"
                  onClick={() => selectIndex(activeIndex + 1)}
                  className="w-6 h-6 rounded-full bg-white/10 hover:bg-white/20 inline-flex items-center justify-center text-xs transition-colors"
                >
                  ›
                </button>
              </div>
            </div>

            {/* Active card body */}
            <motion.div
              key={active.id}
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: animSec * 0.65, ease: "easeOut" }}
              className="space-y-2.5"
            >
              <div className="flex items-center gap-2.5">
                <span
                  style={{ backgroundColor: active.accent }}
                  className="w-8 h-8 rounded-full inline-flex items-center justify-center text-[11px] font-bold text-white shrink-0"
                >
                  {active.shortCode}
                </span>
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-white truncate">{active.label}</div>
                </div>
              </div>

              {showExcerpt ? (
                <p className="text-xs leading-relaxed text-white/70">{active.excerpt}</p>
              ) : null}

              {active.external ? (
                <a
                  href={active.href}
                  target={newTab ? "_blank" : undefined}
                  rel={newTab ? "noreferrer" : undefined}
                  onClick={() => setOpen(false)}
                  className="inline-flex items-center justify-center w-full rounded-full bg-[#6750B9] hover:bg-[#7761c9] py-2 text-xs font-semibold text-white transition-colors"
                >
                  Open {active.label}
                </a>
              ) : (
                <Link
                  href={active.href}
                  onClick={() => setOpen(false)}
                  className="inline-flex items-center justify-center w-full rounded-full bg-[#6750B9] hover:bg-[#7761c9] py-2 text-xs font-semibold text-white transition-colors"
                >
                  Go to {active.label}
                </Link>
              )}
            </motion.div>

            {/* Quick jump pills for all sources */}
            <div className="mt-3 pt-3 border-t border-white/10 flex flex-wrap gap-1.5">
              {sources.map((src, idx) => (
                <button
                  key={src.id}
                  type="button"
                  onClick={() => selectIndex(idx)}
                  className={`px-2 py-1 rounded-full text-[10.5px] font-medium transition-colors ${
                    idx === activeIndex
                      ? "bg-[#6750B9] text-white"
                      : "bg-white/[0.07] text-white/70 hover:text-white hover:bg-white/[0.14]"
                  }`}
                >
                  {src.label}
                </button>
              ))}
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
