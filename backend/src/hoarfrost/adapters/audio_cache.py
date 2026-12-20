"""Content-addressed audio cache backed by S3 (keys stored, URLs signed on read; E21, S-5)."""

from __future__ import annotations

import hashlib
import os
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from hoarfrost.ports.speech import AudioObjectStore, Synthesizer

MAX_PRESIGN_GET_SECONDS = 900  # 15 minutes (RULES.md S-3)


def make_audio_key(voice_id: str, engine: str, text: str) -> str:
    """Return deterministic S3 object key ``audio/{sha256(voice|engine|text)}.mp3``."""
    digest = hashlib.sha256(f"{voice_id}|{engine}|{text}".encode()).hexdigest()
    return f"audio/{digest}.mp3"


class AudioCache:
    """Synthesizes audio only on cache miss and stores only object keys (never URLs)."""

    def __init__(
        self,
        *,
        synthesizer: Synthesizer,
        object_store: AudioObjectStore,
        voice_id: str = "Kajal",
        engine: str = "neural",
    ) -> None:
        self._synthesizer = synthesizer
        self._object_store = object_store
        self._voice_id = voice_id
        self._engine = engine

    def get_or_synthesize(self, text: str, *, lang: str = "hi-IN") -> tuple[str, bool]:
        """Return ``(audio_key, cache_hit)``; skips synthesis if the key already exists."""
        key = make_audio_key(self._voice_id, self._engine, text)
        if self._object_store.exists(key):
            return key, True
        audio_bytes = self._synthesizer.synthesize(text, lang)
        self._object_store.put_mp3(key, audio_bytes)
        return key, False

    def sign_get(self, key: str, *, expires_in: int = MAX_PRESIGN_GET_SECONDS) -> str:
        """Sign a short-lived GET URL (capped at 15 min) for an existing audio key."""
        capped = min(max(1, expires_in), MAX_PRESIGN_GET_SECONDS)
        return self._object_store.presign_get(key, expires_in=capped)


class S3AudioStore:
    """S3-backed AudioObjectStore restricted to ``audio/`` keys and 15-min presigned GETs."""

    def __init__(self, bucket_name: str, *, client: Any | None = None) -> None:
        self._bucket_name = bucket_name
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:
            region = os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
            cfg = Config(signature_version="s3v4", s3={"addressing_style": "virtual"})
            endpoint = f"https://s3.{region}.amazonaws.com" if region else None
            self._client = boto3.client("s3", region_name=region, config=cfg, endpoint_url=endpoint)
        return self._client

    def exists(self, key: str) -> bool:
        try:
            self._get_client().head_object(Bucket=self._bucket_name, Key=key)
            return True
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise

    def put_mp3(self, key: str, data: bytes) -> None:
        self._get_client().put_object(
            Bucket=self._bucket_name,
            Key=key,
            Body=data,
            ContentType="audio/mpeg",
        )

    def presign_get(self, key: str, *, expires_in: int = MAX_PRESIGN_GET_SECONDS) -> str:
        capped = min(max(1, expires_in), MAX_PRESIGN_GET_SECONDS)
        return str(
            self._get_client().generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket_name, "Key": key},
                ExpiresIn=capped,
            )
        )


class MemoryAudioStore:
    """In-memory AudioObjectStore fake that returns a fresh URL on every presign_get call."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self._sign_count = 0

    def exists(self, key: str) -> bool:
        return key in self.objects

    def put_mp3(self, key: str, data: bytes) -> None:
        self.objects[key] = data

    def presign_get(self, key: str, *, expires_in: int = MAX_PRESIGN_GET_SECONDS) -> str:
        self._sign_count += 1
        return f"https://example.invalid/{key}?sig={self._sign_count}&exp={expires_in}"
