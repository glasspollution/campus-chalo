"""Optional choice among server-approved allocations. Only aggregate costs leave the server."""
import hashlib
import json
import os


def invoke(model, scores):
    import boto3
    from botocore.config import Config
    session = boto3.Session() if os.getenv("AWS_LAMBDA_FUNCTION_NAME") else boto3.Session(profile_name="ai-tools")
    client = session.client("bedrock-runtime", config=Config(
        retries={"mode": "adaptive", "total_max_attempts": 1}, connect_timeout=2, read_timeout=3))
    prompt = ("Choose one equal-coverage carpool allocation. Prioritize fewer missed group-size "
              "preferences, then low worst transfer and low total wait. Return only the zero-based "
              "integer index. Costs by option: " + json.dumps(scores))
    result = client.converse(modelId=model, messages=[{"role": "user", "content": [{"text": prompt}]}],
                             inferenceConfig={"maxTokens": 12, "temperature": 0})
    return result["output"]["message"]["content"][0]["text"].strip()


def choose(state, trips, choices, now):
    def cost(groups):
        misses = transfer = wait = 0
        for group in groups:
            for member in group["members"]:
                trip = trips[member]
                misses += trip.get("preferSize") not in (None, len(group["members"]))
                transfer = max(transfer, trip["places"][group["stop"]])
                wait += group["meet"] - trip["ready"]
        return dict(missedPreferences=misses, worstTransferMinutes=transfer, totalWaitSeconds=wait)

    scores = [cost(groups) for groups in choices]
    default = min(range(len(scores)), key=lambda i: scores[i]["missedPreferences"])
    model = os.getenv("CAMPUS_BEDROCK_MODEL")
    if state["replay"] or not model or len(choices) < 2:
        return choices[default], "rules"
    key = hashlib.sha256(json.dumps([model, scores]).encode()).hexdigest()
    previous = state.get("ranking", {})
    if previous.get("key") == key:
        return choices[previous["index"]], previous["source"]
    if now < previous.get("next", 0):
        return choices[default], "rules"
    index, source = default, "rules"
    try:
        answer = invoke(model, scores)
        if answer in {str(i) for i in range(len(scores))}:
            index, source = int(answer), "bedrock"
    except Exception:
        # Provider exceptions can include sensitive request context.
        pass
    state["ranking"] = dict(key=key, index=index, source=source, next=now + 60)
    return choices[index], source
