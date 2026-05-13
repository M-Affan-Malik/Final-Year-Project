"""Send interview invite links via SMTP (requires SMTP_* in backend/.env)."""
from __future__ import annotations

import logging
import socket
import smtplib
import time
from email.message import EmailMessage

from .env_smtp import smtp_config

logger = logging.getLogger(__name__)


def _resolve_smtp_targets(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    targets: list[str] = []
    for _, _, _, _, sockaddr in infos:
        ip = sockaddr[0]
        if ip not in targets:
            targets.append(ip)
    return targets


def _open_smtp_connection(host: str, port: int, use_ssl: bool, timeout: int = 45) -> smtplib.SMTP:
    targets = _resolve_smtp_targets(host, port)
    last_error: Exception | None = None

    for target in targets:
        try:
            if use_ssl:
                server = smtplib.SMTP_SSL(target, port, timeout=timeout)
            else:
                server = smtplib.SMTP(timeout=timeout)
                server.connect(target, port)
            return server
        except Exception as exc:
            last_error = exc

    if last_error is not None:
        raise last_error
    raise OSError(f"Unable to connect to SMTP host {host}:{port}")


def send_interview_invite_email(
    *,
    to_email: str,
    candidate_name: str,
    invite_url: str,
    job_title: str | None = None,
) -> tuple[bool, str]:
    cfg = smtp_config()
    host = str(cfg.get("host") or "").strip()
    if not host:
        return (
            False,
            "SMTP not configured - set SMTP_HOST, SMTP_USER, SMTP_PASSWORD in backend/.env",
        )

    port = int(cfg["port"])
    user = str(cfg.get("user") or "").strip()
    password = str(cfg.get("password") or "")
    from_addr = str(cfg.get("from_addr") or "").strip()
    use_tls = bool(cfg.get("use_tls"))
    use_ssl = bool(cfg.get("use_ssl"))

    if not from_addr:
        return False, "Set SMTP_FROM or SMTP_USER in backend/.env"

    if user and not password:
        return (
            False,
            "SMTP_USER is set but SMTP_PASSWORD is empty - add your Gmail app password to backend/.env",
        )

    subject = f"Interview invitation{f' - {job_title}' if job_title else ''}"
    body = f"""Hello {candidate_name},

You have been invited to complete an AI-powered video interview.

Open this link to start:
{invite_url}

Please complete your interview before the link expires.

If you did not apply for this role, you can ignore this message.

Best regards,
Recruiting Team
"""

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_addr
    msg["To"] = to_email
    msg.set_content(body)

    attempts = 2
    for attempt in range(1, attempts + 1):
        server: smtplib.SMTP | None = None
        try:
            server = _open_smtp_connection(host, port, use_ssl, timeout=45)
            server.ehlo()
            if use_tls:
                server.starttls()
                server.ehlo()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
            logger.info("Invite email sent to %s", to_email)
            return True, ""
        except socket.gaierror as e:
            logger.warning(
                "SMTP DNS lookup failed for %s:%s on attempt %s/%s: %s",
                host,
                port,
                attempt,
                attempts,
                e,
            )
            if attempt < attempts:
                time.sleep(1)
                continue
            return (
                False,
                f"Could not resolve SMTP host '{host}'. Check internet/DNS/VPN, then restart the backend and try again.",
            )
        except OSError as e:
            logger.warning(
                "SMTP connection failed for %s via %s:%s on attempt %s/%s: %s",
                to_email,
                host,
                port,
                attempt,
                attempts,
                e,
            )
            if attempt < attempts:
                time.sleep(1)
                continue
            return False, f"SMTP connection failed: {e}"
        except Exception as e:
            logger.warning("Invite email failed for %s on attempt %s/%s: %s", to_email, attempt, attempts, e)
            return False, str(e)
        finally:
            if server is not None:
                try:
                    server.quit()
                except Exception:
                    pass
