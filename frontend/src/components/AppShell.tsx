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
  isDark: false,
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
  const [isDark, setIsDark] = useState(false);

  const { scrollYProgress } = useScroll();
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 180,
    damping: 28,
    restDelta: 0.001,
  });

  useEffect(() => {
    const saved = window.localStorage.getItem("toneops-theme");
    const nextDark = saved ? saved === "dark" : false;
    setIsDark(nextDark);
    document.documentElement.classList.toggle("dark", nextDark);
  }, []);

  useEffect(() => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) return;

    const lenis = new Lenis({
      duration: 1.0,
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
            <div className="rounded-2xl md:rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 sm:px-5 py-2 flex flex-wrap items-center justify-between gap-2 sm:gap-3 shadow-sm">
              <Link
                href="/"
                className="inline-flex items-center gap-2 text-base font-bold font-display text-[var(--accent)] whitespace-nowrap"
              >
                <img
                  src="/images/toneops-logo.svg"
                  alt="ToneOps logo"
                  width={26}
                  height={26}
                  className="w-6.5 h-6.5 rounded-lg shrink-0"
                />
                <span>ToneOps</span>
              </Link>

              <nav
                aria-label="Primary navigation"
                className="flex flex-wrap items-center gap-1 rounded-full bg-[#24242C] px-1.5 py-1"
              >
                {NAV_ITEMS.map((item) => {
                  const active =
                    item.href === "/"
                      ? pathname === "/"
                      : pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`relative px-3 py-1 text-xs md:text-sm rounded-full transition-colors duration-150 whitespace-nowrap ${
                        active ? "text-white font-medium" : "text-white/75 hover:text-white"
                      }`}
                    >
                      {active ? (
                        <motion.span
                          layoutId="pixgro-nav-pill"
                          transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                          className="absolute inset-0 rounded-full bg-[#644CE0]"
                        />
                      ) : null}
                      <span className="relative z-10">{item.label}</span>
                    </Link>
                  );
                })}
              </nav>

              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center px-2.5 py-1 text-xs rounded-full border border-[var(--border)] bg-[var(--surface-subtle)] text-[var(--text-muted)] whitespace-nowrap">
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
                  className="px-3 py-1 text-xs font-medium rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] transition-colors duration-150 whitespace-nowrap"
                >
                  {isDark ? "Light mode" : "Dark mode"}
                </button>
              </div>
            </div>
          </header>

          <main className="flex-1 mx-auto w-full max-w-6xl px-3 sm:px-4 pt-8 pb-14">{children}</main>

          <footer className="mx-auto w-full max-w-6xl px-3 sm:px-4 pb-6">
            <div className="rounded-[28px] bg-[#14141A] text-white px-6 md:px-10 pt-10 pb-6 space-y-10 overflow-hidden relative">
              <div className="grid grid-cols-1 md:grid-cols-12 gap-8 text-sm">
                <div className="md:col-span-5 space-y-3">
                  <div className="inline-flex items-center gap-2.5 text-base font-bold font-display text-white">
                    <img
                      src="/images/toneops-logo.svg"
                      alt="ToneOps logo"
                      width={26}
                      height={26}
                      className="w-6.5 h-6.5 rounded-lg shrink-0"
                    />
                    <span>ToneOps</span>
                  </div>
                  <p className="text-sm text-white/70 max-w-sm leading-relaxed">
                    An AI voice evaluation harness and guardrail for Indian multilingual speech.
                    Finds spoken mistakes, runs a verified repair loop, and blocks regressions.
                  </p>
                </div>

                <div className="md:col-span-3 space-y-2.5">
                  <div className="text-xs font-semibold text-white/50">Workspace</div>
                  <ul className="space-y-2 text-sm text-white/80">
                    <li>
                      <Link href="/" className="hover:text-white transition-colors duration-150">
                        Overview and runner
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/runs/run-sample-001"
                        className="hover:text-white transition-colors duration-150"
                      >
                        Failure inspector
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/scorecard"
                        className="hover:text-white transition-colors duration-150"
                      >
                        Judge scorecard
                      </Link>
                    </li>
                  </ul>
                </div>

                <div className="md:col-span-4 rounded-2xl border border-white/15 bg-white/5 p-5 space-y-2.5">
                  <div className="text-sm font-semibold text-white">Inspector shortcuts</div>
                  <ul className="space-y-1.5 text-xs text-white/75 tabular-nums">
                    <li>Space: Play or pause audio clip</li>
                    <li>J / K: Next or previous flagged failure</li>
                    <li>Click marked word: Seek waveform and open field</li>
                  </ul>
                </div>
              </div>

              <div className="pt-2">
                <div
                  aria-hidden="true"
                  className="font-display font-bold text-[15vw] md:text-[132px] leading-[0.82] tracking-tight text-white/[0.06] select-none"
                >
                  ToneOps
                </div>
              </div>

              <div className="pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs text-white/60">
                <span>Sample data shown for UI review. Real TTS clips connect in Step 4.</span>
                <span>Sarvam Year-End Hackathon</span>
              </div>
            </div>
          </footer>
        </div>
      </UiContext.Provider>
    </MotionConfig>
  );
}
