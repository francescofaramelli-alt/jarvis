"""Routine: azioni che Jarvis fa da solo a un orario ("ogni venerdi alle 17 riordina Download").
Ogni routine e' un normale comando: passa dagli stessi agenti, quindi invii e cancellazioni chiedono sempre conferma."""
import datetime
import json
import re
import threading
import time

import base
import eventi

NOME = "Routine"
F = base.DATI / "routine.json"
_lock = threading.Lock()
_coda = {"q": None, "in_corso": None}
GIORNI = ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"]
GG_BREVI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
_ORE = {"una": 1, "uno": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9, "dieci": 10, "undici": 11, "dodici": 12}
VERBI = (r"riordin\w+|leggi|leggimi|riassum\w+|controll\w+|apri|metti|fai|fammi|dammi|dimmi|prepar\w+|pulisc\w+|svuota|avvia|mostra\w*|cerca|"
         r"dai|salva|backup|aggiorn\w+")
PERICOLO = r"\b(cancell\w+|elimin\w+|formatt\w+|invia\w*|manda\w*|spedisci|scrivi (una )?mail|paga\w*)\b"


def _norm(c):
    return c.lower().replace("ì", "i").replace("è", "e").replace("é", "e").replace("ò", "o").replace("à", "a").replace("ù", "u")


def _leggi():
    try:
        with open(F, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return []


def _salva(d):
    with open(F, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def _etichetta(r):
    g = r["giorni"]
    if sorted(g) == list(range(7)):
        q = "ogni giorno"
    elif sorted(g) == [0, 1, 2, 3, 4]:
        q = "nei giorni feriali"
    elif sorted(g) == [5, 6]:
        q = "nel weekend"
    else:
        q = "ogni " + ", ".join(GG_BREVI[i] for i in sorted(g))
    return f"{q} alle {r['ora']}"


def elenco():
    out = []
    for r in _leggi():
        out.append(dict(r, quando=_etichetta(r)))
    return out


def aggiungi(giorni, ora, comando):
    comando = re.sub(r"\s+", " ", str(comando or "")).strip(" .,")[:300]
    if not comando:
        return {"ok": False, "msg": "Scrivi cosa deve fare."}
    if re.search(PERICOLO, _norm(comando)):
        return {"ok": False, "msg": "Per sicurezza non programmo invii, pagamenti o cancellazioni automatici."}
    try:
        h, m = (int(x) for x in str(ora).split(":"))
        assert 0 <= h < 24 and 0 <= m < 60
        ora = f"{h:02d}:{m:02d}"
    except Exception:
        return {"ok": False, "msg": "L'orario non e' valido."}
    giorni = sorted({int(g) for g in (giorni or []) if 0 <= int(g) <= 6}) or list(range(7))
    with _lock:
        d = _leggi()
        nuovo = {"id": str(int(time.time() * 1000)), "giorni": giorni, "ora": ora, "comando": comando, "attiva": True, "ultima": ""}
        d.append(nuovo)
        _salva(d)
    return {"ok": True, "routine": dict(nuovo, quando=_etichetta(nuovo))}


def elimina(rid):
    with _lock:
        d = _leggi()
        n = [r for r in d if r["id"] != str(rid)]
        _salva(n)
    return len(n) != len(d)


def attiva(rid, si):
    with _lock:
        d = _leggi()
        for r in d:
            if r["id"] == str(rid):
                r["attiva"] = bool(si)
        _salva(d)
    return True


def esegui_ora(rid):
    for r in _leggi():
        if r["id"] == str(rid) and _coda["q"] is not None:
            _lancia(r, manuale=True)
            return True
    return False


def _lancia(r, manuale=False):
    eventi.emetti("agente", id="chronos")
    _coda["in_corso"] = r["comando"]
    _coda["q"].put(r["comando"])


def _ciclo():
    time.sleep(25)
    while True:
        try:
            ora = datetime.datetime.now()
            oggi = ora.strftime("%Y-%m-%d")
            with _lock:
                d = _leggi()
                cambiato = False
                for r in d:
                    if not r.get("attiva") or ora.weekday() not in r["giorni"] or r.get("ultima") == oggi:
                        continue
                    h, m = (int(x) for x in r["ora"].split(":"))
                    ritardo = (ora - ora.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() / 60
                    if 0 <= ritardo <= 120:  # se il PC era spento, la faccio comunque entro due ore
                        r["ultima"] = oggi
                        cambiato = True
                        _lancia(r)
                if cambiato:
                    _salva(d)
        except Exception as e:
            print("(routine:", e, ")")
        time.sleep(30)


def avvia(coda):
    _coda["q"] = coda
    threading.Thread(target=_ciclo, daemon=True).start()


# ---------------- a voce ----------------
_GG_RX = "|".join(GIORNI)


def _ora_da(c):
    m = re.search(r"\balle?\s+(\d{1,2})(?:\s*(?:e|:|\.)\s*(\d{2}))?", c)
    if m:
        return int(m.group(1)), int(m.group(2) or 0), m.group(0)
    m = re.search(r"\balle?\s+(" + "|".join(_ORE) + r")(?:\s+e\s+(mezza|mezzo|un quarto))?\b", c)
    if m:
        mi = {"mezza": 30, "mezzo": 30, "un quarto": 15}.get(m.group(2) or "", 0)
        return _ORE[m.group(1)], mi, m.group(0)
    return None


def _analizza(c):
    c = _norm(c)
    g = None
    if re.search(r"\b(tutti i giorni|ogni giorno|ogni mattina|ogni sera|ogni pomeriggio|tutte le (mattine|sere))\b", c):
        g = list(range(7))
    elif re.search(r"giorni feriali|dal lunedi al venerdi|nei feriali", c):
        g = [0, 1, 2, 3, 4]
    elif re.search(r"weekend|fine settimana", c):
        g = [5, 6]
    else:
        gg = re.findall(r"\bogni (" + _GG_RX + r")\b|\btutti i (" + _GG_RX[:-0] + r")\b", c)
        g = sorted({GIORNI.index(a or b) for a, b in gg if (a or b) in GIORNI})
    if not g:
        return None
    ora = _ora_da(c)
    if ora:
        h, m, frase = ora
    else:
        h, m, frase = (8, 0, "") if re.search(r"mattin", c) else (20, 0, "") if re.search(r"\bsera\b|sere", c) else (15, 0, "") if "pomeriggio" in c else (9, 0, "")
    cmd = c
    for p in (frase, r"\bogni (giorno|mattina|sera|pomeriggio|settimana|" + _GG_RX + r")\b", r"\btutti i giorni\b", r"\btutte le (mattine|sere)\b", r"\bgiorni feriali\b",
              r"\bdal lunedi al venerdi\b", r"\bnel weekend\b", r"\bweekend\b", r"\b(crea|aggiungi|programma|imposta|fai) (una )?routine\b", r"\bcon routine\b", r"\broutine\b"):
        if p:
            cmd = re.sub(p, " ", cmd)
    cmd = re.sub(r"^[\s,:;.-]*(di|che|per|a)\s+", "", re.sub(r"\s+", " ", cmd)).strip(" ,.:;-")
    if not re.match(r"(" + VERBI + r")\b", cmd):
        return None
    return {"giorni": g, "ora": f"{h:02d}:{m:02d}", "comando": cmd}


RX_LISTA = r"\b(elenco|lista|quali|mostra\w*|dimmi) (delle |le |tutte le )?(mie )?routine\b|\bche routine\b|\ble mie routine\b"
RX_ELIM = r"\b(elimina|cancella|togli|rimuovi)\w* (la |le |tutte le )?routine\b"


def riconosce(c):
    n = _norm(c)
    return bool(re.search(RX_LISTA, n) or re.search(RX_ELIM, n) or ("routine" in n and re.search(r"\bogni\b|tutti i giorni", n)) or _analizza(n))


def esegui(c):
    n = _norm(c)
    if re.search(RX_ELIM, n):
        d = _leggi()
        if not d:
            return "Non hai routine."
        if "tutte" in n:
            _salva([])
            return "Ho eliminato tutte le routine."
        m = re.search(r"\b(\d+)\b", n)
        if m and 1 <= int(m.group(1)) <= len(d):
            r = d[int(m.group(1)) - 1]
            elimina(r["id"])
            return f"Ho eliminato la routine: {r['comando']}."
        trovate = [r for r in d if any(w in _norm(r["comando"]) for w in re.findall(r"\w{5,}", n) if w not in ("routine", "elimina", "cancella", "rimuovi"))]
        if len(trovate) == 1:
            elimina(trovate[0]["id"])
            return f"Ho eliminato la routine: {trovate[0]['comando']}."
        return "Quale routine? Dimmi il numero, per esempio: elimina la routine 2."
    if re.search(RX_LISTA, n):
        d = elenco()
        if not d:
            return "Non hai ancora routine. Dimmi per esempio: ogni venerdi alle 17 riordina la cartella download."
        return "Le tue routine: " + "; ".join(f"{i + 1}, {r['quando']}: {r['comando']}" for i, r in enumerate(d)) + "."
    a = _analizza(n)
    if not a:
        return "Dimmi quando e cosa fare, per esempio: ogni venerdi alle 17 riordina la cartella download."
    r = aggiungi(a["giorni"], a["ora"], a["comando"])
    if not r["ok"]:
        return r["msg"]
    return f"Routine creata: {r['routine']['quando']}, {a['comando']}."


def risultato(comando, risposta):
    """Chiamata dal ciclo principale: il risultato di una routine arriva anche sul telefono (notifica)."""
    if _coda.get("in_corso") and _coda["in_corso"] == comando:
        _coda["in_corso"] = None
        eventi.emetti("avviso", titolo="Routine: " + comando[:40], testo=str(risposta)[:300])
