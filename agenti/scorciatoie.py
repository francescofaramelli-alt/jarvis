"""Scorciatoie personali: dai un nome a una sequenza di comandi e Jarvis la fa tutta in una parola.
"quando dico serata fai briefing della sera, metti della musica rock" -> poi basta dire "serata".
Ogni passo e' un normale comando: passa dagli stessi agenti, quindi invii e cancellazioni chiedono sempre conferma."""
import json
import re
import threading
import time

import base
import eventi

NOME = "Scorciatoie"
F = base.DATI / "scorciatoie.json"
_lock = threading.Lock()
_coda = {"q": None}
RISERVATE = {"meteo", "mail", "email", "musica", "stop", "pausa", "aiuto", "ciao", "ok", "si", "no", "agenda", "briefing", "riunione", "play", "basta", "zitto"}
VERBI = (r"riordin\w+|leggi|leggimi|riassum\w+|controll\w+|apri|metti|fai|fammi|dammi|dimmi|prepar\w+|pulisc\w+|svuota|avvia|mostra\w*|cerca|"
         r"dai|salva|backup|aggiorn\w+|abbassa|alza|non|cosa|quanto|quante|quali|traduci|imposta|spegni|accendi|inizia")
RX_LISTA = r"\b(quali sono|elenca|elencami|mostrami|dimmi|fammi vedere|leggi|leggimi)\b.{0,15}\bscorciatoi\w+"
RX_ELIM = r"\b(elimina|cancella|togli|rimuovi)\w*\s+(la\s+)?scorciatoia\s+(.+)"
RX_CREA1 = r"^(?:quando dico|se dico|quando ti dico)\s+(.+?)[,:]?\s+(?:fai|esegui|fammi|lancia|avvia|devi fare|fa)\s+(.+)$"
RX_CREA2 = r"^(?:crea|nuova|aggiungi|salva|fai)\w*\s+(?:una\s+|la\s+)?(?:nuova\s+)?scorciatoia\s+(?:chiamata\s+|di nome\s+)?(.+?)\s*[:,]\s*(.+)$"


def _norm(c):
    return re.sub(r"\s+", " ", c.lower().replace("ì", "i").replace("è", "e").replace("é", "e").replace("ò", "o").replace("à", "a").replace("ù", "u")).strip(" .!?,;:\"'")


def _leggi():
    try:
        with open(F, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def _salva(d):
    with open(F, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def elenco():
    return _leggi()


def passi_da_testo(t):
    """'briefing della sera, metti musica e poi abbassa la luce' -> lista di passi."""
    base_ = re.split(r"\s*(?:,|;|\n|\be poi\b|\bpoi\b|\bdopo\b|\binfine\b)\s*", t.strip())
    out = []
    for b in base_:
        for p in re.split(r"\s+e\s+(?=(?:" + VERBI + r")\b)", b.strip()):
            p = p.strip(" .")
            if p:
                out.append(p)
    return out[:12]


def aggiungi(nome, passi):
    nome = _norm(nome or "")
    if isinstance(passi, str):
        passi = passi_da_testo(passi)
    passi = [str(p).strip() for p in (passi or []) if str(p).strip()][:12]
    if not nome or len(nome) > 24 or len(nome.split()) > 3 or nome.startswith("/"):
        return {"ok": False, "msg": "Il nome deve essere breve: una, due o tre parole."}
    if nome in RISERVATE:
        return {"ok": False, "msg": f"'{nome}' e' gia' un comando di Jarvis: scegli un altro nome."}
    if not passi:
        return {"ok": False, "msg": "Dimmi cosa deve fare."}
    with _lock:
        d = _leggi()
        d = [x for x in d if x["nome"] != nome]
        s = {"id": str(int(time.time() * 1000)), "nome": nome, "passi": passi, "attiva": True}
        d.append(s)
        _salva(d)
    return {"ok": True, "scorciatoia": s}


def elimina(sid):
    with _lock:
        d = _leggi()
        n = [x for x in d if x["id"] != str(sid) and x["nome"] != _norm(str(sid))]
        _salva(n)
    return len(n) < len(d)


def attiva(sid, si):
    with _lock:
        d = _leggi()
        for x in d:
            if x["id"] == str(sid):
                x["attiva"] = bool(si)
        _salva(d)
    return True


def avvia(coda):
    _coda["q"] = coda


def lancia(s):
    """Mette i passi in coda: il ciclo principale li esegue uno dopo l'altro."""
    q = _coda["q"]
    if q is None:
        return False
    eventi.emetti("agente", id="nexus")
    for p in s["passi"]:
        q.put(p)
    return True


def esegui_id(sid):
    for s in _leggi():
        if s["id"] == str(sid) or s["nome"] == _norm(str(sid)):
            return lancia(s)
    return False


def _trova(n):
    m = re.match(r"^(?:esegui|lancia|avvia|fai|attiva|parti con|fammi|metti)?\s*(?:la\s+)?(?:scorciatoia\s+)?(.+)$", n)
    cand = {n, m.group(1).strip() if m else n}
    for s in _leggi():
        if s.get("attiva", True) and s["nome"] in cand:
            return s
    return None


def riconosce(c):
    n = _norm(c)
    if re.search(RX_LISTA, n) or re.search(RX_ELIM, n) or re.match(RX_CREA1, n) or re.match(RX_CREA2, n):
        return True
    return len(n) < 40 and _trova(n) is not None


def esegui(c):
    n = _norm(c)
    m = re.match(RX_CREA1, n) or re.match(RX_CREA2, n)
    if m:
        r = aggiungi(m.group(1), m.group(2))
        if not r["ok"]:
            return r["msg"]
        s = r["scorciatoia"]
        return f"Fatto. Quando dici {s['nome']}, faccio {len(s['passi'])} cose: " + "; ".join(s["passi"]) + "."
    m = re.search(RX_ELIM, n)
    if m:
        nome = m.group(3).strip()
        d = _leggi()
        if elimina(nome):
            return f"Ho eliminato la scorciatoia {nome}."
        return "Non trovo quella scorciatoia. Dimmi 'quali sono le mie scorciatoie'."
    if re.search(RX_LISTA, n):
        d = _leggi()
        if not d:
            return "Non hai ancora scorciatoie. Dimmi per esempio: quando dico serata fai briefing della sera e metti della musica."
        return "Le tue scorciatoie: " + "; ".join(f"{s['nome']} ({len(s['passi'])} passi{'' if s.get('attiva', True) else ', spenta'})" for s in d) + "."
    s = _trova(n)
    if s and lancia(s):
        return f"Subito: {s['nome']}."
    return "Non riesco a lanciarla adesso."
