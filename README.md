# Aurora Tecnologie

Applicazione web realizzata con Python, Flask e MySQL/MariaDB.

La piattaforma permette di gestire un catalogo di prodotti,
consultare le schede prodotto, pubblicare recensioni e
amministrare gli account degli utenti.

## Funzionalità

- Registrazione e autenticazione degli utenti.
- Verifica dell'indirizzo email.
- Recupero e modifica della password.
- Profilo personale con avatar.
- Catalogo dei prodotti.
- Ricerca e filtri per categoria e tag.
- Recensioni e valutazioni dei prodotti.
- Gestione dei prodotti.
- Gestione degli account.
- Registro delle attività.
- Esportazione del catalogo in CSV.
- Protezione CSRF.
- Protezione contro i tentativi ripetuti di accesso.

## Tecnologie utilizzate

- Python 3.10+
- Flask
- MySQL 8 / MariaDB
- HTML5
- CSS3
- JavaScript

## Requisiti

Prima di avviare il progetto occorrono:

- Python 3.10 o superiore.
- MySQL 8 oppure MariaDB.
- Un database configurato.
- Le variabili d'ambiente necessarie.

## Installazione

### 1. Clonare il repository

```bash
git clone https://github.com/giodavo16/webapp.git
cd webapp
```

### 2. Creare un ambiente virtuale

Windows:

```powershell
python -m venv venv
venv\Scripts\activate
```

Linux / macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Installare le dipendenze

```bash
pip install -r requirements.txt
```

### 4. Configurare le variabili d'ambiente

Creare un file `.env` nella cartella principale.

Il file deve contenere:

- Configurazione del database.
- SECRET_KEY di Flask.
- Configurazione dell'amministratore principale.
- Configurazione SMTP, se necessaria.
- URL dell'applicazione.

Il file `.env` non deve essere pubblicato su GitHub.

È possibile utilizzare `.env.example` come modello,
inserendo i valori effettivi esclusivamente nel file `.env`.

### 5. Creazione dell'amministratore principale

L'applicazione prevede un amministratore principale
identificato tramite una configurazione privata del server.

La creazione iniziale dell'account deve essere effettuata
attraverso una procedura di inizializzazione autorizzata.

Non utilizzare account dimostrativi o password inserite
direttamente nel codice sorgente.

Non eseguire seed contenenti dati demo.

### 6. Avviare l'applicazione

```bash
python sviluppo_web.py
```

In ambiente locale, l'applicazione è normalmente
raggiungibile all'indirizzo:

```text
http://127.0.0.1:5000
```

## Gestione dei ruoli

Il sistema prevede due ruoli:

### Amministratore principale

È il proprietario della piattaforma.

Può:

- Gestire i prodotti.
- Gestire gli account.
- Creare altri gestori.
- Promuovere gli utenti.
- Revocare il ruolo di gestore.
- Eliminare gli account consentiti.
- Accedere al registro delle attività.

### Gestore

Può:

- Gestire i prodotti.
- Moderare le recensioni.
- Creare account utente.
- Gestire gli utenti normali.
- Consultare il registro delle attività.
- Esportare il catalogo.

Non può:

- Creare altri gestori.
- Promuovere utenti a gestori.
- Revocare il ruolo di altri gestori.
- Modificare i privilegi dell'amministratore principale.
- Eliminare l'amministratore principale.

### Utente

Può:

- Consultare il catalogo.
- Visualizzare i prodotti.
- Pubblicare recensioni.
- Modificare il proprio profilo.
- Modificare la propria password.
- Eliminare il proprio account.

La registrazione pubblica assegna automaticamente
il ruolo `base`.

Nessun utente può scegliere autonomamente
il proprio ruolo.

## Database e dati iniziali

Aurora Tecnologie non utilizza account dimostrativi.

Il database non viene popolato automaticamente
con prodotti, categorie, tag o recensioni di esempio.

I contenuti vengono inseriti attraverso
le funzionalità amministrative della piattaforma.

Le strutture tecniche del database vengono create
tramite lo schema SQL.

## Sicurezza

### Password

Le password vengono memorizzate utilizzando
un sistema di hashing con salt casuale.

Le password non devono essere salvate in chiaro
nel database o nel repository.

### Autenticazione

Il sistema utilizza token di sessione salvati
lato server.

I cookie di autenticazione utilizzano le
impostazioni di sicurezza previste dall'applicazione.

### Protezione CSRF

Le operazioni che modificano i dati richiedono
un token CSRF valido.

### Autorizzazioni

I controlli dei ruoli vengono effettuati
lato server.

La visibilità dei pulsanti nell'interfaccia
non sostituisce i controlli sulle route Flask.

### Variabili d'ambiente

Le credenziali e le chiavi private vengono
conservate nelle variabili d'ambiente.

## Struttura del progetto

```text
webapp/
│
├── sviluppo_web.py
├── DB_tool.py
├── sicurezza.py
├── email_tool.py
├── dati.py
├── schema.sql
├── requirements.txt
├── .env.example
├── .gitignore
│
├── static/
│   ├── css/
│   ├── js/
│   └── img/
│
└── templates/
    ├── base.html
    ├── login.html
    ├── registrazione.html
    ├── dashboard.html
    ├── prodotto.html
    ├── profilo.html
    ├── gestione.html
    └── ...
```

## Repository

GitHub:

https://github.com/giodavo16/webapp