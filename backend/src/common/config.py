from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    app_env: str
    aws_region: str
    aws_mode: str  # "aws" or "mock"
    elders_table: str
    checkins_table: str
    memory_table: str
    alerts_table: str
    audio_bucket: str
    alert_topic_arn: str
    bedrock_model_id: str
    embedding_model_id: str
    guardrail_id: str
    guardrail_version: str
    polly_voice_id: str
    polly_engine: str
    alert_email: str
    allowed_origin: str
    weather_api_base: str
    aqi_api_base: str
    geocoding_api_base: str
    weather_cache_ttl_sec: int
    elder_token_ttl_days: int
    elder_token_pepper: str
    local_db_path: str
    max_request_bytes: int
    presigned_url_ttl_sec: int
    user_pool_id: str
    user_pool_client_id: str
    identity_pool_id: str
    frontend_base_url: str
    llm_provider: str
    openai_api_key: str
    openai_base_url: str
    openai_model: str
    gemini_api_key: str
    gemini_model: str
    anthropic_api_key: str
    anthropic_model: str
    ollama_base_url: str
    ollama_model: str

    @property
    def is_mock(self) -> bool:
        return self.aws_mode.lower() == "mock"


def load_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "development").strip()
    aws_mode = os.getenv("AWS_MODE", "mock").strip().lower()
    if aws_mode not in {"aws", "mock"}:
        raise ValueError(
            f"Invalid AWS_MODE='{aws_mode}'. Expected 'aws' or 'mock'."
        )
    if app_env.lower() in {"production", "staging"} and aws_mode != "aws":
        raise RuntimeError(
            f"Refusing to start with AWS_MODE='{aws_mode}' when APP_ENV='{app_env}'. "
            "Staging and production deployments must run with AWS_MODE=aws."
        )
    return Settings(
        app_env=app_env,
        aws_region=os.getenv("AWS_REGION", "ap-south-1").strip(),
        aws_mode=aws_mode,
        elders_table=os.getenv("ELDERS_TABLE", "WinterSaathi-Elders").strip(),
        checkins_table=os.getenv("CHECKINS_TABLE", "WinterSaathi-CheckIns").strip(),
        memory_table=os.getenv("MEMORY_TABLE", "WinterSaathi-Memory").strip(),
        alerts_table=os.getenv("ALERTS_TABLE", "WinterSaathi-Alerts").strip(),
        audio_bucket=os.getenv("AUDIO_BUCKET", "winter-saathi-audio-local").strip(),
        alert_topic_arn=os.getenv("ALERT_TOPIC_ARN", "").strip(),
        bedrock_model_id=os.getenv(
            "BEDROCK_MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0"
        ).strip(),
        embedding_model_id=os.getenv(
            "EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0"
        ).strip(),
        guardrail_id=os.getenv("GUARDRAIL_ID", "").strip(),
        guardrail_version=os.getenv("GUARDRAIL_VERSION", "DRAFT").strip(),
        polly_voice_id=os.getenv("POLLY_VOICE_ID", "Kajal").strip(),
        polly_engine=os.getenv("POLLY_ENGINE", "neural").strip(),
        alert_email=os.getenv("ALERT_EMAIL", "").strip(),
        allowed_origin=os.getenv("ALLOWED_ORIGIN", "http://localhost:5173").strip(),
        weather_api_base=os.getenv(
            "WEATHER_API_BASE", "https://api.open-meteo.com/v1/forecast"
        ).strip(),
        aqi_api_base=os.getenv(
            "AQI_API_BASE", "https://air-quality-api.open-meteo.com/v1/air-quality"
        ).strip(),
        geocoding_api_base=os.getenv(
            "GEOCODING_API_BASE", "https://geocoding-api.open-meteo.com/v1/search"
        ).strip(),
        weather_cache_ttl_sec=int(os.getenv("WEATHER_CACHE_TTL_SEC", "1800")),
        elder_token_ttl_days=int(os.getenv("ELDER_TOKEN_TTL_DAYS", "30")),
        elder_token_pepper=os.getenv("ELDER_TOKEN_PEPPER", "winter-saathi-token-domain-v1").strip(),
        local_db_path=os.getenv("LOCAL_DB_PATH", ".winter_saathi_local.sqlite").strip(),
        max_request_bytes=int(os.getenv("MAX_REQUEST_BYTES", "65536")),
        presigned_url_ttl_sec=int(os.getenv("PRESIGNED_URL_TTL_SEC", "300")),
        user_pool_id=os.getenv("USER_POOL_ID", "").strip(),
        user_pool_client_id=os.getenv("USER_POOL_CLIENT_ID", "").strip(),
        identity_pool_id=os.getenv("IDENTITY_POOL_ID", "").strip(),
        frontend_base_url=os.getenv("FRONTEND_BASE_URL", "http://localhost:5173").strip(),
        llm_provider=os.getenv("LLM_PROVIDER", "auto").strip().lower(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip(),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", "").strip(),
        anthropic_model=os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest").strip(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "").strip(),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
