"""Speech synthesis and audio object store port protocols (L6, RULES.md S-3, S-5, S-13)."""

from __future__ import annotations

from typing import Protocol


class Synthesizer(Protocol):
    """Synthesizes plain text into MP3 audio bytes."""

    def synthesize(self, text: str, lang: str = "hi-IN") -> bytes:
        """Synthesize ``text`` in ``lang`` and return raw MP3 bytes."""
        ...


class AudioObjectStore(Protocol):
    """Stores cached audio objects by key and generates short-lived presigned GET URLs."""

    def exists(self, key: str) -> bool:
        """Return True if an audio object exists at ``key``."""
        ...

    def put_mp3(self, key: str, data: bytes) -> None:
        """Store MP3 bytes at ``key``."""
        ...

    def presign_get(self, key: str, *, expires_in: int = 900) -> str:
        """Return a presigned GET URL valid for at most 900 seconds (15 min)."""
        ...
