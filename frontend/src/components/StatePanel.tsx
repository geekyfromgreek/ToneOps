"use client";

import type { ViewState } from "@/lib/types";

interface StatePanelProps {
  state: ViewState;
  loadingText: string;
  emptyTitle: string;
  emptyDetail: string;
  errorText: string;
  partialBannerText: string;
  onRetry?: () => void;
  children: React.ReactNode;
}

export function StatePanel({
  state,
  loadingText,
  emptyTitle,
  emptyDetail,
  errorText,
  partialBannerText,
  onRetry,
  children,
}: StatePanelProps) {
  if (state === "loading") {
    return (
      <div
        role="status"
        aria-live="polite"
        className="border border-[var(--border)] bg-[var(--surface)] rounded-2xl p-5 space-y-3"
      >
        <p className="text-sm text-[var(--text-muted)]">{loadingText}</p>
        <div className="space-y-2 animate-pulse">
          <div className="h-4 w-2/3 rounded bg-[var(--surface-subtle)]" />
          <div className="h-4 w-full rounded bg-[var(--surface-subtle)]" />
          <div className="h-4 w-5/6 rounded bg-[var(--surface-subtle)]" />
        </div>
      </div>
    );
  }

  if (state === "empty") {
    return (
      <div className="border border-[var(--border)] bg-[var(--surface)] rounded-2xl p-6">
        <h2 className="text-sm font-semibold text-[var(--text)]">{emptyTitle}</h2>
        <p className="mt-1 text-sm text-[var(--text-muted)]">{emptyDetail}</p>
      </div>
    );
  }

  if (state === "error") {
    return (
      <div
        role="alert"
        className="border border-[var(--fail)]/40 bg-[var(--fail-bg)] rounded-2xl p-5 flex flex-wrap items-center justify-between gap-3"
      >
        <div>
          <p className="text-sm font-semibold text-[var(--fail)]">Could not load view</p>
          <p className="mt-1 text-sm text-[var(--text)]">{errorText}</p>
        </div>
        {onRetry ? (
          <button
            type="button"
            onClick={onRetry}
            className="px-4 py-1.5 text-sm font-medium rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] hover:bg-[var(--surface-subtle)] cursor-pointer"
          >
            Retry
          </button>
        ) : null}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {state === "partial" ? (
        <div
          role="status"
          className="border border-[var(--review)]/40 bg-[var(--review-bg)] rounded-xl px-3.5 py-2.5 text-sm text-[var(--text)]"
        >
          <span className="font-semibold text-[var(--review)]">Partial data: </span>
          {partialBannerText}
        </div>
      ) : null}
      {children}
    </div>
  );
}
