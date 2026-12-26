import realShowcase from "./realShowcase.json";
import type { BenchmarkRun, ScorecardSummary } from "./types";

export const SAMPLE_SPEAKERS_BY_MODEL = {
  "beta-voice": [
    "aparna_en_companion",
    "ishita_hi_banking",
    "shubh_enhi_ads",
    "simran_enhi_banking_expressive",
    "aparna_hi_customer",
    "ishita_mr_conversational",
    "shubh_en_narration_gentle",
    "roopa_bn_conversational",
    "pooja_gu_customer",
    "kavitha_te_conversation",
  ],
  "bulbul:v4-flash": [
    "ishita_hi_banking",
    "shubh_enhi_ads",
    "simran_enhi_banking_expressive",
    "aparna_hi_customer",
    "ishita_mr_conversational",
    "aparna_en_companion",
    "shubh_en_narration_gentle",
    "roopa_bn_conversational",
    "pooja_gu_customer",
    "kavitha_te_conversation",
  ],
  "bulbul:v3": ["shubh", "priya", "rahul", "ishita", "rohan", "simran", "ritu"],
} as const;

export const SAMPLE_RUNS: BenchmarkRun[] = [
  realShowcase as unknown as BenchmarkRun,
];

export const SAMPLE_SCORECARD: ScorecardSummary = {
  isSampleData: true,
  sampleNotice:
    "Includes 13 real synthesized showcase clips across 11 Indian locales. Judge precision and recall populate once clips are human-labelled.",
  creditsUsed: Number(realShowcase.creditsUsed.toFixed(2)),
  creditBudget: 1000,
  humanLabelledClips: 0,
  judgePrecision: 0,
  judgeRecall: 0,
  fixRecoveryRate: 0,
  worseAfterFixCount: 0,
  honestFailureNote:
    "Adversarial sweep caught real failures: markup tag leakage (<happy> and [LAUGH] spoken aloud in ADV-TAG-LEAK-HI), an extra zero inserted by codemix STT on SBIN0001234 (ADV-IFSC-EN), and un-normalized ₹50K/0042 phrasing on bulbul:v3 (ADV-ABBR-EN).",
  modelRows: [
    {
      model: "bulbul:v4-flash",
      casesRun: 12,
      entityPassRate: 1.0,
      meanWer: 0.27,
      p50TtfaMs: 1420,
      p95TtfaMs: 2800,
      creditsPerCase: 0.18,
    },
    {
      model: "bulbul:v3",
      casesRun: 1,
      entityPassRate: 1.0,
      meanWer: 0.57,
      p50TtfaMs: 920,
      p95TtfaMs: 920,
      creditsPerCase: 0.15,
    },
  ],
};
