import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from iserv_mcp.browser_login import has_portal_session, session_cookies
from iserv_mcp.config import load_credentials, save_credentials


class BrowserCookieTests(unittest.TestCase):
    def test_keeps_the_school_session_and_drops_other_hosts(self) -> None:
        cookies = session_cookies(
            [
                {
                    "name": "IServSession",
                    "value": "session-value",
                    "domain": ".schule.example",
                    "path": "/",
                },
                {"name": "other", "value": "nope", "domain": "evil.example", "path": "/"},
            ],
            "schule.example",
        )

        self.assertEqual(cookies, [
            {
                "name": "IServSession",
                "value": "session-value",
                "domain": ".schule.example",
                "path": "/",
            }
        ])
        self.assertTrue(has_portal_session(cookies))

    def test_url_alone_is_enough_and_the_password_is_not_stored(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "credentials.json"
            path.write_text(json.dumps({"url": "https://schule.example", "password": "should-not-stick"}), encoding="utf-8")
            with patch.dict(os.environ, {"ISERV_CONFIG": str(path)}):
                credentials = load_credentials()
                save_credentials(credentials)
                saved = json.loads(path.read_text(encoding="utf-8"))

            self.assertEqual(credentials.base_url, "https://schule.example")
            self.assertEqual(credentials.password, "")
            self.assertNotIn("password", saved)
            self.assertNotIn("should-not-stick", path.read_text(encoding="utf-8"))
