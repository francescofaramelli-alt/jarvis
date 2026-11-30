"""Motore AI: prova le intelligenze gratuite in ordine e passa alla successiva se una e' esaurita."""
import json
import re
import time
import urllib.error
import urllib.request

import base
import eventi
import memoria

# nome, indirizzo compatibile OpenAI, modelli preferiti (il primo disponibile viene usato)
MOTORI = [
    {"id": "gemini", "nome": "GEMINI", "url": "https://generativelanguage.googleapis.com/v1beta/openai",
     "pref": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite"]},
    {"id": "openrouter", "nome": "OPENROUTER", "url": "https://openrouter.ai/api/v1",
     "pref": ["openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free"]},
    {"id": "cohere", "nome": "COHERE", "url": "https://api.cohere.ai/compatibility/v1",
     "pref": ["command-a-03-2025", "command-r-plus", "command-r7b"]},
]

_stato = {m["id"]: {"fino": 0.0, "errori": 0, "modello": None, "nota": ""} for m in MOTORI}
try:
    for _k, _v in json.loads(MEMORIA.read_text(encoding="utf-8")).items():
        if _k in _stato:
            _stato[_k]["modello"] = _v
except Exception:
    pass
_corrente = {"nome": None, "modello": ""}
_ultimo = {}


def _chiavi():
    try:
        with open(base.FILE_CONFIG, encoding="utf-8-sig") as f:
            return json.load(f).get("ai_chiavi", {}) or {}
    except Exception:
        return {}


def _richiesta(url, chiave, corpo=None, timeout=25):
    intest = {"Authorization": "Bearer " + chiave, "User-Agent": "Jarvis/1.0", "Content-Type": "application/json"}
    if "anthropic.com" in url:
        intest.update({"x-api-key": chiave, "anthropic-version": "2023-06-01"})
    dati = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dati, headers=intest)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


_morti = set()
_lenti = {}  # modello -> fino a quando lo salto (sovraccarico)
MEMORIA = base.DATI / "ai_modelli.json"
ESCLUDI = re.compile(r"image|tts|audio|embed|live|native|robotics|computer|vision|guard|moderation", re.I)


def _candidati(m, chiave):
    """Modelli adatti, dal migliore: usati uno dopo l'altro se uno e' sovraccarico."""
    forzato = (base.CONFIG.get("ai_modelli") or {}).get(m["id"])
    if forzato:
        return [forzato]
    try:
        elenco = [x["id"] for x in _richiesta(m["url"] + "/models", chiave, timeout=10).get("data", [])]
        elenco = [x for x in elenco if not ESCLUDI.search(x)]
        if m["id"] == "openrouter":
            elenco = [x for x in elenco if x.endswith(":free")]
        if m["id"] == "gemini":
            # tutti i modelli "flash": i piu' recenti per primi (Google ritira presto i vecchi)
            def versione(x):
                v = re.search(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?$", x)
                return (float(v.group(1)), 0 if v.group(2) else 1) if v else None
            ok = [x for x in elenco if versione(x) and x not in _morti]
            ok.sort(key=versione, reverse=True)
            if ok:
                return ok[:5]
        risultato = []
        for p in m["pref"]:
            for x in sorted((y for y in elenco if p in y), key=len):
                if x not in risultato:
                    risultato.append(x)
        if m["id"] == "openrouter":
            risultato += [x for x in elenco if x not in risultato][:3]
        if risultato:
            return risultato[:4]
    except Exception as e:
        print(f"({m['nome']}: elenco modelli non letto: {e})")
    return list(m["pref"])


def _pausa(m, secondi, nota):
    s = _stato[m["id"]]
    s["errori"] += 1
    s["fino"] = time.time() + min(secondi * s["errori"], 1800)
    s["nota"] = nota


def _una_volta(m, chiave, modello, messaggi, token=400):
    corpo = {"model": modello.replace("models/", "", 1), "messages": messaggi}
    if m["id"] == "openai":
        corpo["max_completion_tokens"] = max(600, token)
    else:
        corpo.update({"temperature": 0.6, "max_tokens": token})
    extra = {}
    if m["id"] == "gemini":
        extra = {"reasoning_effort": "low"}
    for prova in (extra, {}):
        try:
            r = _richiesta(m["url"] + "/chat/completions", chiave, dict(corpo, **prova), timeout=25 if token <= 800 else 75)
            testo = (r["choices"][0]["message"].get("content") or "").strip()
            testo = re.sub(r"<think>.*?</think>", "", testo, flags=re.S).strip()
            if not testo:
                raise ValueError("risposta vuota")
            return testo
        except urllib.error.HTTPError as e:
            if e.code == 400 and prova:
                continue  # riprova senza i parametri extra
            raise
    raise RuntimeError("nessuna risposta")


def _tentativo(m, chiave, messaggi, token=400):
    """Prova i modelli del servizio uno dopo l'altro; usa quello che risponde."""
    s = _stato[m["id"]]
    ultimo = None
    prove = ([s["modello"]] if s["modello"] else []) + _candidati(m, chiave)
    viste = []
    for x in prove:
        if x not in viste and _lenti.get(x, 0) < time.time():
            viste.append(x)
    for modello in viste or prove[:1]:
        try:
            testo = _una_volta(m, chiave, modello, messaggi, token)
            s["modello"], s["errori"], s["nota"] = modello, 0, ""
            try:
                MEMORIA.write_text(json.dumps({k: v["modello"] for k, v in _stato.items() if v["modello"]}), encoding="utf-8")
            except Exception:
                pass
            return testo
        except urllib.error.HTTPError as e:
            ultimo = e
            if e.code in (401, 402, 403):
                raise
            if e.code == 404:
                _morti.add(modello)  # ritirato da Google: non lo riprovo
            elif e.code in (429, 500, 502, 503, 504):
                _lenti[modello] = time.time() + 900  # sovraccarico: lo salto per 15 minuti
            print(f"({m['nome']} {modello}: HTTP {e.code}, provo un altro modello)")
            if s["modello"] == modello:
                s["modello"] = None
        except Exception as e:
            ultimo = e
            print(f"({m['nome']} {modello}: {e})")
    raise ultimo or RuntimeError("nessun modello")


def _segnala():
    adesso = time.time()
    chiavi = _chiavi()
    elenco = []
    for m in MOTORI:
        s = _stato[m["id"]]
        if not chiavi.get(m["id"]):
            st = "nochiave"
        elif s["fino"] > adesso:
            st = "pausa"
        else:
            st = "pronto"
        elenco.append({"id": m["id"], "nome": m["nome"], "stato": st, "nota": s["nota"]})
    elenco.append({"id": "locale", "nome": "LOCALE", "stato": "pronto", "nota": ""})
    _ultimo["stato"] = dict(motori=elenco, attivo=_corrente["nome"])
    eventi.emetti("ai_stato", **_ultimo["stato"])


def _con_memoria(messaggi):
    """Aggiunge a qualunque richiesta cio' che Jarvis sa dell'utente: vale per tutte le AI e per tutti gli agenti."""
    try:
        p = memoria.profilo()
    except Exception:
        return messaggi
    if not p:
        return messaggi
    nota = " [Memoria di Jarvis] " + p + " Usala solo quando e' utile e senza ripeterla all'utente."
    out = [dict(m) for m in messaggi]
    if out and out[0].get("role") == "system":
        out[0]["content"] += nota
    else:
        out.insert(0, {"role": "system", "content": nota.strip()})
    return out


def chiedi(messaggi, token=400, contesto=True):
    """Restituisce (testo, nome del motore) oppure (None, None). token: lunghezza massima della risposta.
    contesto: aggiunge la memoria dell'utente (gusti, fatti, riassunto delle conversazioni)."""
    if contesto:
        messaggi = _con_memoria(messaggi)
    chiavi = _chiavi()
    for m in MOTORI:
        chiave = chiavi.get(m["id"])
        s = _stato[m["id"]]
        if not chiave or s["fino"] > time.time():
            continue
        t = time.time()
        try:
            testo = _tentativo(m, chiave, messaggi, token)
            _corrente["nome"] = m["nome"]
            _corrente["modello"] = s["modello"]
            eventi.emetti("ai", nome=m["nome"], modello=s["modello"])
            print(f"[ai: {m['nome']} {s['modello']} {time.time() - t:.1f}s]")
            _segnala()
            return testo, m["nome"]
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    attesa = int(e.headers.get("Retry-After", "0"))
                except Exception:
                    attesa = 0
                _pausa(m, max(attesa, 90), "limite raggiunto")
            elif e.code == 402:
                _pausa(m, 3600, "credito esaurito")
            elif e.code in (401, 403):
                _pausa(m, 3600, "chiave non valida")
            elif e.code in (400, 404):
                s["modello"] = None
                _pausa(m, 120, f"errore {e.code}")
            else:
                _pausa(m, 60, f"errore {e.code}")
            print(f"({m['nome']}: HTTP {e.code} -> passo al successivo)")
        except Exception as e:
            _pausa(m, 60, "non risponde")
            print(f"({m['nome']}: {e} -> passo al successivo)")
        _segnala()
    r = base.chiedi_llm(messaggi)
    if r is not None:
        _corrente["nome"] = "LOCALE"
        eventi.emetti("ai", nome="LOCALE", modello=base.CONFIG.get("modello", ""))
        print("[ai: LOCALE]")
    _segnala()
    return r, ("LOCALE" if r is not None else None)


def stato_iniziale():
    _segnala()


def rinvia():
    if "stato" in _ultimo:
        eventi.emetti("ai_stato", **_ultimo["stato"])
