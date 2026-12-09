
import logging
import os
import smtplib
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

# Carica esplicitamente il .env della webapp
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

logger = logging.getLogger(__name__)


def _invia(destinatario: str, oggetto: str, testo: str, html: str = "") -> bool:
    # Legge la configurazione al momento dell'invio
    server_host = os.getenv("MAIL_SERVER")
    porta = int(os.getenv("MAIL_PORT", "587"))
    usa_ssl = os.getenv("MAIL_USE_SSL", "0") == "1"
    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_PASSWORD")
    mittente = os.getenv("MAIL_SENDER", username or "noreply@localhost")

    if not server_host:
        logger.error("MAIL_SERVER non configurato")
        return False

    if not username or not password:
        logger.error("Credenziali SMTP mancanti")
        return False

    message = MIMEMultipart("alternative")
    message["From"] = mittente
    message["To"] = destinatario
    message["Subject"] = oggetto

    message.attach(MIMEText(testo, "plain"))

    if html:
        message.attach(MIMEText(html, "html"))

    server = None

    try:
        logger.info("Connessione SMTP a %s:%s", server_host, porta)

        if usa_ssl:
            server = smtplib.SMTP_SSL(
                server_host, porta, timeout=20
            )
        else:
            server = smtplib.SMTP(
                server_host, porta, timeout=20
            )

        with server:
            server.ehlo()

            if not usa_ssl:
                server.starttls()
                server.ehlo()

            logger.info("Connessione SMTP stabilita")
            server.login(username, password)
            logger.info("Autenticazione SMTP riuscita")

            server.send_message(message)

            logger.info("Email inviata a %s", destinatario)

        return True

    except Exception:
        logger.exception("Invio email fallito verso %s", destinatario)
        return False


def _modello(titolo, paragrafo, url, etichetta, nota):
    testo = f"Ciao!\n\n{paragrafo}\n\n{url}\n\n{nota}\n"

    html = (
        '<div style="font-family:Segoe UI,Arial,sans-serif;line-height:1.6">'
        f'<h2 style="color:#4f5fc7">{titolo}</h2>'
        f'<p>{paragrafo}</p>'
        f'<p><a href="{url}" style="display:inline-block;padding:11px 20px;'
        f'background:#4f5fc7;color:#fff;border-radius:8px;'
        f'text-decoration:none">{etichetta}</a></p>'
        f'<p style="font-size:13px;color:#6b7280">{nota}</p>'
        f'<p style="font-size:12px;color:#9ca3af;word-break:break-all">{url}</p>'
        '</div>'
    )

    return testo, html


def send_verification_email(email, verification_url):
    testo, html = _modello(
        "Conferma il tuo account",
        "Grazie per esserti registrato. Per attivare l'account usa il pulsante qui sotto.",
        verification_url,
        "Attiva l'account",
        "Il link scade dopo 24 ore. Se non hai richiesto la registrazione, ignora questa email.",
    )

    return _invia(email, "Conferma il tuo account", testo, html)


def send_reset_email(email, reset_url):
    testo, html = _modello(
        "Reimposta la password",
        "Hai richiesto il cambio password. Il link è valido per un'ora e può essere usato una sola volta.",
        reset_url,
        "Scegli una nuova password",
        "Se non hai richiesto il cambio, la tua password resta invariata.",
    )

    return _invia(email, "Reimposta la tua password", testo, html)
