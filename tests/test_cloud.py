"""Offline tests of the Lambda boundary and conditional snapshot writes."""
import importlib.util
import json
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from backend import server
from backend.core import initial
from backend.storage import DynamoStore, SQLiteStore


class Cloud(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("botocore"), "AWS SDK is optional locally")
    def test_conflict_reloads_the_other_vote(self):
        from botocore.exceptions import ClientError
        table = Mock()
        table.get_item.side_effect = [
            {"Item": {"version": 1, "value": '{"votes":[]}'}},
            {"Item": {"version": 2, "value": '{"votes":["other"]}'}},
        ]
        table.put_item.side_effect = [
            ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem"), {}
        ]
        store = DynamoStore(table, "live", {})
        store.transact(lambda s: s["votes"].append("mine"))
        args = table.put_item.call_args.kwargs
        self.assertEqual(json.loads(args["Item"]["value"])["votes"], ["other", "mine"])
        self.assertEqual(args["ExpressionAttributeValues"], {":previous": 2})

    def test_lambda_claims_and_tick(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {
            "CAMPUS_MEMBERS_JSON": '{"synthetic":{"verified":true,"role":"student"}}',
            "CAMPUS_FEED_SECRET_ARN": "", "CAMPUS_MEETING_POINTS_JSON": "{}",
        }):
            store = SQLiteStore(temp + "/live.db", initial(False), "live")
            app = server.Application(store, False)
            context = {"http": {"method": "GET"}}
            event = {"requestContext": context, "rawPath": "/me/plan",
                     "headers": {"Authorization": "Bearer replay-aarav"}}
            with patch.object(server, "_lambda_app", app):
                self.assertEqual(server.lambda_handler(event, None)["statusCode"], 401)
                context["authorizer"] = {"jwt": {"claims": {"sub": "synthetic", "role": "coordinator"}}}
                response = server.lambda_handler(event, None)
                self.assertEqual(json.loads(response["body"])["state"], "onboarding")
                event["rawPath"] = "/admin/demand"
                self.assertEqual(server.lambda_handler(event, None)["statusCode"], 403)
                with patch.object(app, "refresh") as refresh:
                    server.lambda_handler({"source": "aws.events", "detail-type": "Scheduled Event"}, None)
                    refresh.assert_called_once()
