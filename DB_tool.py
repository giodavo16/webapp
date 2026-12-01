import os
import logging
from contextlib import contextmanager
from typing import Any, Callable, Dict, List, Optional, Union

import mysql.connector
from mysql.connector import Error, pooling
from dotenv import load_dotenv

load_dotenv(override=True)

logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURAZIONE POOL DI CONNESSIONI
# ============================================================

_db_pool: Optional[pooling.MySQLConnectionPool] = None

def _inizializza_pool() -> pooling.MySQLConnectionPool:
    global _db_pool
    if _db_pool is None:
        _db_pool = pooling.MySQLConnectionPool(
            pool_name="web_app_pool",
            pool_size=5,
            pool_reset_session=True,
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            charset="utf8mb4",
            collation="utf8mb4_unicode_ci",
            connection_timeout=10,
        )
    return _db_pool


@contextmanager
def connetti():
    pool = _inizializza_pool()
    conn = None
    try:
        conn = pool.get_connection()
        yield conn
    except Exception:
        if conn and conn.is_connected():
            conn.rollback()
        raise
    finally:
        if conn and conn.is_connected():
            conn.close()


# ============================================================
# HELPER PER QUERY E TRANSAZIONI
# ============================================================

def _query(sql: str, parametri: tuple = (), tipo: str = "tutti") -> Any:
    try:
        with connetti() as conn:
            with conn.cursor(dictionary=True) as cursore:
                cursore.execute(sql, parametri)

                if tipo == "tutti":
                    return cursore.fetchall()
                if tipo == "uno":
                    return cursore.fetchone()
                
                raise ValueError(f"Tipo query di lettura non valido: {tipo}")
    except Error:
        logger.exception("Errore durante la lettura MySQL")
        raise


def _scrivi(sql: str, parametri: tuple = (), tipo: str = "conta") -> Any:
    try:
        with connetti() as conn:
            with conn.cursor(dictionary=True) as cursore:
                cursore.execute(sql, parametri)
                
                if tipo == "id":
                    risultato = cursore.lastrowid
                    conn.commit()
                    return risultato

                if tipo == "conta":
                    risultato = cursore.rowcount
                    conn.commit()
                    return risultato

                raise ValueError(f"Tipo query di scrittura non valido: {tipo}")
    except Error:
        logger.exception("Errore durante la scrittura MySQL")
        raise


def _transazione(callback: Callable[[Any], Any]) -> Any:
    with connetti() as conn:
        with conn.cursor(dictionary=True) as cursore:
            try:
                risultato = callback(cursore)
                conn.commit()
                return risultato
            except Exception:
                conn.rollback()
                logger.exception("Errore durante la transazione, eseguito rollback")
                raise


# ============================================================
# UTENTI
# ============================================================

def utente_per_email(email: str) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT id, nome, email, password_hash, ruolo,
                  is_verified, bloccato_fino, stato
           FROM utenti WHERE email = %s""",
        (email,), "uno"
    )


def utente_per_id(utente_id: int) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT u.id, u.nome, u.email, u.ruolo,
                  u.is_verified, u.creato_il, u.stato,
                  p.telefono, p.citta, p.bio, p.avatar_id
           FROM utenti u
           LEFT JOIN profili p ON p.utente_id = u.id
           WHERE u.id = %s""",
        (utente_id,), "uno"
    )


def crea_utente(nome: str, email: str, password_hash: str, token_verifica: str) -> int:
    return _scrivi(
        """INSERT INTO utenti
           (nome, email, password_hash, token_verifica)
           VALUES (%s, %s, %s, %s)""",
        (nome, email, password_hash, token_verifica), "id"
    )


def verifica_utente(token_hash: str) -> bool:
    righe = _scrivi(
        """UPDATE utenti
           SET is_verified = 1, token_verifica = NULL
           WHERE token_verifica = %s AND is_verified = 0""",
        (token_hash,), "conta"
    )
    return righe > 0


def registra_accesso(utente_id: int, fallito: bool = False) -> int:
    if fallito:
        return _scrivi(
            """UPDATE utenti
               SET tentativi_falliti = tentativi_falliti + 1,
                   bloccato_fino = CASE
                       WHEN tentativi_falliti + 1 >= 5
                       THEN NOW() + INTERVAL 10 MINUTE
                       ELSE bloccato_fino
                   END
               WHERE id = %s""",
            (utente_id,), "conta"
        )

    return _scrivi(
        """UPDATE utenti
           SET tentativi_falliti = 0,
               bloccato_fino = NULL,
               ultimo_accesso = NOW()
           WHERE id = %s""",
        (utente_id,), "conta"
    )


def elenco_utenti() -> List[Dict[str, Any]]:
    return _query(
        """SELECT u.id, u.nome, u.email, u.ruolo,
                  u.is_verified, u.creato_il, u.stato,
                  COUNT(v.id) AS voti
           FROM utenti u
           LEFT JOIN voti v ON v.utente_id = u.id
           GROUP BY u.id
           ORDER BY u.ruolo, u.nome"""
    )


def cambia_ruolo(utente_id: int, ruolo: str) -> int:
    if ruolo not in ("gestore", "utente"):
        raise ValueError("Ruolo non valido")

    return _scrivi(
        "UPDATE utenti SET ruolo = %s WHERE id = %s",
        (ruolo, utente_id), "conta"
    )


def elimina_utente(utente_id: int) -> int:
    def operazione(cur):
        cur.execute(
            "SELECT ruolo FROM utenti WHERE id = %s FOR UPDATE",
            (utente_id,)
        )
        utente = cur.fetchone()

        if not utente:
            return 0

        if utente["ruolo"] == "gestore":
            cur.execute(
                "SELECT COUNT(*) AS totale FROM utenti "
                "WHERE ruolo = 'gestore'"
            )
            if cur.fetchone()["totale"] <= 1:
                raise ValueError("Non puoi eliminare l'ultimo gestore")

        cur.execute("DELETE FROM utenti WHERE id = %s", (utente_id,))
        return cur.rowcount

    return _transazione(operazione)


def conta_gestori() -> int:
    riga = _query(
        "SELECT COUNT(*) AS n FROM utenti WHERE ruolo = 'gestore'",
        (), "uno"
    )
    return riga["n"] if riga else 0


# ============================================================
# SESSIONI
# ============================================================

def crea_sessione(token_hash: str, utente_id: int, nome: str, ruolo: str, csrf: str, durata: int) -> int:
    def operazione(cur):
        cur.execute("DELETE FROM sessioni WHERE scadenza < NOW()")
        cur.execute(
            """INSERT INTO sessioni
               (token_hash, utente_id, nome, ruolo, csrf, scadenza)
               VALUES (%s, %s, %s, %s, %s,
                       NOW() + INTERVAL %s SECOND)""",
            (token_hash, utente_id, nome, ruolo, csrf, durata)
        )
        return cur.lastrowid

    return _transazione(operazione)


def leggi_sessione(token_hash: str) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT utente_id, nome, ruolo, csrf
           FROM sessioni
           WHERE token_hash = %s AND scadenza > NOW()""",
        (token_hash,), "uno"
    )


def rinnova_sessione(token_hash: str, durata: int) -> int:
    return _scrivi(
        """UPDATE sessioni
           SET scadenza = NOW() + INTERVAL %s SECOND
           WHERE token_hash = %s AND scadenza > NOW()""",
        (durata, token_hash), "conta"
    )


def elimina_sessione(token_hash: str) -> int:
    return _scrivi(
        "DELETE FROM sessioni WHERE token_hash = %s",
        (token_hash,), "conta"
    )


# ============================================================
# VISITE
# ============================================================

def registra_visita(utente_id: Optional[int], percorso: str, ip: str, user_agent: str) -> int:
    def operazione(cur):
        if utente_id is not None:
            cur.execute(
                """SELECT id FROM visite
                   WHERE utente_id = %s AND percorso = %s
                     AND creato_il > NOW() - INTERVAL 2 MINUTE
                   LIMIT 1""",
                (utente_id, percorso[:120])
            )

            if cur.fetchone():
                return 0

        cur.execute(
            """INSERT INTO visite
               (utente_id, percorso, ip, user_agent)
               VALUES (%s, %s, %s, %s)""",
            (utente_id, percorso[:120], ip[:45], user_agent[:200])
        )
        return cur.rowcount

    return _transazione(operazione)


def ultime_visite(limite: int = 40) -> List[Dict[str, Any]]:
    return _query(
        """SELECT v.creato_il, v.percorso, v.ip,
                  v.user_agent, u.nome, u.ruolo
           FROM visite v
           LEFT JOIN utenti u ON u.id = v.utente_id
           ORDER BY v.id DESC LIMIT %s""",
        (max(1, min(int(limite), 500)),)
    )


def statistiche_visite() -> Dict[str, Any]:
    risultato = _query(
        """SELECT COUNT(*) AS totale,
                  COUNT(DISTINCT utente_id) AS utenti,
                  COUNT(DISTINCT ip) AS indirizzi,
                  SUM(creato_il > NOW() - INTERVAL 1 DAY) AS ultime_24h
           FROM visite""",
        (), "uno"
    )
    return risultato or {
        "totale": 0,
        "utenti": 0,
        "indirizzi": 0,
        "ultime_24h": 0
    }


# ============================================================
# PROFILI
# ============================================================

def salva_profilo(utente_id: int, telefono: str, citta: str, bio: str, avatar_id: Optional[int]) -> int:
    return _scrivi(
        """INSERT INTO profili
           (utente_id, telefono, citta, bio, avatar_id)
           VALUES (%s, %s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE
               telefono = VALUES(telefono),
               citta = VALUES(citta),
               bio = VALUES(bio),
               avatar_id = COALESCE(VALUES(avatar_id), avatar_id)""",
        (utente_id, telefono, citta, bio, avatar_id), "conta"
    )


# ============================================================
# IMMAGINI
# ============================================================

def salva_immagine(nome_file: str, mime: str, dati: bytes, utente_id: int) -> int:
    return _scrivi(
        """INSERT INTO immagini
           (nome_file, mime, dati, caricata_da)
           VALUES (%s, %s, %s, %s)""",
        (nome_file[:160], mime, dati, utente_id), "id"
    )


def immagine_per_id(immagine_id: int) -> Optional[Dict[str, Any]]:
    return _query(
        "SELECT nome_file, mime, dati FROM immagini WHERE id = %s",
        (immagine_id,), "uno"
    )


def elimina_immagine(immagine_id: int) -> int:
    return _scrivi(
        "DELETE FROM immagini WHERE id = %s",
        (immagine_id,), "conta"
    )


# ============================================================
# CATEGORIE E TAG
# ============================================================

def elenco_categorie() -> List[Dict[str, Any]]:
    return _query(
        "SELECT id, nome, descrizione FROM categorie ORDER BY nome"
    )


def elenco_tag() -> List[Dict[str, Any]]:
    return _query("SELECT id, nome FROM tag ORDER BY nome")


def tag_prodotto(prodotto_id: int) -> List[Dict[str, Any]]:
    return _query(
        """SELECT t.id, t.nome
           FROM tag t
           JOIN prodotto_tag pt ON pt.tag_id = t.id
           WHERE pt.prodotto_id = %s
           ORDER BY t.nome""",
        (prodotto_id,)
    )


def salva_tag_prodotto(prodotto_id: int, nomi_tag: List[str]) -> bool:
    def operazione(cur):
        cur.execute(
            "DELETE FROM prodotto_tag WHERE prodotto_id = %s",
            (prodotto_id,)
        )

        for nome in nomi_tag:
            nome = nome.strip().lower()[:40]
            if not nome:
                continue

            cur.execute(
                """INSERT INTO tag (nome)
                   VALUES (%s)
                   ON DUPLICATE KEY UPDATE id = LAST_INSERT_ID(id)""",
                (nome,)
            )

            tag_id = cur.lastrowid

            cur.execute(
                """INSERT IGNORE INTO prodotto_tag
                   (prodotto_id, tag_id)
                   VALUES (%s, %s)""",
                (prodotto_id, tag_id)
            )

        return True

    return _transazione(operazione)


# ============================================================
# PRODOTTI
# ============================================================

_COLONNE_PRODOTTO = """
    p.id,
    p.nome,
    p.descrizione,
    p.prezzo,
    p.immagine_id,
    c.nome AS categoria,
    ROUND(AVG(v.stelle), 1) AS media,
    COUNT(v.id) AS voti
"""


def visualizza_prodotti(ricerca: Optional[str] = None, categoria_id: Optional[int] = None) -> List[Dict[str, Any]]:
    sql = (
        f"SELECT {_COLONNE_PRODOTTO} "
        "FROM prodotti p "
        "JOIN categorie c ON c.id = p.categoria_id "
        "LEFT JOIN voti v ON v.prodotto_id = p.id "
        "WHERE p.stato = 'pubblicato'"
    )

    parametri = []

    if ricerca:
        ricerca = ricerca.strip()[:120]
        if ricerca:
            sql += (
                " AND (p.nome LIKE %s OR "
                "p.descrizione LIKE %s OR c.nome LIKE %s)"
            )
            like = f"%{ricerca}%"
            parametri.extend([like, like, like])

    if categoria_id:
        sql += " AND p.categoria_id = %s"
        parametri.append(categoria_id)

    sql += " GROUP BY p.id ORDER BY p.nome"

    return _query(sql, tuple(parametri))


def prodotto_per_id(prodotto_id: int) -> Optional[Dict[str, Any]]:
    return _query(
        f"""SELECT {_COLONNE_PRODOTTO},
                   u.nome AS autore
            FROM prodotti p
            JOIN categorie c ON c.id = p.categoria_id
            LEFT JOIN voti v ON v.prodotto_id = p.id
            LEFT JOIN utenti u ON u.id = p.creato_da
            WHERE p.id = %s
              AND p.stato = 'pubblicato'
            GROUP BY p.id""",
        (prodotto_id,), "uno"
    )


def crea_prodotto(nome: str, descrizione: str, prezzo: float, categoria_id: int,
                  immagine_id: Optional[int], utente_id: int) -> int:
    return _scrivi(
        """INSERT INTO prodotti
           (nome, descrizione, prezzo, categoria_id,
            immagine_id, creato_da)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (nome, descrizione, prezzo, categoria_id,
         immagine_id, utente_id), "id"
    )


def aggiorna_prodotto(prodotto_id: int, nome: str, descrizione: str,
                      prezzo: float, categoria_id: int, immagine_id: Optional[int]) -> int:
    return _scrivi(
        """UPDATE prodotti
           SET nome = %s,
               descrizione = %s,
               prezzo = %s,
               categoria_id = %s,
               immagine_id = COALESCE(%s, immagine_id)
           WHERE id = %s""",
        (nome, descrizione, prezzo,
         categoria_id, immagine_id, prodotto_id), "conta"
    )


def elimina_prodotto(prodotto_id: int) -> int:
    return _scrivi(
        "DELETE FROM prodotti WHERE id = %s",
        (prodotto_id,), "conta"
    )


# ============================================================
# VOTI E RECENSIONI
# ============================================================

def voti_prodotto(prodotto_id: int) -> List[Dict[str, Any]]:
    return _query(
        """SELECT v.stelle, v.commento,
                  v.creato_il, u.nome
           FROM voti v
           JOIN utenti u ON u.id = v.utente_id
           WHERE v.prodotto_id = %s
           ORDER BY v.creato_il DESC""",
        (prodotto_id,)
    )


def voto_utente(utente_id: int, prodotto_id: int) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT stelle, commento
           FROM voti
           WHERE utente_id = %s AND prodotto_id = %s""",
        (utente_id, prodotto_id), "uno"
    )


def salva_voto(utente_id: int, prodotto_id: int, stelle: int, commento: str) -> int:
    stelle = int(stelle)

    if not 1 <= stelle <= 5:
        raise ValueError("Il voto deve essere compreso tra 1 e 5")

    return _scrivi(
        """INSERT INTO voti
           (utente_id, prodotto_id, stelle, commento)
           VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE
               stelle = VALUES(stelle),
               commento = VALUES(commento)""",
        (utente_id, prodotto_id, stelle, commento[:400]), "conta"
    )


def elimina_voto(utente_id: int, prodotto_id: int) -> int:
    return _scrivi(
        """DELETE FROM voti
           WHERE utente_id = %s AND prodotto_id = %s""",
        (utente_id, prodotto_id), "conta"
    )


# ============================================================
# AMMINISTRAZIONE
# ============================================================

def statistiche() -> Dict[str, int]:
    risultato = _query(
        """SELECT
              (SELECT COUNT(*) FROM prodotti) AS prodotti,
              (SELECT COUNT(*) FROM categorie) AS categorie,
              (SELECT COUNT(*) FROM utenti) AS utenti,
              (SELECT COUNT(*) FROM voti) AS voti,
              (SELECT COUNT(*) FROM immagini) AS immagini""",
        (), "uno"
    )
    return risultato or {
        "prodotti": 0,
        "categorie": 0,
        "utenti": 0,
        "voti": 0,
        "immagini": 0
    }


def log(utente_id: Optional[int], azione: str, entita: str, entita_id: Optional[int], dettaglio: str = "") -> int:
    return _scrivi(
        """INSERT INTO audit_log
           (utente_id, azione, entita, entita_id, dettaglio)
           VALUES (%s, %s, %s, %s, %s)""",
        (
            utente_id,
            azione[:40],
            entita[:40],
            entita_id,
            str(dettaglio)[:255]
        ), "id"
    )


def ultimi_log(limite: int = 25) -> List[Dict[str, Any]]:
    return _query(
        """SELECT l.creato_il, l.azione, l.entita,
                  l.entita_id, l.dettaglio, u.nome
           FROM audit_log l
           LEFT JOIN utenti u ON u.id = l.utente_id
           ORDER BY l.id DESC
           LIMIT %s""",
        (max(1, min(int(limite), 500)),)
    )