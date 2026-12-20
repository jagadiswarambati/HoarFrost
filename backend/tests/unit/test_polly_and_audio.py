"""Unit tests for PollySynthesizer, AudioCache, and S3AudioStore (L6, S-3, S-5, S-13, E21)."""

from __future__ import annotations

import io
from typing import Any

import boto3
import pytest
from botocore.exceptions import ClientError
from hoarfrost.adapters.audio_cache import (
    MAX_PRESIGN_GET_SECONDS,
    AudioCache,
    MemoryAudioStore,
    S3AudioStore,
    make_audio_key,
)
from hoarfrost.adapters.polly import PollySynthesizer
from hoarfrost.domain.errors import UpstreamUnavailable
from moto import mock_aws


class _FakePollyClient:
    def __init__(self, *, fail_times: int = 0) -> None:
        self.calls: list[dict[str, Any]] = []
        self._fail_times = fail_times

    def synthesize_speech(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        if len(self.calls) <= self._fail_times:
            raise ClientError(
                {"Error": {"Code": "ServiceFailureException", "Message": "boom"}},
                "SynthesizeSpeech",
            )
        return {"AudioStream": io.BytesIO(b"ID3-fake-mp3-bytes")}


class _FakeSynth:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail = fail

    def synthesize(self, text: str, lang: str = "hi-IN") -> bytes:
        self.calls.append((text, lang))
        if self.fail:
            raise UpstreamUnavailable("polly down")
        return b"ID3-fake-mp3"


def test_polly_uses_plain_text_kajal_neural_and_rejects_oversize() -> None:
    client = _FakePollyClient()
    synth = PollySynthesizer(client=client, max_text_chars=1500, sleep=lambda _: None)

    out = synth.synthesize("नमस्ते <speak>राम</speak>")
    assert out.startswith(b"ID3")
    assert len(client.calls) == 1
    req = client.calls[0]
    assert req["VoiceId"] == "Kajal"
    assert req["Engine"] == "neural"
    assert req["LanguageCode"] == "hi-IN"
    assert req["OutputFormat"] == "mp3"
    assert req["TextType"] == "text"

    with pytest.raises(ValueError, match="max limit"):
        synth.synthesize("अ" * 1501)
    assert len(client.calls) == 1  # rejected before calling Polly


def test_polly_retries_then_raises_upstream_unavailable() -> None:
    sleeps: list[float] = []
    client_flaky = _FakePollyClient(fail_times=1)
    synth_flaky = PollySynthesizer(client=client_flaky, sleep=sleeps.append, jitter=lambda d: d)
    assert synth_flaky.synthesize("नमस्ते").startswith(b"ID3")
    assert len(client_flaky.calls) == 2
    assert len(sleeps) == 1

    client_dead = _FakePollyClient(fail_times=5)
    synth_dead = PollySynthesizer(client=client_dead, sleep=lambda _: None, jitter=lambda d: d)
    with pytest.raises(UpstreamUnavailable):
        synth_dead.synthesize("नमस्ते")
    assert len(client_dead.calls) == 3


def test_audio_cache_hits_skip_synthesis_and_urls_regenerate() -> None:
    synth = _FakeSynth()
    store = MemoryAudioStore()
    cache = AudioCache(synthesizer=synth, object_store=store)

    key1, hit1 = cache.get_or_synthesize("नमस्ते रमेश")
    assert hit1 is False
    assert key1 == make_audio_key("Kajal", "neural", "नमस्ते रमेश")
    assert key1.startswith("audio/") and key1.endswith(".mp3")
    assert len(synth.calls) == 1

    key2, hit2 = cache.get_or_synthesize("नमस्ते रमेश")
    assert hit2 is True
    assert key2 == key1
    assert len(synth.calls) == 1  # cache hit avoided second synthesis

    url1 = cache.sign_get(key1, expires_in=9999)
    url2 = cache.sign_get(key1, expires_in=9999)
    assert url1 != url2
    assert f"exp={MAX_PRESIGN_GET_SECONDS}" in url1


@mock_aws
def test_s3_audio_store_put_exists_and_presign() -> None:
    s3 = boto3.client("s3", region_name="ap-south-1")
    s3.create_bucket(
        Bucket="hoarfrost-audio-test",
        CreateBucketConfiguration={"LocationConstraint": "ap-south-1"},
    )
    store = S3AudioStore("hoarfrost-audio-test", client=s3)
    key = make_audio_key("Kajal", "neural", "test")

    assert store.exists(key) is False
    store.put_mp3(key, b"ID3-audio")
    assert store.exists(key) is True
    head = s3.head_object(Bucket="hoarfrost-audio-test", Key=key)
    assert head["ContentType"] == "audio/mpeg"
    url = store.presign_get(key, expires_in=900)
    assert "hoarfrost-audio-test" in url and key in url


def test_s3_audio_store_uses_regional_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_client(service: str, **kwargs: Any) -> str:
        captured["service"] = service
        captured.update(kwargs)
        return "stub"

    monkeypatch.setenv("AWS_REGION", "ap-south-1")
    monkeypatch.setattr("hoarfrost.adapters.audio_cache.boto3.client", fake_client)
    store = S3AudioStore("hoarfrost-audio-test")
    assert store._get_client() == "stub"
    assert captured["service"] == "s3"
    assert captured["region_name"] == "ap-south-1"
    assert captured["endpoint_url"] == "https://s3.ap-south-1.amazonaws.com"
