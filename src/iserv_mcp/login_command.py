"""Open the IServ login in the browser and store the session it creates."""

from __future__ import annotations

import sys
from urllib.parse import urlparse

from iserv_mcp.browser_login import BrowserLoginError, capture_session
from iserv_mcp.client import IServClient, LoginError
from iserv_mcp.config import (
    CONFIG_DIRECTORY,
    ConfigError,
    Credentials,
    config_path,
    load_credentials,
    normalize_base_url,
    save_credentials,
    session_path,
)

PROFILE_DIRECTORY = CONFIG_DIRECTORY / "browser-profile"


def run_login() -> int:
    try:
        base_url = _school_url()
        print("Der Browser öffnet die IServ-Anmeldung. Das Passwort bleibt dort.")
        cookies = capture_session(base_url, PROFILE_DIRECTORY)
        credentials = Credentials(base_url=base_url, username="", password="", totp_secret=None)
        client = IServClient(credentials)
        try:
            client.install_session(cookies)
            name = client.display_name()
        finally:
            client.close()
    except (ConfigError, BrowserLoginError, LoginError) as error:
        print(error, file=sys.stderr)
        return 1

    if name:
        credentials = Credentials(base_url=base_url, username=name, password="", totp_secret=None)
    save_credentials(credentials)
    who = name or base_url
    print(f"Angemeldet als {who}.")
    print(f"Sitzung gespeichert: {session_path()}")
    return 0


def _school_url() -> str:
    existing = _existing_url()
    if sys.stdin.isatty():
        raw_url = _ask("IServ-Adresse", existing)
    else:
        raw_url = existing
    if not raw_url:
        raise ConfigError(f"In {config_path()} fehlt die IServ-Adresse.")
    if not raw_url.startswith("http://") and not raw_url.startswith("https://"):
        raw_url = f"https://{raw_url}"
    url = normalize_base_url(raw_url)
    if urlparse(url).hostname is None:
        raise ConfigError("Die IServ-Adresse hat keinen Host.")
    return url


def _ask(label: str, default: str) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def _existing_url() -> str:
    path = config_path()
    if not path.is_file():
        return ""
    try:
        credentials = load_credentials()
    except ConfigError:
        return ""
    return credentials.base_url
