"""Read-only preflight. Print no identifiers, secrets, or raw exceptions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

def main():
    session = boto3.Session(profile_name="ai-tools", region_name="us-east-1")
    config = Config(connect_timeout=4, read_timeout=8, retries={"total_max_attempts": 1})
    def client(name):
        return session.client(name, config=config)
    identity = client("sts").get_caller_identity()
    print("ai-tools identity valid", len(identity["Account"]) == 12)
    stack = "campus-chalo-dev"
    cfn = client("cloudformation")
    bedrock = client("bedrock")
    sm = client("secretsmanager")
    ssm = client("ssm")
    billing = client("billing")
    free = client("freetier")
    db = client("dynamodb")
    fn = client("lambda")
    role = client("iam")
    def credits():
        now = datetime.now(timezone.utc)
        return [(c.get("creditStatus"), c.get("remainingAmount"),
                 [p for p in c.get("applicableProductNames", []) if "bedrock" in p.lower()])
                for c in billing.get_credits(accountId=identity["Account"], startDate=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0))["credits"]
                if c["startDate"] <= now <= c["endDate"]]
    checks = {
        "credits": credits,
        "plan": lambda: {k:v for k,v in free.get_account_plan_state().items() if k in ("accountPlanType","accountPlanStatus","accountPlanRemainingCredits")},
        "stack": lambda: cfn.describe_stacks(StackName=stack)["Stacks"][0]["StackStatus"],
        "template": lambda: len(cfn.validate_template(TemplateBody=Path(__file__).with_name("template.yaml").read_text(encoding="utf-8-sig"))["Parameters"]),
        "lambda": lambda: fn.get_function_configuration(FunctionName=stack)["State"],
        "table": lambda: db.describe_table(TableName=stack)["Table"]["TableStatus"],
        "role": lambda: bool(role.get_role(RoleName=stack)["Role"]),
        "project secrets count": lambda: len(sm.list_secrets(Filters=[dict(Key="name",Values=["campus-chalo","/campus-chalo"])])["SecretList"]),
        "project parameters count": lambda: len(ssm.get_parameters_by_path(Path="/campus-chalo/",WithDecryption=False)["Parameters"]),
        "Nova Micro": lambda: {k:v for k,v in bedrock.get_foundation_model_availability(modelId="amazon.nova-micro-v1:0").items() if k in ("authorizationStatus","regionAvailability","entitlementAvailability")},
        "Amazon text models": lambda: [m["modelId"] for m in bedrock.list_foundation_models(byProvider="Amazon",byOutputModality="TEXT")["modelSummaries"] if "ON_DEMAND" in m.get("inferenceTypesSupported",[])],
    }
    for model in ("amazon.nova-lite-v1:0", "amazon.nova-pro-v1:0", "openai.gpt-oss-20b-1:0", "qwen.qwen3-32b-v1:0"):
        checks[model] = lambda model=model: bedrock.get_foundation_model_availability(modelId=model)["authorizationStatus"]
    def check(pair):
        name, operation = pair
        try:
            result = operation()
        except ClientError as exc:
            err = exc.response["Error"]
            result = err["Code"] + (" (organization policy)" if "service control policy" in err["Message"] else "")
        except Exception as exc:
            result = type(exc).__name__
        print(name, result)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(check, checks.items()))

if __name__ == "__main__":
    main()
