Aurora Tecnologie – Catalogo interno
Applicazione web sviluppata con Python e Flask per la gestione di un catalogo aziendale di prodotti.

Il progetto comprende autenticazione degli utenti, gestione dei ruoli, catalogo prodotti, categorie, tag, immagini, valutazioni e registro delle attività.

Tecnologie utilizzate
Python 3.10+
Flask
MySQL 8 / MariaDB
HTML5 e CSS3
JavaScript
Bootstrap / componenti grafici del progetto
Funzionalità principali
Autenticazione e utenti
Registrazione degli utenti.
Accesso e logout.
Verifica dell'indirizzo email.
Recupero e reimpostazione della password.
Gestione dei ruoli utente e gestore.
Protezione delle pagine riservate.
Catalogo prodotti
Visualizzazione dei prodotti.
Ricerca e filtro per categoria.
Visualizzazione delle schede prodotto.
Inserimento, modifica ed eliminazione dei prodotti.
Gestione delle categorie e dei tag.
Caricamento e visualizzazione delle immagini.
Valutazioni e profili
Valutazione dei prodotti da parte degli utenti.
Inserimento e modifica del profilo personale.
Gestione dell'immagine del profilo.
Gestione e statistiche
Pannello riservato al gestore.
Gestione degli utenti e dei relativi ruoli.
Registro delle operazioni.
Monitoraggio delle visite.
Statistiche relative al catalogo.
Struttura del progetto

File / Cartella	Descrizione
sviluppo_web.py	Applicazione Flask, route e logica delle richieste
DB_tool.py	Connessione MySQL e operazioni sul database
sicurezza.py	Hashing delle password e gestione dei token
email_tool.py	Invio delle email
dati.py	Contenuti informativi aziendali
seed.py	Popolamento dimostrativo del database
aggiungi_immagini.py	Inserimento dell'immagine predefinita
static/	File CSS, JavaScript e immagini
templates/	Template HTML
Database
L'applicazione utilizza un database MySQL già esistente denominato gdavolio.

Il database è composto dalle seguenti tabelle:

utenti
ruoli
profili
sessioni
categorie
prodotti
tag
prodotto_tag
immagini
voti
audit_log
visite
compilazioni
Le sessioni vengono gestite lato server attraverso la tabella sessioni. Le visite e le operazioni effettuate dagli utenti vengono registrate rispettivamente nelle tabelle visite e audit_log.

Il database deve essere già stato creato e configurato prima dell'avvio dell'applicazione. Non è prevista una procedura automatica di creazione o inizializzazione dello schema.

Configurazione
Le impostazioni dell'applicazione vengono lette dal file .env, che deve essere presente nella cartella principale del progetto.

Esempio delle variabili necessarie per la connessione al database:


env
APP_ENV=development
FLASK_DEBUG=0
HOST=127.0.0.1
PORT=5000
BASE_URL=http://127.0.0.1:5000

SECRET_KEY=inserire-una-chiave-segreta

DB_HOST=10.10.0.10
DB_PORT=3306
DB_USER=utente_mysql
DB_PASSWORD=password_mysql
DB_NAME=gdavolio

MAIL_SERVER=
MAIL_PORT=587
MAIL_USE_SSL=0
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_SENDER=noreply@localhost

RATELIMIT_STORAGE_URI=memory://
Le credenziali devono corrispondere a quelle effettivamente autorizzate sul server MySQL.

La configurazione email è facoltativa. Se il server SMTP non è configurato, il link di conferma dell'account viene mostrato nell'applicazione.

Installazione e avvio
1. Creazione dell'ambiente virtuale
Windows:

bash
python -m venv venv
venv\Scripts\activate
2. Installazione delle dipendenze

bash
pip install -r requirements.txt
3. Configurazione del database
Verificare che:

Il server MySQL sia attivo.
Il database gdavolio sia disponibile.
L'utente MySQL abbia i permessi necessari.
Il PC riesca a raggiungere il server sulla porta 3306.
Il file .env contenga i parametri corretti.
4. Avvio dell'applicazione

bash
python sviluppo_web.py
5. Apertura della webapp
Aprire il browser all'indirizzo:

http://127.0.0.1:5000

Sicurezza
Il progetto implementa diverse misure di sicurezza:

Hashing delle password tramite PBKDF2-HMAC-SHA256.
Generazione di token casuali e impronte SHA-256.
Protezione CSRF delle richieste che modificano i dati.
Controllo degli accessi in base al ruolo.
Query SQL parametrizzate per ridurre il rischio di SQL injection.
Cookie di sessione con attributi HttpOnly e SameSite.
Limitazione dei tentativi di accesso.
Controllo del formato e del contenuto dei file immagine.
Note operative
Il database deve essere già predisposto.
Non eseguire seed.py sul database scolastico contenente dati reali.
Non eseguire script di popolamento o modifica del database senza aver prima verificato le operazioni effettuate.
Conservare il file .env esclusivamente nell'ambiente locale.
Per l'utilizzo sulla rete scolastica, verificare che il server MySQL consenta la connessione dal PC utilizzato.
Avvio in ambiente locale
L'applicazione è progettata per essere eseguita localmente tramite Flask e collegarsi al database MySQL presente sul server della rete scolastica.