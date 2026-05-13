"""Load SMTP_* from backend/.env (direct file parse fallback if os.environ is empty)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = _BACKEND_DIR / ".env"


def load_backend_dotenv() -> None:
    if _ENV_FILE.is_file():
        load_dotenv(_ENV_FILE, override=True)


def _parse_dotenv_file() -> dict[str, str]:
    if not _ENV_FILE.is_file():
        return {}
    out: dict[str, str] = {}
    text = _ENV_FILE.read_text(encoding="utf-8-sig", errors="replace")
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, _, v = line.partition("=")
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key:
            out[key] = val
    return out


def _get(key: str, file_vals: dict[str, str], default: str = "") -> str:
    env_v = os.getenv(key)
    if env_v is not None and str(env_v).strip() != "":
        return str(env_v).strip()
    return (file_vals.get(key) or default).strip()


def _normalize_smtp_password(raw: str) -> str:
    """Gmail app passwords are 16 chars; users often paste 'aaaa bbbb cccc dddd' — strip all spaces."""
    return "".join(raw.split())


def smtp_config() -> dict[str, str | int | bool]:
    load_backend_dotenv()
    f = _parse_dotenv_file()
    host = _get("SMTP_HOST", f)
    port_s = _get("SMTP_PORT", f, "587")
    try:
        port = int(port_s)
    except ValueError:
        port = 587

    user = _get("SMTP_USER", f)
    password = _normalize_smtp_password(_get("SMTP_PASSWORD", f))
    from_addr = _get("SMTP_FROM", f) or user

    tls_s = _get("SMTP_USE_TLS", f, "true").lower()
    ssl_s = _get("SMTP_USE_SSL", f, "false").lower()
    use_tls = tls_s in ("1", "true", "yes")
    use_ssl = ssl_s in ("1", "true", "yes")

    # Port implies transport: 465 = implicit SSL; 587 = STARTTLS. Fixes common .env mistakes.
    if port == 465:
        use_ssl, use_tls = True, False
    elif port == 587:
        use_ssl, use_tls = False, True

    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "from_addr": from_addr,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "env_file": str(_ENV_FILE),
        "env_file_exists": _ENV_FILE.is_file(),
    }
