"""Run the portal login and keep the session token it returns."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx

PORTAL_ENTRY = "/iserv/"
TOKEN_PATH = "/iserv/auth/public/token"
AUTH_PATH = "/iserv/auth/auth"
LOGIN_PATH = "/iserv/auth/login"
REDIRECT_PATH = "/iserv/app/authentication/redirect"
TWO_FACTOR_FIELD = "two_factor_login_form"
MAX_HOPS = 12
TOTP_DIGITS = 6
SESSION_COOKIE_NAMES = ("REMEMBERME", "IServSession", "IServAuthSession")


class LoginFlowError(Exception):
    """The portal login did not finish."""


@dataclass
class LoginResult:
    access_token: str | None
    refresh_token: str | None
    expires_in: int | None
    session_cookie_name: str | None


def run_portal_login(
    http: httpx.Client,
    *,
    username: str,
    password: str,
    totp_code: Callable[[], str],
) -> LoginResult:
    """Start at the portal, submit the login, and store an access token when IServ issues one."""
    response = http.get(PORTAL_ENTRY, follow_redirects=False)
    oauth: dict[str, str] = {}
    authorization_code: str | None = None
    token_payload: dict[str, object] | None = None
    submitted_password = False
    submitted_second_factor = False

    for _ in range(MAX_HOPS):
        location = _redirect_target(response)
        if location is not None:
            _reject_foreign_host(http, location)
            if urlparse(location).path.rstrip("/") == AUTH_PATH and "code" not in parse_qs(urlparse(location).query):
                oauth.update(_oauth_params(location))
            authorization_code = _authorization_code(location) or authorization_code
            response = http.get(location, follow_redirects=False)
            continue

        if _is_login_form(response):
            _raise_for_login_text(response.text)
            if submitted_password:
                raise LoginFlowError("Anmeldung fehlgeschlagen. Account oder Passwort stimmen nicht.")
            submitted_password = True
            response = _post_password(http, response, username, password)
            continue

        if _is_two_factor_form(response):
            _raise_for_login_text(response.text)
            if submitted_second_factor:
                raise LoginFlowError("Der zweite Faktor wurde nicht akzeptiert.")
            submitted_second_factor = True
            response = _post_second_factor(http, response, totp_code())
            continue

        break

    if authorization_code:
        token_payload = _exchange_code(http, authorization_code, oauth)

    if _is_login_form(response) and token_payload is None:
        raise LoginFlowError("Die Anmeldung hat keine gültige Sitzung erzeugt.")

    return LoginResult(
        access_token=_text(token_payload, "access_token"),
        refresh_token=_text(token_payload, "refresh_token"),
        expires_in=_expires_in(token_payload),
        session_cookie_name=_session_cookie_name(http),
    )


def _post_password(
    http: httpx.Client,
    page: httpx.Response,
    username: str,
    password: str,
) -> httpx.Response:
    return http.post(
        str(page.url),
        data={"_username": username, "_password": password, "_remember_me": "on"},
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": str(page.url),
        },
        follow_redirects=False,
    )


def _post_second_factor(http: httpx.Client, page: httpx.Response, code: str) -> httpx.Response:
    normalized = code.replace(" ", "")
    if len(normalized) != TOTP_DIGITS or not normalized.isdigit():
        raise LoginFlowError("Der zweite Faktor muss aus 6 Ziffern bestehen.")
    form = _form_values(page.text)
    for index, digit in enumerate(normalized, start=1):
        form[f"{TWO_FACTOR_FIELD}[two_factor_code_digit_{index}]"] = digit
    form["otp"] = normalized
    return http.post(
        str(page.url),
        data=form,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": str(page.url),
        },
        follow_redirects=False,
    )


def _exchange_code(
    http: httpx.Client,
    code: str,
    oauth: dict[str, str],
) -> dict[str, object] | None:
    client_id = oauth.get("client_id")
    redirect_uri = oauth.get("redirect_uri")
    if not client_id or not redirect_uri:
        return None
    response = http.post(
        TOKEN_PATH,
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": client_id,
        },
        headers={"Accept": "application/json"},
        follow_redirects=False,
    )
    if response.status_code != 200:
        return None
    try:
        payload = response.json()
    except ValueError:
        return None
    if not isinstance(payload, dict) or not payload.get("access_token"):
        return None
    return payload


def access_token_record(payload: dict[str, object]) -> dict[str, object]:
    expires_in = _expires_in(payload)
    expires_at = None
    if expires_in is not None:
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
    return {
        "token_type": str(payload.get("token_type") or "Bearer"),
        "access_token": payload.get("access_token"),
        "refresh_token": payload.get("refresh_token"),
        "expires_in": expires_in,
        "expires_at": expires_at,
    }


def _redirect_target(response: httpx.Response) -> str | None:
    if response.status_code not in {301, 302, 303, 307, 308}:
        return None
    location = response.headers.get("location")
    if not location:
        return None
    return str(response.url.join(location))


def _reject_foreign_host(http: httpx.Client, url: str) -> None:
    target = urlparse(url).hostname
    current = urlparse(str(http.base_url)).hostname
    if target and current and target != current:
        raise LoginFlowError("Die Anmeldung wollte die Schule verlassen.")


def _authorization_code(url: str) -> str | None:
    parsed = urlparse(url)
    if not parsed.path.rstrip("/").endswith(REDIRECT_PATH):
        return None
    values = parse_qs(parsed.query).get("code") or []
    return values[0] if values else None


def _oauth_params(url: str) -> dict[str, str]:
    query = parse_qs(urlparse(url).query)
    return {
        key: values[0]
        for key in ("client_id", "redirect_uri", "scope")
        if (values := query.get(key))
    }


def _is_login_form(response: httpx.Response) -> bool:
    return response.status_code == 200 and 'name="_username"' in response.text


def _is_two_factor_form(response: httpx.Response) -> bool:
    return response.status_code == 200 and (
        TWO_FACTOR_FIELD in response.text or "/iserv/auth/twofactor" in str(response.url)
    )


def _raise_for_login_text(html: str) -> None:
    if "Account existiert nicht" in html:
        raise LoginFlowError("Der Account existiert nicht.")
    if "Anmeldung fehlgeschlagen" in html:
        raise LoginFlowError("Anmeldung fehlgeschlagen. Account oder Passwort stimmen nicht.")
    if "bevor Sie sich erneut anmelden" in html and 'id="waiting-time" class="hidden"' not in html:
        raise LoginFlowError("IServ bittet, kurz zu warten, bevor du dich erneut anmeldest.")


def _form_values(html: str) -> dict[str, str]:
    values: dict[str, str] = {}
    lowered = html.lower()
    cursor = 0
    while True:
        start = lowered.find("<input", cursor)
        if start < 0:
            break
        end = html.find(">", start)
        if end < 0:
            break
        tag = html[start:end]
        name = _attribute(tag, "name")
        input_type = _attribute(tag, "type").lower()
        if name and input_type not in {"submit", "button", "image"}:
            values[name] = _attribute(tag, "value")
        cursor = end + 1
    return values


def _attribute(tag: str, name: str) -> str:
    marker = f'{name}="'
    start = tag.find(marker)
    if start < 0:
        return ""
    value_start = start + len(marker)
    value_end = tag.find('"', value_start)
    if value_end < 0:
        return ""
    return tag[value_start:value_end]


def _session_cookie_name(http: httpx.Client) -> str | None:
    names = [cookie.name for cookie in http.cookies.jar]
    for preferred in SESSION_COOKIE_NAMES:
        if preferred in names:
            return preferred
    return names[0] if names else None


def _text(payload: dict[str, object] | None, key: str) -> str | None:
    if not payload:
        return None
    value = payload.get(key)
    return str(value) if value else None


def _expires_in(payload: dict[str, object] | None) -> int | None:
    if not payload or payload.get("expires_in") is None:
        return None
    try:
        return int(str(payload["expires_in"]))
    except ValueError:
        return None
