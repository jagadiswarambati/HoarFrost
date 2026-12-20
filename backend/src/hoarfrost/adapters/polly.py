"""Amazon Polly adapter (Kajal, hi-IN, neural, plain text only, 5 s timeout, bounded retries)."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from hoarfrost.domain.errors import UpstreamUnavailable

DEFAULT_VOICE_ID = "Kajal"
DEFAULT_ENGINE = "neural"
DEFAULT_LANGUAGE_CODE = "hi-IN"
DEFAULT_TIMEOUT_SECONDS = 5.0
DEFAULT_MAX_TEXT_CHARS = 1500
MAX_RETRIES = 2
BASE_BACKOFF_SECONDS = 0.25


class PollySynthesizer:
    """Synthesizes Hindi plain text via Amazon Polly Kajal (neural) into MP3 bytes.

    Always uses ``TextType="text"`` (never SSML) so untrusted names cannot inject markup (S-13).
    """

    def __init__(
        self,
        *,
        voice_id: str = DEFAULT_VOICE_ID,
        engine: str = DEFAULT_ENGINE,
        max_text_chars: int = DEFAULT_MAX_TEXT_CHARS,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_retries: int = MAX_RETRIES,
        client: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[float], float] | None = None,
    ) -> None:
        self.voice_id = voice_id
        self.engine = engine
        self._max_text_chars = max_text_chars
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._client = client
        self._sleep = sleep
        self._jitter = jitter or (lambda d: d * (0.75 + random.random() * 0.5))

    def _get_client(self) -> Any:
        if self._client is None:
            cfg = Config(
                connect_timeout=self._timeout_seconds,
                read_timeout=self._timeout_seconds,
                retries={"max_attempts": 1},
            )
            self._client = boto3.client("polly", config=cfg)
        return self._client

    def synthesize(self, text: str, lang: str = DEFAULT_LANGUAGE_CODE) -> bytes:
        """Synthesize plain text (no SSML) up to ``max_text_chars`` into MP3 bytes."""
        if not text.strip():
            raise ValueError("Speech text must not be empty")
        if len(text) > self._max_text_chars:
            raise ValueError(
                f"Speech text length {len(text)} exceeds max limit {self._max_text_chars}"
            )

        client = self._get_client()
        last_err: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = client.synthesize_speech(
                    VoiceId=self.voice_id,
                    Engine=self.engine,
                    LanguageCode=lang,
                    OutputFormat="mp3",
                    TextType="text",
                    Text=text,
                )
                stream = response["AudioStream"]
                data = stream.read()
                if not isinstance(data, (bytes, bytearray)) or not data:
                    raise UpstreamUnavailable("Polly returned empty audio stream")
                return bytes(data)
            except (ClientError, BotoCoreError, TimeoutError, OSError, KeyError) as exc:
                last_err = exc
                if attempt < self._max_retries:
                    self._sleep(self._jitter(BASE_BACKOFF_SECONDS * (2**attempt)))
                    continue
                raise UpstreamUnavailable(f"Polly unavailable: {type(exc).__name__}") from exc

        raise UpstreamUnavailable(f"Polly unavailable: {last_err}")
