import csv
import hmac
import io
import logging
import os
import re
import secrets
from datetime import datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask, abort, flash, jsonify, g, make_response, redirect, render_template,
    request, send_file, session, url_for,
)
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
import mysql.connector

import DB_tool
import email_tool
import sicurezza
from dati import INFO_AZIENDA, SEZIONI_AZIENDA, dati_profilo

load_dotenv()
EMAIL_AMMINISTRATORE = (
    os.getenv("ADMIN_EMAIL") or ""
).strip().lower()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

PRODUZIONE = os.getenv("APP_ENV", "development").lower() == "production"

app = Flask(__name__)
chiave = os.getenv("SECRET_KEY")
if not chiave:
    if PRODUZIONE:
        raise RuntimeError("SECRET_KEY mancante nel .env in produzione.")
    chiave = secrets.token_hex(32)
    print("ATTENZIONE: SECRET_KEY assente, uso un valore casuale (solo sviluppo).")
app.secret_key = chiave

app.config.update(
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=PRODUZIONE,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    RATELIMIT_HEADERS_ENABLED=True,
)

app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

limiter = Limiter(
    get_remote_address, app=app, default_limits=[],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")
DURATA_TOKEN = 60 * 60 * 8
PAGINA_DIM = 12
ORDINI_AMMESSI = ("recente", "nome", "prezzo_asc", "prezzo_desc", "voto")
STATI_PRODOTTO = ("bozza", "pubblicato", "archiviato")

HASH_FITTIZIO = sicurezza.genera_hash("password-fittizia-per-timing")

MIME_IMMAGINI = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "image/gif": b"GIF8",
    "image/webp": b"RIFF",
}


# ---------------- CONTESTO TEMPLATE ----------------

@app.context_processor
def inietta_contesto():
    token = token_corrente()
    sessione = leggi_token(token)
    return {
        "azienda": INFO_AZIENDA,
        "sezioni": SEZIONI_AZIENDA,
        "csrf_token": sessione["csrf"] if sessione else "",
        "token": token,
        "username": sessione["nome"] if sessione else None,
        "ruolo": sessione["ruolo"] if sessione else None,
        "e_gestore": bool(sessione and sessione["ruolo"] == "gestore"),
        "is_proprietario": amministratore_principale(sessione),
        "utente_corrente_id": (
            sessione["utente_id"] if sessione else None
        ),
        **dati_profilo(),
    }


# ---------------- AUTENTICAZIONE ----------------

def token_corrente():
    return (
        request.args.get("token")
        or request.form.get("token")
        or request.cookies.get("token")
    )


def genera_token(utente):
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)

    DB_tool.crea_sessione(
        sicurezza.sha256(token),
        utente["id"],
        utente["nome"],
        utente["ruolo"],
        csrf,
        DURATA_TOKEN,
    )

    return token


def leggi_token(token):
    if not token:
        return None

    if "sessione_cache" not in g:
        g.sessione_cache = {}

    if token not in g.sessione_cache:
        token_hash = sicurezza.sha256(token)
        sessione = DB_tool.leggi_sessione(token_hash)
        if sessione:
            DB_tool.rinnova_sessione(token_hash, DURATA_TOKEN)
        g.sessione_cache[token] = sessione

    return g.sessione_cache[token]


def sessione_valida():
    return leggi_token(token_corrente())

def amministratore_principale(sessione=None):
    """
    Verifica che l'account collegato sia il proprietario
    effettivo del sito.
    """

    if not sessione or not EMAIL_AMMINISTRATORE:
        return False

    utente = DB_tool.utente_per_id(
        sessione["utente_id"]
    )

    if not utente:
        return False

    return (utente["ruolo"] == "gestore" and utente["email"].strip().lower() == EMAIL_AMMINISTRATORE)


PERCORSI_ESCLUSI = ("/static", "/immagine", "/api/", "/favicon.ico")


@app.before_request
def annota_visita():
    if request.method != "GET":
        return
    sessione = sessione_valida()
    if sessione is None:
        return
    if request.path.startswith(PERCORSI_ESCLUSI):
        return
    DB_tool.registra_visita(
        sessione["utente_id"],
        request.path,
        request.remote_addr or "",
        (request.user_agent.string or "")[:200],
    )


def token_richiesto(funzione):
    @wraps(funzione)
    def wrapper(*args, **kwargs):
        if sessione_valida() is None:
            flash("Sessione scaduta o assente: effettua l'accesso.", "errore")
            return redirect(url_for("login"))
        return funzione(*args, **kwargs)

    return wrapper


def gestore_richiesto(funzione):
    """Secondo livello: oltre al token serve il ruolo gestore."""
    @wraps(funzione)
    def wrapper(*args, **kwargs):
        sessione = sessione_valida()
        if sessione is None:
            flash("Sessione scaduta o assente: effettua l'accesso.", "errore")
            return redirect(url_for("login"))
        if sessione["ruolo"] != "gestore":
            abort(403)
        return funzione(*args, **kwargs)

    return wrapper


def csrf_richiesto(funzione):
    @wraps(funzione)
    def wrapper(*args, **kwargs):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return funzione(*args, **kwargs)

        sessione = sessione_valida()

        if sessione is None:
            abort(401)

        inviato = request.form.get("csrf") or request.headers.get("X-CSRF", "")

        if not inviato or not hmac.compare_digest(inviato, sessione["csrf"]):
            abort(400, "Token CSRF mancante o non valido.")

        return funzione(*args, **kwargs)

    return wrapper


def _valida_password(password, conferma=None):
    if len(password) < 8:
        return "La password deve contenere almeno 8 caratteri."
    if len(password) > 128:
        return "La password non può superare 128 caratteri."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "La password deve contenere almeno una lettera e un numero."
    if conferma is not None and password != conferma:
        return "Le due password non coincidono."
    return None


# ---------------- PAGINE PUBBLICHE ----------------

@app.route("/")
def index():
    if sessione_valida():
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/login")
def login():
    if sessione_valida():
        return redirect(url_for("dashboard"))

    risposta = make_response(render_template("login.html"))
    if token_corrente():
        risposta.delete_cookie("token")
    return risposta


@app.route("/api/login", methods=["POST"])
@limiter.limit("10 per minute")
def api_login():
    dati = request.get_json(silent=True) or request.form
    email = (dati.get("email") or "").strip().lower()
    password = dati.get("password") or ""

    utente = DB_tool.utente_per_email(email)
    hash_da_verificare = utente["password_hash"] if utente else HASH_FITTIZIO
    password_corretta = sicurezza.verifica_password(password, hash_da_verificare)

    if utente is None or not password_corretta:
        if utente:
            DB_tool.registra_accesso(utente["id"], fallito=True)
        return jsonify({"success": False,
                        "messaggio": "Email o password errati."}), 401

    if utente["bloccato_fino"] and utente["bloccato_fino"] > datetime.now():
        return jsonify({"success": False,
                        "messaggio": "Troppi tentativi: riprova tra qualche minuto."}), 429

    if not utente["is_verified"]:
        return jsonify({"success": False,
                        "messaggio": "Account non attivo: conferma l'indirizzo email."}), 403

    DB_tool.registra_accesso(utente["id"], fallito=False)
    token = genera_token(utente)
    risposta = jsonify({"success": True, "redirect": url_for("dashboard")})
    risposta.set_cookie("token", token, httponly=True, samesite="Lax",
                        max_age=DURATA_TOKEN)
    return risposta


@app.route("/logout", methods=["GET", "POST"])
@token_richiesto
def logout():
    token = token_corrente()

    if token:
        DB_tool.elimina_sessione(sicurezza.sha256(token))

    risposta = redirect(url_for("login"))
    risposta.delete_cookie("token")
    return risposta


# ---------------- REGISTRAZIONE ----------------

@app.route("/registrazione", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def registrazione():
    if request.method == "GET":
        return render_template("registrazione.html")

    nome = (request.form.get("nome") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    conferma = request.form.get("conferma") or ""

    errori = []
    if len(nome) < 3:
        errori.append("Il nome deve contenere almeno 3 caratteri.")
    if len(nome) > 120:
        errori.append("Il nome è troppo lungo (massimo 120 caratteri).")
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 160:
        errori.append("Indirizzo email non valido.")
    errore_password = _valida_password(password, conferma)
    if errore_password:
        errori.append(errore_password)
    if DB_tool.utente_per_email(email):
        errori.append("Questa email è già registrata.")

    if errori:
        for errore in errori:
            flash(errore, "errore")
        return render_template("registrazione.html", nome=nome, email=email), 400

    token_verifica = sicurezza.genera_token_verifica()

    try:
        nuovo_id = DB_tool.crea_utente(
            nome, email, sicurezza.genera_hash(password),
            sicurezza.sha256(token_verifica), ruolo="base"
        )
    except mysql.connector.Error:
        app.logger.exception("Registrazione non riuscita")
        flash("Errore durante la registrazione. Riprova più tardi.", "errore")
        return render_template("registrazione.html", nome=nome, email=email), 500

    link = f"{BASE_URL}/conferma/{token_verifica}"
    inviata = email_tool.send_verification_email(email, link)

    DB_tool.log(nuovo_id, "registrazione", "utenti", nuovo_id, email)

    parametri = {"email": email, "inviata": "1" if inviata else "0"}
    if not inviata:
        parametri["link"] = link
    return redirect(url_for("conferma_inviata", **parametri))


@app.route("/registrazione/inviata")
def conferma_inviata():
    return render_template(
        "conferma.html",
        email=request.args.get("email"),
        inviata=request.args.get("inviata", "1") == "1",
        link=request.args.get("link"),
    )


@app.route("/conferma/<token>")
def conferma_account(token):
    attivato = DB_tool.verifica_utente(sicurezza.sha256(token))
    return render_template("conferma.html", attivato=attivato)


@app.route("/conferma/invia-di-nuovo", methods=["POST"])
@limiter.limit("3 per hour")
def invia_conferma():
    email = (request.form.get("email") or "").strip().lower()
    utente = DB_tool.utente_per_email(email)

    if utente is None or utente["is_verified"]:
        flash("Nessun account da confermare con questa email.", "errore")
        return redirect(url_for("login"))

    token = sicurezza.genera_token_verifica()
    DB_tool.rigenera_token_verifica(email, sicurezza.sha256(token))
    link = f"{BASE_URL}/conferma/{token}"

    if email_tool.send_verification_email(email, link):
        flash("Nuovo link di conferma inviato.", "ok")
    else:
        flash(f"Invio non riuscito. Link diretto: {link}", "errore")

    return redirect(url_for("conferma_inviata", email=email))


# ---------------- RECUPERO PASSWORD ----------------

@app.route("/password-dimenticata", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def password_dimenticata():
    if request.method == "GET":
        return render_template("password_dimenticata.html")

    email = (request.form.get("email") or "").strip().lower()
    utente = DB_tool.utente_per_email(email)
    link = None
    inviata = False

    if utente:
        token = sicurezza.genera_token_verifica()
        DB_tool.imposta_token_reset(utente["id"], sicurezza.sha256(token), 60)
        link = f"{BASE_URL}/reimposta/{token}"
        inviata = email_tool.send_reset_email(email, link)
        DB_tool.log(utente["id"], "reset_richiesta", "utenti", utente["id"])

    return render_template(
        "password_dimenticata.html",
        inviato=True,
        email=email,
        link=None if inviata else link,
    )


@app.route("/reimposta/<token>", methods=["GET", "POST"])
def reimposta_password(token):
    utente = DB_tool.utente_per_token_reset(sicurezza.sha256(token))

    if utente is None:
        return render_template("reset_password.html", scaduto=True), 400

    if request.method == "GET":
        return render_template("reset_password.html", token=token)

    password = request.form.get("password") or ""
    conferma = request.form.get("conferma") or ""
    errore = _valida_password(password, conferma)

    if errore:
        flash(errore, "errore")
        return render_template("reset_password.html", token=token), 400

    DB_tool.aggiorna_password(utente["id"], sicurezza.genera_hash(password))
    DB_tool.elimina_sessioni_utente(utente["id"])
    DB_tool.log(utente["id"], "reset_password", "utenti", utente["id"])

    flash("Password aggiornata: accedi con la nuova.", "ok")
    return redirect(url_for("login"))


# ---------------- PROFILO AZIENDALE ----------------

@app.route("/azienda")
@token_richiesto
def azienda():
    return render_template("azienda.html", sezioni_locali=True)


@app.route("/modulo")
@token_richiesto
def mostra_form():
    return render_template("form.html", token=token_corrente())


@app.route("/modulo", methods=["POST"])
@token_richiesto
@csrf_richiesto
def submit_form():
    return jsonify({
        "nome": (request.form.get("nome") or "").strip(),
        "data": request.form.get("data") or "",
        "genere": request.form.get("genere") or "",
        "newsletter": bool(request.form.get("newsletter")),
    })


# ---------------- DASHBOARD (entrambi i ruoli) ----------------

@app.route("/dashboard")
@token_richiesto
def dashboard():
    ricerca = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", type=int)
    tag_id = request.args.get("tag", type=int)
    ordine = request.args.get("ordine", "recente")
    if ordine not in ORDINI_AMMESSI:
        ordine = "recente"

    pagina = max(1, request.args.get("pagina", 1, type=int))
    totale = DB_tool.conta_prodotti(ricerca or None, categoria, True, None, tag_id)
    pagine = max(1, (totale + PAGINA_DIM - 1) // PAGINA_DIM)
    pagina = min(pagina, pagine)

    return render_template(
        "dashboard.html",
        prodotti=DB_tool.visualizza_prodotti(
            ricerca or None, categoria, True, None, ordine,
            PAGINA_DIM, (pagina - 1) * PAGINA_DIM, tag_id
        ),
        categorie=DB_tool.elenco_categorie(),
        tags=DB_tool.tag_piu_usati(20),
        ricerca=ricerca,
        categoria_scelta=categoria,
        tag_scelto=tag_id,
        ordine=ordine,
        pagina=pagina,
        pagine=pagine,
        totale=totale,
    )


@app.route("/prodotto/<int:prodotto_id>")
@token_richiesto
def prodotto(prodotto_id):
    sessione = sessione_valida()
    scheda = DB_tool.prodotto_per_id(
        prodotto_id, solo_pubblicati=sessione["ruolo"] != "gestore"
    )
    if scheda is None:
        abort(404)

    return render_template(
        "prodotto.html",
        prodotto=scheda,
        voti=DB_tool.voti_prodotto(prodotto_id),
        mio_voto=DB_tool.voto_utente(sessione["utente_id"], prodotto_id),
        tags=DB_tool.tag_prodotto(prodotto_id),
    )


@app.route("/prodotto/<int:prodotto_id>/vota", methods=["POST"])
@token_richiesto
@csrf_richiesto
def vota(prodotto_id):
    sessione = sessione_valida()
    stelle = request.form.get("stelle", type=int)
    commento = (request.form.get("commento") or "").strip()

    if stelle is None or not 1 <= stelle <= 5:
        flash("Seleziona un voto da 1 a 5 stelle.", "errore")
        return redirect(url_for("prodotto", prodotto_id=prodotto_id))

    esito = DB_tool.salva_voto(sessione["utente_id"], prodotto_id, stelle, commento)
    if esito is None:
        abort(404)

    DB_tool.log(sessione["utente_id"], "voto", "prodotti", prodotto_id, f"{stelle}/5")
    flash("Recensione aggiornata." if esito == 2 else "Recensione registrata.", "ok")
    return redirect(url_for("prodotto", prodotto_id=prodotto_id))


@app.route("/prodotto/<int:prodotto_id>/voto/elimina", methods=["POST"])
@token_richiesto
@csrf_richiesto
def elimina_voto(prodotto_id):
    sessione = sessione_valida()
    DB_tool.elimina_voto(sessione["utente_id"], prodotto_id)
    DB_tool.log(sessione["utente_id"], "elimina_voto", "prodotti", prodotto_id)
    flash("Voto rimosso.", "ok")
    return redirect(url_for("prodotto", prodotto_id=prodotto_id))


# ---------------- PROFILO PERSONALE (1:1) ----------------

@app.route("/profilo", methods=["GET", "POST"])
@token_richiesto
@csrf_richiesto
def profilo():
    sessione = sessione_valida()

    if request.method == "POST":
        immagine, errore = leggi_immagine()
        if errore:
            flash(errore, "errore")
            return redirect(url_for("profilo"))

        avatar_id = None
        if immagine:
            avatar_id = DB_tool.salva_immagine(*immagine, sessione["utente_id"])

        DB_tool.salva_profilo(
            sessione["utente_id"],
            (request.form.get("telefono") or "").strip()[:30],
            (request.form.get("citta") or "").strip()[:80],
            (request.form.get("bio") or "").strip()[:2000],
            avatar_id,
        )
        DB_tool.log(sessione["utente_id"], "profilo", "profili", sessione["utente_id"])
        flash("Profilo aggiornato.", "ok")
        return redirect(url_for("profilo"))

    return render_template(
        "profilo.html",
        utente=DB_tool.utente_per_id(sessione["utente_id"]),
        miei_voti=DB_tool.voti_utente(sessione["utente_id"]),
    )


@app.route("/profilo/password", methods=["POST"])
@token_richiesto
@csrf_richiesto
def cambia_password():
    sessione = sessione_valida()
    attuale = request.form.get("attuale") or ""
    nuova = request.form.get("nuova") or ""
    conferma = request.form.get("conferma") or ""

    credenziali = DB_tool.credenziali_utente(sessione["utente_id"])
    if credenziali is None or not sicurezza.verifica_password(attuale, credenziali["password_hash"]):
        flash("La password attuale non è corretta.", "errore")
        return redirect(url_for("profilo"))

    errore = _valida_password(nuova, conferma)
    if errore:
        flash(errore, "errore")
        return redirect(url_for("profilo"))

    if sicurezza.verifica_password(nuova, credenziali["password_hash"]):
        flash("La nuova password coincide con quella attuale.", "errore")
        return redirect(url_for("profilo"))

    DB_tool.aggiorna_password(sessione["utente_id"], sicurezza.genera_hash(nuova))
    DB_tool.elimina_sessioni_utente(sessione["utente_id"])
    DB_tool.log(sessione["utente_id"], "cambio_password", "utenti", sessione["utente_id"])

    flash("Password aggiornata: accedi di nuovo.", "ok")
    risposta = redirect(url_for("login"))
    risposta.delete_cookie("token")
    return risposta


@app.route("/profilo/elimina", methods=["POST"])
@token_richiesto
@csrf_richiesto
def elimina_proprio_account():

    sessione = sessione_valida()
    utente_id = sessione["utente_id"]

    # Il proprietario deve prima trasferire la proprietà.
    if amministratore_principale(sessione):
        flash(
            "L'account proprietario è protetto dall'eliminazione.",
            "errore"
        )
        return redirect(url_for("profilo"))

    password = request.form.get("password") or ""

    credenziali = DB_tool.credenziali_utente(utente_id)

    if (
        credenziali is None
        or not sicurezza.verifica_password(
            password,
            credenziali["password_hash"]
        )
    ):
        flash("Password non corretta.", "errore")
        return redirect(url_for("profilo"))

    try:
        DB_tool.elimina_sessioni_utente(utente_id)
        DB_tool.elimina_utente(utente_id)

    except ValueError as errore:
        flash(str(errore), "errore")
        return redirect(url_for("profilo"))

    flash("Il tuo account è stato eliminato.", "ok")

    risposta = redirect(url_for("login"))
    risposta.delete_cookie("token")

    return risposta



# ---------------- AREA GESTORE ----------------

@app.route("/gestione")
@gestore_richiesto
def gestione():

    sessione = sessione_valida()

    return render_template(
        "gestione.html",

        prodotti=DB_tool.visualizza_prodotti(
            solo_pubblicati=False,
            limite=60
        ),
        utenti=DB_tool.elenco_utenti(),
        statistiche=DB_tool.statistiche(),
        stati=DB_tool.conta_per_stato(),
        recensioni=DB_tool.voti_recenti(15),
        log=DB_tool.ultimi_log(),
        is_proprietario=amministratore_principale(sessione),
        email_amministratore=EMAIL_AMMINISTRATORE,
        utente_corrente_id=sessione["utente_id"],
    )


@app.route("/storico")
@gestore_richiesto
def storico():
    return jsonify({
        "statistiche": DB_tool.statistiche_visite(),
        "visite": DB_tool.ultime_visite(),
        "azioni": DB_tool.ultimi_log(20),
    })


@app.route("/gestione/esporta.csv")
@gestore_richiesto
def esporta_csv():
    righe = DB_tool.visualizza_prodotti(solo_pubblicati=False, ordine="nome", limite=500)

    buffer = io.StringIO()
    scrittore = csv.writer(buffer, delimiter=";", lineterminator="\n")
    scrittore.writerow(["id", "nome", "categoria", "prezzo", "stato", "media", "voti", "creato_il"])

    for riga in righe:
        scrittore.writerow([
            riga["id"], riga["nome"], riga["categoria"],
            f"{riga['prezzo']:.2f}".replace(".", ","),
            riga["stato"], riga["media"] or "", riga["voti"], riga["creato_il"],
        ])

    DB_tool.log(sessione_valida()["utente_id"], "esporta", "prodotti", None, f"{len(righe)} righe")

    risposta = make_response("\ufeff" + buffer.getvalue())
    risposta.headers["Content-Type"] = "text/csv; charset=utf-8"
    risposta.headers["Content-Disposition"] = 'attachment; filename="catalogo.csv"'
    return risposta


@app.route("/gestione/prodotti/nuovo", methods=["GET", "POST"])
@gestore_richiesto
@csrf_richiesto
def nuovo_prodotto():
    if request.method == "GET":
        return render_template("prodotto_form.html", prodotto=None,
                               categorie=DB_tool.elenco_categorie(),
                               tag_disponibili=DB_tool.elenco_tag(),
                               tag_scelti=[])

    errore = _salva_prodotto(None)
    if errore:
        flash(errore, "errore")
        return redirect(url_for("nuovo_prodotto"))

    flash("Prodotto creato.", "ok")
    return redirect(url_for("gestione"))


@app.route("/gestione/prodotti/<int:prodotto_id>/modifica", methods=["GET", "POST"])
@gestore_richiesto
@csrf_richiesto
def modifica_prodotto(prodotto_id):
    scheda = DB_tool.prodotto_per_id(prodotto_id, solo_pubblicati=False)
    if scheda is None:
        abort(404)

    if request.method == "GET":
        return render_template("prodotto_form.html", prodotto=scheda,
                               categorie=DB_tool.elenco_categorie(),
                               tag_disponibili=DB_tool.elenco_tag(),
                               tag_scelti=[t["nome"] for t in DB_tool.tag_prodotto(prodotto_id)])

    errore = _salva_prodotto(prodotto_id)
    if errore:
        flash(errore, "errore")
        return redirect(url_for("modifica_prodotto", prodotto_id=prodotto_id))

    flash("Prodotto aggiornato.", "ok")
    return redirect(url_for("gestione"))


@app.route("/gestione/prodotti/<int:prodotto_id>/stato", methods=["POST"])
@gestore_richiesto
@csrf_richiesto
def cambia_stato(prodotto_id):
    scheda = DB_tool.prodotto_per_id(prodotto_id, solo_pubblicati=False)
    if scheda is None:
        abort(404)

    stato = request.form.get("stato")
    if stato not in STATI_PRODOTTO:
        abort(400)

    DB_tool.aggiorna_stato_prodotto(prodotto_id, stato)
    DB_tool.log(sessione_valida()["utente_id"], "stato", "prodotti", prodotto_id, stato)
    flash(f"Stato aggiornato: {stato}.", "ok")
    return redirect(request.referrer or url_for("gestione"))


@app.route("/gestione/prodotti/<int:prodotto_id>/elimina", methods=["POST"])
@gestore_richiesto
@csrf_richiesto
def elimina_prodotto(prodotto_id):
    scheda = DB_tool.prodotto_per_id(prodotto_id, solo_pubblicati=False)
    if scheda is None:
        abort(404)

    DB_tool.elimina_prodotto(prodotto_id)
    if scheda["immagine_id"]:
        DB_tool.elimina_immagine(scheda["immagine_id"])
    DB_tool.log(sessione_valida()["utente_id"], "eliminazione", "prodotti",
                prodotto_id, scheda["nome"])
    flash("Prodotto eliminato.", "ok")
    return redirect(url_for("gestione"))


@app.route("/gestione/voti/<int:voto_id>/elimina", methods=["POST"])
@gestore_richiesto
@csrf_richiesto
def elimina_voto_admin(voto_id):
    riga = DB_tool.voto_per_id(voto_id)
    if riga is None:
        abort(404)

    DB_tool.elimina_voto_per_id(voto_id)
    DB_tool.log(sessione_valida()["utente_id"], "moderazione", "voti", voto_id,
                f"{riga['stelle']}/5 su {riga['prodotto']}")
    flash("Recensione eliminata.", "ok")
    return redirect(url_for("gestione"))

@app.route("/gestione/utenti/nuovo", methods=["GET", "POST"])
@gestore_richiesto
@csrf_richiesto
def nuovo_utente():
    sessione = sessione_valida()
    is_proprietario = amministratore_principale(sessione)

    if request.method == "GET":
        return render_template("utente_form.html", is_proprietario=is_proprietario)

    nome = (request.form.get("nome") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    ruolo = request.form.get("ruolo", "base")
    if ruolo not in ("base", "gestore"):
        abort(400)
    # Soltanto il proprietario può creare gestori.
    if ruolo == "gestore" and not is_proprietario:
        abort(403)
    password = request.form.get("password") or ""
    conferma = request.form.get("conferma") or ""
    verifica_subito = bool(request.form.get("verifica_subito"))

    errori = []
    if len(nome) < 3:
        errori.append("Il nome deve contenere almeno 3 caratteri.")
    if len(nome) > 120:
        errori.append("Il nome è troppo lungo (massimo 120 caratteri).")
    if "@" not in email or "." not in email.split("@")[-1] or len(email) > 160:
        errori.append("Indirizzo email non valido.")
    if ruolo not in ("base", "gestore"):
        errori.append("Ruolo non valido.")
    errore_password = _valida_password(password, conferma)
    if errore_password:
        errori.append(errore_password)
    if DB_tool.utente_per_email(email):
        errori.append("Questa email è già registrata.")

    if errori:
        for errore in errori:
            flash(errore, "errore")
        return render_template("utente_form.html", nome=nome,
                               email=email, ruolo=ruolo), 400

    if verifica_subito:
        nuovo_id = DB_tool.crea_utente(
            nome, email, sicurezza.genera_hash(password),
            None, ruolo=ruolo, verificato=True
        )
        avviso_email = ""
    else:
        token = sicurezza.genera_token_verifica()
        nuovo_id = DB_tool.crea_utente(
            nome, email, sicurezza.genera_hash(password),
            sicurezza.sha256(token), ruolo=ruolo
        )
        link = f"{BASE_URL}/conferma/{token}"
        if not email_tool.send_verification_email(email, link):
            avviso_email = " Email non inviata: usa il reinvio dalla pagina di conferma."

    DB_tool.log(sessione_valida()["utente_id"], "creazione", "utenti",
                nuovo_id, f"{email} ({ruolo})")

    flash(f"Utente creato con ruolo {ruolo}.{avviso_email}", "ok")
    return redirect(url_for("gestione"))

@app.route("/gestione/utenti/<int:utente_id>/ruolo", methods=["POST"])
@gestore_richiesto
@csrf_richiesto

@app.route("/gestione/utenti/<int:utente_id>/ruolo", methods=["POST"])
@gestore_richiesto
@csrf_richiesto
def cambia_ruolo(utente_id):

    sessione = sessione_valida()

    # Solo il proprietario può modificare i ruoli.
    if not amministratore_principale(sessione):
        abort(403)

    ruolo = request.form.get("ruolo")

    if ruolo not in ("base", "gestore"):
        abort(400)

    utente = DB_tool.utente_per_id(utente_id)

    if utente is None:
        abort(404)

    # Protezione permanente del proprietario.
    if utente["email"].strip().lower() == EMAIL_AMMINISTRATORE:
        abort(403)

    # Non è possibile modificare il proprio ruolo.
    if utente_id == sessione["utente_id"]:
        abort(403)

    DB_tool.cambia_ruolo(utente_id, ruolo)

    DB_tool.log(
        sessione["utente_id"],
        "ruolo",
        "utenti",
        utente_id,
        ruolo
    )

    flash("Ruolo aggiornato.", "ok")

    return redirect(url_for("gestione"))


@app.route("/gestione/utenti/<int:utente_id>/elimina", methods=["POST"])
@gestore_richiesto
@csrf_richiesto

@app.route("/gestione/utenti/<int:utente_id>/elimina", methods=["POST"])
@gestore_richiesto
@csrf_richiesto
def elimina_utente(utente_id):

    sessione = sessione_valida()
    is_proprietario = amministratore_principale(sessione)

    if utente_id == sessione["utente_id"]:
        flash(
            "Utilizza la procedura di eliminazione del tuo account.",
            "errore"
        )
        return redirect(url_for("gestione"))

    utente = DB_tool.utente_per_id(utente_id)

    if utente is None:
        abort(404)

    # Il proprietario non può essere eliminato da nessuno.
    if utente["email"].strip().lower() == EMAIL_AMMINISTRATORE:
        abort(403)

    # Soltanto il proprietario può eliminare altri gestori.
    if utente["ruolo"] == "gestore" and not is_proprietario:
        abort(403)

    try:
        DB_tool.elimina_utente(utente_id)
    except ValueError as errore:
        flash(str(errore), "errore")
        return redirect(url_for("gestione"))

    DB_tool.log(
        sessione["utente_id"],
        "eliminazione",
        "utenti",
        utente_id,
        utente["email"]
    )

    flash("Utente eliminato.", "ok")

    return redirect(url_for("gestione"))



# ---------------- SERVIZIO IMMAGINI ----------------

@app.route("/immagine/<int:immagine_id>")
@token_richiesto
def immagine(immagine_id):
    riga = DB_tool.immagine_per_id(immagine_id)
    if riga is None:
        abort(404)
    risposta = send_file(io.BytesIO(riga["dati"]), mimetype=riga["mime"], max_age=86400)
    risposta.headers["X-Content-Type-Options"] = "nosniff"
    return risposta


# ---------------- SUPPORTO ----------------

def leggi_immagine(campo="immagine"):
    file = request.files.get(campo)
    if file is None or not file.filename:
        return None, None

    mime = file.mimetype
    if mime not in MIME_IMMAGINI:
        return None, "Formato non supportato: usa PNG, JPEG, GIF o WEBP."

    contenuto = file.read()
    if len(contenuto) > 3 * 1024 * 1024:
        return None, "Immagine troppo grande (massimo 3 MB)."
    if not contenuto.startswith(MIME_IMMAGINI[mime]):
        return None, "Il contenuto del file non corrisponde al formato dichiarato."
    if mime == "image/webp" and contenuto[8:12] != b"WEBP":
        return None, "File WEBP non valido."

    return (file.filename, mime, contenuto), None


def _salva_prodotto(prodotto_id):
    nome = (request.form.get("nome") or "").strip()
    descrizione = (request.form.get("descrizione") or "").strip()
    prezzo = request.form.get("prezzo", type=float)
    categoria_id = request.form.get("categoria_id", type=int)
    stato = request.form.get("stato", "bozza")
    sessione = sessione_valida()

    if stato not in STATI_PRODOTTO:
        stato = "bozza"
    if len(nome) < 2:
        return "Il nome del prodotto è troppo corto."
    if len(nome) > 120:
        return "Il nome del prodotto è troppo lungo (massimo 120 caratteri)."
    if prezzo is None or prezzo < 0:
        return "Prezzo non valido."
    if categoria_id is None:
        return "Seleziona una categoria."

    immagine, errore = leggi_immagine()
    if errore:
        return errore

    immagine_id = None
    if immagine:
        immagine_id = DB_tool.salva_immagine(*immagine, sessione["utente_id"])

    tag = request.form.getlist("tag")

    if prodotto_id is None:
        nuovo = DB_tool.crea_prodotto(nome, descrizione, prezzo, categoria_id,
                                      immagine_id, sessione["utente_id"], stato)
        DB_tool.salva_tag_prodotto(nuovo, tag)
        DB_tool.log(sessione["utente_id"], "creazione", "prodotti", nuovo, nome)
    else:
        precedente = DB_tool.prodotto_per_id(prodotto_id, solo_pubblicati=False)
        DB_tool.aggiorna_prodotto(prodotto_id, nome, descrizione, prezzo,
                                  categoria_id, immagine_id, stato)
        if immagine_id and precedente and precedente["immagine_id"]:
            DB_tool.elimina_immagine(precedente["immagine_id"])
        DB_tool.salva_tag_prodotto(prodotto_id, tag)
        DB_tool.log(sessione["utente_id"], "modifica", "prodotti", prodotto_id, nome)

    return None


# ---------------- INTESTAZIONI DI SICUREZZA ----------------

@app.after_request
def intestazioni_sicurezza(risposta):
    risposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    risposta.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    risposta.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    risposta.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
        "form-action 'self'; frame-ancestors 'self'",
    )
    return risposta


# ---------------- ERRORI ----------------

@app.errorhandler(400)
def errore_400(errore):
    return render_template("errore.html", codice=400, titolo="Richiesta non valida",
                           testo=getattr(errore, "description", "Dati mancanti o corrotti.")), 400


@app.errorhandler(403)
def errore_403(_):
    return render_template("errore.html", codice=403, titolo="Accesso negato",
                           testo="Questa sezione è riservata agli utenti gestori."), 403


@app.errorhandler(404)
def errore_404(_):
    return render_template("errore.html", codice=404, titolo="Pagina non trovata",
                           testo="L'indirizzo richiesto non esiste."), 404


@app.errorhandler(413)
def errore_413(_):
    return render_template("errore.html", codice=413, titolo="File troppo grande",
                           testo="Il caricamento supera il limite di 5 MB."), 413


@app.errorhandler(429)
def errore_429(_):
    return render_template("errore.html", codice=429, titolo="Troppe richieste",
                           testo="Hai fatto troppi tentativi: attendi qualche minuto."), 429


@app.errorhandler(mysql.connector.Error)
def errore_database(errore):
    app.logger.exception("Errore database")
    return render_template("errore.html", codice=503, titolo="Database non raggiungibile",
                           testo="Il servizio è momentaneamente non disponibile."), 503


@app.errorhandler(500)
def errore_500(_):
    return render_template("errore.html", codice=500, titolo="Errore interno",
                           testo="Si è verificato un problema. Riprova tra poco."), 500


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1"
    )