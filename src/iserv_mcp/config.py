"""Load the local IServ login. The password never lives in the repository."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

CONFIG_DIRECTORY = Path.home() / ".config" / "iserv-mcp"
DEFAULT_CONFIG_PATH = CONFIG_DIRECTORY / "credentials.json"
DEFAULT_SESSION_PATH = CONFIG_DIRECTORY / "session.json"
DEFAULT_TOKEN_PATH = CONFIG_DIRECTORY / "token.json"

PRIVATE_FILE_MODE = 0o600
ACCESS_ENV = "ISERV_ACCESS"
ACCESS_READ = "read"
ACCESS_READ_WRITE = "readwrite"

_ACCESS_ALIASES = {
    "read": ACCESS_READ,
    "readonly": ACCESS_READ,
    "lesen": ACCESS_READ,
    "readwrite": ACCESS_READ_WRITE,
    "read-write": ACCESS_READ_WRITE,
    "read_write": ACCESS_READ_WRITE,
    "write": ACCESS_READ_WRITE,
    "lesen-schreiben": ACCESS_READ_WRITE,
    "lesenundschreiben": ACCESS_READ_WRITE,
}


class ConfigError(Exception):
    """The credentials file is missing or not usable."""


@dataclass(frozen=True)
class Credentials:
    base_url: str
    username: str
    password: str
    totp_secret: str | None


def load_access_mode() -> str:
    """Read the MCP setting that chooses read-only or read-and-write."""
    raw = os.environ.get(ACCESS_ENV, ACCESS_READ).strip().lower().replace(" ", "")
    mode = _ACCESS_ALIASES.get(raw)
    if mode is None:
        raise ConfigError(
            f"{ACCESS_ENV} muss {ACCESS_READ} oder {ACCESS_READ_WRITE} sein."
        )
    return mode


def config_path() -> Path:
    override = os.environ.get("ISERV_CONFIG", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_CONFIG_PATH


def session_path() -> Path:
    override = os.environ.get("ISERV_SESSION", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_SESSION_PATH


def token_path() -> Path:
    override = os.environ.get("ISERV_TOKEN", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_TOKEN_PATH


def normalize_base_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ConfigError("Die IServ-Adresse muss mit https:// beginnen.")
    if parsed.username or parsed.password:
        raise ConfigError("Zugangsdaten gehören nicht in die IServ-Adresse.")
    port = f":{parsed.port}" if parsed.port else ""
    return f"https://{parsed.hostname}{port}"


def load_credentials() -> Credentials:
    path = config_path()
    if not path.is_file():
        raise ConfigError(
            f"Zugangsdaten fehlen in {path}. "
            "Lege die IServ-Adresse unter url dort ab."
        )

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ConfigError(f"Zugangsdaten in {path} sind kein gültiges JSON.") from error

    if not isinstance(payload, dict):
        raise ConfigError(f"Zugangsdaten in {path} müssen ein JSON-Objekt sein.")

    username = str(payload.get("username") or "").strip()
    totp_secret = str(payload.get("totp_secret") or "").strip() or None

    return Credentials(
        base_url=normalize_base_url(str(payload.get("url") or "")),
        username=username,
        password="",
        totp_secret=totp_secret.replace(" ", "") if totp_secret else None,
    )


def save_credentials(credentials: Credentials) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "url": credentials.base_url,
        "username": credentials.username,
    }
    _write_private_json(path, payload)
    return path


def save_access_token(payload: dict[str, object]) -> Path:
    path = token_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_private_json(path, payload)
    return path


def load_access_token() -> str | None:
    path = token_path()
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    expires_at = str(payload.get("expires_at") or "")
    if expires_at:
        try:
            expiry = datetime.fromisoformat(expires_at)
        except ValueError:
            return None
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            return None
    token = str(payload.get("access_token") or "")
    return token or None


def _write_private_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    path.chmod(PRIVATE_FILE_MODE)
