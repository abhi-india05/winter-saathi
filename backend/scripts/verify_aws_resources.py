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
        bedrock = boto3.client("bedrock", region_name=region)
        models = bedrock.list_foundation_models()
        model_ids = {m["modelId"] for m in models.get("modelSummaries", [])}
        profile_ids: set[str] = set()
        try:
            profiles = bedrock.list_inference_profiles()
            profile_ids = {
                p["inferenceProfileId"] for p in profiles.get("inferenceProfileSummaries", [])
            }
            profile_arns = {
                p["inferenceProfileArn"] for p in profiles.get("inferenceProfileSummaries", [])
            }
            profile_ids |= profile_arns
        except Exception:
            pass
        target = os.getenv("BEDROCK_MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0")
        emb = os.getenv("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
        if target in model_ids:
            checks["bedrock_llm"] = f"OK (foundation_model: {target})"
        elif target in profile_ids:
            checks["bedrock_llm"] = f"OK (inference_profile: {target})"
        else:
            checks["bedrock_llm"] = f"NOT_LISTED ({target})"
        checks["bedrock_titan_v2"] = "OK" if emb in model_ids else f"NOT_LISTED ({emb})"
    except Exception as exc:
        checks["bedrock"] = f"ERROR ({exc})"

    print(json.dumps({"region": region, "checks": checks}, indent=2))


if __name__ == "__main__":
    main()
