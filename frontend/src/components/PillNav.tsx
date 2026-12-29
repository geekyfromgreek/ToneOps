"use client";

import { AnimatePresence, motion } from "motion/react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

export interface PillNavItem {
  label: string;
  href: string;
}

export interface NavServiceItem {
  id: string;
  title: string;
  subtitle: string;
  href: string;
  group?: "launcher" | "studio" | "platform";
}

export interface PillNavProps {
  logo: string;
  logoAlt?: string;
  items: PillNavItem[];
  services?: NavServiceItem[];
  servicesLabel?: string;
  activeHref: string;
  isDark?: boolean;
  onToggleDark?: () => void;
  ctaHref?: string;
  ctaLabel?: string;
  onNavigate?: (href: string) => void;
}

export default function PillNav({
  logo,
  logoAlt = "ToneOps",
  items,
  services = [],
  servicesLabel = "Tools",
  activeHref,
  isDark = true,
  onToggleDark,
  ctaHref = "/#run-launcher",
  ctaLabel = "Test Your Agent",
  onNavigate,
}: PillNavProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const [servicesOpen, setServicesOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setServicesOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setServicesOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  const isActive = (href: string) => {
    if (href === "/") return activeHref === "/";
    if (href.startsWith("/#")) return false;
    return activeHref.startsWith(href.split("/").slice(0, 2).join("/"));
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
      className="w-full flex items-center justify-between gap-2 lg:gap-4"
    >
      {/* Left: clean wordmark */}
      <Link
        href="/"
        className="shrink-0 inline-flex items-center gap-2 lg:gap-2.5 text-[var(--text)] hover:opacity-90 transition-opacity whitespace-nowrap"
      >
        <img
          src={logo}
          alt={logoAlt}
          width={30}
          height={30}
          className="w-7.5 h-7.5 rounded-full shrink-0"
        />
        <span className="font-display text-base lg:text-lg font-bold tracking-tight">{logoAlt}</span>
      </Link>

      {/* Center: single calm frosted glass pill bar (zero nested pills, zero clutter) */}
      <nav
        aria-label="Primary navigation"
        onMouseLeave={() => setHovered(null)}
        className="relative flex items-center gap-0.5 rounded-full px-1 lg:px-1.5 py-1.5 bg-[#14141A]/80 dark:bg-[#14141A]/80 backdrop-blur-xl border border-white/[0.10] shadow-[0_8px_30px_rgba(0,0,0,0.22)]"
      >
        {items.map((item) => {
          const active = isActive(item.href);
          const isHover = hovered === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => onNavigate?.(item.href)}
              onMouseEnter={() => setHovered(item.href)}
              className={`relative px-2.5 lg:px-4 py-1.5 text-xs lg:text-[13px] rounded-full transition-colors duration-150 whitespace-nowrap ${
                active ? "text-white font-semibold" : "text-white/75 hover:text-white font-medium"
              }`}
            >
              {isHover && !active ? (
                <motion.span
                  layoutId="pillnav-subtle-hover"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className="absolute inset-0 rounded-full bg-white/[0.08]"
                />
              ) : null}
              {active ? (
                <motion.span
                  layoutId="pillnav-active-capsule"
                  transition={{ type: "spring", stiffness: 380, damping: 32 }}
                  className="absolute inset-0 rounded-full bg-[#6750B9]"
                />
              ) : null}
              <span className="relative z-10">{item.label}</span>
            </Link>
          );
        })}

        {services.length > 0 ? (
          <div ref={menuRef} className="relative">
            <button
              type="button"
              aria-expanded={servicesOpen}
              aria-haspopup="menu"
              onMouseEnter={() => setHovered("__services__")}
              onClick={() => setServicesOpen((v) => !v)}
              className={`relative inline-flex items-center gap-1 px-2.5 lg:px-4 py-1.5 text-xs lg:text-[13px] font-medium rounded-full transition-colors duration-150 whitespace-nowrap cursor-pointer ${
                servicesOpen ? "text-white bg-white/[0.10]" : "text-white/75 hover:text-white"
              }`}
            >
              {hovered === "__services__" && !servicesOpen ? (
                <motion.span
                  layoutId="pillnav-subtle-hover"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                  className="absolute inset-0 rounded-full bg-white/[0.08]"
                />
              ) : null}
              <span className="relative z-10">{servicesLabel}</span>
              <svg
                className={`relative z-10 w-3.5 h-3.5 transition-transform duration-150 ${
                  servicesOpen ? "rotate-180" : ""
                }`}
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>

            <AnimatePresence>
              {servicesOpen ? (
                <motion.div
                  role="menu"
                  initial={{ opacity: 0, y: 8, scale: 0.98 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 6, scale: 0.98 }}
                  transition={{ duration: 0.16, ease: "easeOut" }}
                  className="absolute left-1/2 -translate-x-1/2 top-full mt-3 w-[440px] rounded-2xl bg-[#14141A]/95 backdrop-blur-2xl border border-white/[0.12] p-3 shadow-2xl z-50 space-y-2.5"
                >
                  {services.some((s) => s.group) ? (
                    <>
                      <div className="space-y-1">
                        <div className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-white/45">
                          Test your voice agent
                        </div>
                        <div className="grid grid-cols-1 gap-0.5">
                          {services
                            .filter((s) => s.group === "launcher")
                            .map((svc) => (
                              <Link
                                key={svc.id}
                                href={svc.href}
                                role="menuitem"
                                onClick={() => {
                                  setServicesOpen(false);
                                  onNavigate?.(svc.href);
                                }}
                                className={`rounded-xl px-3 py-2 transition-colors flex items-center justify-between gap-3 text-left ${
                                  svc.id === "external-agent"
                                    ? "bg-[#6750B9]/20 hover:bg-[#6750B9]/30"
                                    : "hover:bg-white/[0.07]"
                                }`}
                              >
                                <div>
                                  <div className="text-[13px] font-semibold text-white">{svc.title}</div>
                                  <div className="text-[11px] text-white/60 leading-snug">{svc.subtitle}</div>
                                </div>
                                <span className="text-xs text-white/50 shrink-0" aria-hidden="true">→</span>
                              </Link>
                            ))}
                        </div>
                      </div>

                      <div className="pt-2 border-t border-white/10 space-y-1">
                        <div className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-white/45">
                          Studio workflows
                        </div>
                        <div className="grid grid-cols-2 gap-1">
                          {services
                            .filter((s) => s.group === "studio")
                            .map((svc) => (
                              <Link
                                key={svc.id}
                                href={svc.href}
                                role="menuitem"
                                onClick={() => {
                                  setServicesOpen(false);
                                  onNavigate?.(svc.href);
                                }}
                                className="rounded-xl px-3 py-2 hover:bg-white/[0.07] transition-colors text-left"
                              >
                                <div className="text-[13px] font-semibold text-white">{svc.title}</div>
                                <div className="text-[11px] text-white/55 leading-snug mt-0.5">
                                  {svc.subtitle}
                                </div>
                              </Link>
                            ))}
                        </div>
                      </div>

                      {services.some((s) => s.group === "platform") ? (
                        <div className="pt-2 border-t border-white/10">
                          {services
                            .filter((s) => s.group === "platform")
                            .map((svc) => (
                              <Link
                                key={svc.id}
                                href={svc.href}
                                role="menuitem"
                                onClick={() => {
                                  setServicesOpen(false);
                                  onNavigate?.(svc.href);
                                }}
                                className="rounded-xl px-3 py-2 hover:bg-white/[0.07] transition-colors flex items-center justify-between gap-3 text-left"
                              >
                                <div>
                                  <div className="text-[13px] font-semibold text-white">{svc.title}</div>
                                  <div className="text-[11px] text-white/55 leading-snug">{svc.subtitle}</div>
                                </div>
                                <span className="text-xs text-white/50 shrink-0" aria-hidden="true">→</span>
                              </Link>
                            ))}
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <div className="grid grid-cols-2 gap-1">
                      {services.map((svc) => (
                        <Link
                          key={svc.id}
                          href={svc.href}
                          role="menuitem"
                          onClick={() => {
                            setServicesOpen(false);
                            onNavigate?.(svc.href);
                          }}
                          className="rounded-xl px-3 py-2.5 hover:bg-white/[0.07] transition-colors text-left"
                        >
                          <div className="text-[13px] font-semibold text-white">{svc.title}</div>
                          <div className="text-[11px] text-white/55 leading-snug mt-0.5">
                            {svc.subtitle}
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </motion.div>
              ) : null}
            </AnimatePresence>
          </div>
        ) : null}
      </nav>

      {/* Right: minimal icon theme switch + single crisp CTA */}
      <div className="shrink-0 flex items-center gap-2">
        {onToggleDark ? (
          <button
            type="button"
            onClick={onToggleDark}
            aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
            className="w-9 h-9 rounded-full inline-flex items-center justify-center border border-[var(--border)] bg-[var(--surface)]/80 backdrop-blur text-[var(--text)] hover:bg-[var(--surface-subtle)] transition-colors cursor-pointer"
          >
            {isDark ? (
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" strokeLinecap="round" />
              </svg>
            ) : (
              <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9">
                <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            )}
          </button>
        ) : null}
        <Link
          href={ctaHref}
          onClick={() => onNavigate?.(ctaHref)}
          className="pixgro-cta inline-flex items-center justify-center px-3.5 lg:px-5 py-2 text-xs lg:text-[13px] font-semibold rounded-full text-white whitespace-nowrap"
        >
          {ctaLabel}
        </Link>
      </div>
    </motion.div>
  );
}
