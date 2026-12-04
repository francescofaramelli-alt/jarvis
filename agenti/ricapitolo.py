"""Ricapitolo della giornata: "oggi ho fatto". Jarvis tiene un piccolo giornale di quello che succede
(comandi, agenti usati, avvisi) e a richiesta, o la sera, lo riassume insieme a impegni, note e progetti di oggi.
A voce: "cosa ho fatto oggi", "ricapitolo", "com'e' andata la giornata"."""
import datetime
import json
import re
import threading
import time

import base
import eventi

NOME = "Ricapitolo"
F = base.DATI / "giornale.json"
_lock = threading.Lock()
_s = {"avviato": False}
NOMI_AGENTI = {"chronos": "agenda", "hermes": "posta", "forge": "file", "sentinel": "sistema", "oracle": "ricerche", "ent": "musica e video", "entertainment": "musica e video",
               "nexus": "conversazione", "aurora": "briefing e meteo", "codex": "note", "atlas": "mercati", "babel": "traduzioni", "iris": "WhatsApp", "pk": "utilita"}
RX = (r"\b(cosa|che cosa|quello che) ho fatto (oggi|in giornata)\b|\boggi ho fatto\b|\bricapitol\w+\b|\briepilog\w+\b.{0,25}\b(giornata|oggi)\b|"
      r"\bcom'?e andata la giornata\b|\bcome e andata (la )?(mia )?giornata\b|\briassum\w+\b.{0,20}\b(giornata|oggi)\b|\bfine giornata\b")


def _norm(c):
    return re.sub(r"\s+", " ", c.lower().replace("è", "e").replace("é", "e").replace("à", "a").replace("ò", "o").replace("ù", "u").replace("ì", "i")).strip(" .!?,;:")


def _oggi():
    return datetime.date.today().isoformat()


def _carica():
    try:
        with open(F, encoding="utf-8-sig") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
    except Exception:
        pass
    return {}


def _salva(d):
    try:
        for k in sorted(d)[:-8]:
            d.pop(k, None)
        with open(F, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception as e:
        print("(giornale:", e, ")")


def _giorno(d):
    return d.setdefault(_oggi(), {"comandi": 0, "agenti": {}, "avvisi": [], "ricapitolato": False})


def _evento(tipo, dati):
    """Si iscrive agli eventi: tiene il conto di comandi, agenti e avvisi del giorno."""
    try:
        if tipo not in ("utente", "agente", "avviso"):
            return
        with _lock:
            d = _carica()
            g = _giorno(d)
            if tipo == "utente":
                t = str(dati.get("testo", "")).strip()
                if t and not re.search(RX, _norm(t)):
                    g["comandi"] += 1
            elif tipo == "agente":
                a = str(dati.get("id", "")).lower()
                if a and a != "nexus":
                    g["agenti"][a] = g["agenti"].get(a, 0) + 1
            else:
                t = str(dati.get("titolo", ""))[:80]
                if t and not re.match(r"(Piano|Passo|Ci lavoro)", t):
                    g["avvisi"].append({"t": t, "x": str(dati.get("testo", ""))[:80], "f": str(dati.get("fonte", ""))[:20]})
                    g["avvisi"] = g["avvisi"][-120:]
            _salva(d)
    except Exception as e:
        print("(giornale:", e, ")")


def _agenda(da, a, passati=False):
    try:
        from agenti import agenda
        out = []
        for i, f, ev in agenda._eventi_tra(da, a):
            out.append((i, agenda._pulisci_t(ev.get("titolo", "Impegno")), bool(ev.get("tutto_giorno"))))
        out.sort(key=lambda x: x[0])
        return out
    except Exception as e:
        print("(ricapitolo agenda:", e, ")")
        return []


def _note_oggi():
    try:
        with open(base.DATI / "note.json", encoding="utf-8-sig") as f:
            d = json.load(f)
        oggi = _oggi()
        return [n.get("titolo") or n.get("testo", "")[:40] for n in d.get("note", []) if str(n.get("data", "")).startswith(oggi)]
    except Exception:
        return []


def _progetti_oggi():
    try:
        with open(base.DATI / "conosco.json", encoding="utf-8-sig") as f:
            d = json.load(f)
        oggi = datetime.date.today().strftime("%d/%m")
        return [n for n, p in d.get("progetti", {}).items() if any(x and x[0] == oggi for x in p.get("note", []))]
    except Exception:
        return []


def _elenco(v, n=3):
    v = [x for x in v if x][:n]
    if not v:
        return ""
    return v[0] if len(v) == 1 else ", ".join(v[:-1]) + " e " + v[-1]


def testo(conferma_fatto=False):
    adesso = datetime.datetime.now()
    inizio = adesso.replace(hour=0, minute=0, second=0, microsecond=0)
    with _lock:
        d = _carica()
        g = _giorno(d)
        if conferma_fatto:
            g["ricapitolato"] = True
            _salva(d)
    parti = []
    # impegni di oggi gia' passati
    fatti = [e for e in _agenda(inizio, adesso) if e[0] <= adesso]
    if fatti:
        parti.append(f"Hai avuto {len(fatti)} impegn{'o' if len(fatti) == 1 else 'i'}: " + _elenco([e[1][:50] for e in fatti], 3) + ".")
    else:
        parti.append("Oggi non avevi impegni in agenda.")
    # lavoro con Jarvis
    if g["comandi"]:
        top = sorted(g["agenti"].items(), key=lambda x: -x[1])[:2]
        piu = _elenco([NOMI_AGENTI.get(a, a) for a, _n in top], 2)
        parti.append(f"Mi hai dato {g['comandi']} comand{'o' if g['comandi'] == 1 else 'i'}" + (f", soprattutto per {piu}." if piu else "."))
    # avvisi
    av = [a for a in g["avvisi"] if not re.match(r"(Tra \d+ min|Promemoria|Il tuo briefing)", a["x"])]
    mail = [a for a in av if re.search(r"mail|posta|gmail|outlook", (a["f"] + " " + a["x"]).lower())]
    wa = [a for a in av if re.search(r"whatsapp", (a["f"] + " " + a["x"] + " " + a["t"]).lower())]
    if mail or wa:
        s = []
        if mail:
            s.append(f"{len(mail)} avvis{'o' if len(mail) == 1 else 'i'} di posta")
        if wa:
            s.append(f"{len(wa)} da WhatsApp")
        parti.append("Ti ho segnalato " + " e ".join(s) + ".")
    # note e progetti
    note = _note_oggi()
    if note:
        parti.append(f"Hai preso {len(note)} nota{'' if len(note) == 1 else ' in piu'}" + (": " + _elenco([n[:40] for n in note], 2) if len(note) <= 2 else "") + ".")
    prog = _progetti_oggi()
    if prog:
        parti.append("Hai fatto avanzare " + _elenco([p.title() for p in prog], 3) + ".")
    # domani
    dom0 = (inizio + datetime.timedelta(days=1))
    dom = [e for e in _agenda(dom0, dom0 + datetime.timedelta(days=1)) if not e[2]]
    if dom:
        e = dom[0]
        parti.append(f"Domani si parte con {e[1][:50]} alle {e[0].strftime('%H:%M')}" + (f", e ne hai {len(dom)} in tutto." if len(dom) > 1 else "."))
    else:
        parti.append("Domani per ora non hai impegni con orario.")
    if len(parti) <= 2 and not g["comandi"]:
        parti.insert(1, "Con me oggi e' stata una giornata tranquilla.")
    return " ".join(parti)


def riconosce(c):
    return bool(re.search(RX, _norm(c)))


def esegui(c):
    return testo(conferma_fatto=True)


def _ciclo():
    time.sleep(120)
    while True:
        try:
            if base.CONFIG.get("ricapitolo_sera", True) is not False:
                ora = int(base.CONFIG.get("ricapitolo_ora", 19))
                adesso = datetime.datetime.now()
                with _lock:
                    d = _carica()
                    g = _giorno(d)
                    gia = g.get("ricapitolato")
                if not gia and adesso.hour >= ora and adesso.hour < 23 and (g["comandi"] or g["avvisi"]):
                    t = testo(conferma_fatto=True)
                    eventi.emetti("avviso", titolo="Il tuo ricapitolo di oggi", testo=t[:240], fonte="Jarvis")
        except Exception as e:
            print("(ricapitolo:", e, ")")
        time.sleep(300)


def avvia():
    if _s["avviato"]:
        return
    _s["avviato"] = True
    try:
        eventi.sottoscrivi(_evento)
    except Exception as e:
        print("(giornale:", e, ")")
    threading.Thread(target=_ciclo, daemon=True).start()
