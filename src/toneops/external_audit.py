"""SSRF-safe external voice-agent webhook fetcher & audio validator for ToneOps.

Enforces 5 security layers:
1. Strict HTTPS-only + DNS pre-resolution blocking all non-public IP ranges.
2. Memory-only SecretStr authentication (never logged, cached, or persisted).
3. Hard timeout (20s), streaming byte cap (10 MB), and follow_redirects=False.
4. Content-type and audio magic-byte validation (WAV, MP3, WebM, OGG, FLAC).
5. Sanitized error messages (no raw upstream bodies or stack traces leaked).
"""

from __future__ import annotations

import base64
import ipaddress
import socket
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import SecretStr

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB hard cap
WEBHOOK_TIMEOUT_SEC = 20.0
ALLOWED_AUDIO_CONTENT_PREFIXES = ("audio/", "application/octet-stream")


class ExternalAuditSecurityError(ValueError):
    """Raised when a target webhook URL or response fails security validation."""


def _is_disallowed_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_public_https_url(
    url: str,
    *,
    resolver: Callable[..., list[Any]] | None = None,
) -> str:
    """Validate URL is HTTPS and resolves exclusively to public routable IPs."""
    raw = url.strip()
    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        raise ExternalAuditSecurityError("Target endpoint rejected: only https:// URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ExternalAuditSecurityError("Target endpoint rejected: missing hostname.")
    if host in {"localhost", "localhost.localdomain", "metadata.google.internal"}:
        raise ExternalAuditSecurityError("Target endpoint rejected: private or local host.")

    # Reject literal private/reserved IPs immediately
    try:
        if _is_disallowed_ip(host):
            raise ExternalAuditSecurityError("Target endpoint rejected: private or reserved IP.")
        return raw
    except ValueError as exc:
        if isinstance(exc, ExternalAuditSecurityError):
            raise
        # Hostname is a domain name; continue to DNS check

    getaddrinfo = resolver or socket.getaddrinfo
    try:
        infos = getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ExternalAuditSecurityError("Target endpoint rejected: DNS resolution failed.") from exc
    if not infos:
        raise ExternalAuditSecurityError("Target endpoint rejected: hostname did not resolve.")

    for info in infos:
        sockaddr = info[4]
        ip_str = str(sockaddr[0])
        if _is_disallowed_ip(ip_str):
            raise ExternalAuditSecurityError(
                "Target endpoint rejected: hostname resolves to a non-public IP."
            )
    return raw


def detect_audio_extension(audio_bytes: bytes, filename: str = "") -> str | None:
    """Verify magic bytes match a supported audio container and return extension."""
    if not audio_bytes or len(audio_bytes) < 12:
        return None
    if audio_bytes.startswith(b"RIFF") and audio_bytes[8:12] == b"WAVE":
        return ".wav"
    if audio_bytes.startswith(b"ID3") or (audio_bytes[0] == 0xFF and (audio_bytes[1] & 0xE0) == 0xE0):
        return ".mp3"
    if audio_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm"
    if audio_bytes.startswith(b"OggS"):
        return ".ogg"
    if audio_bytes.startswith(b"fLaC"):
        return ".flac"
    # Fallback only if caller explicitly provided an audio filename for raw streams
    lower = filename.lower()
    for ext in (".wav", ".mp3", ".webm", ".ogg", ".flac"):
        if lower.endswith(ext) and len(audio_bytes) >= 128:
            return ext
    return None


def validate_audio_bytes(audio_bytes: bytes, *, filename: str = "") -> str:
    """Validate audio size cap and format magic bytes."""
    if not audio_bytes:
        raise ExternalAuditSecurityError("Audio payload is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ExternalAuditSecurityError("Audio payload exceeds the 10 MB limit.")
    ext = detect_audio_extension(audio_bytes, filename=filename)
    if ext is None:
        raise ExternalAuditSecurityError(
            "Unsupported audio format. Provide WAV, MP3, WebM, OGG, or FLAC."
        )
    return ext


def fetch_audio_from_webhook(
    *,
    url: str,
    text: str,
    language: str,
    text_field: str = "text",
    auth_token: SecretStr | None = None,
    auth_header: str = "Authorization",
    resolver: Callable[..., list[Any]] | None = None,
    http_client: httpx.Client | None = None,
) -> tuple[bytes, str]:
    """Call an external HTTPS voice-agent endpoint safely and return (audio_bytes, ext)."""
    safe_url = validate_public_https_url(url, resolver=resolver)
    safe_field = text_field.strip() or "text"
    if len(safe_field) > 64:
        raise ExternalAuditSecurityError("Invalid text field name.")

    headers: dict[str, str] = {"Content-Type": "application/json"}
    if auth_token is not None:
        secret = auth_token.get_secret_value().strip()
        if secret:
            hdr_name = auth_header.strip() or "Authorization"
            if hdr_name.lower() == "authorization" and " " not in secret:
                headers[hdr_name] = f"Bearer {secret}"
            else:
                headers[hdr_name] = secret

    payload = {safe_field: text, "language": language}

    def _do_request(client: httpx.Client) -> tuple[bytes, str]:
        with client.stream(
            "POST",
            safe_url,
            json=payload,
            headers=headers,
        ) as resp:
            if resp.status_code >= 300 and resp.status_code < 400:
                raise ExternalAuditSecurityError(
                    "Target endpoint rejected: redirects are disabled for security."
                )
            if resp.status_code >= 400:
                raise ExternalAuditSecurityError(
                    f"Target endpoint returned HTTP {resp.status_code}."
                )

            ctype = (resp.headers.get("content-type") or "").lower().split(";", 1)[0].strip()
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > MAX_AUDIO_BYTES:
                    raise ExternalAuditSecurityError(
                        "Target endpoint response exceeded the 10 MB limit."
                    )
                chunks.append(chunk)
            raw = b"".join(chunks)

            if ctype == "application/json":
                import json

                try:
                    data = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ExternalAuditSecurityError(
                        "Target endpoint returned invalid JSON."
                    ) from exc
                b64 = data.get("audioBase64") or data.get("audio_base64") or data.get("audio")
                if not isinstance(b64, str) or not b64.strip():
                    raise ExternalAuditSecurityError(
                        "JSON response must include audioBase64."
                    )
                try:
                    audio_bytes = base64.b64decode(b64.strip(), validate=True)
                except ValueError as exc:
                    raise ExternalAuditSecurityError(
                        "JSON audioBase64 field is not valid base64."
                    ) from exc
            elif any(ctype.startswith(p) for p in ALLOWED_AUDIO_CONTENT_PREFIXES) or not ctype:
                audio_bytes = raw
            else:
                raise ExternalAuditSecurityError(
                    "Unsupported response content type. Expected audio/* or application/json."
                )

            ext = validate_audio_bytes(audio_bytes)
            return audio_bytes, ext

    if http_client is not None:
        return _do_request(http_client)

    with httpx.Client(timeout=WEBHOOK_TIMEOUT_SEC, follow_redirects=False) as client:
        return _do_request(client)
