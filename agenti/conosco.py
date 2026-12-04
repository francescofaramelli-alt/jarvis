"""Persone e progetti: Jarvis ricorda chi sono le persone della tua vita e a che punto sono i tuoi progetti.
Tutto a voce: "Marco e' mio fratello", "nuovo progetto Casa", "sul progetto Casa ricorda che ..." """
import datetime
import json
import re
import threading

import base

NOME = "Memoria"
F = base.DATI / "conosco.json"
_lock = threading.Lock()
_NO = {"questo", "quello", "lui", "lei", "esso", "qui", "tutto", "cio", "ciò", "che", "chi", "dove", "come", "jarvis", "oggi", "domani", "ieri", "non", "anche"}
_L = r"[a-zàèéìòù]+"


def _leggi():
    try:
        with open(F, encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("persone", {})
    d.setdefault("progetti", {})
    return d


def _salva(d):
    with _lock:
        try:
            with open(F, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        except Exception:
            pass


def _oggi():
    return datetime.date.today().strftime("%d/%m")


def _trova(d, sezione, nome):
    n = nome.strip().lower()
    for k in d[sezione]:
        if k == n:
            return k
    return None


_RX = [
    ("pers_rel", r"^(?:ricorda(?:ti)? che\s+)?(" + _L + r"(?: " + _L + r")?)\s+(?:è|e'|e)\s+(?:il\s+|la\s+|l')?(?:mio|mia|miei|mie)\s+(" + _L + r"(?: " + _L + r")?)(?:\s*(?:,|e|ed|che)\s+(.+))?$"),
    ("proj_nuovo", r"^(?:nuovo progetto|crea(?:mi)? (?:il |un )?(?:nuovo )?progetto|apri (?:il |un )?(?:nuovo )?progetto|inizia (?:il |un )?(?:nuovo )?progetto)\s+(" + _L + r"(?: " + _L + r"){0,3}?)(?:\s*[:,-]\s*(.+))?$"),
    ("proj_nota", r"^(?:sul |nel |per il |per |al )?progetto\s+(" + _L + r"(?: " + _L + r"){0,2}?)\s*[:,]?\s*(?:ricorda(?:ti)? che|aggiorna|aggiornamento|nota|segna|segnati|novit[aà])\s*[:,]?\s*(.+)$"),
    ("proj_stato", r"^(?:a che punto (?:e'|è|siamo con)|come va|stato d(?:el|i))\s+(?:il\s+|con il\s+)?progetto\s+(" + _L + r"(?: " + _L + r"){0,2})\??$"),
    ("proj_elenco", r"^(?:quali sono i miei progetti|elenco progetti|i miei progetti|mostrami i progetti|progetti in corso)\b"),
    ("pers_elenco", r"^(?:che persone conosci|elenco persone|le persone che conosci|chi conosci)\b"),
    ("pers_chi", r"^(?:chi (?:e'|è)|cosa sai di|dimmi di|che cosa sai di)\s+(" + _L + r"(?: " + _L + r")?)\??$"),
    ("pers_nota", r"^(?:di\s+)?(" + _L + r")\s+(?:ricorda(?:ti)? che|ricordati|nota che)\s+(.+)$"),
    ("pers_nota2", r"^ricorda(?:ti)? che\s+(" + _L + r")\s+(.+)$"),
    ("importanti", r"^(?:cosa mi sono perso|c'e' qualcosa|c'è qualcosa|ho (?:qualcosa|messaggi|cose|mail)) (?:di )?importan\w*|^(?:messaggi|mail|cose) importanti|^cosa c'e' di importante|^cosa c'è di importante"),
    ("giornata", r"^(?:com'e'|com'è|come e'|come è|come sta|come va) (?:la mia |messa la |andando la )?giornata|^che giornata (?:ho|mi aspetta)|^(?:riassumi|riepilogami|fammi il punto d)\w*(?: la| sulla)? (?:mia )?giornata|^fammi il punto"),
    ("elimina", r"^(?:dimentica|elimina|cancella)\s+(?:il\s+|la\s+)?(progetto|persona)\s+(" + _L + r"(?: " + _L + r")?)$"),
]


def _match(c):
    for k, rx in _RX:
        m = re.match(rx, c.strip().rstrip(".!? ").replace("progetto:", "progetto "), re.I)
        if m:
            return k, m
    return None, None


def riconosce(c):
    d = None
    k, m = _match(c)
    if not k:
        return False
    if k == "pers_rel":
        return m.group(1).lower() not in _NO
    if k in ("pers_nota", "pers_nota2"):
        d = _leggi()
        return _trova(d, "persone", m.group(1)) is not None
    if k == "pers_chi":
        d = _leggi()
        return _trova(d, "persone", m.group(1)) is not None or _trova(d, "progetti", m.group(1)) is not None
    return True


def esegui(c):
    d = _leggi()
    k, m = _match(c)
    if k == "pers_rel":
        nome, rel, extra = m.group(1).strip().lower(), m.group(2).strip().lower(), m.group(3)
        p = d["persone"].setdefault(nome, {"rel": rel, "note": []})
        p["rel"] = rel
        if extra:
            p["note"].append(extra.strip())
        _salva(d)
        return f"Va bene, {nome.title()}: {rel}. Me lo ricordo."
    if k == "proj_nuovo":
        nome = m.group(1).strip().lower()
        pr = d["progetti"].setdefault(nome, {"note": []})
        if m.group(2):
            pr["note"].append([_oggi(), m.group(2).strip()])
        _salva(d)
        return f"Progetto {nome.title()} creato. Dimmi gli aggiornamenti quando ci sono."
    if k == "proj_nota":
        nome = m.group(1).strip().lower()
        n = _trova(d, "progetti", nome) or nome
        d["progetti"].setdefault(n, {"note": []})["note"].append([_oggi(), m.group(2).strip()])
        _salva(d)
        return f"Segnato sul progetto {n.title()}."
    if k == "proj_stato":
        n = _trova(d, "progetti", m.group(1))
        if not n:
            return "Non conosco quel progetto. Dimmi 'nuovo progetto' e il nome."
        note = d["progetti"][n]["note"][-4:]
        return f"Progetto {n.title()}: " + (" ".join(f"({a}) {b}." .replace("..", ".") for a, b in note) if note else "ancora nessun aggiornamento.")
    if k == "proj_elenco":
        if not d["progetti"]:
            return "Non hai ancora progetti. Dimmi 'nuovo progetto' e il nome."
        return "I tuoi progetti: " + ", ".join(x.title() for x in d["progetti"]) + "."
    if k == "pers_elenco":
        if not d["persone"]:
            return "Non conosco ancora nessuno. Dimmi per esempio 'Marco e' mio fratello'."
        return "Conosco: " + ", ".join(f"{n.title()} ({p['rel']})" for n, p in d["persone"].items()) + "."
    if k == "pers_chi":
        n = _trova(d, "persone", m.group(1))
        if n:
            p = d["persone"][n]
            return f"{n.title()}: {p['rel']}." + (" " + " ".join(x.rstrip(".") + "." for x in p["note"][-4:]) if p["note"] else "")
        n = _trova(d, "progetti", m.group(1))
        if n:
            return esegui("a che punto è il progetto " + n)
    if k in ("pers_nota", "pers_nota2"):
        n = _trova(d, "persone", m.group(1))
        if n:
            d["persone"][n]["note"].append(m.group(2).strip())
            _salva(d)
            return f"Segnato su {n.title()}."
    if k == "importanti":
        return importanti()
    if k == "giornata":
        return giornata()
    if k == "elimina":
        sez = "progetti" if m.group(1) == "progetto" else "persone"
        n = _trova(d, sez, m.group(2))
        if n:
            del d[sez][n]
            _salva(d)
            return f"Ho dimenticato {n.title()}."
        return "Non lo trovo."
    return "Non ho capito."


def contesto(c):
    """Per il cervello: cio' che si sa delle persone e dei progetti nominati nella frase."""
    try:
        d = _leggi()
    except Exception:
        return ""
    out = []
    for n, p in d["persone"].items():
        if re.search(r"\b" + re.escape(n) + r"\b", c):
            out.append(f"{n.title()} e' {p['rel']} dell'utente." + (" " + " ".join(p["note"][-4:]) if p["note"] else ""))
    for n, pr in d["progetti"].items():
        if re.search(r"\b" + re.escape(n) + r"\b", c):
            out.append(f"Progetto {n.title()}: " + " ".join(f"({a}) {b}" for a, b in pr["note"][-5:]))
    return ((" CIO' CHE SAI: " + " ".join(out)) if out else "") + adesso_testo()


URGENTE = r"\b(urgent\w*|aiuto|emergenza|ospedale|subito|chiamami|richiamami|scadenza|importante)\b"


def vip(testo):
    """Se nel testo c'e' una persona che conosco, ritorna (nome, relazione)."""
    t = (testo or "").lower()
    try:
        for n, p in _leggi()["persone"].items():
            if re.search(r"\b" + re.escape(n) + r"\b", t):
                return n, p["rel"]
    except Exception:
        pass
    return None


def importanti():
    """Mail importanti (parole chiave e persone che conosco) e WhatsApp di persone care o urgenti, ultime 24 ore."""
    import time
    righe = []
    try:
        from agenti import email_agent
        for m in email_agent.elenco_posta().get("messaggi", []):
            if m.get("spam") or time.time() - m.get("ts", 0) > 86400 * 2:
                continue
            if m.get("importante") or vip(m.get("da", "")):
                righe.append("mail di " + str(m.get("da", ""))[:30].split("<")[0].strip() + ": " + str(m.get("oggetto", ""))[:60])
    except Exception as e:
        print("(importanti mail:", e, ")")
    try:
        import wa_ponte
        viste = set()
        for x in wa_ponte.storia():
            if time.time() - x["t"] > 86400:
                break
            if not wa_ponte._e_messaggio(x["testo"]):
                continue
            v = vip(x["nome"])
            if (v or re.search(URGENTE, x["testo"], re.I)) and x["nome"] not in viste:
                viste.add(x["nome"])
                righe.append("WhatsApp da " + x["nome"] + (" (" + v[1] + ")" if v else "") + ": " + x["testo"][:60])
    except Exception as e:
        print("(importanti wa:", e, ")")
    if not righe:
        return "Niente di importante nelle ultime ore."
    return "Di importante ho trovato: " + "; ".join(righe[:6]) + "."


def _impegni_oggi():
    """Impegni di oggi che non sono ancora finiti: [(inizio, titolo, tutto_giorno)]."""
    import datetime
    from agenti import agenda
    adesso = datetime.datetime.now()
    fine = (adesso + datetime.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    out = []
    for i, f, ev in agenda._eventi_tra(adesso.replace(hour=0, minute=0, second=0, microsecond=0), fine, adesso):
        out.append((i, agenda._pulisci_t(ev.get("titolo", "Impegno")), bool(ev.get("tutto_giorno"))))
    return out


def giornata():
    import datetime
    adesso = datetime.datetime.now()
    parti = []
    try:
        ev = _impegni_oggi()
        con_ora = [e for e in ev if not e[2]]
        if not ev:
            parti.append("Per oggi non hai altri impegni.")
        else:
            prox = con_ora[0] if con_ora else None
            parti.append(f"Ti restano {len(ev)} impegni oggi.")
            if prox:
                m = int((prox[0] - adesso).total_seconds() // 60)
                tra = f"tra {m} minuti" if 0 <= m < 90 else "alle " + prox[0].strftime("%H:%M")
                parti.append(f"Il prossimo e' {prox[1]}, {tra}.")
    except Exception as e:
        print("(giornata agenda:", e, ")")
    imp = importanti()
    if not imp.startswith("Niente"):
        parti.append(imp)
    try:
        pr = _leggi()["progetti"]
        if pr:
            n, v = list(pr.items())[-1]
            if v["note"]:
                parti.append(f"Sul progetto {n.title()}: {v['note'][-1][1]}.")
    except Exception:
        pass
    return " ".join(parti) or "Giornata tranquilla."


def adesso_testo():
    """Per il cervello: una riga sul contesto del momento (senza rete)."""
    try:
        ev = [e for e in _impegni_oggi() if not e[2]]
        if ev:
            import datetime
            m = int((ev[0][0] - datetime.datetime.now()).total_seconds() // 60)
            return f" Prossimo impegno dell'utente: {ev[0][1]}" + (f" tra {m} minuti." if 0 <= m < 180 else " alle " + ev[0][0].strftime("%H:%M") + ".")
    except Exception:
        pass
    return ""


def grafo():
    """Per la mappa: persone, progetti e i legami fra loro (un nome citato nelle note dell'altro)."""
    d = _leggi()
    pers = [{"nome": n, "rel": p.get("rel", ""), "note": list(p.get("note", []))[-8:]} for n, p in d["persone"].items()]
    prog = [{"nome": n, "note": [list(x) if isinstance(x, (list, tuple)) else ["", str(x)] for x in pr.get("note", [])[-8:]]} for n, pr in d["progetti"].items()]
    leg = set()
    for p in pers:
        pn = p["nome"].lower()
        for r in prog:
            testo_r = " ".join(x[1] for x in r["note"]).lower()
            testo_p = " ".join(p["note"]).lower()
            if re.search(r"\b" + re.escape(pn.split()[0]) + r"\b", testo_r) or re.search(r"\b" + re.escape(r["nome"].lower()) + r"\b", testo_p):
                leg.add((p["nome"], r["nome"]))
    return {"persone": pers, "progetti": prog, "legami": [list(x) for x in sorted(leg)]}
