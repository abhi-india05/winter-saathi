from __future__ import annotations

import argparse
import os
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a demo Cognito family user for Winter Saathi.")
    parser.add_argument("--user-pool-id", default=os.getenv("USER_POOL_ID", ""), required=False)
    parser.add_argument("--email", default="demo@example.com")
    parser.add_argument("--password", required=True, help="Strong permanent password")
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "ap-south-1"))
    args = parser.parse_args()

    if not args.user_pool_id:
        print("Error: --user-pool-id (or USER_POOL_ID env var) is required.", file=sys.stderr)
        sys.exit(1)

    try:
        import boto3  # type: ignore[import-not-found]
    except ImportError:
        print("Error: boto3 is not installed. Run pip install -r backend/requirements.txt", file=sys.stderr)
        sys.exit(1)

    client = boto3.client("cognito-idp", region_name=args.region)
    try:
        resp = client.admin_create_user(
            UserPoolId=args.user_pool_id,
            Username=args.email,
            UserAttributes=[
                {"Name": "email", "Value": args.email},
                {"Name": "email_verified", "Value": "true"},
            ],
            MessageAction="SUPPRESS",
        )
        sub = next((a["Value"] for a in resp["User"]["Attributes"] if a["Name"] == "sub"), None)
        print(f"Created Cognito user {args.email} (sub={sub}).")
    except client.exceptions.UsernameExistsException:
        print(f"Cognito user {args.email} already exists; updating password.")

    client.admin_set_user_password(
        UserPoolId=args.user_pool_id,
        Username=args.email,
        Password=args.password,
        Permanent=True,
    )
    print("Permanent password configured successfully.")


if __name__ == "__main__":
    main()
