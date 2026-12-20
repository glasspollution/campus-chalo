"""Operator CLI for campus-chalo-dev only. Packaging is the default, AWS writes are explicit."""
import argparse
from getpass import getpass
import hashlib
import json
import os
import sys
from urllib.request import urlopen

from .package import ROOT, build

NAME = "campus-chalo-dev"
REGION = "us-east-1"
SECRET = NAME + "/feeds"
TAG = {"Key": "Project", "Value": "campus-chalo"}
MODEL = "amazon.nova-micro-v1:0"


def session():
    import boto3
    return boto3.Session(profile_name="ai-tools", region_name=REGION)


def collect(group):
    if group == "windows":
        from .local_keys import read, KEYS
        stored = read()
        if set(stored) != set(KEYS):
            raise RuntimeError("Missing Windows transport credentials.")
        return stored
    keys = {
        "rail": ["RAILRADAR_API_KEY"],
        "flight": ["AVIATIONSTACK_API_KEY"],
        "sheet": ["SHEETS_SPREADSHEET_ID", "SHEETS_RANGE", "SHEETS_CLIENT_ID",
                  "SHEETS_CLIENT_SECRET", "SHEETS_REFRESH_TOKEN"],
    }[group]
    if not sys.stdin.isatty():
        raise RuntimeError("Use an interactive private terminal for initial enrollment.")
    values = {key: getpass(key + " (hidden) ").strip() for key in keys}
    if not all(values.values()) or any("\n" in v or "\r" in v for v in values.values()):
        raise RuntimeError("All fields required.")
    return values


def enroll(group):
    client = session().client("secretsmanager")
    try:
        record = client.get_secret_value(SecretId=SECRET)
    except client.exceptions.ResourceNotFoundException:
        record = None
    values = json.loads(record["SecretString"]) if record else {}
    values.update(collect(group))
    if record:
        client.put_secret_value(SecretId=SECRET, SecretString=json.dumps(values))
    else:
        client.create_secret(Name=SECRET, SecretString=json.dumps(values), Tags=[TAG])
    print("Stored server credentials in the project secret. Values hidden.")


def parameters(secret, model, refresh):
    members = json.loads(os.getenv("CAMPUS_MEMBERS_JSON", "{}"))
    places = json.loads(os.getenv("CAMPUS_MEETING_POINTS_JSON", "{}"))
    if not isinstance(members, dict) or not isinstance(places, dict):
        raise ValueError("Invalid pilot configuration")
    settings = {
        "MembersJson": json.dumps(members, separators=(",", ":")),
        "MeetingPointsJson": json.dumps(places, separators=(",", ":")),
        "FeedSecretArn": secret, "BedrockModelArn": model,
        "RefreshState": "ENABLED" if refresh else "DISABLED",
        "FrontendOrigin": os.getenv("CAMPUS_FRONTEND_ORIGIN", "http://localhost:3000"),
    }
    return [dict(ParameterKey=k, ParameterValue=v) for k, v in settings.items()]


def deploy(archive, args):
    from botocore.exceptions import ClientError
    from .ranker import invoke
    aws = session()
    account = aws.client("sts").get_caller_identity()["Account"]
    cfn = aws.client("cloudformation")
    template = archive.with_name("template.yaml").read_text(encoding="utf-8-sig")
    # Fail before any write if validation or stack access is restricted.
    cfn.validate_template(TemplateBody=template.replace("CodeUri: campus-chalo.zip",
                                                      "CodeUri: s3://campus-chalo-placeholder/code.zip"))
    try:
        stack = cfn.describe_stacks(StackName=NAME)["Stacks"][0]
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ValidationError" or "does not exist" not in exc.response["Error"]["Message"]:
            raise
        stack = None
    if stack and TAG not in stack["Tags"]:
        raise RuntimeError("Existing stack is not tagged for this project.")
    secret = ""
    if args.feeds:
        secret = aws.client("secretsmanager").describe_secret(SecretId=SECRET)["ARN"]
    model = ""
    if args.bedrock:
        availability = aws.client("bedrock").get_foundation_model_availability(modelId=MODEL)
        if availability["authorizationStatus"] != "AUTHORIZED":
            raise RuntimeError("Nova Micro is not authorized.")
        model = "arn:aws:bedrock:us-east-1::foundation-model/" + MODEL
        if invoke(model, [dict(missedPreferences=i, worstTransferMinutes=i, totalWaitSeconds=i*60)
                          for i in (0, 1)]) != "0":
            raise RuntimeError("Nova allocation check failed.")
    params = parameters(secret, model, args.refresh)
    if stack:
        previous = {p["ParameterKey"]: p["ParameterValue"] for p in stack["Parameters"]}
        if (previous.get("JwtIssuer") or previous.get("JwtAudience") or
            any(previous.get(k) and not v for k, v in [
                ("BedrockModelArn", model), ("FeedSecretArn", secret)]) or
            (previous.get("RefreshState") == "ENABLED" and not args.refresh)):
            raise RuntimeError("Refusing to remove existing integrations.")
        for p in params:
            if p["ParameterKey"] in ("MembersJson", "MeetingPointsJson", "FrontendOrigin"):
                env = {"MembersJson": "CAMPUS_MEMBERS_JSON", "MeetingPointsJson": "CAMPUS_MEETING_POINTS_JSON",
                       "FrontendOrigin": "CAMPUS_FRONTEND_ORIGIN"}[p["ParameterKey"]]
                if env not in os.environ:
                    p.pop("ParameterValue")
                    p["UsePreviousValue"] = True
    s3 = aws.client("s3")
    bucket = NAME + "-" + hashlib.sha256(account.encode()).hexdigest()[:20]
    try:
        s3.head_bucket(Bucket=bucket, ExpectedBucketOwner=account)
        if TAG not in s3.get_bucket_tagging(Bucket=bucket, ExpectedBucketOwner=account)["TagSet"]:
            raise RuntimeError("Unrecognized staging bucket.")
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "404":
            raise
        s3.create_bucket(Bucket=bucket)
        s3.put_bucket_tagging(Bucket=bucket, ExpectedBucketOwner=account, Tagging={"TagSet":[TAG]})
    s3.put_public_access_block(Bucket=bucket, ExpectedBucketOwner=account, PublicAccessBlockConfiguration={
        "BlockPublicAcls":True, "IgnorePublicAcls":True, "BlockPublicPolicy":True, "RestrictPublicBuckets":True})
    payload = archive.read_bytes()
    key = "lambda/" + hashlib.sha256(payload).hexdigest() + ".zip"
    s3.put_object(Bucket=bucket, Key=key, Body=payload, ExpectedBucketOwner=account, ServerSideEncryption="AES256")
    template = template.replace("CodeUri: campus-chalo.zip", f"CodeUri: s3://{bucket}/{key}")
    request = dict(StackName=NAME, TemplateBody=template, Tags=[TAG], Parameters=params,
                   Capabilities=["CAPABILITY_IAM", "CAPABILITY_AUTO_EXPAND"])
    try:
        if stack:
            cfn.update_stack(**request)
        else:
            cfn.create_stack(**request, OnFailure="ROLLBACK", TimeoutInMinutes=20)
        cfn.get_waiter("stack_update_complete" if stack else "stack_create_complete").wait(
            StackName=NAME, WaiterConfig=dict(Delay=10, MaxAttempts=130))
    except ClientError as exc:
        if "No updates are to be performed" not in exc.response["Error"]["Message"]:
            raise
    outputs = cfn.describe_stacks(StackName=NAME)["Stacks"][0]["Outputs"]
    url = next(o["OutputValue"] for o in outputs if o["OutputKey"] == "BaseUrl")
    if not url.endswith(".execute-api.us-east-1.amazonaws.com") or not url.startswith("https://"):
        raise RuntimeError("Unexpected API address.")
    with urlopen(url + "/schedule", timeout=10) as response:
        if json.load(response).get("sourceMode") != "live":
            raise RuntimeError("Schedule smoke test failed.")
    print("Live timetable verified", url)


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--enroll", choices=["rail", "flight", "sheet", "windows"])
    choice.add_argument("--deploy", action="store_true")
    for name in ("bedrock", "feeds", "refresh"):
        parser.add_argument("--" + name, action="store_true")
    args = parser.parse_args()
    if args.enroll:
        return enroll(args.enroll)
    archive = build(ROOT / ".aws-sam" / NAME)
    print("Built", archive.name)
    if args.deploy:
        deploy(archive, args)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Exceptions from SDKs can include account numbers and raw request details.
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", type(exc).__name__)
        print("Setup stopped:", str(exc) if type(exc) is RuntimeError else code, file=sys.stderr)
        sys.exit(1)
