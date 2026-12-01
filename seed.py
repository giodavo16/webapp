"""
Popolamento database demo.

Sicurezza:
- Non cancella mai dati.
- Funziona soltanto su database vuoto.
- Richiede SEED_DEMO=1.
- Non può essere eseguito in produzione.
"""

import os
import secrets

import DB_tool
import sicurezza


# CORRETTO: il ruolo "base" è stato allineato a "utente" come previsto da DB_tool e sviluppo_web
UTENTI = [
    ("Elena Ruggeri", "gestore@auroratecnologie.it", "Gestore!2026", "gestore"),
    ("Mario Rossi", "mario.rossi@example.it", "Base!2026", "utente"),
    ("Giulia Pavesi", "giulia.pavesi@example.it", "Base!2026", "utente"),
]

CATEGORIE = [
    ("Informatica", "Postazioni, monitor e componenti"),
    ("Accessori", "Periferiche e complementi"),
    ("Audio", "Cuffie e diffusori"),
    ("Rete", "Switch, firewall e cablaggio"),
]

TAG = [
    "aziendale", "economico", "premium",
    "portatile", "silenzioso", "ufficio"
]

PRODOTTI = [
    ("Laptop", 'Notebook 14" aziendale, 16 GB RAM', 899.99,
     "Informatica", ["aziendale", "premium"]),
    ("Mouse wireless", "Ricevitore USB, silenzioso", 24.99,
     "Accessori", ["economico", "silenzioso"]),
    ("Tastiera meccanica", "Switch lineari, layout IT", 79.90,
     "Accessori", ["ufficio"]),
    ("Monitor 27 pollici", "IPS QHD, hub USB-C", 249.99,
     "Informatica", ["ufficio", "premium"]),
    ("Cuffie Bluetooth", "Cancellazione attiva del rumore", 59.90,
     "Audio", ["portatile"]),
    ("Webcam HD", "1080p con microfono", 39.99,
     "Accessori", ["ufficio"]),
    ("Speaker Bluetooth", "10 W, autonomia 12 h", 45.00,
     "Audio", ["portatile", "economico"]),
    ("Switch 24 porte", "Managed, VLAN e PoE", 189.00,
     "Rete", ["aziendale"]),
]

TABELLE = (
    "audit_log",
    "voti",
    "prodotto_tag",
    "compilazioni",
    "prodotti",
    "categorie",
    "tag",
    "profili",
    "immagini",
    "utenti",
)


def verifica_configurazione():
    """Impedisce avvii accidentali del popolamento."""
    ambiente = os.getenv("APP_ENV", "development").lower()

    if ambiente == "production":
        raise SystemExit(
            "ERRORE: il seed non può essere eseguito in produzione."
        )

    if os.getenv("SEED_DEMO") != "1":
        raise SystemExit(
            "Seed disabilitato. Per abilitarlo imposta SEED_DEMO=1."
        )

    if os.getenv("SEED_CONFIRM") != "CONFERMO_DATABASE_VUOTO":
        raise SystemExit(
            "Conferma mancante. Imposta "
            "SEED_CONFIRM=CONFERMO_DATABASE_VUOTO."
        )


def verifica_database_vuoto():
    """Interrompe l'operazione se trova anche un solo record."""
    with DB_tool.connetti() as conn:
        if conn is None:
            raise SystemExit("Connessione al database non riuscita.")

        with conn.cursor() as cursore:
            for tabella in TABELLE:
                cursore.execute(f"SELECT COUNT(*) FROM `{tabella}`")
                risultato = cursore.fetchone()
                
                # Gestione flessibile sia per cursori normali che dizionario
                if isinstance(risultato, dict):
                    numero = list(risultato.values())[0]
                elif isinstance(risultato, tuple):
                    numero = risultato[0]
                else:
                    numero = risultato

                if numero > 0:
                    raise SystemExit(
                        f"Seed annullato: la tabella '{tabella}' "
                        f"contiene già {numero} record."
                    )


def inserisci_categorie():
    with DB_tool.connetti() as conn:
        try:
            with conn.cursor() as cursore:
                for nome, descrizione in CATEGORIE:
                    cursore.execute(
                        """
                        INSERT INTO categorie (nome, descrizione)
                        VALUES (%s, %s)
                        """,
                        (nome, descrizione),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    return {
        categoria["nome"]: categoria["id"]
        for categoria in DB_tool.elenco_categorie()
    }


def inserisci_tag():
    with DB_tool.connetti() as conn:
        try:
            with conn.cursor() as cursore:
                for nome in TAG:
                    cursore.execute(
                        "INSERT INTO tag (nome) VALUES (%s)",
                        (nome,),
                    )
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def main():
    verifica_configurazione()
    verifica_database_vuoto()

    print("Database vuoto verificato. Avvio popolamento demo...")

    utenti_ids = {}

    for nome, email, password, ruolo in UTENTI:
        utente_id = DB_tool.crea_utente(
            nome,
            email,
            sicurezza.genera_hash(password),
            sicurezza.sha256(secrets.token_urlsafe(32)),
        )

        with DB_tool.connetti() as conn:
            try:
                with conn.cursor() as cursore:
                    cursore.execute(
                        """
                        UPDATE utenti
                        SET is_verified = 1, ruolo = %s
                        WHERE id = %s
                        """,
                        (ruolo, utente_id),
                    )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

        utenti_ids[email] = utente_id

    mappa_categorie = inserisci_categorie()
    inserisci_tag()

    prodotti_ids = []

    for nome, descrizione, prezzo, categoria, tag in PRODOTTI:
        prodotto_id = DB_tool.crea_prodotto(
            nome,
            descrizione,
            prezzo,
            mappa_categorie[categoria],
            None,
            1,
        )

        DB_tool.salva_tag_prodotto(prodotto_id, tag)
        prodotti_ids.append(prodotto_id)

    DB_tool.salva_voto(
        utenti_ids["mario.rossi@example.it"],
        prodotti_ids[0],
        4,
        "Buona dotazione, un po' caro.",
    )

    DB_tool.salva_voto(
        utenti_ids["giulia.pavesi@example.it"],
        prodotti_ids[1],
        5,
        "Silenzioso davvero.",
    )

    DB_tool.log(
        utenti_ids["gestore@auroratecnologie.it"],
        "seed",
        "sistema",
        None,
        "Popolamento demo completato",
    )

    print("Popolamento demo completato.")
    print(f"Utenti: {len(UTENTI)}")
    print(f"Categorie: {len(CATEGORIE)}")
    print(f"Prodotti: {len(PRODOTTI)}")
    print(f"Tag: {len(TAG)}")
    print()
    print("Account demo:")
    print("Gestore: gestore@auroratecnologie.it / Gestore!2026")
    print("Utente: mario.rossi@example.it / Base!2026")


if __name__ == "__main__":
    main()