import os
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from iserv_mcp.client import IServClient, IServError, LoginError
from iserv_mcp.config import Credentials

FIXTURE = Path(__file__).parent / "fixtures"
LETTER = "11111111-1111-4111-8111-111111111111"
CHILD = "22222222-2222-4222-8222-222222222222"
SHOW = f"/iserv/parentletter/parent/show/{LETTER}/{CHILD}"
HIDE = (
    "/iserv/parentletter/parent/parent_hide/"
    f"{LETTER}/33333333-3333-4333-8333-333333333333/{CHILD}"
)


def _client(handler) -> IServClient:
    credentials = Credentials("https://school.example", "parent", "secret", None)
    with patch.dict(os.environ, {"ISERV_SESSION": "/tmp/iserv-mcp-no-session", "ISERV_TOKEN": "/tmp/iserv-mcp-no-token"}):
        client = IServClient(credentials)
    client._http.close()
    client._http = httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://school.example",
        follow_redirects=True,
    )
    return client


class WriteActionTests(unittest.TestCase):
    def test_archive_follows_the_hide_link(self) -> None:
        seen: list[str] = []
        letter = (FIXTURE / "letter.html").read_text(encoding="utf-8")

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.url.path)
            if request.url.path == SHOW:
                return httpx.Response(200, text=letter)
            if request.url.path == HIDE:
                return httpx.Response(200, text="<html>inbox</html>")
            return httpx.Response(404, text="missing")

        client = _client(handler)
        try:
            client.archive_parent_letter(LETTER, CHILD)
        finally:
            client.close()

        self.assertEqual(seen, [SHOW, HIDE])

    def test_confirm_posts_the_form_token(self) -> None:
        letter = (FIXTURE / "letter.html").read_text(encoding="utf-8")
        posted: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "POST":
                posted.append(request.content.decode())
                return httpx.Response(200, text="<html>ok</html>")
            return httpx.Response(200, text=letter)

        client = _client(handler)
        try:
            client.confirm_parent_letter(LETTER, CHILD)
        finally:
            client.close()

        self.assertEqual(posted, ["form%5B_token%5D=fixture-token"])

    def test_missing_session_does_not_send_a_password(self) -> None:
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.method)
            if request.url.path == "/iserv/":
                return httpx.Response(302, headers={"location": "/iserv/auth/login"})
            return httpx.Response(200, text="login")

        client = _client(handler)
        try:
            with self.assertRaises(LoginError) as caught:
                client.display_name()
        finally:
            client.close()

        self.assertNotIn("POST", seen)
        self.assertIn("Passwort", str(caught.exception))

    def test_rejects_a_path_outside_the_catalog(self) -> None:
        client = _client(lambda request: httpx.Response(200, text="no"))
        try:
            with self.assertRaises(IServError):
                client.page_html("/iserv/account/settings")
        finally:
            client.close()
