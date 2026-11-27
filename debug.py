import DB_tool
import sicurezza

print("database connesso:", DB_tool._query("SELECT DATABASE() AS db", (), "uno"))

token = sicurezza.genera_token_verifica()
print("token generato:", token[:12], "...")

utente_id = DB_tool.crea_utente(
    "Test Debug",
    "debug@example.it",
    sicurezza.genera_hash("passwordprova"),
    sicurezza.sha256(token),
)
print("id inserito:", utente_id)

print("riga letta:", DB_tool._query(
    "SELECT id, email, is_verified, token_verifica FROM utenti WHERE email = %s",
    ("debug@example.it",), "uno",
))

print("esito verifica:", DB_tool.verifica_utente(sicurezza.sha256(token)))