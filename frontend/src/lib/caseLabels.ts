const CASE_LABELS: Record<string, string> = {
  "ADV-TAG-LEAK-HI": "Tag Leakage Bug (HI)",
  "ADV-DATE-SLASH-EN": "Slash Date as Fraction",
  "ADV-IFSC-EN": "IFSC Extra-Zero STT Slip",
  "ADV-PAISA-EN": "Decimal Paisa Refund (EN)",
  "ADV-ABBR-EN": "₹50K & Account 0042 (v3)",
  "BANK-HI-01": "Hindi EMI Amount",
  "BANK-EN-01": "English EMI Amount",
  "BANK-BN-01": "Bengali EMI Amount",
  "BANK-GU-01": "Gujarati EMI Amount",
  "RAIL-MR-02": "Marathi PNR Code",
  "RAIL-TA-01": "Tamil PNR Code",
  "RAIL-TE-01": "Telugu PNR Code",
  "RAIL-KN-01": "Kannada PNR Code",
  "HLTH-ML-01": "Malayalam Tablet Dose",
  "HLTH-PA-01": "Punjabi Tablet Dose",
  "HLTH-OD-01": "Odia Syrup Dose",
  "CODE-HI-01": "Hinglish OTP Security",
  "EXPR-EN-01": "English Brand & Fee",
};

export function getCaseDisplayName(caseId: string, pack?: string, language?: string): string {
  if (CASE_LABELS[caseId]) return CASE_LABELS[caseId];
  if (caseId.startsWith("CUSTOM-")) {
    const lang = language ? ` (${language})` : "";
    const domain = pack ? ` ${pack.replace("_", " ")}` : "";
    return `Custom${domain} check${lang}`.trim();
  }
  return caseId;
}
