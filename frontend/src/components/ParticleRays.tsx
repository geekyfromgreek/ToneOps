"use client";

import { useEffect, useRef } from "react";

export interface ParticleRaysProps {
  color?: string;
  particleColor?: string;
  angle?: number;
  spread?: number;
  particleCount?: number;
  sparkle?: number;
  rippleStrength?: number;
  intro?: boolean;
  className?: string;
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "").trim();
  const full = clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean;
  const num = Number.parseInt(full, 16);
  if (Number.isNaN(num)) return [103, 80, 185];
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

/**
 * Lightweight, GPU-friendly Canvas2D ParticleRays ambient background tuned for ToneOps.
 * Uses ToneOps violet/lavender beams with shimmering radial particles and gentle cursor ripple.
 */
export function ParticleRays({
  color = "#6750B9",
  particleColor = "#B9A8FF",
  angle = 0,
  spread = 1,
  particleCount = 21000,
  sparkle = 1,
  rippleStrength = 1,
  intro = true,
  className = "",
}: ParticleRaysProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

    const [cr, cg, cb] = hexToRgb(color);
    const [pr, pg, pb] = hexToRgb(particleColor);

    // Cap drawn particle count smoothly for 60fps across mobile & desktop while honoring high counts visually
    const count = Math.min(1800, Math.max(220, Math.round(particleCount / 14)));
    const radBase = (angle * Math.PI) / 180;

    interface Particle {
      ray: number;
      dist: number;
      speed: number;
      size: number;
      phase: number;
      drift: number;
    }

    const particles: Particle[] = [];
    for (let i = 0; i < count; i++) {
      particles.push({
        ray: (Math.random() - 0.5) * 2.2 * spread,
        dist: Math.random(),
        speed: 0.035 + Math.random() * 0.085,
        size: 0.7 + Math.random() * 1.9,
        phase: Math.random() * Math.PI * 2,
        drift: (Math.random() - 0.5) * 0.08,
      });
    }

    let width = 0;
    let height = 0;
    let dpr = 1;
    let pointerX = 0.5;
    let pointerY = 0.35;

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth || window.innerWidth;
      height = canvas.clientHeight || window.innerHeight;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const onPointerMove = (e: PointerEvent) => {
      pointerX = e.clientX / Math.max(1, window.innerWidth);
      pointerY = e.clientY / Math.max(1, window.innerHeight);
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    let rafId = 0;
    let startTime = performance.now();

    const draw = (now: number) => {
      const elapsed = (now - startTime) / 1000;
      const introFactor = intro ? Math.min(1, elapsed / 1.35) : 1;
      const easedIntro = 1 - Math.pow(1 - introFactor, 3);
      const isDark = document.documentElement.classList.contains("dark");

      ctx.clearRect(0, 0, width, height);

      const originX = width * 0.5 + (pointerX - 0.5) * 42 * rippleStrength;
      const originY = -height * 0.08;
      const maxLen = Math.hypot(width, height) * 1.15;

      // Soft volumetric violet rays fanning from top center
      const rayCount = 9;
      for (let r = 0; r < rayCount; r++) {
        const frac = (r / (rayCount - 1) - 0.5) * 2;
        const sway = Math.sin(elapsed * 0.4 + r * 0.9) * 0.04;
        const theta = Math.PI / 2 + radBase + frac * 0.72 * spread + sway;
        const endX = originX + Math.cos(theta) * maxLen * easedIntro;
        const endY = originY + Math.sin(theta) * maxLen * easedIntro;
        const grad = ctx.createLinearGradient(originX, originY, endX, endY);
        const alpha = isDark ? 0.14 : 0.075;
        grad.addColorStop(0, `rgba(${cr}, ${cg}, ${cb}, ${alpha * 1.6})`);
        grad.addColorStop(0.45, `rgba(${cr}, ${cg}, ${cb}, ${alpha * 0.55})`);
        grad.addColorStop(1, `rgba(${cr}, ${cg}, ${cb}, 0)`);

        ctx.strokeStyle = grad;
        ctx.lineWidth = 48 + (r % 3) * 28;
        ctx.beginPath();
        ctx.moveTo(originX, originY);
        ctx.lineTo(endX, endY);
        ctx.stroke();
      }

      // Shimmering radial particles travelling down the beams
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        const progress = prefersReduced
          ? p.dist
          : (p.dist + elapsed * p.speed) % 1;
        const theta =
          Math.PI / 2 +
          radBase +
          p.ray * 0.56 +
          Math.sin(elapsed * 0.65 + p.phase) * 0.025 * rippleStrength +
          p.drift * progress;
        const radius = progress * maxLen * easedIntro;
        const rippleOffset =
          Math.sin(progress * 10 - elapsed * 2.1 + p.phase) *
          8 *
          rippleStrength *
          (0.3 + pointerY * 0.7);
        const x = originX + Math.cos(theta) * radius + rippleOffset;
        const y = originY + Math.sin(theta) * radius;

        if (x < -20 || x > width + 20 || y < -20 || y > height + 20) continue;

        const twinkle =
          sparkle > 0
            ? 0.45 + 0.55 * Math.sin(elapsed * (2.6 + sparkle) + p.phase * 3)
            : 0.75;
        const fadeEdge = Math.sin(progress * Math.PI);
        const baseAlpha = isDark ? 0.58 : 0.34;
        const a = Math.max(0, Math.min(1, baseAlpha * fadeEdge * twinkle * easedIntro));

        ctx.fillStyle = `rgba(${pr}, ${pg}, ${pb}, ${a.toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(x, y, p.size * (0.75 + 0.45 * fadeEdge), 0, Math.PI * 2);
        ctx.fill();
      }

      if (!prefersReduced) {
        rafId = window.requestAnimationFrame(draw);
      }
    };

    rafId = window.requestAnimationFrame(draw);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
    };
  }, [color, particleColor, angle, spread, particleCount, sparkle, rippleStrength, intro]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`pointer-events-none block h-full w-full ${className}`}
    />
  );
}
