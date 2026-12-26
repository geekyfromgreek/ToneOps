export type ViewState = "ready" | "loading" | "empty" | "error" | "partial";

export type RunStatus = "completed" | "running" | "stopped_cap" | "failed";

export type EvalStatus = "fail" | "review" | "pass";

export type HumanLabel = "unreviewed" | "confirmed_bug" | "stt_error" | "valid_variant";

export type FixOutcome = "fixed" | "unchanged" | "worse";

export type ModelId = "beta-voice" | "bulbul:v4-flash" | "bulbul:v3";

export interface WordTimestamp {
  text: string;
  startSec: number;
  endSec: number;
}

export interface AlignedWord {
  index: number;
  expected: string;
  heard: string;
  match: "exact" | "variant" | "mismatch";
  fieldId?: string;
  startSec?: number;
  endSec?: number;
}

export interface FailedField {
  id: string;
  fieldName: string;
  fieldType: "currency" | "booking_code" | "dosage" | "proper_noun" | "code_mix";
  expectedValue: string;
  acceptedForms: string[];
  heardValue: string;
  reason: string;
  startSec?: number;
  endSec?: number;
}

export interface FixAttempt {
  method: "dict_id" | "text_rewrite";
  proposalNote: string;
  beforeText: string;
  afterText: string;
  beforeAudioUrl: string;
  afterAudioUrl: string;
  afterHeardTranscript: string;
  afterCodemixTranscript: string;
  afterAlignedWords: AlignedWord[];
  afterWer: number;
  outcome: FixOutcome;
}

export interface CaseEvaluation {
  id: string;
  caseId: string;
  pack: "banking" | "railways" | "health" | "code_switching" | "expressive";
  language: "hi-IN" | "mr-IN";
  model: ModelId;
  speaker: string;
  inputText: string;
  verbatimTranscript: string;
  codemixTranscript: string;
  audioUrl: string;
  durationSec: number;
  ttfaMs: number;
  costCredits: number;
  wer: number;
  entityF1: number;
  status: EvalStatus;
  humanLabel: HumanLabel;
  hasRealTimestamps: boolean;
  wordTimestamps: WordTimestamp[] | null;
  alignedWords: AlignedWord[];
  failedFields: FailedField[];
  fixAttempt: FixAttempt | null;
}

export interface BenchmarkRun {
  id: string;
  title: string;
  createdAt: string;
  packs: string[];
  models: ModelId[];
  speaker: string;
  creditCap: number;
  creditsUsed: number;
  totalCases: number;
  completedCases: number;
  failedCount: number;
  reviewCount: number;
  passCount: number;
  status: RunStatus;
  items: CaseEvaluation[];
}

export interface CustomCaseInput {
  text: string;
  language: string;
  pack: string;
}

export interface CreateRunPayload {
  title: string;
  packs: string[];
  models: ModelId[];
  speaker: string;
  creditCap: number;
  languages?: string[];
  maxCases?: number;
  customCases?: CustomCaseInput[];
}

export interface ModelScoreRow {
  model: ModelId;
  casesRun: number;
  entityPassRate: number;
  meanWer: number;
  p50TtfaMs: number;
  p95TtfaMs: number;
  creditsPerCase: number;
}

export interface ScorecardSummary {
  isSampleData: boolean;
  sampleNotice: string;
  creditsUsed: number;
  creditBudget: number;
  humanLabelledClips: number;
  judgePrecision: number;
  judgeRecall: number;
  fixRecoveryRate: number;
  worseAfterFixCount: number;
  honestFailureNote: string;
  modelRows: ModelScoreRow[];
}
