import asyncio
import ctypes
import hashlib
import os
import queue
import re
import tempfile
import threading
import time

import pyttsx3
import speech_recognition as sr

import base
import eventi

try:
    import edge_tts
except ImportError:
    edge_tts = None
try:
    import pythoncom
except ImportError:
    pythoncom = None

STATO = {"silenzioso": False, "parlando": False, "interrompi": False,
         "ultimo_parlato": 0.0, "finestra_fino": 0.0}
PAROLE_STOP = r"\b(basta|stop|fermati|ferma|zitto|silenzio)\b"
_blocco = threading.Lock()
CACHE = base.DATI / "voce_cache"
CACHE.mkdir(exist_ok=True)


def _mci(comando):
    return ctypes.windll.winmm.mciSendStringW(comando, None, 0, None)


def _riproduci(percorso):
    """Riproduce un file audio, interrompibile."""
    _mci(f'open "{percorso}" type mpegvideo alias jvoce')
    _mci("play jvoce")
    buf = ctypes.create_unicode_buffer(64)
    time.sleep(0.05)
    while True:
        ctypes.windll.winmm.mciSendStringW("status jvoce mode", buf, 63, None)
        if buf.value != "playing" or STATO["interrompi"]:
            break
        time.sleep(0.05)
    _mci("stop jvoce")
    _mci("close jvoce")


def _sintetizza(testo, percorso):
    voce_nome = base.CONFIG.get("voce", "it-IT-IsabellaNeural")
    ultimo = None
    for _ in range(3):
        try:
            asyncio.run(asyncio.wait_for(edge_tts.Communicate(testo, voce_nome).save(percorso), 3.0 + len(testo) / 60))
            if os.path.exists(percorso) and os.path.getsize(percorso) > 0:
                return True
        except Exception as e:
            ultimo = e
            print(f"[voce] tentativo fallito: {e}")
        try:
            os.remove(percorso)
        except OSError:
            pass
    print("(voce online non disponibile:", ultimo, ")")
    return False


def _dividi(testo):
    frasi = re.split(r"(?<=[.!?;:])\s+", testo.strip())
    pezzi, corrente = [], ""
    for f in frasi:
        corrente = (corrente + " " + f).strip()
        if len(corrente) >= 50:
            pezzi.append(corrente)
            corrente = ""
    if corrente:
        pezzi.append(corrente)
    return _spezza(pezzi or [testo])


def _percorso(pezzo):
    if len(pezzo) <= 60:
        nome = hashlib.md5((base.CONFIG.get("voce", "") + pezzo).encode("utf-8")).hexdigest()
        return str(CACHE / (nome + ".mp3")), True
    return os.path.join(tempfile.gettempdir(), f"jarvis_{time.time_ns()}.mp3"), False


def _parla_windows(testo):
    """Voce di Windows (Elsa), funziona anche offline."""
    try:
        if pythoncom:
            pythoncom.CoInitialize()
        motore = pyttsx3.init()
        for v in motore.getProperty("voices"):
            n = (v.name or "").lower()
            i = (v.id or "").lower()
            if "elsa" in n or "ital" in n or "it-it" in i or "itit" in i:
                motore.setProperty("voice", v.id)
                break
        motore.setProperty("rate", 180)
        for pezzo in _dividi(testo):
            if STATO["interrompi"]:
                break
            motore.say(pezzo)
            motore.runAndWait()
        motore.stop()
    except Exception as e:
        print("(errore voce:", e, ")")


def _parla_online(testo):
    pezzi = _dividi(testo)
    coda = queue.Queue()

    def produttore():
        for i, pezzo in enumerate(pezzi):
            if STATO["interrompi"]:
                break
            percorso, in_cache = _percorso(pezzo)
            if not (in_cache and os.path.exists(percorso)):
                if not _sintetizza(pezzo, percorso):
                    coda.put(("ERR", i, False))
                    return
            coda.put((percorso, i, in_cache))
        coda.put(None)

    threading.Thread(target=produttore, daemon=True).start()
    while True:
        item = coda.get()
        if item is None:
            return
        percorso, i, in_cache = item
        if percorso == "ERR":
            _parla_windows(" ".join(pezzi[i:]))
            return
        if STATO["interrompi"]:
            return
        _riproduci(percorso)
        if not in_cache:
            try:
                os.remove(percorso)
            except OSError:
                pass


def parla(testo, voce_nome=None):
    print("Jarvis:", testo)
    eventi.emetti("jarvis", testo=testo)
    if STATO["silenzioso"]:
        return
    pulito = testo if voce_nome else _numeri_in_parole(testo)
    pulito = re.sub(r"https?://\S+", " ", pulito)
    pulito = re.sub(r"[*#_`]", "", pulito)
    with _blocco:
        STATO["interrompi"] = False
        STATO["parlando"] = True
        eventi.emetti("stato", stato="parla")
        salvata = base.CONFIG.get("voce")
        if voce_nome:
            base.CONFIG["voce"] = voce_nome  # voce nella lingua del testo (traduzioni)
        try:
            if edge_tts is None:
                _parla_windows(pulito)
            else:
                _parla_online(pulito)
        finally:
            if voce_nome:
                base.CONFIG["voce"] = salvata
            STATO["parlando"] = False
            eventi.emetti("stato", stato="ascolto")
            STATO["ultimo_parlato"] = time.time()
            if STATO["interrompi"]:
                print("[voce] lettura interrotta")
            if STATO.get("chiudi_sessione"):
                STATO["chiudi_sessione"] = False
                STATO["finestra_fino"] = 0
            else:
                STATO["finestra_fino"] = time.time() + base.CONFIG.get("sessione_secondi", 45)


def ascolta_continuo(coda, nomi):
    """Ascolta sempre. Accetta una frase se contiene 'Jarvis' o se parli entro
    la sessione aperta. Mentre Jarvis parla ascolta solo le parole di stop."""
    r = sr.Recognizer()
    r.pause_threshold = 1.3
    while True:
        try:
            with sr.Microphone() as fonte:
                time.sleep(0.6)
                while STATO["parlando"]:
                    time.sleep(0.1)
                time.sleep(1.5)
                r.adjust_for_ambient_noise(fonte, duration=1.5)
                r.dynamic_energy_threshold = False
                r.energy_threshold = min(max(r.energy_threshold * 1.5, 35), 150)
                print(f"[mic] soglia fissa: {r.energy_threshold:.0f}")
                stava_parlando = False
                while True:
                    if STATO["parlando"]:
                        stava_parlando = True
                        try:
                            audio = r.listen(fonte, timeout=2, phrase_time_limit=3)
                        except sr.WaitTimeoutError:
                            continue
                        try:
                            frase = r.recognize_google(audio, language="it-IT").lower()
                        except (sr.UnknownValueError, sr.RequestError):
                            continue
                        if len(frase.split()) <= 3 and re.search(PAROLE_STOP, frase):
                            STATO["interrompi"] = True
                            print("[mic] interruzione richiesta:", frase)
                        continue
                    if stava_parlando:
                        stava_parlando = False
                        time.sleep(0.3)
                        try:
                            fonte.stream.pyaudio_stream.read(
                                fonte.stream.pyaudio_stream.get_read_available(),
                                exception_on_overflow=False)
                        except Exception:
                            pass
                    inizio = time.time()
                    audio = r.listen(fonte, phrase_time_limit=6)
                    if STATO["parlando"] or STATO["ultimo_parlato"] > inizio - 0.4:
                        continue
                    try:
                        frase = r.recognize_google(audio, language="it-IT").lower()
                    except sr.UnknownValueError:
                        print("[mic] registrato ma non capito")
                        continue
                    except sr.RequestError:
                        print("(riconoscimento vocale: nessuna connessione)")
                        continue
                    print("Tu (voce):", frase)
                    nome = next((n for n in nomi if n in frase), None)
                    if nome:
                        comando = frase.split(nome, 1)[1].strip(" ,.")
                        eventi.emetti("utente", testo=comando or frase)
                        coda.put(comando or "__chiamata__")
                    elif time.time() < STATO["finestra_fino"]:
                        eventi.emetti("utente", testo=frase)
                        coda.put(frase)
        except Exception as e:
            print("(errore microfono:", e, ") riprovo tra 3 secondi")
            time.sleep(3)


def prepara_voce():
    """In background: scalda la connessione e salva le frasi piu' usate."""
    if edge_tts is None:
        return
    frasi = ["Dimmi pure.", "A presto.", "Fatto.", "Non ho capito.", "Va bene.",
             "Perfetto, torno a parlare.", "Non hai email non lette."]
    for frase in frasi:
        for pezzo in _dividi(frase):
            percorso, in_cache = _percorso(pezzo)
            if in_cache and not os.path.exists(percorso):
                _sintetizza(pezzo, percorso)


def _numeri_in_parole(t):
    try:
        from num2words import num2words
    except ImportError:
        return t

    def ore(m):
        h, mi = int(m.group(1)), int(m.group(2))
        s = num2words(h, lang="it")
        return s if mi == 0 else s + " e " + num2words(mi, lang="it")

    def decimale(m):
        dec = m.group(2)
        zeri = "zero " * (len(dec) - len(dec.lstrip("0")))
        return num2words(int(m.group(1)), lang="it") + " virgola " + zeri + (num2words(int(dec), lang="it") if int(dec) else "")

    t = t.replace("%", " per cento").replace("\u20ac", " euro")
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", ore, t)
    t = re.sub(r"\b(\d+),(\d{1,3})\b", decimale, t)
    t = re.sub(r"\be 00\b", "in punto", t)
    return re.sub(r"\d+", lambda m: num2words(int(m.group()), lang="it"), t)



def _spezza(pezzi, massimo=180):
    risultato = []
    for p in pezzi:
        while len(p) > massimo:
            taglio = p.rfind(" ", 0, massimo)
            if taglio <= 0:
                taglio = massimo
            risultato.append(p[:taglio].strip())
            p = p[taglio:].strip()
        if p:
            risultato.append(p)
    return risultato
