"""Open the school login in a browser and keep only the resulting session cookie.

The password is typed on the IServ page. This module never sees it and never stores it.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import socket
import struct
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

PORTAL_COOKIE_NAMES = ("IServSession", "REMEMBERME")
BROWSER_LOGIN_TIMEOUT_SECONDS = 180
DEBUG_PORT_READY_SECONDS = 20
WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

BROWSER_CANDIDATES = (
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
    Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
    Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
    Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
    Path("/Applications/Arc.app/Contents/MacOS/Arc"),
)


class BrowserLoginError(Exception):
    """The browser login did not produce a usable session."""


def session_cookies(cookies: list[dict[str, object]], host: str) -> list[dict[str, str]]:
    selected: list[dict[str, str]] = []
    for cookie in cookies:
        domain = str(cookie.get("domain") or "")
        if not _domain_matches(domain, host):
            continue
        name = str(cookie.get("name") or "")
        value = cookie.get("value")
        if not name or value is None or value == "":
            continue
        selected.append(
            {
                "name": name,
                "value": str(value),
                "domain": domain,
                "path": str(cookie.get("path") or "/"),
            }
        )
    return selected


def has_portal_session(cookies: list[dict[str, str]]) -> bool:
    names = {cookie["name"] for cookie in cookies}
    return any(name in names for name in PORTAL_COOKIE_NAMES)


def capture_session(base_url: str, profile_dir: Path) -> list[dict[str, str]]:
    host = urlparse(base_url).hostname or ""
    if not host:
        raise BrowserLoginError("Die IServ-Adresse hat keinen Host.")
    browser = _find_browser()
    if browser is None:
        raise BrowserLoginError(
            "Kein Chrome, Chromium, Edge, Brave oder Arc gefunden. "
            "Die Anmeldung läuft nur im Browser, nicht über ein Passwort."
        )

    profile_dir.mkdir(parents=True, exist_ok=True)
    port = _free_port()
    process = subprocess.Popen(
        [
            str(browser),
            f"--remote-debugging-port={port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--new-window",
            base_url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_debug_port(port)
        deadline = time.monotonic() + BROWSER_LOGIN_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise BrowserLoginError("Der Browser wurde geschlossen, bevor eine Sitzung da war.")
            cookies = session_cookies(_read_browser_cookies(port), host)
            if has_portal_session(cookies):
                return cookies
            time.sleep(1)
    finally:
        if process.poll() is not None:
            process.wait(timeout=1)
    raise BrowserLoginError(
        "Im Browser war nach drei Minuten keine IServ-Sitzung sichtbar. "
        "Das Passwort wird hier nicht abgefragt."
    )


def _find_browser() -> Path | None:
    for candidate in BROWSER_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_debug_port(port: int) -> None:
    deadline = time.monotonic() + DEBUG_PORT_READY_SECONDS
    while time.monotonic() < deadline:
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/json/version", timeout=1)
            if response.status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.2)
    raise BrowserLoginError("Der Browser hat den lokalen Debug-Port nicht geöffnet.")


def _read_browser_cookies(port: int) -> list[dict[str, object]]:
    version = httpx.get(f"http://127.0.0.1:{port}/json/version", timeout=5).json()
    socket_url = str(version.get("webSocketDebuggerUrl") or "")
    if not socket_url:
        return []
    payload = _cdp_call(socket_url, "Storage.getCookies")
    result = payload.get("result")
    if not isinstance(result, dict):
        return []
    cookies = result.get("cookies")
    if not isinstance(cookies, list):
        return []
    return [cookie for cookie in cookies if isinstance(cookie, dict)]


def _cdp_call(socket_url: str, method: str) -> dict[str, object]:
    parsed = urlparse(socket_url)
    port = parsed.port or 80
    path = parsed.path or "/"
    with socket.create_connection((parsed.hostname or "127.0.0.1", port), timeout=5) as sock:
        sock.settimeout(5)
        _open_websocket(sock, parsed.hostname or "127.0.0.1", port, path)
        _send_text(sock, json.dumps({"id": 1, "method": method}))
        while True:
            message = _read_text_frame(sock)
            if message is None:
                continue
            payload = json.loads(message)
            if isinstance(payload, dict) and payload.get("id") == 1:
                return payload


def _open_websocket(sock: socket.socket, host: str, port: int, path: str) -> None:
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    request = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        "\r\n"
    )
    sock.sendall(request.encode("ascii"))
    header = _recv_until(sock, b"\r\n\r\n").decode("latin1")
    accept_value = base64.b64encode(hashlib.sha1((key + WEBSOCKET_GUID).encode("ascii")).digest()).decode("ascii")
    if "101" not in header.split("\r\n", 1)[0] or accept_value not in header:
        raise BrowserLoginError("Der Browser hat die Debug-Verbindung abgelehnt.")


def _send_text(sock: socket.socket, text: str) -> None:
    payload = text.encode("utf-8")
    mask = os.urandom(4)
    masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
    header = bytearray([0x81])
    length = len(payload)
    if length < 126:
        header.append(0x80 | length)
    elif length < 65536:
        header.append(0x80 | 126)
        header.extend(struct.pack("!H", length))
    else:
        header.append(0x80 | 127)
        header.extend(struct.pack("!Q", length))
    header.extend(mask)
    header.extend(masked)
    sock.sendall(header)


def _read_text_frame(sock: socket.socket) -> str | None:
    while True:
        first, second = _recv_exact(sock, 2)
        opcode = first & 0x0F
        length = second & 0x7F
        if length == 126:
            length = struct.unpack("!H", _recv_exact(sock, 2))[0]
        elif length == 127:
            length = struct.unpack("!Q", _recv_exact(sock, 8))[0]
        mask = _recv_exact(sock, 4) if second & 0x80 else b""
        payload = _recv_exact(sock, length)
        if mask:
            payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
        if opcode == 0x9:
            _send_pong(sock, payload)
            continue
        if opcode == 0x8:
            raise BrowserLoginError("Die Browser-Verbindung wurde geschlossen.")
        if opcode == 0x1:
            return payload.decode("utf-8")
        return None


def _send_pong(sock: socket.socket, payload: bytes) -> None:
    mask = os.urandom(4)
    masked = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
    header = bytearray([0x8A, 0x80 | len(payload)])
    header.extend(mask)
    header.extend(masked)
    sock.sendall(header)


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        part = sock.recv(size - len(chunks))
        if not part:
            raise BrowserLoginError("Die Browser-Verbindung wurde unterbrochen.")
        chunks.extend(part)
    return bytes(chunks)


def _recv_until(sock: socket.socket, marker: bytes) -> bytes:
    data = bytearray()
    while marker not in data:
        part = sock.recv(4096)
        if not part:
            raise BrowserLoginError("Die Browser-Verbindung wurde unterbrochen.")
        data.extend(part)
    return bytes(data)


def _domain_matches(domain: str, host: str) -> bool:
    normalized = domain.lstrip(".").lower()
    expected = host.lower()
    return expected == normalized or expected.endswith(f".{normalized}")
