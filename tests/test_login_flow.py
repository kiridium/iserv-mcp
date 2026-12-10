import unittest
from urllib.parse import parse_qs

import httpx

from iserv_mcp.login_flow import LoginFlowError, run_portal_login

SCHOOL = "https://school.example"
AUTH_CODE = "portal-auth-code"
ACCESS_TOKEN = "portal-access-token"


class PortalLoginTests(unittest.TestCase):
    def test_starts_login_and_extracts_the_access_token(self) -> None:
        seen: list[tuple[str, str]] = []
        home_visits = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal home_visits
            seen.append((request.method, request.url.path))
            if request.method == "GET" and request.url.path == "/iserv/":
                home_visits += 1
                if home_visits == 1:
                    return httpx.Response(
                        302,
                        headers={
                            "location": (
                                "/iserv/auth/auth?client_id=portal-client"
                                "&redirect_uri=https%3A%2F%2Fschool.example%2Fiserv%2Fapp%2Fauthentication%2Fredirect"
                                "&response_type=code"
                            )
                        },
                    )
                return httpx.Response(200, text="<html>home</html>")
            if request.method == "GET" and request.url.path == "/iserv/auth/auth":
                return httpx.Response(302, headers={"location": "/iserv/auth/login?_target_path=%2Fcontinue"})
            if request.method == "GET" and request.url.path == "/iserv/auth/login":
                return httpx.Response(200, text='<form><input name="_username"></form>')
            if request.method == "POST" and request.url.path == "/iserv/auth/login":
                self.assertIn("_username=parent.name", request.content.decode())
                self.assertIn("_target_path=%2Fcontinue", str(request.url))
                return httpx.Response(
                    302,
                    headers={
                        "location": f"/iserv/app/authentication/redirect?code={AUTH_CODE}&state=state-1"
                    },
                )
            if request.method == "GET" and request.url.path == "/iserv/app/authentication/redirect":
                return httpx.Response(
                    302,
                    headers={
                        "location": "/iserv/",
                        "set-cookie": "IServSession=session-value; Path=/; HttpOnly",
                    },
                )
            if request.method == "POST" and request.url.path == "/iserv/auth/public/token":
                body = parse_qs(request.content.decode())
                self.assertEqual(body["grant_type"], ["authorization_code"])
                self.assertEqual(body["code"], [AUTH_CODE])
                self.assertEqual(body["client_id"], ["portal-client"])
                return httpx.Response(
                    200,
                    json={
                        "access_token": ACCESS_TOKEN,
                        "refresh_token": "portal-refresh-token",
                        "expires_in": 3600,
                        "token_type": "Bearer",
                    },
                )
            return httpx.Response(500, text=f"unexpected {request.method} {request.url}")

        with httpx.Client(base_url=SCHOOL, transport=httpx.MockTransport(handler)) as http:
            result = run_portal_login(
                http,
                username="parent.name",
                password="secret",
                totp_code=lambda: "",
            )

        self.assertEqual(result.access_token, ACCESS_TOKEN)
        self.assertEqual(result.expires_in, 3600)
        self.assertEqual(result.session_cookie_name, "IServSession")
        self.assertIn(("POST", "/iserv/auth/public/token"), seen)

    def test_rejects_a_failed_password(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if request.method == "GET" and request.url.path == "/iserv/":
                return httpx.Response(302, headers={"location": "/iserv/auth/login"})
            if request.method == "GET":
                return httpx.Response(200, text='<form><input name="_username"></form>')
            return httpx.Response(200, text='<form><input name="_username">Anmeldung fehlgeschlagen</form>')

        with httpx.Client(base_url=SCHOOL, transport=httpx.MockTransport(handler)) as http:
            with self.assertRaises(LoginFlowError):
                run_portal_login(http, username="parent.name", password="wrong", totp_code=lambda: "")


if __name__ == "__main__":
    unittest.main()
