"use client";

import Lenis from "lenis";
import { MotionConfig, motion, useScroll, useSpring } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import type { ViewState } from "@/lib/types";

interface UiContextValue {
  viewState: ViewState;
  setViewState: (next: ViewState) => void;
  isDark: boolean;
  toggleDark: () => void;
}

const UiContext = createContext<UiContextValue>({
  viewState: "ready",
  setViewState: () => {},
  isDark: true,
  toggleDark: () => {},
});

export function useUiState() {
  return useContext(UiContext);
}

const NAV_ITEMS = [
  { href: "/", label: "Overview" },
  { href: "/runs/run-sample-001", label: "Inspector" },
  { href: "/scorecard", label: "Scorecard" },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [viewState, setViewState] = useState<ViewState>("ready");
  const [isDark, setIsDark] = useState(true);

  const { scrollYProgress } = useScroll();
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 180,
    damping: 28,
    restDelta: 0.001,
  });

  useEffect(() => {
    const saved = window.localStorage.getItem("toneops-theme");
    const nextDark = saved ? saved === "dark" : true;
    setIsDark(nextDark);
    document.documentElement.classList.toggle("dark", nextDark);
  }, []);

  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;

    const lenis = new Lenis({
      duration: 1.05,
      smoothWheel: true,
      wheelMultiplier: 0.95,
    });

    let rafId = 0;
    const raf = (time: number) => {
      lenis.raf(time);
      rafId = window.requestAnimationFrame(raf);
    };
    rafId = window.requestAnimationFrame(raf);

    return () => {
      window.cancelAnimationFrame(rafId);
      lenis.destroy();
    };
  }, [pathname]);

  const toggleDark = () => {
    const next = !isDark;
    setIsDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("toneops-theme", next ? "dark" : "light");
  };

  return (
    <MotionConfig reducedMotion="user">
      <UiContext.Provider value={{ viewState, setViewState, isDark, toggleDark }}>
        <div className="min-h-screen flex flex-col bg-[var(--bg)] text-[var(--text)] overflow-x-clip">
          <motion.div
            aria-hidden="true"
            style={{ scaleX: smoothProgress, transformOrigin: "0% 50%" }}
            className="fixed top-0 left-0 right-0 h-[2px] bg-[var(--accent)] z-50"
          />

          <header className="sticky top-3 z-40 mx-auto w-full max-w-6xl px-3 sm:px-4">
            <div className="rounded-2xl md:rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 sm:px-4 py-2 flex flex-wrap items-center justify-between gap-2 sm:gap-3">
              <div className="flex flex-wrap items-center gap-2 sm:gap-5 min-w-0">
                <Link
                  href="/"
                  className="inline-flex items-center gap-2 text-sm font-semibold font-display tracking-tight text-[var(--text)] whitespace-nowrap"
                >
                  <img
                    src="/images/toneops-logo.svg"
                    alt="ToneOps logo"
                    width={24}
                    height={24}
                    className="w-6 h-6 rounded-md shrink-0"
                  />
                  <span>ToneOps</span>
                </Link>

                <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-1">
                  {NAV_ITEMS.map((item) => {
                    const active =
                      item.href === "/"
                        ? pathname === "/"
                        : pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        className={`relative px-2.5 sm:px-3 py-1 sm:py-1.5 text-xs md:text-sm rounded-full transition-colors duration-150 whitespace-nowrap ${
                          active
                            ? "text-[var(--text)] font-medium"
                            : "text-[var(--text-muted)] hover:text-[var(--text)]"
                        }`}
                      >
                        {active ? (
                          <motion.span
                            layoutId="nav-capsule-pill"
                            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                            className="absolute inset-0 rounded-full bg-[var(--surface-subtle)] border border-[var(--border)]"
                          />
                        ) : null}
                        <span className="relative z-10 nav-roll">
                          <span className="nav-roll-inner">{item.label}</span>
                          <span className="nav-roll-inner nav-roll-clone" aria-hidden="true">
                            {item.label}
                          </span>
                        </span>
                      </Link>
                    );
                  })}
                </nav>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center px-2.5 py-1 text-xs rounded-full border border-[var(--border)] bg-[var(--bg)] text-[var(--text-muted)]">
                  Sample data
                </span>
                <label className="inline-flex items-center gap-1.5 text-xs text-[var(--text-muted)]">
                  <span>State</span>
                  <select
                    aria-label="Preview screen state"
                    value={viewState}
                    onChange={(e) => setViewState(e.target.value as ViewState)}
                    className="px-2.5 py-1 leading-normal text-xs rounded-full border border-[var(--border)] bg-[var(--bg)] text-[var(--text)]"
                  >
                    <option value="ready">Ready</option>
                    <option value="loading">Loading</option>
                    <option value="empty">Empty</option>
                    <option value="error">Error</option>
                    <option value="partial">Partial</option>
                  </select>
                </label>
                <button
                  type="button"
                  onClick={toggleDark}
                  className="px-3 py-1 text-xs font-medium rounded-full border border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:border-[var(--border-strong)] transition-colors duration-150"
                >
                  {isDark ? "Light mode" : "Dark mode"}
                </button>
              </div>
            </div>
          </header>

          <main className="flex-1 mx-auto w-full max-w-6xl px-4 pt-8 pb-12">{children}</main>

          <footer className="border-t border-[var(--border)] bg-[var(--surface)] overflow-hidden">
            <div className="mx-auto max-w-6xl px-4 pt-10 pb-6 space-y-10">
              <div className="grid grid-cols-1 md:grid-cols-12 gap-8 text-xs">
                <div className="md:col-span-5 space-y-3">
                  <div className="inline-flex items-center gap-2.5 text-sm font-semibold font-display text-[var(--text)]">
                    <img
                      src="/images/toneops-logo.svg"
                      alt="ToneOps logo"
                      width={24}
                      height={24}
                      className="w-6 h-6 rounded-md shrink-0"
                    />
                    <span>ToneOps</span>
                  </div>
                  <p className="text-sm text-[var(--text-muted)] max-w-sm leading-relaxed">
                    Voice Reliability & Pronunciation Guard for Indian AI systems. Audits Bulbul
                    speech output, verifies transcripts with Saaras, repairs errors with Sarvam 105B,
                    and gates releases before callers hear failures.
                  </p>
                </div>

                <div className="md:col-span-3 space-y-2.5">
                  <div className="pb-2 border-b border-[var(--border)] font-medium text-[var(--text)]">
                    Workspace views
                  </div>
                  <ul className="space-y-2 text-[var(--text-muted)]">
                    <li>
                      <Link href="/" className="hover:text-[var(--text)] transition-colors duration-150">
                        Overview and run launcher
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/runs/run-sample-001"
                        className="hover:text-[var(--text)] transition-colors duration-150"
                      >
                        Failure inspector
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/scorecard"
                        className="hover:text-[var(--text)] transition-colors duration-150"
                      >
                        Judge scorecard
                      </Link>
                    </li>
                  </ul>
                </div>

                <div className="md:col-span-4 space-y-2.5">
                  <div className="pb-2 border-b border-[var(--border)] font-medium text-[var(--text)]">
                    Inspector controls
                  </div>
                  <ul className="space-y-2 text-[var(--text-muted)] font-mono-tech">
                    <li>Space: Play or pause audio</li>
                    <li>J / K: Next or previous flagged failure</li>
                    <li>Click marked token: Seek waveform and expand field</li>
                  </ul>
                </div>
              </div>

              <div className="pt-4 border-t border-[var(--border)]">
                <div
                  aria-hidden="true"
                  className="font-display font-bold text-[15vw] md:text-[116px] leading-[0.86] tracking-tighter text-[var(--text)]/10 select-none"
                >
                  ToneOps
                </div>
              </div>

              <div className="pt-4 border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
                <span>Sample data shown for Day 1 UI review. Real TTS audio connects in Step 4.</span>
                <span className="font-mono-tech">Sarvam Year-End Hackathon | Beta Testers track</span>
              </div>
            </div>
          </footer>
        </div>
      </UiContext.Provider>
    </MotionConfig>
  );
}
