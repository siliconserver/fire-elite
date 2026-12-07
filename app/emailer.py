"""E-Mail-Versand über SMTP.

Die Zugangsdaten stellt der Elite-Admin seit 1.21 unter /admin ein (Issue #43,
globale Settings-Zeile ohne Mandant). Solange dort kein Server eingetragen
ist, gelten weiter die Umgebungsvariablen SMTP_* aus der .env.
"""
import logging
import os
import smtplib
import ssl
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid, parseaddr

logger = logging.getLogger("emailer")

# Verschlüsselung: starttls (meist Port 587), ssl (Port 465), none (nur intern)
TLS_MODES = {"starttls": "STARTTLS (Port 587)", "ssl": "SSL/TLS (Port 465)", "none": "keine"}


def _env_config():
    tls = os.environ.get("SMTP_USE_TLS", "true").lower() == "true"
    return {
        "host": os.environ.get("SMTP_HOST"),
        "port": int(os.environ.get("SMTP_PORT") or "587"),
        "user": os.environ.get("SMTP_USER"),
        "password": os.environ.get("SMTP_PASSWORD"),
        "from_addr": os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or "fire-elite@example.com",
        "from_name": os.environ.get("SMTP_FROM_NAME") or "",
        "tls": "starttls" if tls else "none",
        "source": "env",
    }


def _db_settings():
    """Globale Settings-Zeile (ohne Mandant) oder None."""
    import models
    import tenancy

    db = tenancy.tenant_session(None)
    try:
        return db.query(models.Settings).filter(models.Settings.tenant_id.is_(None)).first()
    except Exception:
        logger.exception("SMTP-Einstellungen nicht lesbar")
        return None
    finally:
        db.close()


def get_config():
    s = _db_settings()
    if s is not None and s.smtp_host:
        return {
            "host": s.smtp_host,
            "port": s.smtp_port or (465 if s.smtp_tls == "ssl" else 587),
            "user": s.smtp_user,
            "password": s.smtp_password,
            "from_addr": s.smtp_from or s.smtp_user or "fire-elite@example.com",
            "from_name": s.smtp_from_name or "",
            "tls": s.smtp_tls or "starttls",
            "source": "admin",
        }
    return _env_config()


def sender(cfg) -> tuple:
    """(Adresse, From-Header) aus der Konfiguration.

    Der Absendername kommt aus dem eigenen Feld (SMTP_FROM_NAME bzw. „Absendername“
    beim Elite-Admin). Steht der Absender schon als „Name <adresse>“ da, gilt der
    Name daraus, solange das eigene Feld leer ist. Umlaute im Namen werden nach
    RFC 2047 kodiert; die reine Adresse geht als Envelope-Absender an den Server."""
    parsed_name, addr = parseaddr(cfg.get("from_addr") or "")
    addr = addr or "fire-elite@example.com"
    name = (cfg.get("from_name") or "").strip() or parsed_name.strip()
    return addr, formataddr((name, addr), charset="utf-8") if name else addr


def is_configured() -> bool:
    return bool(get_config()["host"])


def send_mail(to: str, subject: str, body: str, bcc: str = None, attachments=None,
              raise_errors: bool = False) -> bool:
    """Schickt eine Text-Mail. attachments: Liste von (Dateiname, Bytes, MIME-Typ).
    Gibt True bei Erfolg zurück; Fehler werden geloggt oder mit raise_errors
    weitergereicht (Testversand im Admin-Bereich, E-Mail-Kanal)."""
    cfg = get_config()

    if not cfg["host"] or not to:
        print(f"[MAIL SKIPPED - kein SMTP oder keine Empfängeradresse] to={to!r} subject={subject!r}")
        if raise_errors:
            raise RuntimeError("kein SMTP-Server eingerichtet" if not cfg["host"] else "keine Empfängeradresse")
        return False

    from_addr, from_header = sender(cfg)
    msg = MIMEMultipart()
    msg["From"] = from_header
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=(from_addr.split("@")[-1] or "fire-elite"))
    msg.attach(MIMEText(body, "plain", "utf-8"))
    for filename, data, mime in attachments or []:
        maintype, _, subtype = (mime or "application/octet-stream").partition("/")
        part = MIMEApplication(data, _subtype=subtype or "octet-stream")
        part.add_header("Content-Disposition", "attachment", filename=filename)
        msg.attach(part)

    recipients = [to] + ([bcc] if bcc else [])
    try:
        if cfg["tls"] == "ssl":
            server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=20, context=ssl.create_default_context())
        else:
            server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=20)
        with server:
            if cfg["tls"] == "starttls":
                server.starttls(context=ssl.create_default_context())
            if cfg["user"] and cfg["password"]:
                server.login(cfg["user"], cfg["password"])
            server.sendmail(from_addr, recipients, msg.as_string())
        print(f"[MAIL GESENDET] to={to} bcc={bcc!r} subject={subject!r}")
        return True
    except Exception as exc:
        print(f"[MAIL FEHLER] to={to} subject={subject!r}: {exc}")
        if raise_errors:
            raise
        return False
