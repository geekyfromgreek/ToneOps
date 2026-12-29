import { SAMPLE_RUNS, SAMPLE_SCORECARD } from "./fixtures";
import type {
  BenchmarkRun,
  CaseEvaluation,
  CreateRunPayload,
  HumanLabel,
  ScorecardSummary,
} from "./types";

export interface ApiResult<T> {
  data: T;
  isSampleData: boolean;
}

export interface BackendHealth {
  status: string;
  app: string;
  env: string;
  sarvamKeyConfigured: boolean;
  betaVoiceConfigured?: boolean;
  sessionCreditCap: number;
  sessionCreditsUsed: number;
  hackathonDay?: number;
  dailyCreditCap?: number;
  sampleDataMode: boolean;
}

export interface EcosystemProduct {
  id: string;
  name: string;
  category: string;
  status: "live_api" | "target_audited" | "roadmap";
  sdkSurface: string;
  roleInToneops: string;
}

export interface TranslateResult {
  translatedText: string;
  sourceLanguageCode: string;
  targetLanguageCode: string;
  model: string;
  requestId?: string | null;
  estimatedCredits: number;
}

const API_BASE = "/api/v1";

/** Map backend-canonical /v1/audio/... URLs through the Next.js /api proxy rewrite. */
export function resolveAudioUrl(rawUrl: string): string {
  if (!rawUrl) return rawUrl;
  if (rawUrl.startsWith("/v1/audio/")) {
    return `/api${rawUrl}`;
  }
  return rawUrl;
}

export async function checkBackendHealth(): Promise<BackendHealth | null> {
  try {
    const response = await fetch("/api/health", { cache: "no-store" });
    if (!response.ok) return null;
    return (await response.json()) as BackendHealth;
  } catch {
    return null;
  }
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!response.ok) {
    let detail = "";
    try {
      const errBody = (await response.json()) as {
        detail?: string | Array<{ msg?: string }>;
        message?: string;
      };
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody.detail) && errBody.detail[0]?.msg) {
        detail = errBody.detail[0].msg;
      } else if (typeof errBody.message === "string") {
        detail = errBody.message;
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new Error(detail ? `Request failed (${response.status}): ${detail}` : `Request failed (${response.status})`);
  }
  return (await response.json()) as T;
}

export async function listRuns(useSampleOnly = true): Promise<ApiResult<BenchmarkRun[]>> {
  if (useSampleOnly) {
    return { data: structuredClone(SAMPLE_RUNS), isSampleData: true };
  }
  try {
    const data = await fetchJson<BenchmarkRun[]>("/runs");
    return { data, isSampleData: false };
  } catch {
    return { data: structuredClone(SAMPLE_RUNS), isSampleData: true };
  }
}

export async function getRun(runId: string, useSampleOnly = true): Promise<ApiResult<BenchmarkRun | null>> {
  if (useSampleOnly || runId.startsWith("run-sample-")) {
    const found = SAMPLE_RUNS.find((run) => run.id === runId) ?? null;
    return { data: found ? structuredClone(found) : null, isSampleData: true };
  }
  try {
    const data = await fetchJson<BenchmarkRun>(`/runs/${encodeURIComponent(runId)}`);
    return { data, isSampleData: false };
  } catch {
    const found = SAMPLE_RUNS.find((run) => run.id === runId) ?? null;
    return { data: found ? structuredClone(found) : null, isSampleData: true };
  }
}

export async function createRun(
  payload: CreateRunPayload,
  useSampleOnly = true,
): Promise<ApiResult<BenchmarkRun>> {
  if (useSampleOnly) {
    const derivedPacks =
      payload.packs.length > 0
        ? payload.packs
        : [payload.customCases?.[0]?.pack || "custom"];
    const derivedTotal =
      payload.packs.length > 0
        ? payload.packs.length * 2
        : Math.max(1, payload.customCases?.length ?? 1);
    const newRun: BenchmarkRun = {
      id: `run-sample-${Date.now().toString().slice(-4)}`,
      title: payload.title.trim() || "Custom sample benchmark",
      createdAt: "Just now",
      packs: derivedPacks,
      models: payload.models,
      speaker: payload.speaker,
      creditCap: payload.creditCap,
      creditsUsed: 0,
      totalCases: derivedTotal,
      completedCases: 0,
      failedCount: 0,
      reviewCount: 0,
      passCount: 0,
      status: "running",
      items: structuredClone(SAMPLE_RUNS[0].items),
    };
    return { data: newRun, isSampleData: true };
  }
  const data = await fetchJson<BenchmarkRun>("/runs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return { data, isSampleData: false };
}

export async function executeRun(runId: string): Promise<ApiResult<BenchmarkRun>> {
  const data = await fetchJson<BenchmarkRun>(`/runs/${encodeURIComponent(runId)}/execute`, {
    method: "POST",
  });
  return { data, isSampleData: false };
}

export async function listPacks(): Promise<{
  packs: Record<string, number>;
  languages: string[];
  totalCases: number;
} | null> {
  try {
    return await fetchJson("/packs");
  } catch {
    return null;
  }
}

export async function submitHumanReview(
  evalId: string,
  humanLabel: HumanLabel,
  useSampleOnly = true,
  runId?: string,
): Promise<ApiResult<{ id: string; humanLabel: HumanLabel }>> {
  if (useSampleOnly || !runId) {
    return { data: { id: evalId, humanLabel }, isSampleData: true };
  }
  const data = await fetchJson<{ id: string; humanLabel: HumanLabel }>(
    `/runs/${encodeURIComponent(runId)}/cases/${encodeURIComponent(evalId)}/review`,
    {
      method: "POST",
      body: JSON.stringify({ label: humanLabel }),
    },
  );
  return { data, isSampleData: false };
}

export async function triggerFixRetest(
  evalId: string,
  useSampleOnly = true,
  runId?: string,
  item?: CaseEvaluation,
): Promise<ApiResult<CaseEvaluation["fixAttempt"]>> {
  if (!useSampleOnly && runId && !runId.startsWith("run-sample-")) {
    const updated = await fetchJson<CaseEvaluation>(
      `/runs/${encodeURIComponent(runId)}/cases/${encodeURIComponent(evalId)}/retest`,
      { method: "POST" },
    );
    return { data: updated.fixAttempt, isSampleData: false };
  }
  if (item) {
    const fix = await fetchJson<NonNullable<CaseEvaluation["fixAttempt"]>>("/retest-adhoc", {
      method: "POST",
      body: JSON.stringify({
        caseId: item.caseId,
        inputText: item.inputText,
        verbatimTranscript: item.verbatimTranscript,
        codemixTranscript: item.codemixTranscript,
        failedReason: item.failedFields[0]?.reason ?? "Pronunciation mismatch.",
        language: item.language,
        pack: item.pack,
        model: item.model,
        speaker: item.speaker,
        wer: item.wer,
        beforeAudioUrl: item.audioUrl,
      }),
    });
    return { data: fix, isSampleData: false };
  }
  return { data: null, isSampleData: true };
}

export async function getScorecard(useSampleOnly = true): Promise<ApiResult<ScorecardSummary>> {
  if (useSampleOnly) {
    return { data: structuredClone(SAMPLE_SCORECARD), isSampleData: true };
  }
  try {
    const data = await fetchJson<ScorecardSummary>("/scorecard");
    return { data, isSampleData: false };
  } catch {
    return { data: structuredClone(SAMPLE_SCORECARD), isSampleData: true };
  }
}

export async function listEcosystem(): Promise<EcosystemProduct[]> {
  return fetchJson<EcosystemProduct[]>("/ecosystem");
}

export async function translatePrompt(payload: {
  text: string;
  sourceLanguageCode: string;
  targetLanguageCode: string;
  model: "mayura:v1" | "sarvam-translate:v1";
  mode: "formal" | "modern-colloquial" | "classic-colloquial" | "code-mixed";
  outputScript: "roman" | "fully-native" | "spoken-form-in-native";
  numeralsFormat: "international" | "native";
}): Promise<TranslateResult> {
  return fetchJson<TranslateResult>("/tools/translate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function identifyLanguage(text: string): Promise<{
  languageCode: string;
  scriptCode?: string | null;
  requestId?: string | null;
}> {
  return fetchJson("/tools/identify-language", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export async function getDocAiCapabilities(): Promise<Record<string, unknown>> {
  return fetchJson<Record<string, unknown>>("/tools/doc-ai/capabilities");
}

export interface DocTestCandidate {
  id: string;
  text: string;
  language: string;
  pack: string;
  entities: Array<{ fieldName: string; fieldType: string; expectedValue: string }>;
}

export async function runTranslateAndAudit(payload: {
  text: string;
  sourceLanguageCode: string;
  targetLanguageCode: string;
  pack: string;
  models: string[];
  speaker: string;
  translateModel: "mayura:v1" | "sarvam-translate:v1";
}): Promise<BenchmarkRun> {
  return fetchJson<BenchmarkRun>("/workflows/translate-and-audit", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function runDocToTests(payload: {
  text: string;
  language: string;
  pack: string;
}): Promise<{ candidates: DocTestCandidate[]; count: number }> {
  return fetchJson("/workflows/doc-to-tests", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function runDocFileToTests(
  file: File,
  language: string,
  pack: string,
): Promise<{
  filename: string;
  extractedPreview: string;
  candidates: DocTestCandidate[];
  count: number;
}> {
  const form = new FormData();
  form.append("file", file, file.name);
  form.append("language", language);
  form.append("pack", pack);
  const response = await fetch(`${API_BASE}/workflows/doc-file-to-tests`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    let detail = "";
    try {
      const err = (await response.json()) as { detail?: string };
      if (typeof err.detail === "string") detail = err.detail;
    } catch {
      // ignore non-JSON
    }
    throw new Error(detail || `File upload failed (${response.status})`);
  }
  return response.json();
}

export async function runDictateToTest(
  file: Blob,
  filename: string,
  languageCode?: string,
): Promise<{
  transcript: string;
  languageCode: string;
  scriptCode?: string | null;
  detectedEntities: Array<{ fieldName: string; fieldType: string; expectedValue: string }>;
  estimatedCredits?: number;
}> {
  const form = new FormData();
  form.append("file", file, filename);
  if (languageCode) form.append("language_code", languageCode);
  const response = await fetch(`${API_BASE}/workflows/dictate-to-test`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    let detail = "";
    try {
      const err = (await response.json()) as { detail?: string };
      if (typeof err.detail === "string") detail = err.detail;
    } catch {
      // ignore non-JSON
    }
    throw new Error(detail || `Dictate failed (${response.status})`);
  }
  return response.json();
}
