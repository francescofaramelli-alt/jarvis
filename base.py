import json
import os
import datetime
from pathlib import Path

try:
    import ollama
except Exception:
    ollama = None

# RADICE: dove sta il programma. CASA: dove stanno i dati dell'utente (config, memoria, chiavi).
# Installato per altri utenti: JARVIS_CASA punta a %APPDATA%\Jarvis, cosi' un aggiornamento non cancella nulla.
RADICE = Path(__file__).parent
CASA = Path(os.environ.get("JARVIS_CASA") or RADICE)
CASA.mkdir(parents=True, exist_ok=True)
DATI = CASA / "dati"
DATI.mkdir(exist_ok=True)
FILE_CONFIG = CASA / "config.json"

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]

# Impostazioni di partenza per un nuovo utente (nessun dato personale, nessuna chiave)
PREDEFINITE = {
    "modello": "llama3.2", "musica": "", "voce": "it-IT-IsabellaNeural", "account_email": [], "usa_outlook": False,
    "google_ical": [], "ai_chiavi": {}, "briefing_automatico": True, "briefing_notizie": True, "whatsapp": False,
    "ascolto_sempre": False, "whatsapp_avvisi": False, "agenda_conflitti": True, "agenda_pranzo": True, "agenda_anticipo": 10,
    "agenda_inizio": 9, "agenda_fine": 18, "citta": "", "sentinel_avvisi": True, "mail_avvisi": "tutte",
    "mail_importanti": [], "proxy_url": "", "proxy_chiave": "",
}

# Due edizioni: "prime" (la tua, con Spotify) e "distribuzione" (installata dall'installer, musica su YouTube)
EDIZIONE = "distribuzione" if (RADICE / "installato.flag").exists() else "prime"

def python_cli():
    """Il python.exe (con console) accanto a pythonw.exe: con pythonw pip non ha dove scrivere e si ferma con errore 2."""
    import sys
    e = sys.executable
    if e.lower().endswith("pythonw.exe"):
        c = e[:-len("pythonw.exe")] + "python.exe"
        import os
        if os.path.exists(c):
            return c
    return e


NUOVO_UTENTE = not FILE_CONFIG.exists()
if NUOVO_UTENTE:
    FILE_CONFIG.write_text(json.dumps(PREDEFINITE, ensure_ascii=False, indent=2), encoding="utf-8")

with open(FILE_CONFIG, encoding="utf-8-sig") as f:
    CONFIG = json.load(f)
for _k, _v in PREDEFINITE.items():
    CONFIG.setdefault(_k, _v)
if EDIZIONE == "distribuzione":
    CONFIG["musica"] = "youtube"


def data_testo(dt=None):
    dt = dt or datetime.datetime.now()
    return f"{GIORNI[dt.weekday()]} {dt.day} {MESI[dt.month - 1]} {dt.year}, ore {dt:%H:%M}"


def chiedi_llm(messaggi, come_json=False):
    """Interroga il modello locale. Restituisce None se Ollama non c'e' o non risponde."""
    if ollama is None:
        return None
    try:
        r = ollama.chat(model=CONFIG["modello"], messages=messaggi,
                        format="json" if come_json else None, keep_alive="30m")
        return r["message"]["content"].strip()
    except Exception as e:
        print("(errore Ollama:", e, ")")
        return None
