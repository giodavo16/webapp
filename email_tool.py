import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

MITTENTE = os.getenv("MAIL_SENDER", "noreply@localhost")




def _invia(destinatario: str, oggetto: str, testo: str, html: str = "") -> bool:
    message = MIMEMultipart("alternative")
    message["From"] = MITTENTE
    message["To"] = destinatario
    message["Subject"] = oggetto
    message.attach(MIMEText(testo, "plain"))

    if html:
        message.attach(MIMEText(html, "html"))

    server_host = os.getenv("MAIL_SERVER")
    if not server_host:
        logger.error("MAIL_SERVER non configurato")
        return False

    porta = int(os.getenv("MAIL_PORT", "587"))
    usa_ssl = os.getenv("MAIL_USE_SSL", "0") == "1"
    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_PASSWORD")

    try:
        logger.info("Connessione SMTP a %s:%s", server_host, porta)

        if usa_ssl:
            server = smtplib.SMTP_SSL(server_host, porta, timeout=20)
        else:
            server = smtplib.SMTP(server_host, porta, timeout=20)

        with server:
            server.set_debuglevel(0)

            logger.info("Connessione SMTP stabilita")

            if not usa_ssl:
                server.ehlo()
                server.starttls()
                server.ehlo()
                logger.info("Connessione TLS attivata")

            if username:
                logger.info("Tentativo autenticazione SMTP")
                server.login(username, password or "")
                logger.info("Autenticazione SMTP riuscita")

            server.send_message(message)
            logger.info("Email inviata a %s", destinatario)

        return True

    except Exception:
        logger.exception("Invio email fallito verso %s", destinatario)
        return False


def _modello(titolo: str, paragrafo: str, url: str, etichetta: str, nota: str) -> tuple[str, str]:
    testo = f"Ciao!\n\n{paragrafo}\n\n{url}\n\n{nota}\n"
    html = (
        f'<div style="font-family:Segoe UI,Arial,sans-serif;line-height:1.6">'
        f'<h2 style="color:#4f5fc7">{titolo}</h2><p>{paragrafo}</p>'
        f'<p><a href="{url}" style="display:inline-block;padding:11px 20px;'
        f'background:#4f5fc7;color:#fff;border-radius:8px;text-decoration:none">{etichetta}</a></p>'
        f'<p style="font-size:13px;color:#6b7280">{nota}</p>'
        f'<p style="font-size:12px;color:#9ca3af;word-break:break-all">{url}</p></div>'
    )
    return testo, html


def send_verification_email(email: str, verification_url: str) -> bool:
    testo, html = _modello(
        "Conferma il tuo account",
        "Grazie per esserti registrato. Per attivare l'account usa il pulsante qui sotto.",
        verification_url, "Attiva l'account",
        "Il link scade dopo 24 ore. Se non hai richiesto la registrazione, ignora questa email.",
    )
    return _invia(email, "Conferma il tuo account", testo, html)


def send_reset_email(email: str, reset_url: str) -> bool:
    testo, html = _modello(
        "Reimposta la password",
        "Hai richiesto il cambio password. Il link è valido per un'ora e può essere usato una sola volta.",
        reset_url, "Scegli una nuova password",
        "Se non hai richiesto il cambio, la tua password resta invariata.",
    )
    return _invia(email, "Reimposta la tua password", testo, html)