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

STATO = {"ascolto_off": False, "silenzioso": False, "parlando": False, "interrompi": False,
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


def _taglia_coda(percorso):
    """Edge-tts aggiunge quasi un secondo di silenzio in fondo a ogni audio: e' la pausa 'forzata' tra un pezzo e l'altro.
    Il formato e' fisso (mp3 24 kHz, 48 kbps: frame da 144 byte = 24 ms), quindi tolgo 31 frame interi (744 ms) e ne restano circa 150 di respiro."""
    try:
        n = os.path.getsize(percorso)
        if n > 9000:
            with open(percorso, "rb") as f:
                dati = f.read()
            if dati[:2] == b"\xff\xf3" or dati[:3] == b"ID3" or dati[:1] == b"\xff":
                with open(percorso, "wb") as f:
                    f.write(dati[:n - 31 * 144])
    except Exception as e:
        print("(taglio coda:", e, ")")


def _sintetizza(testo, percorso, voce_forzata=None, velocita_forzata=None, tono_forzato=None):
    voce_nome = voce_forzata or base.CONFIG.get("voce", "it-IT-IsabellaNeural")
    velocita = str(velocita_forzata or base.CONFIG.get("voce_velocita", "+4%"))
    if not re.fullmatch(r"[+-]\d{1,2}%", velocita):
        velocita = "+0%"
    tono = str(tono_forzato or base.CONFIG.get("voce_tono", "+0Hz"))
    if not re.fullmatch(r"[+-]\d{1,2}Hz", tono):
        tono = "+0Hz"
    ultimo = None
    for _ in range(3):
        try:
            asyncio.run(asyncio.wait_for(edge_tts.Communicate(testo, voce_nome, rate=velocita, pitch=tono).save(percorso), 3.0 + len(testo) / 60))
            if os.path.exists(percorso) and os.path.getsize(percorso) > 0:
                _taglia_coda(percorso)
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
    """Pochi pezzi e solo a fine frase: ogni pezzo e' un audio a se' (intonazione e pausa nuove), quindi tagliare a meta' frase o dopo i due punti suona spezzato.
    Il primo pezzo e' breve (per partire presto), gli altri piu' lunghi."""
    frasi = re.split(r"(?<=[.!?…])\s+|\n+", testo.strip())
    pezzi, corrente = [], ""
    for f in frasi:
        corrente = (corrente + " " + f).strip()
        if len(corrente) >= (70 if not pezzi else 240):
            pezzi.append(corrente)
            corrente = ""
    if corrente:
        pezzi.append(corrente)
    return _spezza(pezzi or [testo], 420)


# Come si leggono davvero le parole inglesi piu' comuni (la voce italiana le legge "all'italiana")
LESSICO = [(r"\bhey\b", "ei"), (r"\bspotify\b", "Spotifài"), (r"\bwhats ?app\b", "Uotsàp"), (r"\boutlook\b", "Àutluk"), (r"\bgmail\b", "Gimeil"),
           (r"\be-?mail\b", "imeil"), (r"\byoutube\b", "Iutùb"), (r"\bgoogle\b", "Gùgol"), (r"\bexcel\b", "Eccel"), (r"\bword\b", "Uord"),
           (r"\bpower ?point\b", "Pauerpoint"), (r"\bwindows\b", "Uindous"), (r"\bwi-?fi\b", "Uaifai"), (r"\bbluetooth\b", "Blutùf"),
           (r"\bdownload\b", "daunlòd"), (r"\bupload\b", "aplòd"), (r"\bonline\b", "onlàin"), (r"\boffline\b", "offlàin"), (r"\bcloudflare\b", "Clàudflèr"),
           (r"\btailscale\b", "Tèilschèil"), (r"\binstagram\b", "Instagram"), (r"\bfacebook\b", "Fèisbuc"), (r"\bchatgpt\b", "Ciat gi pi ti"),
           (r"\bgemini\b", "Gèmini"), (r"\bgithub\b", "Ghitàb"), (r"\bnetflix\b", "Nèt-flix"), (r"\bamazon\b", "Àmazon"), (r"\bzoom\b", "zum"),
           (r"\bpdf\b", "pi di èffe"), (r"\bwhatsapp\b", "Uotsàp"), (r"\bsmartphone\b", "smartfon"), (r"\bjarvis\b", "Giàrvis"),
           (r"\bdesktop\b", "dèsktop"), (r"\bbackup\b", "bècap"), (r"\bwebcam\b", "uèbcam"), (r"\bplaylist\b", "plèilist"),
           (r"\bhttps?\b", "acca ti ti pi")]
_ENG = set("""the you your and of to for with not this that what when where why how love baby night day time heart world life hello good bad never always just
like dont don't cant can't will let know say feel down back home girl boy man light dream dreams fire rain sun moon sky blue black white red rock roll
song music play take make get got want need then than does did have has had they she them him her our their his girls boys people money city town
street road river sea ocean mountain angel devil god queen king lady shine shining stand stay sleep cry cried crying dance dancing under over
again away forever tonight tomorrow yesterday summer winter city lights wild free fly flying give gonna wanna gotta going up oh yeah everybody everything nothing
something without together alone only every after before think thinking wish hope hold holding run running walk walking long short big little small old new young dark
paradise stone stones thunder storm hurricane killer beat sweet sugar honey candy crazy lonely crying baby's lovin loving living being feeling heaven hell
mine yours ours is are was were am be been do""".split())


def _pronuncia(t):
    for rx, r in LESSICO:
        t = re.sub(rx, r, t, flags=re.I)
    return t


def _voce_inglese():
    v = base.CONFIG.get("voce", "")
    return "en-GB-RyanNeural" if "Diego" in v or "Giuseppe" in v else "en-GB-SoniaNeural"


def _dividi_lingue(testo):
    """Separa i passaggi in inglese (titoli di canzoni, frasi) da quelli in italiano: ognuno con la voce giusta."""
    if "en-" in str(base.CONFIG.get("voce", "")):
        return [(None, p) for p in _dividi(testo)]
    parole = re.findall(r"\S+\s*", testo)
    inglese = [re.sub(r"[^a-z']", "", p.lower()) in _ENG for p in parole]
    segmenti, i = [], 0
    while i < len(parole):
        if inglese[i]:
            j = i
            while j < len(parole) and (inglese[j] or (j > i and re.match(r"[A-Z][a-z']+[,.!?]?\s*$", parole[j]) and j + 1 < len(parole) and inglese[j + 1])):
                j += 1
            if j - i >= 2:
                segmenti.append(("en", "".join(parole[i:j]).strip()))
                i = j
                continue
        segmenti.append(("it", parole[i]))
        i += 1
    uniti = []
    for lang, s in segmenti:
        if uniti and uniti[-1][0] == lang:
            uniti[-1][1] += (" " if lang == "it" and not uniti[-1][1].endswith(" ") else " ") + s if lang == "en" else s
        else:
            uniti.append([lang, s])
    out = []
    for lang, s in uniti:
        s = s.strip()
        if not s:
            continue
        if lang == "en":
            out.append((_voce_inglese(), s))
        else:
            try:
                import lessico_en
                s = lessico_en.applica(s)  # parole inglesi sparse: pronuncia corretta
            except Exception:
                pass
            out += [(None, p) for p in _dividi(s)]
    return out or [(None, testo)]


def _percorso(pezzo, voce=None):
    if len(pezzo) <= 60:
        nome = hashlib.md5(("t2" + (voce or base.CONFIG.get("voce", "")) + base.CONFIG.get("voce_velocita", "+4%") + base.CONFIG.get("voce_tono", "+0Hz") + pezzo).encode("utf-8")).hexdigest()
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
    pezzi_v = _dividi_lingue(testo)          # [(voce o None, testo)]
    pezzi = [p for _v, p in pezzi_v]
    coda = queue.Queue()

    def produttore():
        for i, (vox, pezzo) in enumerate(pezzi_v):
            if STATO["interrompi"]:
                break
            percorso, in_cache = _percorso(pezzo, vox)
            if not (in_cache and os.path.exists(percorso)):
                if not _sintetizza(pezzo, percorso, vox):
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
        if STATO.get("t_frase"):
            print(f"[tempi] dalla tua frase alla prima parola: {time.time() - STATO.pop('t_frase'):.1f}s")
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


def parla(testo, voce_nome=None, mostra=True):
    if mostra:
        print("Jarvis:", testo)
        eventi.emetti("jarvis", testo=testo)
    if STATO["silenzioso"]:
        return
    if voce_nome:
        pulito = testo
    else:
        try:
            import parlato
            pulito = _pronuncia(parlato.prepara(testo))
        except Exception as e:  # se qualcosa va storto leggo come prima
            print("(parlato:", e, ")")
            pulito = _pronuncia(_numeri_in_parole(testo))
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
                STATO["finestra_fino"] = time.time() + base.CONFIG.get("sessione_secondi", 240)


def mp3_per_telefono(testo):
    """La voce di Jarvis (quella scelta nelle Impostazioni, es. Diego) come audio mp3 per il telefono."""
    if edge_tts is None:
        return b""
    try:
        import parlato
        t = _pronuncia(parlato.prepara(testo))
    except Exception:
        t = _pronuncia(_numeri_in_parole(testo))
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"[*#_`]", "", t)
    out = b""
    for vox, pezzo in _dividi_lingue(t):
        cache, in_cache = _percorso(pezzo, vox)
        dati = b""
        if in_cache and os.path.exists(cache):
            try:
                with open(cache, "rb") as f:
                    dati = f.read()
            except OSError:
                dati = b""
        if not dati:
            # file mio, mai quello in cache: il PC puo' star sintetizzando la stessa frase nello stesso momento
            tmp = os.path.join(tempfile.gettempdir(), f"jarvis_tel_{time.time_ns()}.mp3")
            try:
                if not _sintetizza(pezzo, tmp, vox):
                    print("[voce telefono] sintesi fallita per:", pezzo[:50])
                    return b""
                with open(tmp, "rb") as f:
                    dati = f.read()
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        out += dati
    return out


def _amplifica(audio):
    """Microfono basso (voce lontana o poco volume): alzo il volume prima del riconoscimento, senza distorcere."""
    try:
        import audioop
        picco = audioop.max(audio.frame_data, audio.sample_width)
        massimo = (1 << (8 * audio.sample_width - 1)) - 1
        if picco < 50:
            return audio
        g = min(10.0, 0.7 * massimo / picco)
        if g < 1.25:
            return audio
        return sr.AudioData(audioop.mul(audio.frame_data, audio.sample_width, g), audio.sample_rate, audio.sample_width)
    except Exception:
        return audio


def _rms(audio):
    try:
        import audioop
        return audioop.rms(audio.frame_data, audio.sample_width)
    except Exception:
        return 0


def _log(msg):
    """Diario del microfono (dati/mic.log): serve a capire perche' una frase non e' stata presa."""
    try:
        f = base.DATI / "mic.log"
        if f.exists() and f.stat().st_size > 200000:
            f.write_text("", encoding="utf-8")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def _riconosci(r, audio):
    """Il testo piu' probabile tra le alternative del riconoscimento; un secondo tentativo se la rete ha esitato."""
    modo = str(base.CONFIG.get("riconoscimento", "auto"))
    audio = _amplifica(audio)
    if modo != "google":
        try:
            import vosk_it
            t = vosk_it.trascrivi(audio)
        except Exception:
            t = None
        if t:
            return t
        if modo == "offline":
            print("[mic] registrato ma non capito (offline)")
            return None
    for tentativo in (1, 2):
        try:
            ris = r.recognize_google(audio, language="it-IT", show_all=True)
        except sr.UnknownValueError:
            ris = None
        except sr.RequestError:
            if tentativo == 1:
                time.sleep(0.4)
                continue
            print("(riconoscimento vocale: nessuna connessione)")
            return None
        alt = (ris or {}).get("alternative") if isinstance(ris, dict) else None
        if not alt:
            print("[mic] registrato ma non capito")
            _log("registrato ma non capito (durata %.1fs, volume %d)" % (len(audio.frame_data) / (audio.sample_rate * audio.sample_width), _rms(audio)))
            return None
        # preferisco l'alternativa che contiene il nome di Jarvis, altrimenti la prima (la piu' sicura)
        testi = [a.get("transcript", "").lower() for a in alt if a.get("transcript")]
        for x in testi:
            if _nome_simile(x) or any(n in x for n in ("jarvis", "giarvis")):
                return x
        return testi[0] if testi else None
    return None


def _riconosci_breve(r, audio):
    """Per le parole di stop mentre Jarvis parla: prima offline, poi Google (se permesso)."""
    modo = str(base.CONFIG.get("riconoscimento", "auto"))
    audio = _amplifica(audio)
    if modo != "google":
        try:
            import vosk_it
            t = vosk_it.trascrivi(audio)
        except Exception:
            t = None
        if t or modo == "offline":
            return t
    try:
        return r.recognize_google(audio, language="it-IT").lower()
    except (sr.UnknownValueError, sr.RequestError):
        return None


def _nome_simile(frase):
    """Il nome 'Jarvis' sentito storpiato (garvis, jarves, charvis...): restituisce la parola trovata nella frase."""
    import difflib
    for w in re.findall(r"[a-zàèéìòù']+", frase):
        if len(w) >= 5 and difflib.SequenceMatcher(None, w, "jarvis").ratio() >= 0.72:
            return w
    return None


def ascolta_continuo(coda, nomi):
    """Ascolta sempre. Accetta una frase se contiene 'Jarvis' o se parli entro
    la sessione aperta. Mentre Jarvis parla ascolta solo le parole di stop."""
    r = sr.Recognizer()
    r.pause_threshold = float(base.CONFIG.get("pausa_voce", 0.75))  # silenzio che chiude la frase: piu' basso = risponde prima
    r.non_speaking_duration = min(0.45, r.pause_threshold)
    errori = 0
    while True:
        try:
            with sr.Microphone() as fonte:
                errori = 0
                time.sleep(0.6)
                while STATO["parlando"]:
                    time.sleep(0.1)
                time.sleep(1.5)
                r.adjust_for_ambient_noise(fonte, duration=1.5)
                r.dynamic_energy_threshold = False
                r.energy_threshold = min(max(r.energy_threshold * 1.5, 30), 70)
                print(f"[mic] soglia fissa: {r.energy_threshold:.0f}")
                _log(f"soglia fissa {r.energy_threshold:.0f}")
                stava_parlando = False
                while True:
                    if STATO["ascolto_off"]:
                        time.sleep(0.3)  # microfono spento dal tasto ASCOLTO: non ascolto ne' invio nulla
                        continue
                    if STATO["parlando"]:
                        stava_parlando = True
                        try:
                            audio = r.listen(fonte, timeout=2, phrase_time_limit=3)
                        except sr.WaitTimeoutError:
                            continue
                        frase = _riconosci_breve(r, audio)
                        if not frase:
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
                    audio = r.listen(fonte, phrase_time_limit=12)
                    if STATO["parlando"] or STATO["ultimo_parlato"] > inizio - 0.4 or STATO["ascolto_off"]:
                        continue
                    frase = _riconosci(r, audio)
                    if frase is None:
                        continue
                    print("Tu (voce):", frase)
                    STATO["t_frase"] = time.time()
                    nome = next((n for n in nomi if n in frase), None)
                    if not nome:
                        nome = _nome_simile(frase)
                    _log(f"sentito: {frase!r} | nome={'si' if nome else 'no'} | sessione={'aperta' if time.time() < STATO['finestra_fino'] else 'chiusa'} | volume {_rms(audio)}")
                    if STATO.get("riunione") is not None:
                        if not nome and re.search(r"\b(fine|termina\w*|chiudi\w*|finita)\b.{0,15}\briunione\b|\b(fai|prepara)(mi)? il verbale\b", frase):
                            eventi.emetti("utente", testo=frase)
                            coda.put(frase)
                            continue
                        if not nome:
                            STATO["riunione"].append((time.time(), frase))
                            continue
                    if nome:
                        comando = frase.split(nome, 1)[1].strip(" ,.")
                        eventi.emetti("utente", testo=comando or frase)
                        coda.put(comando or "__chiamata__")
                    elif time.time() < STATO["finestra_fino"] or (base.CONFIG.get("ascolto_sempre") and len(frase.split()) >= 2):
                        eventi.emetti("utente", testo=frase)
                        coda.put(frase)
                    else:
                        _log("IGNORATA: sessione chiusa e senza 'Jarvis'")
        except Exception as e:
            errori += 1
            attesa = min(3 * 2 ** min(errori - 1, 5), 120)
            if errori <= 3 or errori % 20 == 0:
                print("(microfono non disponibile:", e, ") riprovo tra", attesa, "secondi")
            time.sleep(attesa)


FRASI_ATTESA = ["Un attimo.", "Vediamo.", "Ci penso io.", "Controllo subito.", "Dammi un secondo.", "Subito.", "Faccio girare le rotelline.", "Un momento, consulto le mie sinapsi."]


def prepara_voce():
    """In background: scalda la connessione e salva le frasi piu' usate."""
    if edge_tts is None:
        return
    frasi = ["Dimmi pure.", "A presto.", "Fatto.", "Non ho capito.", "Va bene.",
             "Perfetto, torno a parlare.", "Non hai email non lette."] + FRASI_ATTESA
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



def _spezza(pezzi, massimo=260):
    risultato = []
    for p in pezzi:
        while len(p) > massimo:
            # frase lunghissima: taglio a una virgola (pausa naturale) il piu' avanti possibile, altrimenti a uno spazio
            taglio = max(p.rfind(", ", int(massimo * 0.5), massimo), p.rfind("; ", int(massimo * 0.5), massimo))
            if taglio > 0:
                taglio += 1
            else:
                taglio = p.rfind(" ", 0, massimo)
            if taglio <= 0:
                taglio = massimo
            risultato.append(p[:taglio].strip())
            p = p[taglio:].strip()
        if p:
            risultato.append(p)
    return risultato


def prova(voce_nome, velocita, tono, testo="Buongiorno. Sono Jarvis, a sua disposizione. Oggi ci sono meno uno gradi, ma i miei sistemi sono perfettamente operativi."):
    """Anteprima della voce con le impostazioni scelte (senza salvarle)."""
    if edge_tts is None:
        return False
    percorso = os.path.join(tempfile.gettempdir(), f"jarvis_prova_{time.time_ns()}.mp3")
    try:
        import parlato
        testo = _pronuncia(parlato.prepara(testo))  # stessa preparazione del parlato vero (Jarvis si legge "Giàrvis")
    except Exception:
        testo = _pronuncia(testo)
    with _blocco:
        STATO["interrompi"] = False
        if _sintetizza(testo, percorso, voce_nome, velocita, tono):
            STATO["parlando"] = True
            eventi.emetti("stato", stato="parla")
            try:
                _riproduci(percorso)
            finally:
                STATO["parlando"] = False
                eventi.emetti("stato", stato="ascolto")
                try:
                    os.remove(percorso)
                except OSError:
                    pass
            return True
    return False
