# Bridging the Voice Evaluation Gap: A 5-Layer Cross-Modal Verification Protocol for Indian Multilingual Voice Agents

**Document ID:** ToneOps-RES-001  
**Target System:** ToneOps Voice Evaluation Harness and Guardrail Proxy  
**Invented Protocol:** **PRAMA-5L** (*Probabilistic and Rule-Anchored Multimodal Audit: Five-Layer Voice Verification*)  
**Corpus Coverage:** 31 verified peer-reviewed and preprint papers across 7 speech and evaluation domains  

---

## Executive Summary

Voice agents operating in Indian banking, railways, healthcare, and commerce routinely synthesize high-stakes semiotic entities (Indian Rupee amounts, lakh/crore scales, 10-digit PNRs, IFSC banking codes, clinical dosages, and date expressions) inside code-mixed utterances (Hindi-English, Marathi-English, and 10+ regional scripts). Empirical failures observed in production voice pipelines and across 31 surveyed speech and NLP papers converge on a central diagnosis: **standard voice evaluation pipelines (single-pass WER + single-ASR round-trip + uncalibrated LLM-as-a-judge) systematically miss catastrophic entity corruptions while generating high-rate false positives on valid Indian spoken variants.**

To close this gap for ToneOps, we synthesize the literature into a formal **Fundamental Evaluation Gap** and specify **PRAMA-5L** (*Probabilistic and Rule-Anchored Multimodal Audit*), a five-layer verification protocol that separates pre-synthesis template hygiene, dual-mode cross-script entity equivalence, segment-aligned semantic scoring, acoustic/metamorphic probing, and anchor-calibrated judge adjudication with deterministic five-way root-cause attribution.

---

## 1. Verified Literature Table (31 Papers Across 7 Core Areas)

The table below catalogs 31 verified academic papers spanning all seven evaluation dimensions required for Indian multilingual voice agents. Each entry lists its primary focus area, exact publication year, venue or arXiv identifier, core empirical finding, and direct canonical URL.

| ID | Area | Title & Authors | Year | Venue / arXiv ID | Key Finding | Direct URL |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| P01 | 1. Text Norm & Entities | *RNN Approaches to Text Normalization: A Challenge* (Sproat & Jaitly) | 2016 | arXiv:1611.00068 | Pure neural seq2seq text normalization achieves high aggregate accuracy yet suffers unrecoverable semantic errors on numbers, units, and abbreviations. | https://arxiv.org/abs/1611.00068 |
| P02 | 1. Text Norm & Entities | *Neural Models of Text Normalization for Speech Applications* (Zhang, Sproat, Ng, Stahlberg, Peng, Gorman & Roark) | 2019 | *Computational Linguistics* 45(2), J19-2004 | Unconstrained neural TN produces dangerous unit/digit hallucinations (e.g., `3 cm` read as `three kilometers`); finite-state covering grammars are needed to bound errors. | https://aclanthology.org/J19-2004/ |
| P03 | 1. Text Norm & Entities | *Transformer-based Models of Text Normalization for Speech Applications* (Ro, Stahlberg, Wu & Kumar) | 2022 | arXiv:2202.00153 | Two-stage Transformer taggers with fine-tuned BERT sentence context significantly reduce disambiguation errors on context-dependent semiotic classes (years vs. cardinals). | https://arxiv.org/abs/2202.00153 |
| P04 | 1. Text Norm & Entities | *Thutmose Tagger: Single-pass neural model for Inverse Text Normalization* (Antonova, Bakhturina & Ginsburg) | 2022 | arXiv:2208.00064 | Framing ITN as aligned token-level tagging rather than free-form seq2seq generation prevents hallucinated digits, dropped words, and corrupted currency/date spans. | https://arxiv.org/abs/2208.00064 |
| P05 | 1. Text Norm & Entities | *PolyNorm: Few-Shot LLM-Based Text Normalization for Text-to-Speech* (Wong, Alshehri, Kao & He) | 2025 | EMNLP 2025 / arXiv:2511.03080 | Few-shot LLM normalization reduces multilingual TTS WER relative to brittle rule sets, while demonstrating sensitivity to domain semiotic patterns. | https://arxiv.org/abs/2511.03080 |
| P06 | 2. WER vs. Semantics | *Semantic Distance: A New Metric for ASR Performance Analysis Towards Spoken Language Understanding* (Kim, Arora, Le, Yeh, Fuegen, Kalinli & Seltzer) | 2021 | Interspeech 2021 / arXiv:2104.02138 | WER penalizes harmless surface edits equally with meaning-inverting substitutions and correlates poorly with downstream SLU accuracy; RoBERTa SemDist fixes this. | https://arxiv.org/abs/2104.02138 |
| P07 | 2. WER vs. Semantics | *SeMaScore: A New Evaluation Metric for Automatic Speech Recognition Tasks* (Sasindran, Yelchuri & Prabhakar) | 2024 | Interspeech 2024 / arXiv:2401.07506 | Combines character-level segment alignment with contextual embeddings, aligning far closer with human judgment on noisy/atypical speech at 41x the speed of BERTScore. | https://arxiv.org/abs/2401.07506 |
| P08 | 3. Code-Mixed Indic | *Aksharantar: Open Indic-language Transliteration datasets and models for the Next Billion Users* (Madhani et al.) | 2023 | Findings of EMNLP 2023 / arXiv:2205.03018 | Introduces IndicXlit across 21 Indian languages, enabling Roman-to-native script equivalence so valid Hinglish/Indic transliterations do not break string matching. | https://aclanthology.org/2023.findings-emnlp.4/ |
| P09 | 3. Code-Mixed Indic | *Vistaar: Diverse Benchmarks and Training Sets for Indian Language ASR* (Bhogale, Sundaresan, Raman, Javed, Khapra & Kumar) | 2023 | Interspeech 2023 / arXiv:2305.15386 | Benchmarks 59 test sets across 12 Indian languages, proving narrow domain evals misrepresent real-world Indian ASR generalization across accents and channels. | https://arxiv.org/abs/2305.15386 |
| P10 | 3. Code-Mixed Indic | *Code-Mixed Text-to-Speech Synthesis under Low-Resource Constraints* (Joshi & Garera) | 2023 | arXiv:2312.01103 | Demonstrates Hindi-English TTS for Indian voice assistants by mapping Roman terms into a shared Devanagari space, exposing script-boundary pronunciation pitfalls. | https://arxiv.org/abs/2312.01103 |
| P11 | 3. Code-Mixed Indic | *IndicVoices: Towards building an Inclusive Multilingual Speech Dataset for Indian Languages* (Javed et al.) | 2024 | Findings of ACL 2024 / arXiv:2403.01926 | Covers spontaneous and conversational speech across all 22 scheduled Indian languages, highlighting regional and conversational gaps missed by read-speech benchmarks. | https://aclanthology.org/2024.findings-acl.639/ |
| P12 | 3. Code-Mixed Indic | *Rasa: Building Expressive Speech Synthesis Systems for Indian Languages in Low-resource Settings* (Varadhan, Sankar, Raju & Khapra) | 2024 | Interspeech 2024 / arXiv:2407.14056 | Releases expressive multi-style Indian speech synthesis across conversational and Ekman-emotion styles, proving neutral read MOS misses expressive failure modes. | https://arxiv.org/abs/2407.14056 |
| P13 | 4. Round-Trip & Dual ASR | *UTMOS: UTokyo-SaruLab System for VoiceMOS Challenge 2022* (Saeki, Xin, Nakata, Koriyama, Takamichi & Saruwatari) | 2022 | Interspeech 2022 / arXiv:2204.02152 | Acoustic MOS predictors capture perceptual naturalness well but are blind to lexical fidelity, allowing fluent numeric or entity hallucinations to score high. | https://arxiv.org/abs/2204.02152 |
| P14 | 4. Round-Trip & Dual ASR | *Speech Intelligibility Assessment with Uncertainty-Aware Whisper Embeddings and sLSTM* (Zezario, Wisnu, Wang & Tsao) | 2025 | arXiv:2509.03013 | Single-point ASR transcriptions discard decoder uncertainty; entropy and variance features from Whisper embeddings significantly improve intelligibility prediction. | https://arxiv.org/abs/2509.03013 |
| P15 | 4. Round-Trip & Dual ASR | *Best-of-N TTS Evaluation is Confounded by ASR Family Alignment* (Yu & Kang) | 2026 | arXiv:2607.08256 | Same-family ASR verifiers and evaluators exhibit lineage coupling that artificially inflates TTS scores; cross-family rank ensembles are required for unbiased eval. | https://arxiv.org/abs/2607.08256 |
| P16 | 4. Round-Trip & Dual ASR | *ASR-Roundtrip Evaluation Can Mask Context- and Convention-Dependent Reading Errors in Chinese News TTS* (Luo & Wan) | 2026 | arXiv:2608.10606 | Powerful ASR language models auto-correct or normalize erroneous TTS pronunciations of scores, units, and codes during round-trip transcription, creating false negatives. | https://arxiv.org/abs/2608.10606 |
| P17 | 5. LLM-as-Judge Calibration | *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena* (Zheng et al.) | 2023 | NeurIPS 2023 / arXiv:2306.05685 | Establishes systematic position, verbosity, and self-enhancement biases in uncalibrated LLM judges despite >80% agreement under carefully controlled rubrics. | https://arxiv.org/abs/2306.05685 |
| P18 | 5. LLM-as-Judge Calibration | *Judging the Judges: A Systematic Study of Position Bias in LLM-as-a-Judge* (Shi, Ma, Liang, Diao, Ma & Vosoughi) | 2024 | arXiv:2406.07791 | Analyzes 150,000+ pairwise evaluations to show position bias is systematic and intensifies sharply when quality differences between candidates are small. | https://arxiv.org/abs/2406.07791 |
| P19 | 5. LLM-as-Judge Calibration | *AudioJudge: Understanding What Works in Large Audio Model Based Speech Evaluation* (Manakul et al.) | 2026 | EACL 2026 / arXiv:2507.12705 | Decomposed multi-aspect audio judge juries achieve 0.91 Spearman correlation with humans, yet retain measurable verbosity and positional biases needing mitigation. | https://aclanthology.org/2026.eacl-long.168/ |
| P20 | 5. LLM-as-Judge Calibration | *Calibrating LLM Judges for Human and AI Conversations* (Züfle et al.) | 2026 | arXiv:2609.29431 | Pairwise LLM judges degrade on long spoken dialogue transcripts due to order bias; small human-labeled anchor sets enable cross-model score calibration. | https://arxiv.org/abs/2609.29431 |
| P21 | 5. LLM-as-Judge Calibration | *A CaLLM Judge is a Better Judge: Mitigating Bias in LLM-as-a-judge* (Barbera, Stradiotti, Cascioli, Perini, Tax, Haimovich, Davis, Passerini & Pugnana) | 2026 | arXiv:2610.18108 | Post-hoc multicalibration bounds judge errors simultaneously across overlapping subgroups (length, position, domain slices) without sacrificing overall accuracy. | https://arxiv.org/abs/2610.18108 |
| P22 | 6. Adversarial & Metamorphic | *AequeVox: Automated Fairness Testing of Speech Recognition Systems* (Rajan, Udeshi & Chattopadhyay) | 2022 | FASE 2022 / arXiv:2110.09843 | Uses acoustic metamorphic transformations without ground-truth transcripts to expose demographic/accent fairness gaps and non-robust words in commercial ASR. | https://arxiv.org/abs/2110.09843 |
| P23 | 6. Adversarial & Metamorphic | *SR-MT: A Metamorphic Method to Test the Robustness of Speech Recognition Software* (Wang, Ben & Zhang) | 2022 | IEEE/ACM MET 2022 | Solves the speech oracle problem by defining acoustic metamorphic relations that enforce transcription invariance under semantic-preserving perturbations. | https://dl.acm.org/doi/10.1145/3524846.3527339 |
| P24 | 6. Adversarial & Metamorphic | *Speech Robust Bench: A Robustness Benchmark For Speech Recognition* (Shah, Solans Noguero, Heikkila, Raj & Kourtellis) | 2025 | ICLR 2025 / arXiv:2403.07937 | Evaluates ASR models across 114 acoustic, speaker, and synthetic TTS corruptions, documenting severe WER cliffs relative to clean laboratory benchmarks. | https://arxiv.org/abs/2403.07937 |
| P25 | 6. Adversarial & Metamorphic | *Towards Evaluating the Robustness of Automatic Speech Recognition Systems via Audio Style Transfer* (Jin et al.) | 2024 | arXiv:2405.09470 | Demonstrates that manipulating speaking rate, emotion, or acoustic style breaks ASR pipelines while remaining completely natural to human listeners. | https://arxiv.org/abs/2405.09470 |
| P26 | 6. Adversarial & Metamorphic | *AdvTTS: Adversarial Text-to-Speech Synthesis Attack on Speaker Identification Systems* (Zuo, Jia & Li) | 2024 | ICASSP 2024 | Crafts adversarial speech directly through TTS synthesis conditioning rather than Lp waveform noise, bypassing signal defenses while preserving naturalness. | https://ieeexplore.ieee.org/document/10447190 |
| P27 | 7. Prosody & Markup Safety | *Expressive Text-to-Speech using Style Tag* (Kim, Cheon, Choi, Kim & Kim) | 2021 | arXiv:2104.00436 | Introduces inline natural-language style tags for expressive TTS, creating a parser surface where malformed or out-of-vocabulary tags risk prosodic or lexical breakage. | https://arxiv.org/abs/2104.00436 |
| P28 | 7. Prosody & Markup Safety | *EmergentTTS-Eval: Evaluating TTS Models on Complex Prosodic, Expressiveness, and Linguistic Challenges Using Model-as-a-Judge* (Manku, Tang, Shi, Li & Smola) | 2025 | NeurIPS 2025 / arXiv:2505.23009 | Benchmarks expressive TTS on paralinguistic cues, syntactic complexity, and emotional delivery using audio-language judges where WER and MOS fail. | https://arxiv.org/abs/2505.23009 |
| P29 | 7. Prosody & Markup Safety | *NonverbalTTS: A Public English Corpus of Text-Aligned Nonverbal Vocalizations with Emotion Annotations for Text-to-Speech* (Borisov, Spirin & Diatlova) | 2025 | arXiv:2507.13155 | Provides text-aligned nonverbal vocalizations across emotion classes, enabling verification that inline nonverbal cues match intended emotional prosody. | https://arxiv.org/abs/2507.13155 |
| P30 | 7. Prosody & Markup Safety | *NVSpeech: An Integrated and Scalable Pipeline for Human-Like Speech Modeling with Paralinguistic Vocalizations* (Liao et al.) | 2025 | arXiv:2508.04195 | Treats cues like `[Laughter]` as inline decodable tokens alongside lexical text, highlighting the need to verify against tag omission or literal tag vocalization. | https://arxiv.org/abs/2508.04195 |
| P31 | 7. Prosody & Markup Safety | *TTScore: Objective Evaluation of Prosody and Intelligibility in Speech Synthesis via Conditional Prediction of Discrete Tokens* (Ulgen, Du, Lu, Koehn et al.) | 2025 | arXiv:2509.20485 | Decouples reference-free intelligibility (`TTScore-int`) from prosodic structure (`TTScore-pro`) via conditional discrete speech token prediction. | https://arxiv.org/abs/2509.20485 |

---

## 2. The Fundamental Evaluation Gap

Synthesizing findings from P01 through P31 alongside empirical testing on Indian banking, railway, healthcare, and expressive voice packs reveals **five structural blind spots** that cause conventional evaluation stacks (`single-pass WER + single-ASR round-trip + naive LLM-as-a-judge`) to fail systematically on Indian multilingual voice agents:

### 2.1 Equal-Weight Lexical Error vs. Asymmetric Semiotic Risk (P01, P02, P06, P07)
Standard WER assigns identical unit cost to dropping a filler particle (`"जी"` / `"please"`) and corrupting a high-stakes entity (`₹1,840` spoken as `₹1,804`, `2.5 mg` spoken as `25 mg`, or slash date `3/11` spoken as fraction `"three by eleven"`). Conversely, valid Indian spoken expansions (`"₹1,840"` verbalized in Hindi as `"एक हज़ार आठ सौ चालीस रुपये"`) inflate raw string WER above 0.80 even when the spoken utterance is 100% accurate. Pure neural text normalizers (P01, P02) and unaligned metrics cannot bound these localized, catastrophic entity errors.

### 2.2 Single-ASR Round-Trip Blindness and Lineage Coupling (P04, P13, P14, P15, P16)
Evaluating TTS by running one ASR engine in a round-trip loop suffers from bidirectional distortion:
1. **ASR-Induced False Positives (ITN Slips):** Normalized or code-mixed ASR decoders often hallucinate or alter digit sequences during inverse text normalization (P04). For example, an Indian banking IFSC code spoken cleanly character-by-character (`"S B I N zero zero zero one two three four"`) can be inverse-normalized by a code-mixed STT mode into `"SBI N 00001234"` (inserting a phantom fourth zero and splitting the prefix), falsely indicting a correct TTS clip.
2. **ASR-Induced False Negatives (LM Auto-Correction):** Conversely, high-prior ASR language models silently auto-correct ambiguous or slightly mispronounced domain tokens to the expected written form (P16), while acoustic MOS predictors like UTMOS (P13) reward fluent audio even when critical digits are wrong. Moreover, relying on a single ASR family introduces lineage alignment bias (P15) and discards decoder uncertainty (P14).

### 2.3 Cross-Script and Code-Mixed Equivalence Blindness (P08, P09, P10, P11)
Indian voice agents mix Roman English tokens (product names, medical units, acronyms like `EMI`, `IFSC`, `PNR`) inside Devanagari, Tamil, Bengali, Gujarati, Odia, Telugu, Kannada, Malayalam, and Gurmukhi sentences. An ASR transcript may legitimately emit `"एक हज़ार आठ सौ चालीस"`, `"१८४०"`, `"1840"`, or transliterated `"ek hazaar aath so chalis"`. Naive lexical matchers lack cross-script digit translation across the 9 Indic Unicode decimal blocks (`U+0966` through `U+0D66`), Indian scale parsing (`lakh` = $10^5$, `crore` = $10^7$), and Indic-to-Roman transliteration equivalence (P08), producing excessive false alarms across regional packs (P09, P11).

### 2.4 Uncalibrated, Token-Exhausted, and Biased LLM Judges (P17, P18, P19, P20, P21)
Deploying a reasoning LLM directly as a pass/fail judge creates three operational failures:
1. **Calibration and Position/Verbosity Bias:** LLM judges exhibit systematic order preferences on pairwise audio/dialogue comparisons (P17, P18, P19, P20) and subgroup drift across languages unless multicalibrated against human anchors (P21).
2. **Hot-Path Latency and Reasoning Exhaustion:** Invoking heavy reasoning models on every sentence for deterministic numeric comparisons wastes credits and risks `finish_reason="length"` empty outputs when reasoning budgets saturate before emitting structured JSON verdicts.
3. **Lack of Grounded Attribution:** A naive LLM judge cannot reliably distinguish whether a transcript discrepancy came from the TTS frontend, the STT ITN decoder, or an ambiguous user input template.

### 2.5 Unchecked Expressive Markup Leakage and Perturbation Fragility (P12, P22, P23, P24, P25, P26, P27, P28, P29, P30, P31)
Expressive Indian TTS systems accept inline emotion tags (e.g., `<happy>`, `<whisper>`) and paralinguistic cues (e.g., `[LAUGH]`). When a developer or upstream LLM introduces a subtle typo (such as `<hapyp>`), fuzzy tag resolution can silently fail for one tag family while succeeding for another, causing the TTS engine to vocalize raw syntax aloud (`"less than happy, greater than..."`). Simultaneously, expressive conditioning can perturb speaking rate or prosody enough to destabilize downstream ASR or corrupt embedded entities (P25, P26, P28, P30), a failure mode invisible to clean-text WER checks.

---

## 3. Our Invented Method: The PRAMA-5L Evaluation Protocol

We define **PRAMA-5L** (*Probabilistic and Rule-Anchored Multimodal Audit: Five-Layer Voice Verification*), designed specifically for ToneOps across both offline benchmark sweeps and pre-cache verification in the guarded proxy.

```
Input Text + Expressive Tags + Expected Entities + Language
   |
   v
[L1] Pre-Synthesis Surface & Semiotic Hygiene Gate
   |-- (FAIL: Template Formatting Bug / Unknown Markup Precursor)
   v
Synthesize Audio (TTS) + Capture API Warnings & Latency
   |
   +--> [L2] Dual-Mode Cross-Script Entity & Equivalence Verification (verbatim + codemix + cross-family tie-breaker)
   |       |-- Checks 9 Indic digit blocks, Indian scales, transliteration, & Dual-STT concordance
   |
   +--> [L3] Segment-Aligned Semantic & Word Error Decomposition (WER_norm, SeMaScore, markup-leak regex)
   |       |-- Pinpoints timestamped error spans & detects lexicalized tag syntax ("less than ... greater than")
   |
   +--> [L4] Acoustic, Prosodic & Metamorphic Invariance Probe (Signal health + MR-1..MR-4 invariance)
   |       |-- Checks clipping, silence, F0/RMS tag delta, & entity survival under expressive/script perturbations
   |
   v
[L5] Calibrated Judge Adjudication, Self-Consistency & Human-Anchor Loop (triggered on REVIEW / conflicts)
   |-- Position-swapped K=3 jury + anchor-set calibration (P_judge, R_judge, ECE_sub)
   |-- Closed-loop repair (dict_id or text rewrite) -> Single retest -> Outcome {fixed, unchanged, worse}
   v
5-Way Root-Cause Attribution + Release Gate Decision (PASS / REVIEW / FAIL)
```

---

### Layer 1 (`L1`): Pre-Synthesis Surface & Semiotic Hygiene Gate

* **Purpose:** Catch ambiguous text-normalization inputs and malformed expressive markup *before* spending TTS/STT credits, preventing predictable upstream formatting bugs from masquerading as acoustic TTS failures (grounded in P01, P02, P03, P27, P30).
* **Signals & Mathematical Formulation:**
  1. **Markup Tag Grammar Distance:** Let $\mathcal{T}_{\text{markup}}(x)$ be all angle-bracket `<...>` and square-bracket `[...]` tokens in input $x$, and let $\mathcal{V}_{\text{tag}}$ be the validated model tag vocabulary. For each tag $t \in \mathcal{T}_{\text{markup}}(x)$:
     $$d_{\text{tag}}(t) = \min_{v \in \mathcal{V}_{\text{tag}}} \text{Levenshtein}(t, v), \quad L_{\text{tag}}(x) = \sum_{t \in \mathcal{T}_{\text{markup}}(x)} \mathbb{I}[t \notin \mathcal{V}_{\text{tag}} \lor \text{unclosed}(t)]$$
  2. **Semiotic Template Ambiguity Score:** Over high-risk pattern rules $\mathcal{R}_{\text{ambig}}$ (slash dates `\b\d{1,2}/\d{1,2}\b`, ambiguous hyphenated ranges, unspaced mixed-alphanumeric codes without explicit delimiter hints, missing unit spaces):
     $$A_{\text{tmpl}}(x) = \sum_{r \in \mathcal{R}_{\text{ambig}}} w_r \cdot \mathbb{I}[r \text{ matches } x]$$
     where $w_r = 1.0$ for hard ambiguities (e.g., slash dates `3/11` known to verbalize as `"three by eleven"`) and $w_r = 0.4$ for soft ambiguities (e.g., unformatted abbreviations).
  3. **Frontend Warning Capture:** Captures any TTS response `warnings` field indicating auto-resolved tags or unverified quality warnings: $W_{\text{api}} \in \{0, 1\}$.
* **Thresholds:**
  * `PASS`: $L_{\text{tag}}(x) = 0$ and $A_{\text{tmpl}}(x) = 0$ and $W_{\text{api}} = 0$.
  * `REVIEW`: $0 < A_{\text{tmpl}}(x) < 1.0$ OR ($W_{\text{api}} = 1$ with confirmed benign auto-correction).
  * `FAIL`: $L_{\text{tag}}(x) \ge 1$ (unknown/malformed tag such as `<hapyp>` not in $\mathcal{V}_{\text{tag}}$) OR $A_{\text{tmpl}}(x) \ge 1.0$ (hard template ambiguity such as `3/11`).

---

### Layer 2 (`L2`): Dual-Mode Cross-Script Entity & Equivalence Verification

* **Purpose:** Verify 100% preservation of critical entities (currency, clinical dosages, PNR/OTP/IFSC codes, dates) while eliminating false failures caused by Indic script divergence, Indian number phrasing, and single-ASR ITN hallucinations (grounded in P04, P08, P09, P10, P11, P15, P16).
* **Signals & Mathematical Formulation:**
  1. **Dual-Mode Decoding:** Transcribe synthesized audio $y$ using two complementary STT modes:
     * Raw lexical/phonetic `verbatim` transcript $T_{\text{verb}}$ with word-level timestamps $\{(w_j, t^{\text{start}}_j, t^{\text{end}}_j)\}$.
     * Inverse-normalized `codemix` transcript $T_{\text{cm}}$.
  2. **Canonical Equivalence Operator $\Phi_{\text{ind}}(\cdot)$:** Maps every text span through:
     * 9-block Indic decimal digit normalization (`U+0966` Devanagari, `U+09E6` Bengali, `U+0A66` Gurmukhi, `U+0AE6` Gujarati, `U+0B66` Odia, `U+0BE6` Tamil, `U+0C66` Telugu, `U+0CE6` Kannada, `U+0D66` Malayalam to ASCII `0`–`9`).
     * Spoken number parsing across English (`hundred`, `thousand`, `lakh`, `crore`) and regional Indic numerals.
     * Cross-script transliteration set $\tau(e)$ (IndicXlit-style Roman $\leftrightarrow$ native mapping, P08) with fuzzy character threshold $\text{Sim}_{\text{char}} \ge 0.72$ for non-numeric named entities.
  3. **Per-Entity Dual Concordance & Entity-Critical F1:** For each critical entity $e \in \mathcal{E}(x)$ with canonical accepted set $\mathcal{A}(e)$:
     $$m_{\text{verb}}(e) = \mathbb{I}[\Phi_{\text{ind}}(T_{\text{verb}}) \cap \mathcal{A}(e) \neq \emptyset], \quad m_{\text{cm}}(e) = \mathbb{I}[\Phi_{\text{ind}}(T_{\text{cm}}) \cap \mathcal{A}(e) \neq \emptyset]$$
     $$\Delta_{\text{STT}}(e) = \mathbb{I}[m_{\text{verb}}(e) \neq m_{\text{cm}}(e)]$$
     $$F_{1,\text{ent}} = \frac{1}{|\mathcal{E}(x)|} \sum_{e \in \mathcal{E}(x)} \mathbb{I}[m_{\text{verb}}(e) \lor m_{\text{cm}}(e) = 1] \quad (\text{or } 1.0 \text{ if } \mathcal{E}=\emptyset \land \text{WER}_{\text{norm}} \le 0.15)$$
  4. **Cross-Family Verifier Tie-Breaker (P15):** Whenever $\Delta_{\text{STT}}(e) = 1$ (e.g., `verbatim` hears `"S B I N zero zero zero one two three four"` while `codemix` emits `"SBI N 00001234"`) or when both modes fail on a high-risk entity, invoke an independent cross-family ASR verifier $T_{\text{sec}}$ (e.g., Whisper-family or CTC-based acoustic decoder) to break same-family lineage coupling and isolate TTS synthesis faults from primary STT ITN slips.
* **Thresholds:**
  * `PASS`: $F_{1,\text{ent}} = 1.0$ AND $\forall e \in \mathcal{E}, \Delta_{\text{STT}}(e) = 0$ (or $T_{\text{sec}}$ confirms valid spoken entity when $\Delta_{\text{STT}}(e)=1$).
  * `REVIEW`: $\exists e \in \mathcal{E}$ with $\Delta_{\text{STT}}(e) = 1$ (mode disagreement requiring tie-breaker/human confirmation) OR transliteration-only match ($0.72 \le \text{Sim}_{\text{char}} < 0.88$).
  * `FAIL`: $F_{1,\text{ent}} < 1.0$ with concordant failure ($m_{\text{verb}}(e) = 0 \land m_{\text{cm}}(e) = 0$) confirmed by $T_{\text{sec}}$.

---

### Layer 3 (`L3`): Segment-Aligned Semantic & Word Error Decomposition

* **Purpose:** Replace brittle raw WER pass/fail thresholds with a risk-aware decomposition that distinguishes benign surface phrasing from semantic drift and detects spoken markup-tag leakage (grounded in P06, P07, P14, P30).
* **Signals & Mathematical Formulation:**
  1. **Normalized Word Error Rate ($\text{WER}_{\text{norm}}$):** Computed on $\Phi_{\text{ind}}$-normalized expected text and normalized `codemix` (or `verbatim` fallback) transcripts so valid digit/currency formatting differences do not inflate error counts.
  2. **Segment-Aligned Semantic Score ($S_{\text{SeMa}}$):** Following SeMaScore (P07), align expected and heard phrases into $K$ segments $(s_k^{\text{ref}}, s_k^{\text{hyp}})$ via character-level edit alignment, then weight contextual multilingual embedding similarity by segment length $\alpha_k$ and complement of Match Error Rate ($\text{MER}_k$):
     $$S_{\text{SeMa}} = \frac{\sum_{k=1}^{K} \alpha_k \cdot \cos\big(\mathbf{h}(s_k^{\text{ref}}),\, \mathbf{h}(s_k^{\text{hyp}})\big) \cdot (1 - \text{MER}_k)}{\sum_{k=1}^{K} \alpha_k} \in [0, 1]$$
  3. **Markup Leakage Detector ($M_{\text{leak}}$):** Scans `verbatim` transcript $T_{\text{verb}}$ for literal vocalization of markup delimiters or tag identifiers (e.g., regex patterns for `"less than"`, `"greater than"`, `"open bracket"`, `"close bracket"`, `"slash"`, or raw tag words like `"hapyp"` / `"laugh"` spoken when bracketed in input):
     $$M_{\text{leak}}(x, T_{\text{verb}}) = \mathbb{I}[\mathcal{T}_{\text{markup}}(x) \neq \emptyset \land \text{leak\_pattern\_hits}(T_{\text{verb}}) > 0]$$
  4. **Timestamped Fault Localization:** Maps every mismatched or variant token span $[i_1, i_2)$ to its acoustic window $[t^{\text{start}}_{j_1}, t^{\text{end}}_{j_2-1}]$ for rapid QA audio inspection.
* **Thresholds:**
  * `PASS`: $M_{\text{leak}} = 0$ AND $\text{WER}_{\text{norm}} \le 0.15$ AND $S_{\text{SeMa}} \ge 0.88$.
  * `REVIEW`: $M_{\text{leak}} = 0$ AND ($0.15 < \text{WER}_{\text{norm}} \le 0.30$ OR $0.75 \le S_{\text{SeMa}} < 0.88$).
  * `FAIL`: $M_{\text{leak}} = 1$ (literal markup tag spoken aloud) OR ($\text{WER}_{\text{norm}} > 0.30$ AND $S_{\text{SeMa}} < 0.75$).

---

### Layer 4 (`L4`): Acoustic, Prosodic & Metamorphic Invariance Probe

* **Purpose:** Ensure acoustic integrity, verify that expressive/paralinguistic tags produce genuine prosodic shifts rather than flat silence or broken synthesis, and detect brittle model behavior under semantic-preserving input perturbations (grounded in P12, P13, P22, P23, P24, P25, P26, P28, P29, P31).
* **Signals & Mathematical Formulation:**
  1. **Acoustic Signal Health:**
     * Clipping ratio: $r_{\text{clip}} = \frac{1}{T}\sum_{t=1}^{T} \mathbb{I}[|y[t]| \ge 0.99]$
     * RMS loudness (dBFS): $E_{\text{RMS}} = 20 \log_{10}\sqrt{\frac{1}{T}\sum_{t=1}^{T} y[t]^2}$
     * Silence/truncation ratio: $r_{\text{sil}}$ (fraction of frames below $-45$ dBFS) and total duration $D_{\text{sec}}$.
  2. **Expressive Prosody Shift ($\Delta_{\text{pros}}$):** For prompts containing expressive tags (`<happy>`, `<whisper>`, `[LAUGH]`), compare pitch coefficient of variation $CV_{F0} = \sigma_{F0}/\mu_{F0}$ and RMS delta against a neutral baseline synthesis of the untagged text:
     $$\Delta_{\text{pros}} = |CV_{F0}(\text{tagged}) - CV_{F0}(\text{neutral})| + 0.05 \cdot |E_{\text{RMS}}(\text{tagged}) - E_{\text{RMS}}(\text{neutral})|$$
  3. **Four Metamorphic Relations ($\text{MR-1}$ to $\text{MR-4}$):** Run on regression/adversarial sweeps (P22, P23, P24):
     * **MR-1 (Semiotic Format Invariance):** `₹1,840` vs. `Rs 1840` vs. `रुपये 1840` must preserve $F_{1,\text{ent}} = 1.0$.
     * **MR-2 (Code-Mix Script Invariance):** Romanized vs. native-script surrounding context must keep $\Delta S_{\text{SeMa}} \le 0.05$ and $F_{1,\text{ent}} = 1.0$.
     * **MR-3 (Expressive Conditioning Safety):** Adding valid expressive tags must not degrade entity preservation ($F_{1,\text{ent}}(\text{tagged}) \ge F_{1,\text{ent}}(\text{neutral})$).
     * **MR-4 (Telecom Channel Perturbation):** Downsampling to 8 kHz with 18 dB SNR telephony noise measures STT audit sensitivity vs. underlying TTS defect.
     $$V_{\text{MR}}(x, x') = \mathbb{I}[F_{1,\text{ent}}(x') < F_{1,\text{ent}}(x) \lor \Delta S_{\text{SeMa}}(x, x') > 0.12]$$
* **Thresholds:**
  * `PASS`: $r_{\text{clip}} \le 0.001$, $E_{\text{RMS}} \in [-32, -10]$ dBFS, $r_{\text{sil}} \le 0.45$, $D_{\text{sec}} \ge 0.25$, $V_{\text{MR}} = 0$, and (when expressive tags present) $\Delta_{\text{pros}} \ge 0.05$.
  * `REVIEW`: $0.001 < r_{\text{clip}} \le 0.01$ OR $\Delta_{\text{pros}} < 0.05$ on an expressive-tagged prompt (flat/ignored style tag) OR MR-4 channel degradation only.
  * `FAIL`: $r_{\text{clip}} > 0.01$ OR $D_{\text{sec}} < 0.25$ OR $r_{\text{sil}} > 0.80$ OR $V_{\text{MR}} = 1$ (expressive conditioning or script variant breaks entity integrity).

---

### Layer 5 (`L5`): Calibrated Judge Adjudication, Self-Consistency & Human-Anchor Loop

* **Purpose:** Resolve ambiguous `REVIEW` cases from L1–L4 without bias or token-budget collapse, continuously measure judge accuracy against human-labeled anchors, and verify pronunciation repairs before closing the loop (grounded in P17, P18, P19, P20, P21).
* **Signals & Mathematical Formulation:**
  1. **Selective Triggering & Token-Budget Guard:** L5 runs *only* when L1–L4 returns `REVIEW` or pairwise model A/B adjudication is requested. Reasoning effort is capped with reserved output token headroom and deterministic schema fallback so `finish_reason="length"` never produces an unparsed verdict.
  2. **Decomposed Self-Consistent & Position-Swapped Jury:**
     * Evaluates entity equivalence, semantic naturalness, and expressive appropriateness as separate sub-scores (P19).
     * For pairwise model comparisons $(A, B)$, runs bidirectional order-swapping $((A, B)$ and $(B, A))$:
       $$PI = \mathbb{I}[\text{pref}(A, B) = \text{flip}(\text{pref}(B, A))]$$
     * Runs $K=3$ symmetric self-consistency passes for ambiguous single-clip reviews:
       $$SC = \frac{1}{K} \sum_{k=1}^{K} \mathbb{I}[\hat{y}_k = \hat{y}_{\text{maj}}]$$
  3. **Anchor-Set Multicalibration (P20, P21):** Using a stratified golden anchor set $\mathcal{D}_{\text{anchor}}$ labeled by QA reviewers across language $\times$ pack subgroups $g$, fit a monotonic calibration map $\hat{p}_{\text{cal}} = g_{\text{anchor}}(s_{\text{judge}})$ and track:
     $$P_{\text{judge}} = \frac{\text{TP}_{\text{flag}}}{\text{TP}_{\text{flag}} + \text{FP}_{\text{flag}}}, \quad R_{\text{judge}} = \frac{\text{TP}_{\text{flag}}}{\text{TP}_{\text{flag}} + \text{FN}_{\text{flag}}}, \quad \text{ECE}_{\text{sub}} = \sum_{g} \frac{|B_g|}{N} |\text{acc}(B_g) - \text{conf}(B_g)|$$
  4. **Closed-Loop Repair & Single Retest:** For confirmed TTS failures, propose a structured pronunciation dictionary entry (`dict_id`) or minimal pre-TTS text rewrite, re-synthesize once, and re-run L1–L4 to classify outcome as `fixed`, `unchanged`, or `worse`.
* **Thresholds:**
  * `PASS`: $SC = 1.0$, $\hat{p}_{\text{cal}}(\text{valid\_variant}) \ge 0.85$, and pairwise $PI = 1$.
  * `REVIEW` (Escalate to Human QA): $SC < 1.0$ OR $\hat{p}_{\text{cal}} \in [0.40, 0.85)$ OR $PI = 0$ OR subgroup $P_{\text{judge}}(g) < 0.80$.
  * `FAIL` (Confirmed Bug / CI Blocker): Confirmed by human label or $\hat{p}_{\text{cal}}(\text{bug}) \ge 0.85$ with $SC = 1.0$. CI release gates block builds if any critical banking/clinical entity fails concordantly, if `worse` > 0 after repair, or if global judge calibration drops below $P_{\text{judge}} \ge 0.85$ and $R_{\text{judge}} \ge 0.80$.

---

## 4. Five-Way Failure Attribution Rules

Every flagged evaluation clip is deterministically routed into exactly one of five root-cause categories using the decision rules below. This prevents STT artifacts, upstream template mistakes, and valid Indian linguistic variants from polluting TTS bug reports.

| Attribution Class | Triggering Layer(s) | Exact Diagnostic Signature | Example from Indian Voice Packs | Automated Action / Remediation |
| :--- | :---: | :--- | :--- | :--- |
| **1. Template Formatting Bug** | L1 -> L2/L3 | $A_{\text{tmpl}}(x) \ge 1.0$ in L1 (e.g., slash date or unspaced code) AND TTS faithfully reads literal ambiguity (`"three by eleven"`). | Input `"appointment on 3/11"` spoken as `"three by eleven"` instead of `"3 November"`. | Block at pre-synthesis gate; rewrite template into canonical spoken-safe date/unit format. |
| **2. Prosodic / Markup Leak** | L1, L3, L4 | ($L_{\text{tag}}(x) \ge 1$ in L1) OR ($M_{\text{leak}} = 1$ in L3) OR (expressive prompt yields $\Delta_{\text{pros}} < 0.05$ or $V_{\text{MR}}=1$ in L4). | `<hapyp>You came back!` spoken as `"Less than happy, greater than, you came back"`. | Strip/reject invalid tags pre-synthesis; log reproducible markup-parser bug if tag is in documented spec. |
| **3. TTS Bug** | L2, L3, L4, L5 | Concordant L2 entity mismatch ($m_{\text{verb}}(e)=0 \land m_{\text{cm}}(e)=0$) confirmed by cross-family $T_{\text{sec}}$, OR ($S_{\text{SeMa}} < 0.75 \land \text{WER}_{\text{norm}} > 0.30$), OR L4 clipping/truncation ($r_{\text{clip}} > 0.01$ / $D_{\text{sec}} < 0.25$). | `"2.5 mg"` spoken as `"twenty five mg"`, or `"1,25,000"` drops a zero. | Trigger L5 closed-loop repair (`dict_id` override or semiotic text rewrite) and retest once; block CI on unfixed critical entities. |
| **4. STT Slip (False Positive)** | L2 -> L5 | Dual-STT disagreement $\Delta_{\text{STT}}(e) = 1$ where `verbatim` $T_{\text{verb}}$ and tie-breaker $T_{\text{sec}}$ contain exact spoken digits/letters, while `codemix` $T_{\text{cm}}$ hallucinates or drops digits. | Input `SBIN0001234`: `verbatim` hears `"S B I N zero zero zero one two three four"`, `codemix` writes `"SBI N 00001234"`. | Reclassify clip as `PASS` for TTS quality; log STT ITN regression in audit log without failing TTS release gate. |
| **5. Valid Spoken Variant** | L2, L3, L5 | Entity matched via $\Phi_{\text{ind}}$ (9-block Indic digits, `lakh`/`crore` expansion, or IndicXlit transliteration) OR ($S_{\text{SeMa}} \ge 0.88$ despite $\text{WER}_{\text{norm}} > 0.15$) verified by L5 anchor calibration. | `"₹1,840"` spoken as `"एक हज़ार आठ सौ चालीस रुपये"` or `"one thousand eight hundred forty rupees"`. | Auto-clear to `PASS` and append normalized spoken form to case's accepted equivalence cache $\mathcal{A}(e)$. |

---

## 5. Summary of Thresholds and Release-Gate Policy

| Layer | `PASS` Condition | `REVIEW` Condition | `FAIL` Condition |
| :--- | :--- | :--- | :--- |
| **L1: Pre-Synthesis Hygiene** | $L_{\text{tag}} = 0 \land A_{\text{tmpl}} = 0 \land W_{\text{api}} = 0$ | $0 < A_{\text{tmpl}} < 1.0 \lor W_{\text{api}} = 1$ | $L_{\text{tag}} \ge 1 \lor A_{\text{tmpl}} \ge 1.0$ |
| **L2: Cross-Script Entity** | $F_{1,\text{ent}} = 1.0 \land \forall e,\Delta_{\text{STT}}(e) = 0$ | $\exists e, \Delta_{\text{STT}}(e) = 1 \lor 0.72 \le \text{Sim}_{\text{char}} < 0.88$ | $F_{1,\text{ent}} < 1.0$ (concordant + $T_{\text{sec}}$ confirmed) |
| **L3: Semantic & Alignment** | $M_{\text{leak}} = 0 \land \text{WER}_{\text{norm}} \le 0.15 \land S_{\text{SeMa}} \ge 0.88$ | $0.15 < \text{WER}_{\text{norm}} \le 0.30 \lor 0.75 \le S_{\text{SeMa}} < 0.88$ | $M_{\text{leak}} = 1 \lor (\text{WER}_{\text{norm}} > 0.30 \land S_{\text{SeMa}} < 0.75)$ |
| **L4: Acoustic & Metamorphic** | $r_{\text{clip}} \le 0.001 \land r_{\text{sil}} \le 0.45 \land V_{\text{MR}} = 0 \land \Delta_{\text{pros}} \ge 0.05$ | $0.001 < r_{\text{clip}} \le 0.01 \lor \Delta_{\text{pros}} < 0.05$ | $r_{\text{clip}} > 0.01 \lor r_{\text{sil}} > 0.80 \lor D_{\text{sec}} < 0.25 \lor V_{\text{MR}} = 1$ |
| **L5: Calibrated Judge & Anchor** | $SC = 1.0 \land \hat{p}_{\text{cal}}(\text{valid}) \ge 0.85 \land PI = 1$ | $SC < 1.0 \lor \hat{p}_{\text{cal}} \in [0.40, 0.85) \lor PI = 0$ | Human-confirmed bug $\lor$ ($\hat{p}_{\text{cal}}(\text{bug}) \ge 0.85 \land SC = 1.0$) |

By combining deterministic Indic semiotic rules (L1–L2), segment-aligned semantic verification (L3), metamorphic acoustic probing (L4), and multicalibrated judge adjudication (L5), **PRAMA-5L** enables ToneOps to separate genuine synthesis defects from STT decoding noise and legitimate Indian multilingual variation at production scale.
