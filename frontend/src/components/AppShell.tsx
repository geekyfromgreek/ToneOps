"use client";

import Lenis from "lenis";
import { AnimatePresence, MotionConfig, motion, useScroll, useSpring } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState } from "react";
import ParticleRays from "@/components/ParticleRays";
import PillNav, { type NavServiceItem } from "@/components/PillNav";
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
  { href: "/", label: "Home" },
  { href: "/#prama-5l", label: "PRAMA-5L" },
  { href: "/runs/run-sample-001", label: "Diagnostics" },
  { href: "/scorecard", label: "Scorecard" },
];

const NAV_SERVICES: NavServiceItem[] = [
  {
    id: "custom-sentence",
    title: "Custom Sentence",
    subtitle: "Test any single prompt quickly",
    href: "/#custom-sentence",
    group: "launcher",
  },
  {
    id: "benchmark-packs",
    title: "Benchmark Packs",
    subtitle: "Banking, Railways, Health suites",
    href: "/#benchmark-packs",
    group: "launcher",
  },
  {
    id: "external-agent",
    title: "External / Custom Agent",
    subtitle: "Audit your webhook or audio file",
    href: "/#external-agent",
    group: "launcher",
  },
  {
    id: "translate",
    title: "Translate + Audit",
    subtitle: "Mayura code-mix + dual STT",
    href: "/#workflow-translate",
    group: "studio",
  },
  {
    id: "doc-tests",
    title: "Doc to Tests",
    subtitle: "Extract entities from docs",
    href: "/#workflow-doc",
    group: "studio",
  },
  {
    id: "dictate",
    title: "Dictate to Test",
    subtitle: "Voice note to runnable test",
    href: "/#workflow-dictate",
    group: "studio",
  },
  {
    id: "content-studio",
    title: "Content Studio",
    subtitle: "Audio asset QA gate catalog",
    href: "/#workflow-studio",
    group: "studio",
  },
  {
    id: "ecosystem",
    title: "Sarvam Ecosystem",
    subtitle: "All 11 integrated products and live console",
    href: "/#ecosystem",
    group: "platform",
  },
];

function emitToneOpsNav(href: string) {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("toneops:nav", { detail: href }));
  }
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [viewState, setViewState] = useState<ViewState>("ready");
  const [isDark, setIsDark] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [subscribed, setSubscribed] = useState(false);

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

  const handleSubscribe = (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim()) return;
    setSubscribed(true);
    setEmail("");
  };

  return (
    <MotionConfig reducedMotion="user">
      <UiContext.Provider value={{ viewState, setViewState, isDark, toggleDark }}>
        <div className="relative min-h-screen flex flex-col bg-[var(--bg)] text-[var(--text)] overflow-x-clip">
          <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
            <ParticleRays
              color="#6750B9"
              particleColor="#B9A8FF"
              angle={0}
              spread={1}
              particleCount={21000}
              sparkle={1}
              rippleStrength={1}
              intro={true}
              lightMode={!isDark}
            />
          </div>
          <motion.div
            aria-hidden="true"
            style={{ scaleX: smoothProgress, transformOrigin: "0% 50%" }}
            className="fixed top-0 left-0 right-0 h-[2px] bg-[var(--accent)] z-50"
          />

          <header className="relative z-40 mx-auto w-full max-w-[1320px] px-4 sm:px-6 pt-3 sm:pt-4 pb-2">
            {/* Desktop unified frosted-glass PillNav */}
            <div className="hidden md:block">
              <PillNav
                logo="/images/toneops-logo.svg"
                logoAlt="ToneOps"
                items={NAV_ITEMS}
                services={NAV_SERVICES}
                servicesLabel="Tools"
                activeHref={pathname}
                isDark={isDark}
                onToggleDark={toggleDark}
                ctaHref="/#run-launcher"
                ctaLabel="Test Your Agent"
                onNavigate={emitToneOpsNav}
              />
            </div>

            {/* Mobile single-row header */}
            <div className="flex md:hidden items-center justify-between gap-2">
              <Link
                href="/"
                onClick={() => setMobileMenuOpen(false)}
                className="inline-flex items-center gap-2 text-lg font-bold font-display text-[#6750B9] whitespace-nowrap"
              >
                <img
                  src="/images/toneops-logo.svg"
                  alt="ToneOps logo"
                  width={30}
                  height={30}
                  className="w-7.5 h-7.5 rounded-full shrink-0 shadow-sm"
                />
                <span>ToneOps</span>
              </Link>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={toggleDark}
                  aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
                  className="px-2.5 py-1.5 text-xs font-medium rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] whitespace-nowrap cursor-pointer"
                >
                  {isDark ? "Light" : "Dark"}
                </button>
                <button
                  type="button"
                  aria-label="Toggle navigation menu"
                  aria-expanded={mobileMenuOpen}
                  onClick={() => setMobileMenuOpen((v) => !v)}
                  className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-[#14141A] text-white cursor-pointer"
                >
                  <svg className="w-4.5 h-4.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    {mobileMenuOpen ? (
                      <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
                    ) : (
                      <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
                    )}
                  </svg>
                </button>
              </div>
            </div>

            {/* Collapsible mobile nav drawer */}
            <AnimatePresence initial={false}>
              {mobileMenuOpen ? (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: 0.18, ease: "easeOut" }}
                  className="md:hidden overflow-hidden mt-3"
                >
                  <div className="rounded-3xl bg-[#14141A] text-white p-4 space-y-4 shadow-xl">
                    <nav aria-label="Mobile navigation" className="grid grid-cols-2 gap-1.5">
                      {NAV_ITEMS.map((item) => {
                        const active =
                          item.href === "/"
                            ? pathname === "/"
                            : !item.href.startsWith("/#") &&
                              pathname.startsWith(item.href.split("/").slice(0, 2).join("/"));
                        return (
                          <Link
                            key={item.href}
                            href={item.href}
                            onClick={() => {
                              setMobileMenuOpen(false);
                              emitToneOpsNav(item.href);
                            }}
                            className={`px-3.5 py-2.5 text-sm rounded-2xl transition-colors ${
                              active
                                ? "bg-[#6750B9] text-white font-medium"
                                : "bg-white/[0.06] text-white/85 hover:text-white"
                            }`}
                          >
                            {item.label}
                          </Link>
                        );
                      })}
                    </nav>

                    <div className="pt-3 border-t border-white/10 space-y-2">
                      <div className="text-[11px] font-medium text-white/50 px-1">
                        Test your voice agent
                      </div>
                      <div className="grid grid-cols-1 gap-1.5 text-xs">
                        {NAV_SERVICES.filter((s) => s.group === "launcher").map((svc) => (
                          <Link
                            key={svc.id}
                            href={svc.href}
                            onClick={() => {
                              setMobileMenuOpen(false);
                              emitToneOpsNav(svc.href);
                            }}
                            className={`px-3 py-2 rounded-xl transition-colors flex items-center justify-between gap-2 ${
                              svc.id === "external-agent"
                                ? "bg-[#6750B9]/25 text-[#D5CAFF] font-medium hover:bg-[#6750B9]/35"
                                : "bg-white/[0.06] text-white/90 hover:bg-white/[0.12]"
                            }`}
                          >
                            <span>{svc.title}</span>
                            <span className="text-[11px] opacity-70">→</span>
                          </Link>
                        ))}
                      </div>
                    </div>

                    <div className="pt-3 border-t border-white/10 space-y-2">
                      <div className="text-[11px] font-medium text-white/50 px-1">
                        Studio workflows
                      </div>
                      <div className="grid grid-cols-2 gap-1.5 text-xs">
                        {NAV_SERVICES.filter((s) => s.group === "studio").map((svc) => (
                          <Link
                            key={svc.id}
                            href={svc.href}
                            onClick={() => {
                              setMobileMenuOpen(false);
                              emitToneOpsNav(svc.href);
                            }}
                            className="px-3 py-2 rounded-xl transition-colors bg-white/[0.06] text-white/90 hover:bg-white/[0.12]"
                          >
                            {svc.title}
                          </Link>
                        ))}
                      </div>
                      {NAV_SERVICES.filter((s) => s.group === "platform").map((svc) => (
                        <Link
                          key={svc.id}
                          href={svc.href}
                          onClick={() => {
                            setMobileMenuOpen(false);
                            emitToneOpsNav(svc.href);
                          }}
                          className="block w-full px-3 py-2 rounded-xl text-xs transition-colors bg-white/[0.04] border border-white/10 text-white/85 hover:bg-white/[0.10]"
                        >
                          <span className="font-medium">{svc.title}</span>
                          <span className="text-white/55"> · {svc.subtitle}</span>
                        </Link>
                      ))}
                    </div>

                    <Link
                      href="/#run-launcher"
                      onClick={() => {
                        setMobileMenuOpen(false);
                        emitToneOpsNav("/#run-launcher");
                      }}
                      className="pixgro-cta w-full inline-flex items-center justify-center py-2.5 text-sm font-semibold rounded-full text-white"
                    >
                      Test Your Agent
                    </Link>
                  </div>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </header>

          <main className="relative z-10 flex-1 mx-auto w-full max-w-[1320px] px-4 sm:px-6 pt-2 pb-16">
            {children}
          </main>

          <footer className="mx-auto w-full max-w-[1405px] px-2.5 sm:px-4 pb-4">
            <div className="relative rounded-[36px] bg-[#14141A] text-white px-6 sm:px-10 md:px-14 pt-14 pb-8 overflow-hidden">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -top-24 -left-24 w-80 h-80 rounded-full bg-[#6750B9]/25 blur-3xl"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute -bottom-24 -right-24 w-80 h-80 rounded-full bg-[#6750B9]/20 blur-3xl"
              />

              <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
                <div className="lg:col-span-6 grid grid-cols-2 sm:grid-cols-3 gap-8 text-sm">
                  <div className="space-y-3">
                    <div className="text-xs font-semibold tracking-wider text-white/90">EXPLORE</div>
                    <ul className="space-y-2.5 text-white/70">
                      <li>
                        <Link href="/" onClick={() => emitToneOpsNav("/")} className="hover:text-white transition-colors">
                          Home
                        </Link>
                      </li>
                      <li>
                        <Link href="/#prama-5l" onClick={() => emitToneOpsNav("/#prama-5l")} className="hover:text-white transition-colors">
                          PRAMA-5L
                        </Link>
                      </li>
                      <li>
                        <Link href="/#Work" onClick={() => emitToneOpsNav("/#Work")} className="hover:text-white transition-colors">
                          Recent Audits
                        </Link>
                      </li>
                      <li>
                        <Link href="/#run-launcher" onClick={() => emitToneOpsNav("/#run-launcher")} className="hover:text-white transition-colors">
                          Test Your Agent
                        </Link>
                      </li>
                      <li>
                        <Link href="/#external-agent" onClick={() => emitToneOpsNav("/#external-agent")} className="hover:text-white transition-colors">
                          External Agent
                        </Link>
                      </li>
                    </ul>
                  </div>

                  <div className="space-y-3">
                    <div className="text-xs font-semibold tracking-wider text-white/90">WORKSPACE</div>
                    <ul className="space-y-2.5 text-white/70">
                      <li>
                        <Link href="/runs/run-sample-001" className="hover:text-white transition-colors">
                          Audio Diagnostics
                        </Link>
                      </li>
                      <li>
                        <Link href="/scorecard" className="hover:text-white transition-colors">
                          Scorecard
                        </Link>
                      </li>
                      <li>
                        <Link href="/#ecosystem" onClick={() => emitToneOpsNav("/#ecosystem")} className="hover:text-white transition-colors">
                          Integrations
                        </Link>
                      </li>
                      <li>
                        <Link href="/#FAQ" onClick={() => emitToneOpsNav("/#FAQ")} className="hover:text-white transition-colors">
                          FAQ
                        </Link>
                      </li>
                    </ul>
                  </div>

                  <div className="space-y-3">
                    <div className="text-xs font-semibold tracking-wider text-white/90">PROJECT</div>
                    <ul className="space-y-2.5 text-white/70">
                      <li>
                        <a
                          href="https://github.com/geekyfromgreek/ToneOps"
                          target="_blank"
                          rel="noreferrer"
                          className="hover:text-white transition-colors"
                        >
                          GitHub Repo
                        </a>
                      </li>
                      <li>
                        <span className="text-white/55">Space: Play audio</span>
                      </li>
                      <li>
                        <span className="text-white/55">J / K: Next or prev bug</span>
                      </li>
                    </ul>
                  </div>
                </div>

                <div className="lg:col-span-6 rounded-[28px] border border-white/15 bg-[#2A2932]/80 p-6 sm:p-8 space-y-5">
                  <div>
                    <div className="text-sm text-white/75">Subscribe to Our</div>
                    <h3 className="font-display text-3xl sm:text-4xl font-bold text-white mt-1">
                      Release Notes
                    </h3>
                  </div>

                  <form
                    onSubmit={handleSubscribe}
                    className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 rounded-2xl sm:rounded-full bg-[#3D3C46] p-1.5"
                  >
                    <input
                      id="Email"
                      type="email"
                      value={email}
                      onChange={(e) => {
                        setEmail(e.target.value);
                        if (subscribed) setSubscribed(false);
                      }}
                      placeholder="Your email here..."
                      className="flex-1 bg-transparent px-4 py-2.5 text-sm text-white placeholder:text-white/50 focus:outline-none"
                    />
                    <button
                      type="submit"
                      className="pixgro-cta px-6 py-2.5 text-sm font-medium rounded-full text-white whitespace-nowrap cursor-pointer"
                    >
                      {subscribed ? "Saved" : "Subscribe"}
                    </button>
                  </form>

                  <p className="text-xs sm:text-sm text-white/65">
                    {subscribed
                      ? "Release note updates saved locally for this preview session."
                      : "Multilingual voice eval benchmarks and guardrail updates, straight to your inbox."}
                  </p>
                </div>
              </div>

              <div className="relative z-10 mt-10 pt-4 text-center">
                <div
                  aria-hidden="true"
                  className="font-display font-bold text-[19vw] lg:text-[210px] leading-[0.82] tracking-tight text-white/[0.045] select-none"
                >
                  ToneOps
                </div>
                <div className="mt-4 flex flex-wrap items-center justify-center gap-4 text-xs text-white/60">
                  <span>Built for the Sarvam Year-End Hackathon</span>
                  <span className="text-[#B9A8FF]">5-layer safety harness for Indian multilingual voice agents</span>
                </div>
              </div>
            </div>
          </footer>
        </div>
      </UiContext.Provider>
    </MotionConfig>
  );
}
