"""Hashing sicuro di password e generazione di token."""

import hashlib
import hmac
import secrets

ITERAZIONI: int = 260_000
ALGORITMO: str = "pbkdf2_sha256"
LUNGHEZZA_SALT: int = 32
LUNGHEZZA_DIGEST: int = 32
ITERAZIONI_MIN: int = 100_000
ITERAZIONI_MAX: int = 1_000_000


def genera_hash(password: str) -> str:
    """Genera un hash PBKDF2 con salt casuale."""
    if not isinstance(password, str) or not password:
        raise ValueError("La password non può essere vuota.")

    sale = secrets.token_hex(LUNGHEZZA_SALT // 2)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        sale.encode("utf-8"),
        ITERAZIONI,
        dklen=LUNGHEZZA_DIGEST,
    )

    return f"{ALGORITMO}${ITERAZIONI}${sale}${digest.hex()}"


def verifica_password(password: str, hash_salvato: str) -> bool:
    """Verifica una password senza confronti vulnerabili a timing attack."""
    if not isinstance(password, str) or not isinstance(hash_salvato, str):
        return False

    if not password or not hash_salvato:
        return False

    try:
        algoritmo, iterazioni_str, sale, atteso = hash_salvato.split("$")

        if algoritmo != ALGORITMO:
            return False

        iterazioni = int(iterazioni_str)

        if not ITERAZIONI_MIN <= iterazioni <= ITERAZIONI_MAX:
            return False

        if len(sale) != LUNGHEZZA_SALT:
            return False

        bytes.fromhex(sale)

        if len(atteso) != LUNGHEZZA_DIGEST * 2:
            return False

        bytes.fromhex(atteso)

    except (ValueError, TypeError):
        return False

    calcolato = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        sale.encode("utf-8"),
        iterazioni,
        dklen=LUNGHEZZA_DIGEST,
    ).hex()

    return hmac.compare_digest(calcolato, atteso)


def sha256(testo: str) -> str:
    """Restituisce l'impronta SHA-256 di un testo."""
    if not isinstance(testo, str):
        raise TypeError("Il valore deve essere una stringa.")

    return hashlib.sha256(testo.encode("utf-8")).hexdigest()


def genera_token_verifica() -> str:
    """Genera un token crittograficamente sicuro."""
    return secrets.token_urlsafe(32)