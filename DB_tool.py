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
            host=os.getenv("DB_HOST", "10.10.0.10"),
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


def crea_utente(nome: str, email: str, password_hash: str, token_verifica: Optional[str],
                scadenza_ore: int = 24, ruolo: str = "base",
                verificato: bool = False) -> int:
    if ruolo not in ("base", "gestore"):
        raise ValueError("Ruolo non valido")

    if verificato:
        return _scrivi(
            """INSERT INTO utenti
               (nome, email, password_hash, ruolo, stato, is_verified)
               VALUES (%s, %s, %s, %s, 'attivo', 1)""",
            (nome, email, password_hash, ruolo), "id"
        )

    return _scrivi(
        """INSERT INTO utenti
           (nome, email, password_hash, ruolo, stato,
            token_verifica, scadenza_verifica)
           VALUES (%s, %s, %s, %s, 'attivo', %s, NOW() + INTERVAL %s HOUR)""",
        (nome, email, password_hash, ruolo, token_verifica, scadenza_ore), "id"
    )


def verifica_utente(token_hash: str) -> bool:
    righe = _scrivi(
        """UPDATE utenti
           SET is_verified = 1, token_verifica = NULL, scadenza_verifica = NULL
           WHERE token_verifica = %s AND is_verified = 0
             AND scadenza_verifica > NOW()""",
        (token_hash,), "conta"
    )
    return righe > 0


def rigenera_token_verifica(email: str, token_hash: str, scadenza_ore: int = 24) -> bool:
    righe = _scrivi(
        """UPDATE utenti
           SET token_verifica = %s,
               scadenza_verifica = NOW() + INTERVAL %s HOUR
           WHERE email = %s AND is_verified = 0""",
        (token_hash, scadenza_ore, email), "conta"
    )
    return righe > 0

def imposta_token_reset(utente_id: int, token_hash: str, minuti: int = 60) -> int:
    return _scrivi(
        """UPDATE utenti
           SET token_reset = %s,
               scadenza_reset = NOW() + INTERVAL %s MINUTE
           WHERE id = %s""",
        (token_hash, minuti, utente_id), "conta"
    )


def utente_per_token_reset(token_hash: str) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT id, nome, email FROM utenti
           WHERE token_reset = %s AND scadenza_reset > NOW()""",
        (token_hash,), "uno"
    )


def aggiorna_password(utente_id: int, password_hash: str) -> int:
    return _scrivi(
        """UPDATE utenti
           SET password_hash = %s, token_reset = NULL, scadenza_reset = NULL,
               tentativi_falliti = 0, bloccato_fino = NULL
           WHERE id = %s""",
        (password_hash, utente_id), "conta"
    )


def elimina_sessioni_utente(utente_id: int) -> int:
    return _scrivi("DELETE FROM sessioni WHERE utente_id = %s", (utente_id,), "conta")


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


def elenco_utenti(limite: int = 25, offset: int = 0) -> List[Dict[str, Any]]:
    return _query(
        """SELECT u.id, u.nome, u.email, u.ruolo, u.is_verified, u.creato_il,
                  u.stato, COUNT(v.id) AS voti
           FROM utenti u
           LEFT JOIN voti v ON v.utente_id = u.id
           GROUP BY u.id
           ORDER BY u.ruolo, u.nome
           LIMIT %s OFFSET %s""",
        (max(1, min(int(limite), 100)), max(0, int(offset)))
    )


def conta_utenti() -> int:
    riga = _query("SELECT COUNT(*) AS n FROM utenti", (), "uno")
    return riga["n"] if riga else 0




def cambia_ruolo(utente_id: int, ruolo: str) -> int:

    if ruolo not in ("gestore", "base"):
        raise ValueError("Ruolo non valido")

    def operazione(cur):

        cur.execute(
            "UPDATE utenti SET ruolo = %s WHERE id = %s",
            (ruolo, utente_id)
        )

        modifiche = cur.rowcount

        if modifiche:
            # Invalida tutte le sessioni dell'account.
            cur.execute(
                "DELETE FROM sessioni WHERE utente_id = %s",
                (utente_id,)
            )

        return modifiche

    return _transazione(operazione)



def elimina_utente(utente_id: int) -> int:
    def operazione(cur):
        cur.execute(
            "SELECT ruolo, (SELECT avatar_id FROM profili WHERE utente_id = %s) AS avatar "
            "FROM utenti WHERE id = %s FOR UPDATE",
            (utente_id, utente_id)
        )
        utente = cur.fetchone()

        if not utente:
            return 0

        if utente["ruolo"] == "gestore":
            cur.execute("SELECT COUNT(*) AS totale FROM utenti WHERE ruolo = 'gestore'")
            if cur.fetchone()["totale"] <= 1:
                raise ValueError("Non puoi eliminare l'ultimo gestore")

        cur.execute("DELETE FROM utenti WHERE id = %s", (utente_id,))
        if utente["avatar"]:
            cur.execute("DELETE FROM immagini WHERE id = %s", (utente["avatar"],))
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
                     AND creato_il > NOW() - INTERVAL 5 MINUTE
                   LIMIT 1""",
                (utente_id, percorso[:120])
            )
            if cur.fetchone():
                return 0

        cur.execute(
            """INSERT INTO visite (utente_id, percorso, ip, user_agent)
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
    p.categoria_id,
    p.stato,
    p.creato_il,
    c.nome AS categoria,
    ROUND(AVG(v.stelle), 1) AS media,
    COUNT(v.id) AS voti
"""


ORDINI_PRODOTTI = {
    "recente": "p.creato_il DESC, p.id DESC",
    "nome": "p.nome ASC",
    "prezzo_asc": "p.prezzo ASC",
    "prezzo_desc": "p.prezzo DESC",
    "voto": "media DESC, voti DESC",
}


def _filtri_prodotti(ricerca, categoria_id, solo_pubblicati, stato, tag_id=None):
    sql = ""
    parametri: List[Any] = []

    if solo_pubblicati:
        sql += " AND p.stato = 'pubblicato'"
    elif stato:
        sql += " AND p.stato = %s"
        parametri.append(stato)

    if ricerca:
        ricerca = ricerca.strip()[:120]
        if ricerca:
            sql += (
                " AND (p.nome LIKE %s OR p.descrizione LIKE %s OR c.nome LIKE %s"
                " OR CAST(p.id AS CHAR) = %s)"
            )
            like = f"%{ricerca}%"
            parametri.extend([like, like, like, ricerca])

    if categoria_id:
        sql += " AND p.categoria_id = %s"
        parametri.append(categoria_id)

    if tag_id:
        sql += (" AND EXISTS (SELECT 1 FROM prodotto_tag pt"
                " WHERE pt.prodotto_id = p.id AND pt.tag_id = %s)")
        parametri.append(tag_id)

    return sql, parametri


def visualizza_prodotti(ricerca: Optional[str] = None, categoria_id: Optional[int] = None,
                        solo_pubblicati: bool = True, stato: Optional[str] = None,
                        ordine: str = "recente", limite: int = 12,
                        offset: int = 0, tag_id: Optional[int] = None) -> List[Dict[str, Any]]:
    filtro, parametri = _filtri_prodotti(ricerca, categoria_id, solo_pubblicati, stato, tag_id)
    order_by = ORDINI_PRODOTTI.get(ordine, ORDINI_PRODOTTI["recente"])

    sql = (
        f"SELECT {_COLONNE_PRODOTTO} "
        "FROM prodotti p "
        "JOIN categorie c ON c.id = p.categoria_id "
        "LEFT JOIN voti v ON v.prodotto_id = p.id "
        "WHERE 1 = 1" + filtro +
        f" GROUP BY p.id ORDER BY {order_by} LIMIT %s OFFSET %s"
    )

    parametri.extend([max(1, min(int(limite), 500)), max(0, int(offset))])
    return _query(sql, tuple(parametri))


def conta_prodotti(ricerca: Optional[str] = None, categoria_id: Optional[int] = None,
                   solo_pubblicati: bool = True, stato: Optional[str] = None,
                   tag_id: Optional[int] = None) -> int:
    filtro, parametri = _filtri_prodotti(ricerca, categoria_id, solo_pubblicati, stato, tag_id)
    riga = _query(
        "SELECT COUNT(*) AS n FROM prodotti p "
        "JOIN categorie c ON c.id = p.categoria_id "
        "WHERE 1 = 1" + filtro,
        tuple(parametri), "uno"
    )
    return riga["n"] if riga else 0


def aggiorna_stato_prodotto(prodotto_id: int, stato: str) -> int:
    if stato not in ("bozza", "pubblicato", "archiviato"):
        raise ValueError("Stato non valido")
    return _scrivi(
        "UPDATE prodotti SET stato = %s WHERE id = %s", (stato, prodotto_id), "conta"
    )


def prodotto_per_id(prodotto_id: int, solo_pubblicati: bool = True) -> Optional[Dict[str, Any]]:
    condizione = " AND p.stato = 'pubblicato'" if solo_pubblicati else ""
    return _query(
        f"""SELECT {_COLONNE_PRODOTTO}, u.nome AS autore
            FROM prodotti p
            JOIN categorie c ON c.id = p.categoria_id
            LEFT JOIN voti v ON v.prodotto_id = p.id
            LEFT JOIN utenti u ON u.id = p.creato_da
            WHERE p.id = %s{condizione}
            GROUP BY p.id""",
        (prodotto_id,), "uno"
    )


def crea_prodotto(nome: str, descrizione: str, prezzo: float, categoria_id: int,
                  immagine_id: Optional[int], utente_id: int,
                  stato: str = "bozza") -> int:
    if stato not in ("bozza", "pubblicato", "archiviato"):
        raise ValueError("Stato non valido")
    return _scrivi(
        """INSERT INTO prodotti
           (nome, descrizione, prezzo, categoria_id, immagine_id, creato_da, stato)
           VALUES (%s, %s, %s, %s, %s, %s, %s)""",
        (nome, descrizione, prezzo, categoria_id, immagine_id, utente_id, stato), "id"
    )


def aggiorna_prodotto(prodotto_id: int, nome: str, descrizione: str,
                      prezzo: float, categoria_id: int, immagine_id: Optional[int],
                      stato: str = "bozza") -> int:
    if stato not in ("bozza", "pubblicato", "archiviato"):
        raise ValueError("Stato non valido")
    return _scrivi(
        """UPDATE prodotti
           SET nome = %s,
               descrizione = %s,
               prezzo = %s,
               categoria_id = %s,
               immagine_id = COALESCE(%s, immagine_id),
               stato = %s
           WHERE id = %s""",
        (nome, descrizione, prezzo,
         categoria_id, immagine_id, stato, prodotto_id), "conta"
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


def salva_voto(utente_id: int, prodotto_id: int, stelle: int, commento: str) -> Optional[int]:
    stelle = int(stelle)
    if not 1 <= stelle <= 5:
        raise ValueError("Il voto deve essere compreso tra 1 e 5")

    if prodotto_per_id(prodotto_id, solo_pubblicati=False) is None:
        return None

    return _scrivi(
        """INSERT INTO voti (utente_id, prodotto_id, stelle, commento)
           VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE
               stelle = VALUES(stelle), commento = VALUES(commento)""",
        (utente_id, prodotto_id, stelle, commento[:400]), "conta"
    )


def elimina_voto(utente_id: int, prodotto_id: int) -> int:
    return _scrivi(
        """DELETE FROM voti
           WHERE utente_id = %s AND prodotto_id = %s""",
        (utente_id, prodotto_id), "conta"
    )

def conta_per_stato() -> Dict[str, int]:
    base = {"bozza": 0, "pubblicato": 0, "archiviato": 0}
    for riga in _query("SELECT stato, COUNT(*) AS n FROM prodotti GROUP BY stato"):
        base[riga["stato"]] = riga["n"]
    return base


def voto_per_id(voto_id: int) -> Optional[Dict[str, Any]]:
    return _query(
        """SELECT v.id, v.stelle, v.prodotto_id, v.utente_id, p.nome AS prodotto
           FROM voti v JOIN prodotti p ON p.id = v.prodotto_id
           WHERE v.id = %s""",
        (voto_id,), "uno"
    )


def elimina_voto_per_id(voto_id: int) -> int:
    return _scrivi("DELETE FROM voti WHERE id = %s", (voto_id,), "conta")


def voti_recenti(limite: int = 15) -> List[Dict[str, Any]]:
    return _query(
        """SELECT v.id, v.stelle, v.commento, v.creato_il,
                  u.nome AS utente, p.nome AS prodotto, p.id AS prodotto_id
           FROM voti v
           JOIN utenti u ON u.id = v.utente_id
           JOIN prodotti p ON p.id = v.prodotto_id
           ORDER BY v.id DESC LIMIT %s""",
        (max(1, min(int(limite), 100)),)
    )


def voti_utente(utente_id: int) -> List[Dict[str, Any]]:
    return _query(
        """SELECT v.stelle, v.commento, v.creato_il, p.id AS prodotto_id, p.nome
           FROM voti v JOIN prodotti p ON p.id = v.prodotto_id
           WHERE v.utente_id = %s ORDER BY v.id DESC""",
        (utente_id,)
    )


def credenziali_utente(utente_id: int) -> Optional[Dict[str, Any]]:
    return _query("SELECT password_hash FROM utenti WHERE id = %s", (utente_id,), "uno")


def tag_piu_usati(limite: int = 20) -> List[Dict[str, Any]]:
    return _query(
        """SELECT t.id, t.nome, COUNT(pt.prodotto_id) AS usi
           FROM tag t LEFT JOIN prodotto_tag pt ON pt.tag_id = t.id
           GROUP BY t.id ORDER BY usi DESC, t.nome LIMIT %s""",
        (max(1, min(int(limite), 50)),)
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