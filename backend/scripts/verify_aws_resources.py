from __future__ import annotations

import json
import os
import sys


def main() -> None:
    region = os.getenv("AWS_REGION", "ap-south-1")
    try:
        import boto3  # type: ignore[import-not-found]
    except ImportError:
        print("boto3 not installed; install backend/requirements.txt first.", file=sys.stderr)
        sys.exit(1)

    checks: dict[str, str] = {}
    for env_key in ("ELDERS_TABLE", "CHECKINS_TABLE", "MEMORY_TABLE", "ALERTS_TABLE"):
        tname = os.getenv(env_key, "")
        if not tname:
            checks[env_key] = "MISSING_ENV"
            continue
        try:
            boto3.client("dynamodb", region_name=region).describe_table(TableName=tname)
            checks[env_key] = f"OK ({tname})"
        except Exception as exc:
            checks[env_key] = f"ERROR ({exc})"

    try:
        voices = boto3.client("polly", region_name=region).describe_voices(LanguageCode="hi-IN")
        kajal = [v for v in voices.get("Voices", []) if v.get("Id") == "Kajal"]
        checks["polly_kajal_hi_IN"] = "OK" if kajal else "NOT_FOUND_IN_REGION"
    except Exception as exc:
        checks["polly_kajal_hi_IN"] = f"ERROR ({exc})"

    try:
        models = boto3.client("bedrock", region_name=region).list_foundation_models()
        ids = {m["modelId"] for m in models.get("modelSummaries", [])}
        target = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-haiku-20241022-v1:0")
        emb = os.getenv("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
        checks["bedrock_llm"] = "OK" if target in ids else f"NOT_LISTED ({target})"
        checks["bedrock_titan_v2"] = "OK" if emb in ids else f"NOT_LISTED ({emb})"
    except Exception as exc:
        checks["bedrock"] = f"ERROR ({exc})"

    print(json.dumps({"region": region, "checks": checks}, indent=2))


if __name__ == "__main__":
    main()
