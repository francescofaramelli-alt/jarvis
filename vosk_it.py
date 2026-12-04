"""Riconoscimento vocale offline con Vosk (gratuito, gira sul PC, senza internet).
Scarica il modello una volta:  py vosk_it.py"""
import json
import re
import sys
import threading
import zipfile
from pathlib import Path

CASA = Path(__file__).resolve().parent
CARTELLA = CASA / "modelli" / "vosk-it"
URL = "https://alphacephei.com/vosk/models/vosk-model-small-it-0.22.zip"
_s = {"modello": None, "provato": False}
_lock = threading.Lock()


def disponibile():
    return (CARTELLA / "am").exists() or (CARTELLA / "conf").exists()


def _carica():
    with _lock:
        if _s["provato"]:
            return _s["modello"]
        _s["provato"] = True
        if not disponibile():
            return None
        try:
            try:
                import vosk  # noqa: F401
            except ImportError:
                # il programma gira con un Python diverso da quello dove l'hai installato: lo installo qui, una volta
                import subprocess
                print("(installo Vosk per questo Python...)")
                import base
                subprocess.run([base.python_cli(), "-m", "pip", "install", "--quiet", "vosk"], timeout=240, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                import importlib
                importlib.invalidate_caches()
            from vosk import Model, SetLogLevel
            SetLogLevel(-1)
            _s["modello"] = Model(str(CARTELLA))
            print("(riconoscimento offline Vosk pronto)")
        except Exception as e:
            print("(Vosk non disponibile:", e, ")")
        return _s["modello"]


def _nome(t):
    """Il modello piccolo non conosce 'Jarvis': lo sente come 'già vis', 'giarvis'... lo rimetto a posto."""
    t = re.sub(r"\b(?:già|gia|giar|jar|char|iar|ciar)\s?(?:vis|viss|vice|bis|biss)\b", "jarvis", t)
    t = re.sub(r"\b(?:giarvis|giarves|jarves|iarvis|garvis|charvis|giarbis|jarbis|iarbis)\b", "jarvis", t)
    return re.sub(r"\s+", " ", t).strip()


def trascrivi(audio):
    """audio: speech_recognition.AudioData. Ritorna il testo (minuscolo) o None."""
    m = _carica()
    if m is None:
        return None
    try:
        from vosk import KaldiRecognizer
        raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
        rec = KaldiRecognizer(m, 16000)
        rec.AcceptWaveform(raw)
        t = json.loads(rec.FinalResult()).get("text", "").strip().lower()
        return _nome(t) or None
    except Exception as e:
        print("(Vosk:", e, ")")
        return None


def trascrivi_pcm(raw):
    """raw: audio grezzo 16 kHz, 16 bit, mono (dal telefono). Ritorna il testo o None."""
    m = _carica()
    if m is None or not raw:
        return None
    try:
        from vosk import KaldiRecognizer
        rec = KaldiRecognizer(m, 16000)
        rec.AcceptWaveform(bytes(raw))
        return _nome(json.loads(rec.FinalResult()).get("text", "").strip().lower()) or None
    except Exception as e:
        print("(Vosk telefono:", e, ")")
        return None


def scarica():
    import shutil
    import urllib.request
    CARTELLA.parent.mkdir(exist_ok=True)
    zp = CARTELLA.parent / "vosk-it.zip"
    print("Scarico il modello italiano (circa 50 MB)...")
    urllib.request.urlretrieve(URL, zp)
    print("Scompatto...")
    with zipfile.ZipFile(zp) as z:
        z.extractall(CARTELLA.parent)
    interna = next((p for p in CARTELLA.parent.iterdir() if p.is_dir() and p.name.startswith("vosk-model")), None)
    if interna is None:
        print("Modello non trovato nello zip.")
        return False
    if CARTELLA.exists():
        shutil.rmtree(CARTELLA)
    interna.rename(CARTELLA)
    zp.unlink(missing_ok=True)
    print("Fatto. Riavvia Jarvis.")
    return True


if __name__ == "__main__":
    sys.exit(0 if scarica() else 1)
