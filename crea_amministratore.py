
"""
Creazione del primo amministratore di Aurora Tecnologie.

Sicurezza:
- Non crea utenti demo.
- Non crea prodotti, categorie o tag.
- Non cancella dati.
- Funziona soltanto se non esistono ancora utenti.
- Richiede un'autorizzazione esplicita.
- Le credenziali provengono dalle variabili d'ambiente.
"""

import os

from dotenv import load_dotenv

import DB_tool
import sicurezza


load_dotenv()


def main():

    if os.getenv("BOOTSTRAP_ADMIN") != "1":
        raise SystemExit(
            "Creazione amministratore disabilitata."
        )

    if os.getenv("BOOTSTRAP_CONFIRM") != "CREA_PRIMO_AMMINISTRATORE":
        raise SystemExit(
            "Conferma mancante."
        )

    nome = os.getenv("ADMIN_NAME")
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")

    if not nome or not email or not password:
        raise SystemExit(
            "Configurare ADMIN_NAME, ADMIN_EMAIL e ADMIN_PASSWORD."
        )

    nome = nome.strip()
    email = email.strip().lower()

    if len(nome) < 3 or len(nome) > 120:
        raise SystemExit("Nome amministratore non valido.")

    if len(password) < 14:
        raise SystemExit(
            "La password deve contenere almeno 14 caratteri."
        )

    # Impedisce la creazione di un secondo proprietario.
    if DB_tool.conta_utenti() != 0:
        raise SystemExit(
            "Creazione annullata: esistono già utenti nel database."
        )

    utente_id = DB_tool.crea_utente(
        nome,
        email,
        sicurezza.genera_hash(password),
        None,
        ruolo="gestore",
        verificato=True
    )

    print("Amministratore creato correttamente.")
    print(f"ID account: {utente_id}")
    print(f"Email: {email}")
    print("Password: non visualizzata.")

    print()
    print("Non eseguire nuovamente questo script.")


if __name__ == "__main__":
    main()
