"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

export interface PillNavItem {
  label: string;
  href: string;
  external?: boolean;
}

export interface PillNavProps {
  logo: string;
  logoAlt?: string;
  items: PillNavItem[];
  activeHref: string;
  itemStyle?: "pill" | "text";
  hoverEffect?: "fill" | "underline" | "none";
  indicator?: "dot" | "pill" | "none";
  layout?: "split" | "center";
  surface?: "glass" | "solid";
  size?: "sm" | "md" | "lg";
  bounce?: number;
  stretch?: number;
  collapse?: "auto" | "never";
  intro?: boolean;
  navEndSlot?: React.ReactNode;
  rightSlot?: React.ReactNode;
}

export default function PillNav({
  logo,
  logoAlt = "Logo",
  items,
  activeHref,
  itemStyle = "pill",
  hoverEffect = "fill",
  indicator = "dot",
  layout = "split",
  surface = "glass",
  size = "md",
  bounce = 0.3,
  stretch = 0.5,
  collapse = "auto",
  intro = true,
  navEndSlot,
  rightSlot,
}: PillNavProps) {
  const [hoveredHref, setHoveredHref] = useState<string | null>(null);

  const sizeClass =
    size === "sm"
      ? "px-2.5 py-1 text-xs"
      : size === "lg"
        ? "px-4 py-2 text-sm"
        : "px-3 py-1.5 text-[12.5px]";

  const surfaceClass =
    surface === "glass"
      ? "bg-[#14141A]/75 dark:bg-[#14141A]/75 backdrop-blur-xl border border-white/15 shadow-[0_8px_32px_rgba(12,10,24,0.32)]"
      : "bg-[#14141A] border border-white/10 shadow-md";

  const isActive = (href: string) => {
    if (href === "/") return activeHref === "/";
    if (href.startsWith("http") || href.startsWith("/#")) return false;
    return activeHref.startsWith(href.split("/").slice(0, 2).join("/"));
  };

  const stiffness = Math.round(280 + bounce * 220);
  const damping = Math.max(16, Math.round(30 - bounce * 22));

  return (
    <motion.div
      initial={intro ? { opacity: 0, y: -10, scale: 0.98 } : false}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness, damping }}
      className={`w-full flex items-center gap-3 ${
        layout === "split" ? "justify-between" : "justify-center"
      }`}
    >
      {/* Left logo pill */}
      <Link
        href="/"
        className={`shrink-0 inline-flex items-center gap-2 rounded-full px-3.5 py-2 font-display font-bold text-white whitespace-nowrap ${surfaceClass}`}
      >
        <img
          src={logo}
          alt={logoAlt}
          width={28}
          height={28}
          className="w-7 h-7 rounded-full shrink-0 shadow-sm"
        />
        <span className="text-sm tracking-tight">{logoAlt}</span>
      </Link>

      {/* Center glass pill nav containing ALL options (no dropdown) */}
      <nav
        aria-label="Primary navigation"
        onMouseLeave={() => setHoveredHref(null)}
        className={`flex-1 min-w-0 rounded-full p-1.5 ${surfaceClass} ${
          collapse === "auto"
            ? "flex items-center gap-0.5 overflow-x-auto md:overflow-visible no-scrollbar md:flex-wrap md:justify-center md:rounded-[28px]"
            : "flex items-center gap-0.5 flex-wrap justify-center rounded-[28px]"
        }`}
      >
        {items.map((item) => {
          const active = isActive(item.href);
          const hovered = hoveredHref === item.href;

          const inner = (
            <motion.span
              onMouseEnter={() => setHoveredHref(item.href)}
              whileHover={{ scaleX: 1 + stretch * 0.06, scaleY: 1 + bounce * 0.06 }}
              whileTap={{ scale: 0.96 }}
              transition={{ type: "spring", stiffness, damping }}
              className={`relative inline-flex items-center justify-center whitespace-nowrap transition-colors duration-150 ${sizeClass} ${
                itemStyle === "pill" ? "rounded-full" : "rounded-md"
              } ${
                active
                  ? "text-white font-semibold"
                  : hovered
                    ? "text-white"
                    : "text-white/75"
              }`}
            >
              {/* Hover fill pill */}
              {hoverEffect === "fill" && hovered && !active ? (
                <motion.span
                  layoutId="pillnav-hover-fill"
                  transition={{ type: "spring", stiffness: 360, damping: 30 }}
                  className="absolute inset-0 rounded-full bg-white/12"
                />
              ) : null}

              {/* Active background pill */}
              {active ? (
                <motion.span
                  layoutId="pillnav-active-pill"
                  transition={{ type: "spring", stiffness, damping }}
                  className="absolute inset-0 rounded-full bg-[#6750B9] shadow-[0_2px_12px_rgba(103,80,185,0.55)]"
                />
              ) : null}

              <span className="relative z-10">{item.label}</span>

              {/* Active dot indicator */}
              {indicator === "dot" && active ? (
                <motion.span
                  layoutId="pillnav-active-dot"
                  transition={{ type: "spring", stiffness, damping }}
                  className="absolute -bottom-0.5 left-1/2 -translate-x-1/2 w-1.5 h-1.5 rounded-full bg-[#D5CAFF] shadow-[0_0_8px_rgba(185,168,255,0.9)]"
                />
              ) : null}
            </motion.span>
          );

          return item.external ? (
            <a
              key={`${item.label}-${item.href}`}
              href={item.href}
              target="_blank"
              rel="noreferrer"
              className="shrink-0"
            >
              {inner}
            </a>
          ) : (
            <Link
              key={`${item.label}-${item.href}`}
              href={item.href}
              className="shrink-0"
            >
              {inner}
            </Link>
          );
        })}
        {navEndSlot ? (
          <>
            <span aria-hidden="true" className="mx-1 h-4 w-px bg-white/15 shrink-0" />
            <div className="shrink-0">{navEndSlot}</div>
          </>
        ) : null}
      </nav>

      {/* Right actions slot */}
      {rightSlot ? <div className="shrink-0 flex items-center gap-2">{rightSlot}</div> : null}
    </motion.div>
  );
}
