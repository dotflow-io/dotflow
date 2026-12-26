"""Regression tests for the security hardening."""

import tempfile
import unittest
from unittest.mock import MagicMock, patch

from dotflow.cloud.aws.deployers.ecs_scheduled import ECSScheduledDeployer
from dotflow.cloud.aws.deployers.lambda_api import LambdaApiDeployer
from dotflow.cloud.github.deployers.actions import ActionsDeployer
from dotflow.core.config_file import resolve_token
from dotflow.core.context import Context
from dotflow.providers.notify_discord import NotifyDiscord
from dotflow.providers.notify_telegram import NotifyTelegram
from dotflow.providers.server_default import ServerDefault
from dotflow.providers.storage_file import StorageFile
from dotflow.utils.url import is_secure_url

SAVED = {"base_url": "https://host.example/api", "token": "saved-token"}


class TestSecureUrl(unittest.TestCase):
    def test_accepts_https_and_loopback_http(self):
        for url in ("https://a.example", "http://localhost:8000"):
            self.assertTrue(is_secure_url(url), url)

    def test_refuses_remote_http_and_other_schemes(self):
        for url in ("http://a.example", "file:///etc/passwd", "https://"):
            self.assertFalse(is_secure_url(url), url)


@patch("dotflow.core.config_file.load_cloud_config", return_value=SAVED)
@patch.dict("os.environ", {}, clear=True)
class TestSavedToken(unittest.TestCase):
    def test_used_for_its_own_host(self, _):
        self.assertEqual(
            resolve_token("https://host.example/api/"), "saved-token"
        )

    def test_not_sent_to_another_host(self, _):
        self.assertIsNone(resolve_token("https://evil.example/api"))

    def test_plain_http_disables_managed_mode(self, _):
        env = {
            "SERVER_BASE_URL": "http://evil.example",
            "SERVER_USER_TOKEN": "env-token",
        }

        with patch.dict("os.environ", env):
            self.assertFalse(ServerDefault()._managed)


class TestStorageKey(unittest.TestCase):
    def test_refuses_key_outside_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            storage = StorageFile(path=folder)

            for key in ("../escape", "/etc/passwd", "a/b"):
                with self.assertRaises(ValueError):
                    storage.post(key=key, context=Context(storage=1))


class TestNotifyRedaction(unittest.TestCase):
    def assert_redacted(self, module, provider, secret, message):
        target = f"dotflow.providers.{module}"

        with (
            patch(f"{target}.post", side_effect=Exception(message)),
            patch(f"{target}.logger") as logger,
            patch.object(type(provider), "_build_message", create=True),
            patch.object(type(provider), "_build_embed", create=True),
            patch(f"{target}.dumps", return_value="{}"),
        ):
            provider.hook_status_task(MagicMock())

        self.assertNotIn(secret, str(logger.error.call_args))

    def test_telegram_token(self):
        self.assert_redacted(
            "notify_telegram",
            NotifyTelegram(token="123:SECRET", chat_id=1),
            "123:SECRET",
            "url: /bot123:SECRET/sendMessage",
        )

    def test_discord_webhook(self):
        self.assert_redacted(
            "notify_discord",
            NotifyDiscord(webhook_url="https://d.example/api/webhooks/1/SEC"),
            "SEC",
            "Max retries exceeded with url: /api/webhooks/1/SEC",
        )


class TestSecretFiles(unittest.TestCase):
    def test_skips_secrets_and_keeps_code(self):
        is_secret = ActionsDeployer._is_secret_file

        for name in (".env", "app/.env.prod", "tls.pem", "credentials.json"):
            self.assertTrue(is_secret(name), name)

        for name in (".env.example", "main.py", "environment.py"):
            self.assertFalse(is_secret(name), name)


class TestAwsHardening(unittest.TestCase):
    def test_events_policy_is_least_privilege(self):
        deployer = ECSScheduledDeployer.__new__(ECSScheduledDeployer)
        deployer._region = "us-east-1"
        deployer._account_id = "1"
        deployer._execution_role_arn = "arn:aws:iam::1:role/exec"

        statements = deployer._events_policy("job")["Statement"]

        self.assertEqual(
            [s["Action"] for s in statements],
            ["ecs:RunTask", "iam:PassRole"],
        )
        self.assertNotIn("*", [s["Resource"] for s in statements])

    def test_new_api_route_requires_iam(self):
        deployer = LambdaApiDeployer.__new__(LambdaApiDeployer)
        deployer._region = "us-east-1"
        deployer._account_id = "1"
        deployer._name = "job"
        deployer._boto3 = MagicMock()
        deployer._lambda = MagicMock()
        deployer._lambda.exceptions.ResourceConflictException = KeyError
        apigw = deployer._boto3.client.return_value
        apigw.get_apis.return_value = {"Items": []}
        apigw.create_api.return_value = {"ApiId": "x"}
        apigw.create_integration.return_value = {"IntegrationId": "y"}

        deployer._configure_trigger("job")

        route = apigw.create_route.call_args.kwargs
        self.assertEqual(route["AuthorizationType"], "AWS_IAM")


if __name__ == "__main__":
    unittest.main()
