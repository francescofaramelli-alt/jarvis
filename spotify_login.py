"""Collega Jarvis al tuo Spotify (una volta sola). I dati restano sul tuo PC."""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import base
DATI = base.DATI
FILE = DATI / "spotify.json"
REDIRECT = "http://127.0.0.1:8888/callback"
SCOPE = ("user-modify-playback-state user-read-playback-state user-read-currently-playing streaming user-read-email user-read-private "
         "playlist-read-private playlist-read-collaborative playlist-modify-private playlist-modify-public user-library-read user-library-modify")

client_id = ""
try:
    client_id = json.loads(FILE.read_text(encoding="utf-8")).get("client_id", "")
except Exception:
    pass
nuovo = input(f"Incolla il Client ID di Spotify{' (Invio per tenere quello salvato)' if client_id else ''}: ").strip()
client_id = (nuovo or client_id).strip().strip("\"'")
print(f"Client ID letto: {len(client_id)} caratteri, inizia con {client_id[:4]}...")
if not re.fullmatch(r"[0-9a-f]{32}", client_id):
    raise SystemExit("Il Client ID di Spotify e' fatto da 32 tra lettere e numeri (senza spazi). "
                     "Riprova copiandolo dalla pagina Settings della tua app, riga 'Client ID' (non 'Client secret').")

verifier = secrets.token_urlsafe(64)[:100]
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
stato = secrets.token_urlsafe(16)
risultato = {}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if not self.path.startswith("/callback"):
            self.send_response(404); self.end_headers(); return
        risultato.update({k: v[0] for k, v in q.items()})
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<h2>Fatto! Puoi chiudere questa pagina e tornare a Jarvis.</h2>".encode("utf-8"))

    def log_message(self, *a):
        pass


server = HTTPServer(("127.0.0.1", 8888), H)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
    "response_type": "code", "client_id": client_id, "scope": SCOPE, "redirect_uri": REDIRECT,
    "code_challenge_method": "S256", "code_challenge": challenge, "state": stato})
print("\nSi apre il browser: accedi a Spotify e premi 'Accetta'...")
webbrowser.open(url)
for _ in range(240):
    if risultato:
        break
    time.sleep(0.5)
server.shutdown()
if risultato.get("state") != stato or "code" not in risultato:
    raise SystemExit("Collegamento non riuscito: " + risultato.get("error", "nessuna risposta"))
corpo = urllib.parse.urlencode({"grant_type": "authorization_code", "code": risultato["code"],
                                "redirect_uri": REDIRECT, "client_id": client_id,
                                "code_verifier": verifier}).encode()
try:
    with urllib.request.urlopen(urllib.request.Request("https://accounts.spotify.com/api/token", data=corpo,
                                headers={"Content-Type": "application/x-www-form-urlencoded"}), timeout=20) as r:
        t = json.loads(r.read().decode())
except Exception as e:
    raise SystemExit(f"Spotify ha rifiutato lo scambio: {e}")
FILE.write_text(json.dumps({"client_id": client_id, "access_token": t["access_token"],
                            "refresh_token": t["refresh_token"], "scope": t.get("scope", SCOPE),
                            "scadenza": time.time() + int(t.get("expires_in", 3600))}), encoding="utf-8")
print("Collegato a Spotify. Ora puoi chiudere questa finestra.")
