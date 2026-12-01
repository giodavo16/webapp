import os
import DB_tool

def assegna_immagine_default():
    # Percorso dell'immagine logo già presente nel progetto
    percorso_file = "static/img/logo.svg"
    
    if not os.path.exists(percorso_file):
        print(f"File non trovato: {percorso_file}")
        return

    with open(percorso_file, "rb") as f:
        dati_immagine = f.read()

    # 1. Salva l'immagine nel database (usiamo utente_id = 1 come riferimento)
    immagine_id = DB_tool.salva_immagine(
        nome_file="logo_default.svg", 
        mime="image/svg+xml", 
        dati=dati_immagine, 
        utente_id=1
    )
    
    print(f"Immagine predefinita caricata con successo (ID: {immagine_id}).")

    # 2. Aggiorna tutti i prodotti che hanno immagine_id a NULL o vuota
    with DB_tool.connetti() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE prodotti SET immagine_id = %s WHERE immagine_id IS NULL",
                (immagine_id,)
            )
            conn.commit()
            print(f"Fatto! Aggiornati {cur.rowcount} prodotti con l'immagine predefinita.")

if __name__ == "__main__":
    assegna_immagine_default()