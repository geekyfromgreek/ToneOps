"use client";

import { motion } from "motion/react";
import { useCallback, useEffect, useRef, useState } from "react";
import WaveSurfer from "wavesurfer.js";
import RegionsPlugin from "wavesurfer.js/dist/plugins/regions.esm.js";
import { resolveAudioUrl } from "@/lib/api";
import type { AlignedWord, WordTimestamp } from "@/lib/types";

interface WaveformInspectorProps {
  audioUrl: string;
  label: string;
  hasRealTimestamps: boolean;
  wordTimestamps: WordTimestamp[] | null;
  alignedWords: AlignedWord[];
  activeFieldId: string | null;
  seekRequest: { sec: number; seq: number } | null;
  playToggleSeq: number;
  onTimeChange?: (currentSec: number) => void;
}

type WebAudioPlayerLike = {
  audioContext?: AudioContext;
};

export function WaveformInspector({
  audioUrl,
  label,
  hasRealTimestamps,
  wordTimestamps,
  alignedWords,
  activeFieldId,
  seekRequest,
  playToggleSeq,
  onTimeChange,
}: WaveformInspectorProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const wsRef = useRef<WaveSurfer | null>(null);
  const regionsRef = useRef<RegionsPlugin | null>(null);
  const onTimeChangeRef = useRef(onTimeChange);
  onTimeChangeRef.current = onTimeChange;

  const [isReady, setIsReady] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [volume, setVolume] = useState(1);
  const [currentSec, setCurrentSec] = useState(0);
  const [durationSec, setDurationSec] = useState(0);
  const [audioError, setAudioError] = useState<string | null>(null);

  const resolvedAudioUrl = resolveAudioUrl(audioUrl);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    setIsReady(false);
    setIsPlaying(false);
    setCurrentSec(0);
    setAudioError(null);

    const regions = RegionsPlugin.create();
    regionsRef.current = regions;

    const isDark = document.documentElement.classList.contains("dark");
    const styles = getComputedStyle(document.documentElement);
    const waveColor = isDark ? "rgba(255, 255, 255, 0.24)" : "#A4A7B8";
    const progressColor = styles.getPropertyValue("--accent").trim() || "#644CE0";
    const cursorColor = styles.getPropertyValue("--text").trim() || "#222434";

    const ws = WaveSurfer.create({
      container,
      url: resolvedAudioUrl,
      backend: "WebAudio",
      height: 76,
      waveColor,
      progressColor,
      cursorColor,
      cursorWidth: 2,
      barWidth: 2,
      barGap: 2,
      barRadius: 2,
      normalize: true,
      plugins: [regions],
    });

    wsRef.current = ws;

    ws.on("ready", (dur) => {
      setDurationSec(dur);
      setIsReady(true);
      ws.setMuted(false);
      ws.setVolume(volume);
    });

    ws.on("timeupdate", (sec) => {
      setCurrentSec(sec);
      onTimeChangeRef.current?.(sec);
    });

    ws.on("play", () => setIsPlaying(true));
    ws.on("pause", () => setIsPlaying(false));
    ws.on("finish", () => setIsPlaying(false));
    ws.on("error", () => {
      setAudioError("Audio could not be decoded for this clip.");
      setIsReady(false);
    });

    return () => {
      ws.destroy();
      wsRef.current = null;
      regionsRef.current = null;
    };
  }, [resolvedAudioUrl]);

  useEffect(() => {
    if (!wsRef.current || !isReady) return;
    wsRef.current.setMuted(isMuted);
    wsRef.current.setVolume(isMuted ? 0 : volume);
  }, [isMuted, volume, isReady]);

  useEffect(() => {
    const regions = regionsRef.current;
    if (!regions || !isReady) return;
    regions.clearRegions();
    if (hasRealTimestamps && wordTimestamps && wordTimestamps.length > 0) {
      const mismatched = alignedWords.filter(
        (w) => w.match === "mismatch" && w.startSec != null && w.endSec != null,
      );
      for (const token of mismatched) {
        const isSelected = activeFieldId && token.fieldId === activeFieldId;
        regions.addRegion({
          start: token.startSec as number,
          end: token.endSec as number,
          color: isSelected ? "rgba(194, 54, 43, 0.30)" : "rgba(194, 54, 43, 0.16)",
          drag: false,
          resize: false,
        });
      }
    }
  }, [activeFieldId, alignedWords, hasRealTimestamps, isReady, wordTimestamps]);

  const handlePlayPause = useCallback(async () => {
    const ws = wsRef.current;
    if (!ws || !isReady) return;
    try {
      setAudioError(null);
      const player = ws.getMediaElement() as unknown as WebAudioPlayerLike;
      if (player?.audioContext && player.audioContext.state === "suspended") {
        await player.audioContext.resume();
      }
      ws.setMuted(isMuted);
      ws.setVolume(isMuted ? 0 : volume);
      await ws.playPause();
    } catch {
      setAudioError("Browser blocked audio playback. Click Play again or use the fallback audio link.");
    }
  }, [isReady, isMuted, volume]);

  useEffect(() => {
    if (!seekRequest || !wsRef.current || !isReady) return;
    wsRef.current.setTime(seekRequest.sec);
    setCurrentSec(seekRequest.sec);
    onTimeChangeRef.current?.(seekRequest.sec);
  }, [seekRequest, isReady]);

  useEffect(() => {
    if (playToggleSeq === 0) return;
    void handlePlayPause();
  }, [playToggleSeq, handlePlayPause]);

  const progressPct = durationSec > 0 ? Math.min(100, (currentSec / durationSec) * 100) : 0;
  const isPlaceholderSample = audioUrl.startsWith("/samples/");

  return (
    <div className="bg-[var(--surface)] p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => void handlePlayPause()}
            disabled={!isReady}
            aria-label={isPlaying ? "Pause audio" : "Play audio"}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-semibold rounded-full bg-[var(--action)] text-white hover:bg-[var(--action-hover)] disabled:opacity-50 transition-colors duration-150 cursor-pointer disabled:cursor-not-allowed"
          >
            {isPlaying ? (
              <svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                <rect x="3" y="2.5" width="3.5" height="11" rx="0.5" />
                <rect x="9.5" y="2.5" width="3.5" height="11" rx="0.5" />
              </svg>
            ) : (
              <svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                <polygon points="4,2.5 13.5,8 4,13.5" />
              </svg>
            )}
            <span>{isPlaying ? "Pause" : "Play"}</span>
          </button>
          <div>
            <div className="text-sm font-medium text-[var(--text)]">{label}</div>
            {isPlaceholderSample ? (
              <div className="text-xs text-[var(--text-muted)]">
                Sample tone preview (run a live test for real Sarvam voice)
              </div>
            ) : (
              <div className="text-xs text-[var(--pass)]">
                Live Sarvam audio (Bulbul TTS)
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)] tabular-nums">
          <div className="inline-flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setIsMuted((m) => !m)}
              className="px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text)] hover:bg-[var(--surface-subtle)] transition-colors duration-150 cursor-pointer"
            >
              {isMuted ? "Unmute" : "Mute"}
            </button>
            <input
              type="range"
              aria-label="Playback volume"
              min={0}
              max={1}
              step={0.05}
              value={isMuted ? 0 : volume}
              onChange={(e) => {
                const next = Number(e.target.value);
                setVolume(next);
                if (next > 0 && isMuted) setIsMuted(false);
              }}
              className="w-16 accent-[var(--action)] cursor-pointer"
            />
          </div>
          <span>
            {currentSec.toFixed(2)}s / {durationSec > 0 ? durationSec.toFixed(2) : "--"}s
          </span>
          <a
            href={resolvedAudioUrl}
            download
            className="inline-flex items-center gap-1 px-3 py-1 rounded-full border border-[var(--border)] text-[var(--text)] hover:bg-[var(--surface-subtle)] transition-colors duration-150"
          >
            <svg
              width="13"
              height="13"
              viewBox="0 0 16 16"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              aria-hidden="true"
            >
              <path d="M8 2.5v7.5m0 0l-3-3m3 3l3-3M3 13h10" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>Download</span>
          </a>
        </div>
      </div>

      <div className="relative rounded-xl border border-[var(--border)] bg-[var(--bg)] px-2 py-2 overflow-hidden">
        {isPlaying || currentSec > 0 ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-0 bottom-0 w-6 -ml-3 bg-[var(--action)]/10 transition-[left] duration-150 ease-linear"
            style={{ left: `${progressPct}%` }}
          />
        ) : null}

        <motion.div
          initial={{ opacity: 0.25, scaleY: 0.85 }}
          animate={{ opacity: isReady ? 1 : 0.4, scaleY: isReady ? 1 : 0.88 }}
          transition={{ duration: 0.2, ease: "easeOut" }}
        >
          <div ref={containerRef} className="w-full min-h-[76px]" />
        </motion.div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
        {audioError ? (
          <span className="text-[var(--fail)]">{audioError}</span>
        ) : hasRealTimestamps && wordTimestamps && wordTimestamps.length > 0 ? (
          <span>Red regions mark words with verified STT timestamps. Click any marked word below to inspect.</span>
        ) : (
          <span>No word timestamps available for this clip. Waveform markers disabled.</span>
        )}
      </div>
    </div>
  );
}
