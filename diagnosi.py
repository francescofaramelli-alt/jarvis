"""Controllo di Jarvis: verifica che tutto il necessario ci sia (librerie, microfono, voce, riconoscimento offline, internet, spazio) e ripara da solo cio' che manca."""
import importlib
import os
import shutil
import subprocess
import sys
import urllib.request

import base

# (nome mostrato, modulo da importare, pacchetto pip, importante?)
LIBRERIE = [
    ("Interfaccia", "webview", "pywebview", True), ("Voce online", "edge_tts", "edge-tts", True), ("Riconoscimento vocale", "speech_recognition", "SpeechRecognition", True),
    ("Microfono (PyAudio)", "pyaudio", "PyAudio", True), ("Riconoscimento offline", "vosk", "vosk", False), ("Ricerca web", "ddgs", "ddgs", False),
    ("Icona nella barra", "pystray", "pystray", False), ("Immagini", "PIL", "Pillow", True), ("Sistema (CPU, RAM)", "psutil", "psutil", False),
    ("Windows e Outlook", "win32com", "pywin32", False), ("Notifiche Windows", "winotify", "winotify", False), ("Calendari", "icalendar", "icalendar", False),
    ("Calendari ripetuti", "recurring_ical_events", "recurring-ical-events", False), ("Notifiche telefono", "pywebpush", "pywebpush", False),
    ("Codice QR", "segno", "segno", False), ("Numeri a parole", "num2words", "num2words", False), ("Excel", "openpyxl", "openpyxl", False),
    ("Word", "docx", "python-docx", False), ("PDF", "pypdf", "pypdf", False),
]


def _ok(nome, ok, dettaglio="", ripara=None):
    return {"nome": nome, "ok": bool(ok), "dettaglio": dettaglio, "ripara": ripara}


def controlla():
    r = []
    v = sys.version.split()[0]
    r.append(_ok("Python", True, f"{v} ({os.path.dirname(sys.executable)})"))
    for nome, modulo, pip, importante in LIBRERIE:
        try:
            importlib.import_module(modulo)
            r.append(_ok(nome, True))
        except Exception as e:
            r.append(_ok(nome, False, ("Manca: " if isinstance(e, ImportError) else "Errore: ") + str(e)[:60] + ("" if importante else " (facoltativo)"), "pip:" + pip))
    try:
        import vosk_it
        r.append(_ok("Modello vocale italiano", vosk_it.disponibile(), "" if vosk_it.disponibile() else "Non scaricato (50 MB)", None if vosk_it.disponibile() else "modello"))
    except Exception as e:
        r.append(_ok("Modello vocale italiano", False, str(e)[:60]))
    try:
        import speech_recognition as sr
        mic = sr.Microphone.list_microphone_names()
        r.append(_ok("Microfono", bool(mic), (mic[0][:40] + (f" (+{len(mic) - 1})" if len(mic) > 1 else "")) if mic else "Nessun microfono trovato: controlla Windows, Impostazioni, Privacy, Microfono"))
    except Exception as e:
        r.append(_ok("Microfono", False, str(e)[:70]))
    try:
        urllib.request.urlopen(urllib.request.Request("https://www.google.com/generate_204", headers={"User-Agent": "Jarvis"}), timeout=5)
        r.append(_ok("Internet", True))
    except Exception as e:
        r.append(_ok("Internet", False, "Non raggiungibile: " + str(e)[:50]))
    try:
        import motore
        n = len([k for k, x in (motore._chiavi() or {}).items() if x])
        r.append(_ok("Intelligenza artificiale", n > 0, f"{n} servizi configurati" if n else "Nessuna chiave: aggiungila in Impostazioni"))
    except Exception as e:
        r.append(_ok("Intelligenza artificiale", False, str(e)[:60]))
    try:
        t = base.DATI / "_prova.tmp"
        t.write_text("x")
        t.unlink()
        liberi = shutil.disk_usage(str(base.DATI)).free / 1e9
        r.append(_ok("Dati e spazio", liberi > 1, f"{liberi:.0f} GB liberi"))
    except Exception as e:
        r.append(_ok("Dati e spazio", False, "Non riesco a scrivere in " + str(base.DATI) + ": " + str(e)[:40]))
    try:
        import spotify
        r.append(_ok("Spotify", True, "collegato" if spotify.collegato() else "non collegato (facoltativo)"))
    except Exception:
        pass
    return r


def ripara():
    """Installa le librerie mancanti con LO STESSO Python con cui gira Jarvis e scarica il modello vocale."""
    fatti, errori = [], []
    for voce in controlla():
        if voce["ok"] or not voce.get("ripara"):
            continue
        try:
            if voce["ripara"].startswith("pip:"):
                pkg = voce["ripara"][4:]
                p = subprocess.run([base.python_cli(), "-m", "pip", "install", "--quiet", pkg], timeout=300, stdin=subprocess.DEVNULL, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if p.returncode != 0:
                    raise RuntimeError((p.stderr or p.stdout or "pip errore")[-200:])
                importlib.invalidate_caches()
                fatti.append(voce["nome"])
            elif voce["ripara"] == "modello":
                import vosk_it
                if vosk_it.scarica():
                    fatti.append(voce["nome"])
                else:
                    errori.append(voce["nome"])
        except Exception as e:
            errori.append(voce["nome"])
            print("(riparazione", voce["nome"], ":", str(e)[:80], ")")
    return {"riparati": fatti, "errori": errori}


def testo():
    r = controlla()
    male = [x for x in r if not x["ok"]]
    if not male:
        return f"Ho controllato tutto: {len(r)} verifiche, tutte a posto."
    return f"Ho controllato: {len(r) - len(male)} cose a posto e {len(male)} da sistemare: " + ", ".join(x["nome"] for x in male[:6]) + ". Apri Impostazioni e premi Controlla e ripara."


NOME = "Controllo"
RX = r"\b(controlla|verifica|diagnostica|diagnosi)\b.{0,25}\b(sistema|tutto|jarvis|programma|installazione|funzion\w+)\b|\bcome stai messo\b|\bhai (dei )?problemi\b"


def riconosce(c):
    import re
    return re.search(RX, c.lower()) is not None


def esegui(c):
    return testo()
