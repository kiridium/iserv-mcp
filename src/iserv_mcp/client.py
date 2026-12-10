"""Call IServ with the session captured from the browser login."""

from __future__ import annotations

import json
from http.cookiejar import Cookie
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup

from iserv_mcp.config import (
    PRIVATE_FILE_MODE,
    Credentials,
    load_access_token,
    session_path,
)
from iserv_mcp.endpoints import MODULE_PAGES
from iserv_mcp.letters import archive_target, confirmation_token

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
)
INBOX_PATH = "/iserv/parentletter/parent/index"
ARCHIVE_PATH = "/iserv/parentletter/parent/archive"
SHOW_PATH = "/iserv/parentletter/parent/show/{letter_uuid}/{child_uuid}"
HIDE_PATH = "/iserv/parentletter/parent/parent_hide/{letter_uuid}/{receipt_uuid}/{child_uuid}"
BATCH_ARCHIVE_PATH = "/iserv/parentletter/parent/index/batch/confirm"
ARCHIVE_ACTION = "iserv_crud_multi_select[actions][parent-archive-letter]"
REQUEST_TIMEOUT_SECONDS = 30.0
_SESSION_EXPIRED = (
    "Keine gültige Sitzung. Starte `python -m iserv_mcp login` und melde dich im Browser an. "
    "Ein Passwort wird nicht abgefragt."
)


class IServError(Exception):
    """IServ rejected the request or the session is not usable."""


class LoginError(IServError):
    """The browser session is missing or no longer valid."""


class IServClient:
    def __init__(self, credentials: Credentials) -> None:
        self._credentials = credentials
        self._http = httpx.Client(
            base_url=credentials.base_url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept-Language": "de-DE,de;q=0.9",
            },
            follow_redirects=True,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        self._load_session()
        self._apply_access_token(load_access_token())

    def close(self) -> None:
        self._http.close()

    def list_letters_html(self, *, archive: bool, search: str | None = None) -> str:
        path = ARCHIVE_PATH if archive else INBOX_PATH
        query = (search or "").strip()
        if query:
            path = f"{path}?{urlencode({'filter[search]': query})}"
        return self._authenticated_get(path).text

    def letter_html(self, letter_uuid: str, child_uuid: str) -> str:
        return self._authenticated_get(self._show_path(letter_uuid, child_uuid)).text

    def page_html(self, path: str) -> str:
        allowed = {page.path for page in MODULE_PAGES}
        if path not in allowed:
            raise IServError("Dieser Endpunkt ist nicht freigegeben.")
        return self._authenticated_get(path).text

    def archive_parent_letter(self, letter_uuid: str, child_uuid: str) -> None:
        html = self.letter_html(letter_uuid, child_uuid)
        target = archive_target(html)
        if target is None:
            self._archive_from_inbox(letter_uuid, child_uuid)
            return
        letter, receipt, child = target
        if letter.lower() != letter_uuid.lower() or child.lower() != child_uuid.lower():
            raise IServError("Der Archivieren-Link gehört zu einem anderen Brief.")
        path = HIDE_PATH.format(letter_uuid=letter, receipt_uuid=receipt, child_uuid=child)
        self._require_success(self._authenticated_get(path))

    def confirm_parent_letter(self, letter_uuid: str, child_uuid: str) -> None:
        path = self._show_path(letter_uuid, child_uuid)
        html = self._authenticated_get(path).text
        token = confirmation_token(html)
        if token is None:
            raise IServError("Dieser Brief hat kein Bestätigungsformular.")
        response = self._http.post(path, data={"form[_token]": token})
        if self._is_login_page(response):
            raise LoginError(_SESSION_EXPIRED)
        self._require_success(response)

    def _archive_from_inbox(self, letter_uuid: str, child_uuid: str) -> None:
        html = self.list_letters_html(archive=False)
        token = _input_value(html, "iserv_crud_multi_select[_token]")
        if not token:
            raise IServError("Dieser Brief kann nicht archiviert werden.")
        response = self._http.post(
            BATCH_ARCHIVE_PATH,
            data={
                "iserv_crud_multi_select[multi][]": f"{letter_uuid}-{child_uuid}",
                ARCHIVE_ACTION: "",
                "iserv_crud_multi_select[_token]": token,
            },
        )
        if self._is_login_page(response):
            raise LoginError(_SESSION_EXPIRED)
        self._require_success(response)

    def _show_path(self, letter_uuid: str, child_uuid: str) -> str:
        return SHOW_PATH.format(letter_uuid=letter_uuid, child_uuid=child_uuid)

    def _require_success(self, response: httpx.Response) -> None:
        if self._is_login_page(response):
            raise LoginError(_SESSION_EXPIRED)
        if response.status_code >= 400:
            raise IServError(f"IServ hat die Aktion abgelehnt ({response.status_code}).")

    def display_name(self) -> str | None:
        response = self._authenticated_get("/iserv/")
        marker = 'id="locked-user-data"'
        html = response.text
        start = html.find(marker)
        if start < 0:
            return None
        json_start = html.find(">", start)
        json_end = html.find("</script>", json_start)
        if json_start < 0 or json_end < 0:
            return None
        try:
            payload = json.loads(html[json_start + 1 : json_end])
        except json.JSONDecodeError:
            return None
        name = payload.get("displayname") if isinstance(payload, dict) else None
        return str(name) if name else None

    def _authenticated_get(self, path: str) -> httpx.Response:
        response = self._http.get(path)
        if not self._is_login_page(response):
            return response
        raise LoginError(_SESSION_EXPIRED)

    def install_session(self, cookies: list[dict[str, str]]) -> None:
        self._http.cookies.clear()
        for cookie in cookies:
            name = cookie.get("name")
            value = cookie.get("value")
            if not name or value is None:
                continue
            self._http.cookies.set(
                str(name),
                str(value),
                domain=str(cookie.get("domain") or ""),
                path=str(cookie.get("path") or "/"),
            )
        self._save_session()

    def _apply_access_token(self, token: str | None) -> None:
        if token:
            self._http.headers["Authorization"] = f"Bearer {token}"

    def _is_login_page(self, response: httpx.Response) -> bool:
        return response.url.path.rstrip("/").endswith("/iserv/auth/login")

    def _load_session(self) -> None:
        path = session_path()
        if not path.is_file():
            return
        try:
            cookies = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return
        if not isinstance(cookies, list):
            return
        for cookie in cookies:
            if not isinstance(cookie, dict):
                continue
            name = cookie.get("name")
            value = cookie.get("value")
            if not name or value is None:
                continue
            self._http.cookies.set(
                str(name),
                str(value),
                domain=str(cookie.get("domain") or ""),
                path=str(cookie.get("path") or "/"),
            )

    def _save_session(self) -> None:
        path = session_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        cookies = [_cookie_record(cookie) for cookie in self._http.cookies.jar]
        path.write_text(json.dumps(cookies), encoding="utf-8")
        path.chmod(PRIVATE_FILE_MODE)


def _input_value(html: str, name: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select("input"):
        if node.get("name") != name:
            continue
        value = str(node.get("value") or "").strip()
        return value or None
    return None


def _cookie_record(cookie: Cookie) -> dict[str, str]:
    return {
        "name": cookie.name,
        "value": cookie.value,
        "domain": cookie.domain or "",
        "path": cookie.path or "/",
    }

