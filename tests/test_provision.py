import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from zipfile import ZipFile

from backend import feeds, package, provision


class SetupTests(unittest.TestCase):
    def test_runtime_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = package.build(Path(tmp))
            with ZipFile(archive) as bundle:
                self.assertCountEqual(bundle.namelist(), package.FILES)
                self.assertNotIn("backend/provision.py", bundle.namelist())
                self.assertIn("backend/server.py", bundle.namelist())
                self.assertIn("CodeUri: campus-chalo.zip", archive.with_name("template.yaml").read_text(encoding="utf-8-sig"))

    @patch.dict(os.environ, {"SHEETS_REFRESH_TOKEN":"mock-refresh", "SHEETS_CLIENT_ID":"mock-id",
                           "SHEETS_CLIENT_SECRET":"mock-secret", "SHEETS_SPREADSHEET_ID":"sample",
                           "SHEETS_RANGE":"Test!A:B"})
    @patch.object(feeds, "_get")
    def test_daily_oauth_refresh(self, get):
        get.side_effect = [{"access_token":"mock-token"}, {"values":[["header", "column"]]}]
        self.assertEqual(feeds.sheet_csv(), "header,column\r\n")
        self.assertEqual(get.call_args_list[0].args[0], "https://oauth2.googleapis.com/token")
        self.assertNotIn("mock-secret", str(get.call_args_list[1]))
        self.assertEqual(get.call_args_list[1].args[1]["Authorization"], "Bearer mock-token")

    @patch.object(provision, "session")
    @patch.object(provision, "collect", return_value={"AVIATIONSTACK_API_KEY":"mock-new"})
    def test_enroll_preserves_other_credentials(self, collect, session):
        client = session.return_value.client.return_value
        client.get_secret_value.return_value = {"SecretString": '{"RAILRADAR_API_KEY":"mock-old"}'}
        with patch("builtins.print") as output:
            provision.enroll("flight")
        self.assertNotIn("mock-new", str(output.call_args))
        self.assertEqual(json.loads(client.put_secret_value.call_args.kwargs["SecretString"]),
                         {"AVIATIONSTACK_API_KEY":"mock-new", "RAILRADAR_API_KEY":"mock-old"})

    @unittest.skipUnless(importlib.util.find_spec("botocore"), "AWS SDK optional")
    @patch.object(provision, "session")
    def test_no_writes_when_organization_blocks_validation(self, session):
        from botocore.exceptions import ClientError
        clients = {"sts": Mock(), "cloudformation": Mock()}
        session.return_value.client.side_effect = clients.__getitem__
        clients["sts"].get_caller_identity.return_value = {"Account":"synthetic"}
        cfn = clients["cloudformation"]
        cfn.validate_template.side_effect = ClientError({"Error":{"Code":"AccessDenied"}}, "ValidateTemplate")
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ClientError):
            provision.deploy(package.build(Path(tmp)), Mock())
        self.assertEqual([m[0] for m in cfn.method_calls], ["validate_template"])

    @unittest.skipUnless(importlib.util.find_spec("botocore"), "AWS SDK optional")
    @patch.object(provision, "session")
    @patch.object(provision, "urlopen")
    def test_new_stack_uses_packaged_code(self, urlopen, session):
        from botocore.exceptions import ClientError
        clients = {key: Mock() for key in ("sts", "cloudformation", "s3")}
        session.return_value.client.side_effect = clients.__getitem__
        clients["sts"].get_caller_identity.return_value = {"Account":"synthetic"}
        cfn = clients["cloudformation"]
        cfn.describe_stacks.side_effect = [
            ClientError({"Error":{"Code":"ValidationError","Message":"Stack does not exist"}}, "DescribeStacks"),
            {"Stacks":[{"Outputs":[{"OutputKey":"BaseUrl","OutputValue":"https://sample.execute-api.us-east-1.amazonaws.com"}]}]}]
        clients["s3"].head_bucket.side_effect = ClientError({"Error":{"Code":"404"}}, "HeadBucket")
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"sourceMode":"live"}'
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            provision.deploy(package.build(Path(tmp)), Mock(feeds=False,bedrock=False,refresh=False))
        request = cfn.create_stack.call_args.kwargs
        self.assertIn("CodeUri: s3://campus-chalo-dev-", request["TemplateBody"])
        self.assertEqual(request["StackName"], provision.NAME)
        clients["s3"].put_public_access_block.assert_called_once()
