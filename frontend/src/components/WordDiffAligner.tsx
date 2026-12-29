"use client";

import { AnimatePresence, motion } from "motion/react";
import type { AlignedWord, FailedField } from "@/lib/types";

interface WordDiffAlignerProps {
  alignedWords: AlignedWord[];
  failedFields: FailedField[];
  selectedFieldId: string | null;
  onSelectField: (fieldId: string | null, seekSec?: number) => void;
  hasRealTimestamps: boolean;
  currentSec: number;
  verbatimTranscript: string;
  codemixTranscript: string;
  isAfterFix?: boolean;
}

export function WordDiffAligner({
  alignedWords,
  failedFields,
  selectedFieldId,
  onSelectField,
  hasRealTimestamps,
  currentSec,
  verbatimTranscript,
  codemixTranscript,
  isAfterFix = false,
}: WordDiffAlignerProps) {
  const selectedField = isAfterFix ? null : (failedFields.find((f) => f.id === selectedFieldId) ?? null);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
      className="border border-[var(--border)] bg-[var(--surface)] rounded-[26px] p-4 sm:p-6 space-y-4 min-w-0"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <h2 className="font-display text-base font-semibold text-[var(--text)]">
            Expected vs Heard alignment
          </h2>
          <span className="text-xs px-2.5 py-0.5 rounded-full bg-[var(--bg)] border border-[var(--border)] text-[var(--text-muted)]">
            Top: Expected · Bottom: Heard
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)]">
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-[var(--fail)]" />
            <span>Mismatch (click to inspect)</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-[var(--review)]" />
            <span>Spoken variant</span>
          </span>
        </div>
      </div>

      <div className="overflow-x-auto pb-1">
        <div className="flex flex-wrap gap-1.5">
          {alignedWords.map((word) => {
            const isActiveAudio =
              hasRealTimestamps &&
              word.startSec != null &&
              word.endSec != null &&
              currentSec >= word.startSec &&
              currentSec <= word.endSec;

            const isMismatch = word.match === "mismatch";
            const isVariant = word.match === "variant";
            const isSelected = Boolean(word.fieldId && word.fieldId === selectedFieldId);

            const containerClass = isMismatch
              ? isSelected
                ? "border-[var(--fail)] bg-[var(--fail-bg)] ring-1 ring-[var(--fail)]"
                : "border-[var(--fail)]/50 bg-[var(--fail-bg)] hover:border-[var(--fail)]"
              : isVariant
                ? "border-[var(--review)]/40 bg-[var(--review-bg)]"
                : isActiveAudio
                  ? "border-[var(--action)] bg-[var(--surface-subtle)]"
                  : "border-[var(--border)] bg-[var(--bg)]";

            if (isMismatch && word.fieldId) {
              return (
                <button
                  key={`${word.index}-${word.expected}`}
                  type="button"
                  onClick={() =>
                    onSelectField(
                      isSelected ? null : (word.fieldId ?? null),
                      hasRealTimestamps ? word.startSec : undefined,
                    )
                  }
                  aria-expanded={isSelected}
                  className={`text-left px-2.5 py-1.5 rounded-lg border transition-colors duration-150 cursor-pointer ${containerClass}`}
                >
                  <div className="text-sm font-medium text-[var(--text)]">{word.expected}</div>
                  <div className="mt-1 pt-1 border-t border-[var(--fail)]/30 text-sm font-semibold text-[var(--fail)]">
                    {word.heard}
                  </div>
                </button>
              );
            }

            return (
              <div
                key={`${word.index}-${word.expected}`}
                className={`px-2.5 py-1.5 rounded-lg border transition-colors duration-150 ${containerClass}`}
              >
                <div className="text-sm font-medium text-[var(--text)]">{word.expected}</div>
                <div className="mt-1 pt-1 border-t border-[var(--border)] text-sm text-[var(--text-muted)]">
                  {word.heard}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <AnimatePresence initial={false}>
        {selectedField ? (
          <motion.div
            key={selectedField.id}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="border border-[var(--fail)]/40 bg-[var(--fail-bg)] rounded-xl p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-[var(--fail)]">
                    Failed field: {selectedField.fieldName}
                  </span>
                  <span className="text-xs px-2 py-0.5 rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-muted)]">
                    {selectedField.fieldType}
                  </span>
                </div>
                {hasRealTimestamps && selectedField.startSec != null ? (
                  <button
                    type="button"
                    onClick={() => onSelectField(selectedField.id, selectedField.startSec)}
                    className="text-xs font-medium text-[#593DB8] dark:text-[#C4B5FD] hover:underline tabular-nums cursor-pointer"
                  >
                    Jump to {selectedField.startSec.toFixed(2)}s
                  </button>
                ) : null}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                <div>
                  <span className="text-xs text-[var(--text-muted)]">Expected</span>
                  <p className="font-medium text-[var(--text)]">{selectedField.expectedValue}</p>
                </div>
                <div>
                  <span className="text-xs text-[var(--text-muted)]">Heard</span>
                  <p className="font-medium text-[var(--fail)]">{selectedField.heardValue}</p>
                </div>
              </div>

              <div className="text-xs text-[var(--text-muted)]">
                <span>Accepted spoken forms: </span>
                <span className="text-[var(--text)]">{selectedField.acceptedForms.join(", ")}</span>
              </div>
              <p className="text-sm text-[var(--text)]">{selectedField.reason}</p>
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-[var(--border)] text-xs">
        <div>
          <span className="font-medium text-[var(--text-muted)]">saaras:v4 verbatim</span>
          <p className="mt-1 text-sm text-[var(--text)]">{verbatimTranscript}</p>
        </div>
        <div>
          <span className="font-medium text-[var(--text-muted)]">saaras:v4 codemix</span>
          <p className="mt-1 text-sm text-[var(--text)]">{codemixTranscript}</p>
        </div>
      </div>
    </motion.div>
  );
}
