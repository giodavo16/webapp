"""Contenuti del profilo aziendale. Nessun accesso al database."""

INFO_AZIENDA = {
    "ragione_sociale": "Aurora Tecnologie S.r.l.",
    "forma_giuridica": "Società a responsabilità limitata",
    "partita_iva": "IT 03412870281",
    "codice_fiscale": "03412870281",
    "rea": "MO-412879",
    "capitale_sociale": "€ 250.000,00 interamente versati",
    "sede_legale": "Via dei Cantieri 14, 41122 Modena (MO)",
    "orari": "Lunedì–Venerdì 8:30–13:00 / 14:00–18:00",
    "telefono": "+39 059 412 8800",
    "email": "info@auroratecnologie.it",
    "pec": "auroratecnologie@pec.it",
    "codice_sdi": "M5UXCR1",
    "settore": "Infrastruttura IT e servizi gestiti",
    "fondazione": 2009,
    "dipendenti": 68,
    "claim": "Infrastrutture che non si fermano.",
    "descrizione": (
        "Progettiamo, mettiamo in esercizio e presidiamo infrastrutture IT per aziende "
        "manifatturiere e del terziario avanzato. Data center, reti, continuità operativa "
        "e sicurezza: tutto seguito da personale interno, con contratti a obiettivo "
        "misurabile e reperibilità notturna."
    ),
    "missione": (
        "Tenere su i sistemi di chi produce, con un presidio tecnico che non dipende "
        "da un singolo fornitore."
    ),
}

SEZIONI_AZIENDA = [
    ("panoramica", "Panoramica"),
    ("storia", "Storia"),
    ("missione", "Missione"),
    ("valori", "Valori"),
    ("servizi", "Servizi"),
    ("numeri", "Numeri"),
    ("team", "Team"),
    ("sostenibilita", "Sostenibilità"),
    ("certificazioni", "Certificazioni"),
    ("sedi", "Sedi"),
    ("carriere", "Carriere"),
    ("faq", "FAQ"),
    ("contatti", "Contatti"),
]

STORIA = [
    {"anno": 2009, "titolo": "Costituzione",
     "testo": "Aurora Tecnologie nasce a Modena come studio di due ingegneri "
              "specializzati in reti industriali."},
    {"anno": 2012, "titolo": "Prima sala macchine",
     "testo": "Apre il primo spazio di colocation da 40 armadi, con gruppo elettrogeno "
              "e doppia alimentazione."},
    {"anno": 2015, "titolo": "Servizi gestiti",
     "testo": "Parte la linea di monitoraggio 24/7 e il presidio notturno, con due "
              "turni coperti da personale interno."},
    {"anno": 2018, "titolo": "Certificazione qualità",
     "testo": "Ottiene la ISO 9001 dopo diciotto mesi di riorganizzazione dei processi."},
    {"anno": 2020, "titolo": "Sicurezza delle informazioni",
     "testo": "Consegue la ISO/IEC 27001 e separa logicamente i tenant dei clienti."},
    {"anno": 2022, "titolo": "Data center di Modena",
     "testo": "Il sito passa a 180 armadi con raffreddamento a free-cooling per otto "
              "mesi l'anno e recupero del calore di scarto."},
    {"anno": 2024, "titolo": "Filiale estera",
     "testo": "Apre la sede di Lugano per i clienti con requisiti di residenza dati "
              "in Svizzera."},
]

VALORI = [
    ("Ridondanza prima di tutto",
     "Ogni componente critico ha un gemello. Progettiamo assumendo che qualcosa si rompa."),
    ("Un referente che risponde",
     "Il cliente parla con un tecnico, non con un centralino. Il referente resta lo stesso."),
    ("Nessun lock-in",
     "Documentiamo architetture e configurazioni perché il cliente possa andarsene."),
    ("Misure, non promesse",
     "Ogni contratto ha indicatori verificabili: uptime, tempo di ripristino, latenza."),
    ("Persona interna, non esternalizzata",
     "Nessun servizio critico appaltato a terzi. Chi risponde è in organico."),
    ("Formazione continua",
     "Quaranta ore annue per tecnico, pagate e in orario di lavoro."),
]

SERVIZI = [
    {"titolo": "Colocation e housing",
     "testo": "Spazi in armadio o gabbia con alimentazione ridondata e controllo accessi.",
     "voci": ["Doppia alimentazione A/B", "Raffreddamento a free-cooling",
              "Accesso biometrico", "Badge nominativi"]},
    {"titolo": "Reti industriali",
     "testo": "Segmentazione di impianto e ufficio, con priorità al traffico di produzione.",
     "voci": ["Segmentazione VLAN", "Switch managed ridondati",
              "Firewall perimetrale", "Documentazione delle regole"]},
    {"titolo": "Continuità operativa",
     "testo": "Replica dei sistemi critici e prove di ripristino documentate.",
     "voci": ["Replica asincrona", "Snapshot immutabili",
              "Prove di restore trimestrali", "Piano di ripartenza"]},
    {"titolo": "Sicurezza gestita",
     "testo": "Presidio del perimetro e risposta agli incidenti con tempi contrattuali.",
     "voci": ["Analisi log", "Gestione delle vulnerabilità",
              "Risposta agli incidenti", "Report mensile"]},
    {"titolo": "Postazioni di lavoro",
     "testo": "Fornitura, configurazione e dismissione certificata dei terminali.",
     "voci": ["Imaging standardizzato", "Cifratura disco",
              "Cancellazione certificata", "Reimmisione sul mercato"]},
    {"titolo": "Consulenza architetturale",
     "testo": "Revisione indipendente di progetti esistenti, con piano di correzione.",
     "voci": ["Analisi dello stato", "Scenari alternativi",
              "Analisi dei costi su cinque anni", "Collaudo"]},
]

NUMERI = [
    ("68", "Dipendenti in organico"),
    ("412", "Server in gestione"),
    ("99,98%", "Uptime medio contrattuale"),
    ("16", "Anni di attività"),
    ("3", "Sedi in Italia"),
    ("24/7", "Reperibilità notturna"),
]

TEAM = [
    ("Elena Ruggeri", "Amministratrice delegata",
     "Ingegneria delle telecomunicazioni, dodici anni nella gestione di reti industriali "
     "prima di fondare l'azienda."),
    ("Davide Contini", "Direttore tecnico",
     "Responsabile delle sale macchine dal 2012. Ha progettato il passaggio al "
     "free-cooling."),
    ("Sara Neri", "Responsabile sicurezza",
     "Guida il team di presidio del perimetro e il processo di risposta agli incidenti."),
    ("Marco Fabbri", "Responsabile qualità e conformità",
     "Cura gli audit degli organismi di certificazione e il sistema documentale."),
]

SOSTENIBILITA = [
    ("100%", "Energia da fonti rinnovabili certificate"),
    ("8 mesi", "Raffreddamento a free-cooling all'anno"),
    ("94%", "Hardware dismesso riciclato o reimmesso"),
    ("0", "Rifiuti del sito inviati in discarica"),
    ("-38%", "Emissioni Scope 1 e 2 dal 2021"),
]

CERTIFICAZIONI = [
    ("ISO 9001:2015", "Sistema di gestione per la qualità", 2018),
    ("ISO/IEC 27001:2022", "Sicurezza delle informazioni", 2020),
    ("ISO 14001:2015", "Sistema di gestione ambientale", 2019),
    ("ISO 45001:2018", "Salute e sicurezza dei lavoratori", 2021),
    ("SOC 2 Type II", "Controlli sui servizi erogati", 2023),
]

SEDI = [
    ("Modena", "Sede legale e data center", "Via dei Cantieri 14", "Italia"),
    ("Bologna", "Ufficio tecnico", "Via del Borgo 8", "Italia"),
    ("Torino", "Ufficio commerciale", "Corso Vercelli 112", "Italia"),
    ("Lugano", "Filiale estera", "Via Cantonale 21", "Svizzera"),
]

BENEFIT = [
    "Buoni pasto da 8 € per giornata lavorativa",
    "Quaranta ore annue di formazione pagata in orario di lavoro",
    "Integrazione al congedo parentale per sei mesi",
    "Polizza sanitaria integrativa per il nucleo familiare",
    "Turni notturni retribuiti con maggiorazione del 30%",
    "Rimborso integrale dell'abbonamento al trasporto pubblico",
]

POSIZIONI = [
    ("Tecnico di rete junior", "Modena", "Configurazione switch e documentazione"),
    ("Sistemista Linux", "Modena", "Gestione server e automazione dei riavvii"),
    ("Analista sicurezza", "Bologna", "Analisi log e gestione delle vulnerabilità"),
    ("Addetto commerciale", "Torino", "Gestione gare e rapporti con la PA"),
]

FAQ = [
    ("Quanto dura il colloquio tecnico?",
     "Due ore, in presenza o da remoto, con un caso reale semplificato."),
    ("È richiesta la laurea?",
     "No. Contano le competenze dimostrate nel colloquio tecnico."),
    ("Si lavora nei festivi?",
     "Solo per reperibilità, coperta a turni e retribuita a parte."),
    ("Come gestite il lavoro da remoto?",
     "Due giorni a settimana, con obbligo di presenza per le attività in sala macchine."),
    ("Che strumenti fornite?",
     "Dotazione completa, a scelta tra le due piattaforme supportate."),
    ("Ci sono stage?",
     "Sì, sei mesi con rimborso spese e affiancamento a un tecnico senior."),
]


def dati_profilo():
    return {
        "numeri": NUMERI,
        "storia": STORIA,
        "valori": VALORI,
        "servizi": SERVIZI,
        "team": TEAM,
        "sostenibilita": SOSTENIBILITA,
        "certificazioni": CERTIFICAZIONI,
        "sedi": SEDI,
        "benefit": BENEFIT,
        "posizioni": POSIZIONI,
        "faq": FAQ,
    }