"use client";

import { AnimatePresence, motion, useMotionValue, useSpring, useTransform } from "motion/react";
import { useEffect, useState } from "react";

interface ReactionDef {
  id: string;
  label: string;
  animate: {
    y: number[];
    x?: number[];
    rotate: number[];
    rotateY?: number[];
    scale: number[];
  };
  duration: number;
}

const REACTIONS: ReactionDef[] = [
  {
    id: "wave",
    label: "Hi! Test me",
    animate: { y: [2, -6, 2], rotate: [-4, 5, -3, 4, -4], scale: [1, 1.03, 1] },
    duration: 2.2,
  },
  {
    id: "peek",
    label: "India-ready?",
    animate: { y: [10, -4, 10], rotate: [-3, 3, -3], scale: [0.98, 1.02, 0.98] },
    duration: 2.8,
  },
  {
    id: "nod",
    label: "Verified fix",
    animate: { y: [0, 5, -2, 5, 0], rotate: [0, 1, -1, 0], scale: [1, 0.97, 1.03, 1] },
    duration: 1.9,
  },
  {
    id: "think",
    label: "Auditing...",
    animate: { y: [0, -3, 0], rotate: [-6, -2, -6], scale: [1, 1.01, 1] },
    duration: 2.6,
  },
  {
    id: "celebrate",
    label: "Ready to ship",
    animate: { y: [2, -12, 0, -9, 2], rotate: [-5, 5, -4, 4, 0], scale: [1, 1.08, 0.98, 1.06, 1] },
    duration: 1.8,
  },
  {
    id: "alert",
    label: "Bug caught!",
    animate: { y: [0, -2, 0], x: [0, -4, 4, -3, 3, 0], rotate: [0, -3, 3, 0], scale: [1, 1.05, 1] },
    duration: 1.4,
  },
  {
    id: "float",
    label: "Guardrail on",
    animate: { y: [0, -9, 0], rotate: [-1.5, 1.5, -1.5], scale: [1, 1.02, 1] },
    duration: 3.4,
  },
  {
    id: "tilt",
    label: "Listening...",
    animate: { y: [0, -3, 0], rotate: [6, -6, 6], scale: [1, 1.02, 1] },
    duration: 2.5,
  },
  {
    id: "spinPop",
    label: "One-retry fix",
    animate: { y: [2, -8, 2], rotate: [0, 2, 0], rotateY: [0, 18, -18, 0], scale: [1, 1.06, 1] },
    duration: 2.4,
  },
  {
    id: "pulseGlow",
    label: "11 locales",
    animate: { y: [1, -4, 1], rotate: [-2, 2, -2], scale: [0.98, 1.07, 0.98] },
    duration: 2.0,
  },
];

export function ToneOpsMascot() {
  const [idx, setIdx] = useState(0);
  const [hovered, setHovered] = useState(false);

  const mouseX = useMotionValue(0);
  const mouseY = useMotionValue(0);
  const rotateY3d = useSpring(useTransform(mouseX, [-80, 80], [-18, 18]), {
    stiffness: 220,
    damping: 20,
  });
  const rotateX3d = useSpring(useTransform(mouseY, [-60, 60], [14, -14]), {
    stiffness: 220,
    damping: 20,
  });

  useEffect(() => {
    const timer = window.setInterval(() => {
      setIdx((prev) => (prev + 1) % REACTIONS.length);
    }, 4500);
    return () => window.clearInterval(timer);
  }, []);

  const current = REACTIONS[idx];

  const handleMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    mouseX.set(e.clientX - (rect.left + rect.width / 2));
    mouseY.set(e.clientY - (rect.top + rect.height / 2));
  };

  const handleLeave = () => {
    setHovered(false);
    mouseX.set(0);
    mouseY.set(0);
  };

  return (
    <div
      className="relative flex flex-col items-center select-none"
      style={{ perspective: "800px" }}
      onPointerMove={handleMove}
      onPointerEnter={() => setHovered(true)}
      onPointerLeave={handleLeave}
    >
      <AnimatePresence mode="wait">
        {hovered ? (
          <motion.span
            key={current.id}
            initial={{ opacity: 0, y: 4, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -3, scale: 0.94 }}
            transition={{ duration: 0.16, ease: "easeOut" }}
            className="absolute -top-6 z-20 whitespace-nowrap rounded-full bg-[#14141A] text-white text-[11px] font-medium px-2.5 py-0.5 shadow-md"
          >
            {current.label}
          </motion.span>
        ) : null}
      </AnimatePresence>

      <motion.button
        type="button"
        onClick={() => setIdx((prev) => (prev + 1) % REACTIONS.length)}
        aria-label={`ToneOps robot reaction: ${current.label}. Click to switch animation.`}
        title={`Click for next reaction (${idx + 1}/10: ${current.label})`}
        style={{
          rotateX: rotateX3d,
          rotateY: rotateY3d,
          transformStyle: "preserve-3d",
        }}
        className="relative -mb-2.5 z-0 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#6750B9] rounded-full"
      >
        <motion.div
          aria-hidden="true"
          animate={
            current.id === "pulseGlow" || hovered
              ? { opacity: [0.35, 0.75, 0.35], scale: [0.95, 1.15, 0.95] }
              : { opacity: 0.25, scale: 1 }
          }
          transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }}
          className="absolute inset-x-4 bottom-2 h-10 rounded-full bg-[#7d64c5]/50 blur-xl pointer-events-none"
        />

        <motion.img
          key={current.id}
          src="/images/toneops-mascot-cutout.png"
          alt="ToneOps 3D voice agent robot mascot"
          width={140}
          height={91}
          animate={current.animate}
          transition={{
            duration: current.duration,
            repeat: Infinity,
            ease: "easeInOut",
          }}
          className="relative z-10 w-28 sm:w-32 h-auto drop-shadow-[0_10px_18px_rgba(90,75,153,0.28)]"
        />
      </motion.button>
    </div>
  );
}
