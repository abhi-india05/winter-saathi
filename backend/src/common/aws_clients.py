from __future__ import annotations

from functools import lru_cache
from typing import Any

from common.config import get_settings


def _require_boto3() -> Any:
    try:
        import boto3  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "boto3 is required when AWS_MODE=aws. Install backend/requirements.txt or use AWS_MODE=mock."
        ) from exc
    return boto3


@lru_cache(maxsize=8)
def get_boto_client(service_name: str, region_name: str | None = None) -> Any:
    boto3 = _require_boto3()
    region = region_name or get_settings().aws_region
    return boto3.client(service_name, region_name=region)


@lru_cache(maxsize=4)
def get_boto_resource(service_name: str, region_name: str | None = None) -> Any:
    boto3 = _require_boto3()
    region = region_name or get_settings().aws_region
    return boto3.resource(service_name, region_name=region)


def reset_aws_clients() -> None:
    get_boto_client.cache_clear()
    get_boto_resource.cache_clear()
