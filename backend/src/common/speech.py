from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from common.aws_clients import get_boto_client
from common.config import get_settings


@dataclass(frozen=True)
class SynthesizedSpeech:
    audio_url: str | None
    provider: str
    s3_key: str | None = None
    fallback_reason: str | None = None


class SpeechAdapter(Protocol):
    def synthesize(
        self,
        elder_id: str,
        session_id: str,
        turn_index: int,
        text: str,
        language: str,
    ) -> SynthesizedSpeech: ...


class PollyS3SpeechAdapter:
    def synthesize(
        self,
        elder_id: str,
        session_id: str,
        turn_index: int,
        text: str,
        language: str,
    ) -> SynthesizedSpeech:
        settings = get_settings()
        polly = get_boto_client("polly", settings.aws_region)
        s3 = get_boto_client("s3", settings.aws_region)
        s3_key = f"audio/{elder_id}/{session_id}/{turn_index}.mp3"

        try:
            polly_resp = polly.synthesize_speech(
                Text=text,
                OutputFormat="mp3",
                VoiceId=settings.polly_voice_id,
                Engine=settings.polly_engine,
                LanguageCode=language,
            )
            audio_bytes = polly_resp["AudioStream"].read()
            s3.put_object(
                Bucket=settings.audio_bucket,
                Key=s3_key,
                Body=audio_bytes,
                ContentType="audio/mpeg",
                ServerSideEncryption="AES256",
            )
            presigned_url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": settings.audio_bucket, "Key": s3_key},
                ExpiresIn=settings.presigned_url_ttl_sec,
            )
            return SynthesizedSpeech(
                audio_url=presigned_url,
                provider="polly_s3",
                s3_key=s3_key,
            )
        except Exception as exc:
            return SynthesizedSpeech(
                audio_url=None,
                provider="browser_fallback",
                s3_key=None,
                fallback_reason=f"Polly/S3 unavailable: {exc}",
            )


class LocalMockSpeechAdapter:
    def synthesize(
        self,
        elder_id: str,
        session_id: str,
        turn_index: int,
        text: str,
        language: str,
    ) -> SynthesizedSpeech:
        return SynthesizedSpeech(
            audio_url=None,
            provider="browser_fallback",
            s3_key=f"audio/{elder_id}/{session_id}/{turn_index}.mp3",
            fallback_reason="Local mock mode uses browser speech synthesis.",
        )


_SPEECH_ADAPTER: SpeechAdapter | None = None


def get_speech_adapter() -> SpeechAdapter:
    global _SPEECH_ADAPTER
    if _SPEECH_ADAPTER is None:
        settings = get_settings()
        _SPEECH_ADAPTER = LocalMockSpeechAdapter() if settings.is_mock else PollyS3SpeechAdapter()
    return _SPEECH_ADAPTER


def set_speech_adapter_override(adapter: SpeechAdapter | None) -> None:
    global _SPEECH_ADAPTER
    _SPEECH_ADAPTER = adapter
