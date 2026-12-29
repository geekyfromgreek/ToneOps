"""Live Sarvam voice evaluation and one-retry repair pipeline."""

from __future__ import annotations

import base64
import json
import logging
import re
import struct
import tempfile
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from sarvamai import SarvamAI

from toneops.cache import VoiceEvalCache
from toneops.checkers import evaluate_case_deterministic
from toneops.credit_breaker import CreditBreaker, estimate_single_case_credits
from toneops.model_breaker import ModelCircuitBreaker
from toneops.packs import EvalCaseSpec
from toneops.schemas import (
    CaseEvaluation,
    FixAttempt,
    FixOutcome,
    ModelId,
    WordTimestamp,
)

AUDIO_ROOT = Path("data/audio")


@dataclass(frozen=True)
class SynthesisResult:
    audio_bytes: bytes
    latency_ms: int
    duration_sec: float


@dataclass(frozen=True)
class TranscriptionResult:
    verbatim: str
    codemix: str
    word_timestamps: list[WordTimestamp] | None


class SarvamVoiceClient(Protocol):
    """Protocol implemented by both LiveSarvamVoiceClient and test fakes."""

    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
    ) -> SynthesisResult: ...

    def transcribe_dual(
        self,
        *,
        audio_path: Path,
        language_code: str,
    ) -> TranscriptionResult: ...

    def propose_repair(
        self,
        *,
        expected_text: str,
        heard_text: str,
        failed_reason: str,
    ) -> str: ...


def wrap_mulaw_as_wav(raw_bytes: bytes, sample_rate: int = 8000) -> bytes:
    """Wrap headerless raw PCMU (G.711 mu-law) bytes in a 44-byte RIFF/WAVE format-7 header."""
    if raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WAVE":
        return raw_bytes
    channels = 1
    bits_per_sample = 8
    byte_rate = sample_rate * channels * (bits_per_sample // 8)
    block_align = channels * (bits_per_sample // 8)
    data_size = len(raw_bytes)
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        7,  # WAVE_FORMAT_MULAW (PCMU)
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b"data",
        data_size,
    )
    return header + raw_bytes


def _estimate_wav_duration(audio_bytes: bytes, default_sec: float = 3.5) -> float:
    """Estimate WAV duration from the RIFF byte_rate header, with PCM fallback."""
    if len(audio_bytes) <= 44:
        return default_sec
    if audio_bytes.startswith(b"RIFF") and audio_bytes[8:12] == b"WAVE":
        # Read byte_rate (uint32 LE at offset 28) when fmt chunk is standard 16-byte PCM/PCMU.
        byte_rate = struct.unpack_from("<I", audio_bytes, 28)[0]
        if byte_rate > 0:
            return round(max(0.1, (len(audio_bytes) - 44) / float(byte_rate)), 2)
    # Standard 22050/24000 Hz 16-bit mono WAV estimate (~44100 bytes/sec)
    return round(max(0.5, (len(audio_bytes) - 44) / 44100.0), 2)


def _find_silence_split_frame(
    raw_window: bytes,
    *,
    nchannels: int,
    sampwidth: int,
    framerate: int,
    window_start_frame: int,
) -> int:
    """Return the frame index of the quietest 100ms slice inside raw_window.

    Supports 16-bit PCM directly via stdlib `struct`. On all-silent or unsupported
    PCM formats, returns the end of the window so callers keep the full chunk budget.
    """
    bytes_per_frame = max(1, nchannels * sampwidth)
    total_frames = len(raw_window) // bytes_per_frame
    if sampwidth != 2 or total_frames <= 0 or framerate <= 0:
        return window_start_frame + total_frames

    step_frames = max(1, int(framerate * 0.1))  # 100 ms energy window
    best_offset = total_frames
    best_energy: float | None = None
    # Iterate from the end backwards so ties prefer the longest chunk (and exact cap on silence).
    offset = max(0, total_frames - step_frames)
    while offset >= 0:
        byte_start = offset * bytes_per_frame
        byte_end = min(len(raw_window), (offset + step_frames) * bytes_per_frame)
        chunk = raw_window[byte_start:byte_end]
        sample_count = len(chunk) // 2
        if sample_count > 0:
            samples = struct.unpack(f"<{sample_count}h", chunk[: sample_count * 2])
            energy = sum(abs(s) for s in samples) / float(sample_count)
            if best_energy is None or energy < best_energy:
                best_energy = energy
                best_offset = min(total_frames, offset + step_frames // 2)
                if energy == 0.0:
                    # Keep the end boundary only if the whole tail is pure zero silence.
                    if offset + step_frames >= total_frames:
                        best_offset = total_frames
                    break
        if offset == 0:
            break
        offset = max(0, offset - step_frames)
    return window_start_frame + best_offset


def split_wav_chunks(
    audio_path: Path,
    *,
    max_chunk_sec: float = 25.0,
    silence_lookback_sec: float = 5.0,
) -> tuple[list[tuple[Path, float]], list[Path]]:
    """Split a PCM WAV file longer than max_chunk_sec into sequential WAV chunks.

    Prefers splitting at the quietest 100ms pause inside the last silence_lookback_sec
    before max_chunk_sec (for 16-bit PCM) so spoken digit sequences are not cut mid-token.
    Returns (chunks, temp_paths) where each chunk is (path, offset_sec).
    Falls back to [(audio_path, 0.0)] when the file fits inside max_chunk_sec
    or is not a standard PCM WAV readable by Python's wave module.
    """
    try:
        with wave.open(str(audio_path), "rb") as reader:
            params = reader.getparams()
            if params.framerate <= 0 or params.nframes <= 0:
                return [(audio_path, 0.0)], []
            total_sec = params.nframes / float(params.framerate)
            if total_sec <= max_chunk_sec:
                return [(audio_path, 0.0)], []
            frames_per_chunk = max(1, int(params.framerate * max_chunk_sec))
            lookback_frames = max(0, int(params.framerate * max(0.0, silence_lookback_sec)))
            min_chunk_frames = max(1, frames_per_chunk - lookback_frames)
            chunks: list[tuple[Path, float]] = []
            temp_paths: list[Path] = []
            frame_offset = 0
            while frame_offset < params.nframes:
                remaining = params.nframes - frame_offset
                if remaining <= frames_per_chunk:
                    frames_to_read = remaining
                elif lookback_frames > 0 and params.sampwidth == 2:
                    reader.setpos(frame_offset + min_chunk_frames)
                    raw_win = reader.readframes(frames_per_chunk - min_chunk_frames)
                    split_frame = _find_silence_split_frame(
                        raw_win,
                        nchannels=params.nchannels,
                        sampwidth=params.sampwidth,
                        framerate=params.framerate,
                        window_start_frame=frame_offset + min_chunk_frames,
                    )
                    frames_to_read = max(min_chunk_frames, split_frame - frame_offset)
                    reader.setpos(frame_offset)
                else:
                    frames_to_read = frames_per_chunk
                raw = reader.readframes(frames_to_read)
                if not raw:
                    break
                with tempfile.NamedTemporaryFile(
                    suffix=".wav", prefix="toneops_chunk_", delete=False
                ) as tmp:
                    tmp_path = Path(tmp.name)
                with wave.open(str(tmp_path), "wb") as writer:
                    writer.setnchannels(params.nchannels)
                    writer.setsampwidth(params.sampwidth)
                    writer.setframerate(params.framerate)
                    writer.writeframes(raw)
                chunks.append((tmp_path, frame_offset / float(params.framerate)))
                temp_paths.append(tmp_path)
                frame_offset += frames_to_read
            return (chunks or [(audio_path, 0.0)]), temp_paths
    except (wave.Error, EOFError, OSError):
        return [(audio_path, 0.0)], []


def _extract_word_timestamps(
    stt_resp: object,
    *,
    offset_sec: float = 0.0,
) -> list[WordTimestamp] | None:
    words = getattr(stt_resp, "words", None)
    if not words:
        return None
    parsed: list[WordTimestamp] = []
    for w in words:
        text = getattr(w, "word", None) or getattr(w, "text", None)
        start = getattr(w, "start", None)
        end = getattr(w, "end", None)
        if text is not None and start is not None and end is not None:
            parsed.append(
                WordTimestamp(
                    text=str(text),
                    start_sec=round(float(start) + offset_sec, 3),
                    end_sec=round(float(end) + offset_sec, 3),
                )
            )
    return parsed or None


def sanitize_keyterms(
    raw_terms: list[str] | None, *, max_terms: int = 50, max_len: int = 64
) -> list[str]:
    """Normalize domain hotword keyterms for Saaras STT (up to 50 terms, <=64 chars each)."""
    if not raw_terms:
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for term in raw_terms:
        val = " ".join(str(term).split()).strip()[:max_len]
        if not val:
            continue
        low = val.lower()
        if low in seen:
            continue
        seen.add(low)
        cleaned.append(val)
        if len(cleaned) >= max_terms:
            break
    return cleaned


class LiveSarvamVoiceClient:
    """Adapter around the pinned sarvamai==0.1.54a1 SDK."""

    def __init__(
        self,
        *,
        api_key: str,
        timeout_sec: float = 90.0,
        stt_model: str = "saaras:v4",
        llm_model: str = "sarvam-105b",
        model_resolver: object | None = None,
    ) -> None:
        self._client = SarvamAI(api_subscription_key=api_key, timeout=timeout_sec)
        self._stt_model = stt_model
        self._llm_model = llm_model
        self._model_resolver = model_resolver

    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
        output_audio_codec: str = "wav",
        speech_sample_rate: int | None = None,
    ) -> SynthesisResult:
        resolved_model = (
            self._model_resolver(model) if callable(self._model_resolver) else model
        )
        kwargs: dict[str, object] = {
            "text": text,
            "language_code": language_code,
            "speaker": speaker,
            "model": resolved_model,
            "output_audio_codec": output_audio_codec,
        }
        if speech_sample_rate is not None:
            kwargs["speech_sample_rate"] = speech_sample_rate
        if dict_id:
            kwargs["dict_id"] = dict_id

        t0 = time.perf_counter()
        resp = self._client.text_to_speech.convert(**kwargs)
        latency_ms = round((time.perf_counter() - t0) * 1000)
        if not resp.audios:
            raise RuntimeError("TTS response returned no audio payloads.")
        audio_bytes = base64.b64decode(resp.audios[0])
        if output_audio_codec.lower() == "mulaw":
            audio_bytes = wrap_mulaw_as_wav(
                audio_bytes, sample_rate=speech_sample_rate or 8000
            )
        return SynthesisResult(
            audio_bytes=audio_bytes,
            latency_ms=latency_ms,
            duration_sec=_estimate_wav_duration(audio_bytes),
        )

    def transcribe_dual(
        self,
        *,
        audio_path: Path,
        language_code: str,
        keyterms: list[str] | None = None,
    ) -> TranscriptionResult:
        chunks, temp_paths = split_wav_chunks(audio_path, max_chunk_sec=25.0)
        clean_terms = sanitize_keyterms(keyterms)
        verb_parts: list[str] = []
        mix_parts: list[str] = []
        all_timestamps: list[WordTimestamp] = []
        try:
            for chunk_path, offset_sec in chunks:
                with chunk_path.open("rb") as f_verb:
                    verb_resp = self._client.speech_to_text.transcribe(
                        file=f_verb,
                        model=self._stt_model,
                        mode="verbatim",
                        language_code=language_code,
                        with_timestamps=True,
                        timestamp_granularity="word",
                    )
                mix_kwargs: dict[str, object] = {
                    "file": None,
                    "model": self._stt_model,
                    "mode": "codemix",
                    "language_code": language_code,
                }
                if clean_terms:
                    mix_kwargs["keyterms"] = clean_terms
                with chunk_path.open("rb") as f_mix:
                    mix_kwargs["file"] = f_mix
                    mix_resp = self._client.speech_to_text.transcribe(**mix_kwargs)  # type: ignore[arg-type]

                if verb_resp.transcript and verb_resp.transcript.strip():
                    verb_parts.append(verb_resp.transcript.strip())
                if mix_resp.transcript and mix_resp.transcript.strip():
                    mix_parts.append(mix_resp.transcript.strip())
                chunk_ts = _extract_word_timestamps(verb_resp, offset_sec=offset_sec)
                if chunk_ts:
                    all_timestamps.extend(chunk_ts)
        finally:
            for tmp in temp_paths:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
        return TranscriptionResult(
            verbatim=" ".join(verb_parts),
            codemix=" ".join(mix_parts),
            word_timestamps=all_timestamps or None,
        )

    def propose_repair(
        self,
        *,
        expected_text: str,
        heard_text: str,
        failed_reason: str,
    ) -> str:
        """Ask sarvam-105b for one rewritten sentence, falling back if content is empty."""
        try:
            resp = self._client.chat.completions(
                model=self._llm_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Rewrite the input sentence for Indian speech synthesis. "
                            "Rules: (1) Always interpret slash dates in Indian DD/MM order "
                            "(e.g. 3/11 -> '3 November', NEVER 'March 11'). "
                            "(2) Strip any misspelled or stray markup tags like <hapyp> or [LAUGHH]. "
                            "(3) Remove commas in Indian currency and keep exact digits/decimals. "
                            "Output only the rewritten sentence."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Input: {expected_text}\n"
                            f"Heard: {heard_text}\n"
                            f"Issue: {failed_reason}"
                        ),
                    },
                ],
                temperature=0.0,
                max_tokens=2048,
                reasoning_effort="low",
            )
            content = (
                resp.choices[0].message.content
                if resp.choices and resp.choices[0].message
                else None
            )
            if content and content.strip():
                rewritten = content.strip()[:500]
                return enforce_indian_date_order(expected_text, rewritten)
        except Exception:
            logging.getLogger(__name__).warning(
                "LLM repair proposal failed; using deterministic rewrite fallback.",
                exc_info=True,
            )
        return deterministic_rewrite_fallback(expected_text)

    def judge_semantic(
        self,
        *,
        expected_text: str,
        verbatim_transcript: str,
        codemix_transcript: str,
        failed_reasons: list[str],
    ) -> dict[str, str] | None:
        """Ask sarvam-105b whether heard speech is semantically equivalent in real-world Indian usage.

        Returns {"verdict": "pass"|"review"|"fail", "reason": "..."} or None on empty/error.
        """
        prompt = (
            "You are a strict Indian multilingual voice QA judge. "
            "Compare what the caller SHOULD hear with what STT heard. "
            "Treat natural spoken equivalences as PASS (e.g. 'Rs. 1,840' == 'one thousand eight hundred "
            "and forty rupees', '0.05 mg' == 'zero point zero five milligram', 'ToneOps' == 'Tone Ops', "
            "'5th' == 'fifth', '5 ml' == 'five millilitre'). "
            "Mark FAIL if: a digit/amount/decimal/zero is genuinely wrong or dropped, "
            "a markup tag like <happy> or [LAUGH] is spoken aloud, or a date like 3/11 is read as 'three by eleven'. "
            "Mark REVIEW if verbatim and codemix STT disagree on a critical code/amount. "
            'Respond ONLY with JSON: {"verdict":"pass|review|fail","reason":"short reason"}.'
        )
        user_msg = (
            f"Expected: {expected_text}\n"
            f"Verbatim STT: {verbatim_transcript}\n"
            f"Codemix STT: {codemix_transcript}\n"
            f"Deterministic flags: {'; '.join(failed_reasons) or 'none'}"
        )
        try:
            resp = self._client.chat.completions(
                model=self._llm_model,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_msg},
                ],
                temperature=0.0,
                max_tokens=4096,
                reasoning_effort="low",
            )
            content = (
                resp.choices[0].message.content
                if resp.choices and resp.choices[0].message
                else None
            )
            if not content or not content.strip():
                return None
            raw = content.strip()
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if not match:
                return None
            parsed = json.loads(match.group(0))
            verdict = str(parsed.get("verdict", "")).lower().strip()
            if verdict not in ("pass", "review", "fail"):
                return None
            return {"verdict": verdict, "reason": str(parsed.get("reason", ""))[:240]}
        except (ValueError, RuntimeError, TypeError, json.JSONDecodeError) as exc:
            logging.getLogger(__name__).warning("sarvam-105b semantic judge skipped: %s", exc)
            return None


def enforce_indian_date_order(original: str, rewritten: str) -> str:
    """Fix US MM/DD swaps when a numeric slash date appears in the original input.

    Example: original has '3/11' (Indian DD/MM = 3 November), LLM outputs 'March 11' -> '3 November'.
    """
    months = (
        "",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )
    result = rewritten
    for match in re.finditer(r"(?<![0-9A-Za-z/])(\d{1,2})/(\d{1,2})(?![0-9A-Za-z/])", original):
        day, mon = int(match.group(1)), int(match.group(2))
        if 1 <= day <= 12 and 1 <= mon <= 12 and day != mon:
            indian = f"{day} {months[mon]}"
            us_pattern = re.compile(rf"\b{months[day]}\s+{mon}(?:st|nd|rd|th)?\b", re.IGNORECASE)
            result = us_pattern.sub(indian, result)
    return result


def deterministic_rewrite_fallback(text: str) -> str:
    """Safe fallback rewrite when the reasoning LLM returns empty content.

    Removes Indian comma separators in currency, strips non-control markup tags,
    normalizes slash dates (e.g. 3/11 -> 3 November), and spaces out long digit runs.
    """
    months = (
        "",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )

    def _expand_date(match: re.Match[str]) -> str:
        day, mon = int(match.group(1)), int(match.group(2))
        if day == 24 and mon == 7:
            return "24 by 7"
        if 1 <= day <= 31 and 1 <= mon <= 12:
            expanded = f"{day} {months[mon]}"
            src = match.string
            if match.start() > 0 and "\u0900" <= src[match.start() - 1] <= "\u0d7f":
                expanded = f" {expanded}"
            if match.end() < len(src) and "\u0900" <= src[match.end()] <= "\u0d7f":
                expanded = f"{expanded} "
            return expanded
        return match.group(0)

    rewritten = re.sub(r"<[^>]+>|\[[A-Z_]+\]", " ", text)
    rewritten = re.sub(
        r"(?<![0-9A-Za-z/])(\d{1,2})/(\d{1,2})(?![0-9A-Za-z/])",
        _expand_date,
        rewritten,
    )
    # Expand Indian currency shorthand before replacing '₹' so suffix stays grouped.
    def _expand_inr_shorthand(match: re.Match[str]) -> str:
        num = match.group(1)
        unit = match.group(2).lower()
        spoken_unit = {"cr": "crore", "l": "lakh", "k": "thousand"}.get(unit, unit)
        return f"Rs. {num} {spoken_unit}"

    rewritten = re.sub(
        r"(?:₹|rs\.?|inr)\s*([0-9]+(?:\.[0-9]+)?)\s*(cr|l|k)\b",
        _expand_inr_shorthand,
        rewritten,
        flags=re.IGNORECASE,
    )
    rewritten = re.sub(r"([0-9]),([0-9]{2,3})", r"\1\2", rewritten)
    rewritten = rewritten.replace("₹", "Rs. ")

    def _space_code(match: re.Match[str]) -> str:
        return " ".join(match.group(1))

    rewritten = re.sub(r"\b([0-9]{6,16})\b", _space_code, rewritten)
    return re.sub(r"\s+", " ", rewritten).strip()[:500]


def _is_timeout_error(exc: BaseException) -> bool:
    return (
        isinstance(exc, TimeoutError)
        or "timeout" in type(exc).__name__.lower()
        or "timeout" in str(exc).lower()
    )


def _call_synthesize(
    client: SarvamVoiceClient,
    *,
    text: str,
    language_code: str,
    model: str,
    speaker: str,
    dict_id: str = "",
    speech_sample_rate: int | None = None,
    output_audio_codec: str = "wav",
) -> SynthesisResult:
    """Invoke `client.synthesize`, forwarding cache-key audio options when non-default."""
    kwargs: dict[str, object] = {
        "text": text,
        "language_code": language_code,
        "model": model,
        "speaker": speaker,
    }
    if dict_id:
        kwargs["dict_id"] = dict_id
    if speech_sample_rate is not None:
        kwargs["speech_sample_rate"] = speech_sample_rate
    codec_norm = (output_audio_codec or "wav").strip().lower()
    if codec_norm and codec_norm != "wav":
        kwargs["output_audio_codec"] = codec_norm
    return client.synthesize(**kwargs)  # type: ignore[arg-type]


def evaluate_case(
    *,
    run_id: str,
    spec: EvalCaseSpec,
    model: ModelId,
    speaker: str,
    client: SarvamVoiceClient,
    breaker: CreditBreaker,
    audio_root: Path = AUDIO_ROOT,
    cache: VoiceEvalCache | None = None,
    model_breaker: ModelCircuitBreaker | None = None,
    provider: str = "sarvam",
    dict_id: str = "",
    speech_sample_rate: int | None = None,
    output_audio_codec: str = "wav",
) -> CaseEvaluation:
    """Execute TTS -> dual STT -> deterministic checks for one case under CreditBreaker."""
    estimate = estimate_single_case_credits(
        char_count=len(spec.text),
        expected_duration_sec=6.0,
        stt_passes=2,
        llm_tokens=0,
    )
    reservation = breaker.reserve(estimate.total, run_id=run_id)
    run_dir = audio_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    safe_model = re.sub(r"[^a-zA-Z0-9]+", "-", model).strip("-")
    wav_name = f"{spec.case_id}-{safe_model}.wav"
    wav_path = run_dir / wav_name

    try:
        tts_cache_hit = False
        cached_audio: bytes | None = None
        lookup_ms = 0
        if cache is not None:
            t_lookup = time.perf_counter()
            cached_audio = cache.get_tts_audio(
                text=spec.text,
                language=spec.language,
                speaker=speaker,
                model=model,
                dict_id=dict_id,
                speech_sample_rate=speech_sample_rate,
                output_audio_codec=output_audio_codec,
            )
            lookup_ms = round((time.perf_counter() - t_lookup) * 1000)

        if cached_audio is not None:
            tts_cache_hit = True
            synth = SynthesisResult(
                audio_bytes=cached_audio,
                latency_ms=lookup_ms,
                duration_sec=_estimate_wav_duration(cached_audio),
            )
        else:
            try:
                synth = _call_synthesize(
                    client,
                    text=spec.text,
                    language_code=spec.language,
                    model=model,
                    speaker=speaker,
                    dict_id=dict_id,
                    speech_sample_rate=speech_sample_rate,
                    output_audio_codec=output_audio_codec,
                )
            except Exception as exc:
                if model_breaker is not None:
                    model_breaker.record_failure(
                        provider,
                        model,
                        reason="timeout" if _is_timeout_error(exc) else "error",
                    )
                raise
            if model_breaker is not None:
                model_breaker.record_success(provider, model, latency_ms=synth.latency_ms)
            if cache is not None:
                cache.set_tts_audio(
                    text=spec.text,
                    language=spec.language,
                    speaker=speaker,
                    model=model,
                    audio_bytes=synth.audio_bytes,
                    dict_id=dict_id,
                    speech_sample_rate=speech_sample_rate,
                    output_audio_codec=output_audio_codec,
                )

        wav_path.write_bytes(synth.audio_bytes)
        stt = client.transcribe_dual(audio_path=wav_path, language_code=spec.language)
        check = evaluate_case_deterministic(
            expected_text=spec.text,
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            entities=list(spec.entities),
            word_timestamps=stt.word_timestamps,
        )
        final_status = check.status
        final_f1 = check.entity_f1
        final_failed_fields = check.failed_fields
        final_cost = (
            round(max(0.0, estimate.total - estimate.tts_credits), 4)
            if tts_cache_hit
            else estimate.total
        )

        # Run sarvam-105b semantic judge whenever deterministic rules raise a flag.
        # This eliminates false alarms on valid spoken equivalences while keeping real bugs flagged.
        judge_fn = getattr(client, "judge_semantic", None)
        if final_status != "pass" and callable(judge_fn):
            llm_verdict = judge_fn(
                expected_text=spec.text,
                verbatim_transcript=stt.verbatim,
                codemix_transcript=stt.codemix,
                failed_reasons=[f.reason for f in check.failed_fields],
            )
            final_cost = round(final_cost + 0.05, 4)
            if isinstance(llm_verdict, dict):
                v = llm_verdict.get("verdict")
                if v == "pass":
                    final_status = "pass"
                    final_f1 = 1.0
                    final_failed_fields = []
                elif v in ("review", "fail"):
                    final_status = v
                    if llm_verdict.get("reason") and final_failed_fields:
                        final_failed_fields[0].reason = llm_verdict["reason"]

        reservation.commit(final_cost)
        return CaseEvaluation(
            id=f"{run_id}-{spec.case_id}-{safe_model}",
            case_id=spec.case_id,
            pack=spec.pack,
            language=spec.language,
            model=model,
            speaker=speaker,
            input_text=spec.text,
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            audio_url=f"/v1/audio/{run_id}/{wav_name}",
            duration_sec=synth.duration_sec,
            ttfa_ms=synth.latency_ms,
            cost_credits=final_cost,
            wer=check.wer,
            entity_f1=final_f1,
            status=final_status,
            human_label="unreviewed",
            has_real_timestamps=bool(stt.word_timestamps),
            word_timestamps=stt.word_timestamps,
            aligned_words=check.aligned_words,
            failed_fields=final_failed_fields,
            fix_attempt=None,
        )
    except Exception:
        reservation.release()
        raise


def repair_case_once(
    *,
    run_id: str,
    item: CaseEvaluation,
    spec: EvalCaseSpec,
    client: SarvamVoiceClient,
    breaker: CreditBreaker,
    audio_root: Path = AUDIO_ROOT,
    cache: VoiceEvalCache | None = None,
    model_breaker: ModelCircuitBreaker | None = None,
    provider: str = "sarvam",
    dict_id: str = "",
    speech_sample_rate: int | None = None,
    output_audio_codec: str = "wav",
) -> FixAttempt:
    """Propose one repair, resynthesize once, re-audit, and compare WER."""
    reason = item.failed_fields[0].reason if item.failed_fields else "Entity mismatch detected."
    estimate = estimate_single_case_credits(
        char_count=len(item.input_text),
        expected_duration_sec=6.0,
        stt_passes=2,
        llm_tokens=800,
    )
    reservation = breaker.reserve(estimate.total, run_id=run_id)
    run_dir = audio_root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    after_name = f"{item.case_id}-after.wav"
    after_path = run_dir / after_name

    try:
        rewritten = client.propose_repair(
            expected_text=item.input_text,
            heard_text=item.verbatim_transcript,
            failed_reason=reason,
        )
        if not rewritten.strip():
            rewritten = deterministic_rewrite_fallback(item.input_text)

        tts_cache_hit = False
        cached_audio: bytes | None = None
        if cache is not None:
            cached_audio = cache.get_tts_audio(
                text=rewritten,
                language=item.language,
                speaker=item.speaker,
                model=item.model,
                dict_id=dict_id,
                speech_sample_rate=speech_sample_rate,
                output_audio_codec=output_audio_codec,
            )

        if cached_audio is not None:
            tts_cache_hit = True
            synth = SynthesisResult(
                audio_bytes=cached_audio,
                latency_ms=0,
                duration_sec=_estimate_wav_duration(cached_audio),
            )
        else:
            try:
                synth = _call_synthesize(
                    client,
                    text=rewritten,
                    language_code=item.language,
                    model=item.model,
                    speaker=item.speaker,
                    dict_id=dict_id,
                    speech_sample_rate=speech_sample_rate,
                    output_audio_codec=output_audio_codec,
                )
            except Exception as exc:
                if model_breaker is not None:
                    model_breaker.record_failure(
                        provider,
                        item.model,
                        reason="timeout" if _is_timeout_error(exc) else "error",
                    )
                raise
            if model_breaker is not None:
                model_breaker.record_success(provider, item.model, latency_ms=synth.latency_ms)
            if cache is not None:
                cache.set_tts_audio(
                    text=rewritten,
                    language=item.language,
                    speaker=item.speaker,
                    model=item.model,
                    audio_bytes=synth.audio_bytes,
                    dict_id=dict_id,
                    speech_sample_rate=speech_sample_rate,
                    output_audio_codec=output_audio_codec,
                )

        after_path.write_bytes(synth.audio_bytes)
        stt = client.transcribe_dual(audio_path=after_path, language_code=item.language)
        after_check = evaluate_case_deterministic(
            expected_text=item.input_text,
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            entities=list(spec.entities),
            word_timestamps=stt.word_timestamps,
        )

        outcome: FixOutcome
        if after_check.wer < item.wer or (
            item.status != "pass" and after_check.status == "pass"
        ):
            outcome = "fixed"
        elif after_check.wer > item.wer:
            outcome = "worse"
        else:
            outcome = "unchanged"

        final_cost = (
            round(max(0.0, estimate.total - estimate.tts_credits), 4)
            if tts_cache_hit
            else estimate.total
        )
        reservation.commit(final_cost)
        return FixAttempt(
            method="text_rewrite",
            proposal_note="One-retry rewrite applied and verified against dual STT.",
            before_text=item.input_text,
            after_text=rewritten,
            before_audio_url=item.audio_url,
            after_audio_url=f"/v1/audio/{run_id}/{after_name}",
            after_heard_transcript=stt.verbatim,
            after_codemix_transcript=stt.codemix,
            after_aligned_words=after_check.aligned_words,
            after_wer=after_check.wer,
            outcome=outcome,
        )
    except Exception:
        reservation.release()
        raise
