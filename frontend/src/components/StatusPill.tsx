import type { EvalStatus, FixOutcome, HumanLabel, RunStatus } from "@/lib/types";

export function StatusPill({
  kind,
  label,
}: {
  kind: "fail" | "pass" | "review" | "neutral";
  label: string;
}) {
  const styles =
    kind === "fail"
      ? "text-[var(--fail)] bg-[var(--fail-bg)] border-[var(--fail)]/30"
      : kind === "pass"
        ? "text-[var(--pass)] bg-[var(--pass-bg)] border-[var(--pass)]/30"
        : kind === "review"
          ? "text-[var(--review)] bg-[var(--review-bg)] border-[var(--review)]/30"
          : "text-[var(--text-muted)] bg-[var(--surface-subtle)] border-[var(--border)]";

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-xs font-mono-tech font-medium rounded-full border whitespace-nowrap ${styles}`}
    >
      {label}
    </span>
  );
}

export function evalStatusLabel(status: EvalStatus): { kind: "fail" | "pass" | "review"; text: string } {
  if (status === "fail") return { kind: "fail", text: "Fail" };
  if (status === "review") return { kind: "review", text: "Review" };
  return { kind: "pass", text: "Pass" };
}

export function runStatusLabel(status: RunStatus): { kind: "fail" | "pass" | "review" | "neutral"; text: string } {
  if (status === "completed") return { kind: "pass", text: "Completed" };
  if (status === "running") return { kind: "review", text: "Running" };
  if (status === "stopped_cap") return { kind: "review", text: "Stopped at cap" };
  return { kind: "fail", text: "Failed" };
}

export function humanLabelText(label: HumanLabel): string {
  if (label === "confirmed_bug") return "Confirmed bug";
  if (label === "stt_error") return "STT misheard";
  if (label === "valid_variant") return "Valid spoken form";
  return "Unreviewed";
}

export function fixOutcomeBadge(outcome: FixOutcome): { kind: "fail" | "pass" | "review"; text: string } {
  if (outcome === "fixed") return { kind: "pass", text: "Fixed" };
  if (outcome === "worse") return { kind: "fail", text: "Worse" };
  return { kind: "review", text: "Unchanged" };
}
