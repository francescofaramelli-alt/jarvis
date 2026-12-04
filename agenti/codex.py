"""CODEX: note e liste (spesa, cose da fare, ...). Si legge e si modifica anche dalla dashboard."""
import datetime
import json
import re
import threading

import base
import eventi

NOME = "Note"
FILE = base.DATI / "note.json"
_blocco = threading.Lock()

NOMI_LISTA = r"(?:della|dello|di|delle|dei|degli|del|dell')\s*"


REPARTI = ["ortofrutta", "panetteria", "latticini e uova", "carne e pesce", "dispensa", "bevande", "surgelati", "casa e igiene", "altro"]
_KW = [
    ("surgelati", r"surgelat|gelat|bastoncini|minestrone cong|piselli cong"),
    ("casa e igiene", r"carta|detersiv|sapone|shampoo|dentifric|spazzolin|ammorbident|sacchett|pulizi|lavastoviglie|bagnoschiuma|deodorant|assorbent|scottex|igienic|candeggin|spugn|pile\b|lampadin|batterie"),
    ("bevande", r"acqua|vino|birra|succo|coca|aranciata|bibit|spumante|\bth[eè]\b|tisana|energy|chinotto|limonata"),
    ("ortofrutta", r"\bmel[ae]\b|\bper[ae]\b|banan|aranc|limon|insalat|pomodor|zucchin|carot|patat|cipoll|aglio|spinac|verdur|frutta|funghi|melanzan|peperon|finocch|basilic|prezzemol|\buva\b|fragol|kiwi|avocado|cetriol|sedano|broccol|cavol|zucca|ananas|pesche|albicocch|ciliegi|melone|anguria|rucola|lattuga"),
    ("latticini e uova", r"latte|yogurt|formaggi|mozzarell|parmigian|burro|\buov|panna|ricotta|grana|pecorin|mascarpone|stracchino|scamorza|gorgonzola"),
    ("carne e pesce", r"pollo|manzo|maiale|salsicc|prosciutt|salame|bresaola|pesce|tonno fresco|salmone|gamber|\bcarne\b|hamburger|bistecc|mortadella|speck|merluzz|orata|cozze|vitello|tacchino|polpett|wurstel|calamar|branzin"),
    ("panetteria", r"\bpane\b|focaccia|grissini|cornett|brioche|piadin|taralli|fette biscottate|panini|pancarr|pizza"),
    ("dispensa", r"pasta|\bris[oi]\b|farina|zucchero|\bsale\b|\bolio\b|aceto|biscott|cereali|caff[eè]|legumi|fagioli|ceci|lenticch|passata|pelati|scatolett|marmellat|nutella|miele|\bsugo|spezie|cracker|patatine|cioccolat|merendin|pangrattato|lievito|tonno|conserve|noci|mandorle|dolci|snack|maionese|ketchup|senape"),
]


def reparto(testo):
    t = (testo or "").lower()
    for nome, rx in _KW:
        if re.search(rx, t):
            return nome
    return "altro"


def _carica():
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("note", [])
    d.setdefault("liste", {})
    d.setdefault("prossimo", 1)
    d.setdefault("cestino", [])
    d.setdefault("abitudini", {})
    return d


def _salva(d):
    limite = (datetime.datetime.now() - datetime.timedelta(days=30)).isoformat(timespec="minutes")
    d["cestino"] = [x for x in d.get("cestino", []) if x.get("quando", "") >= limite][-300:]
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    eventi.emetti("codex", **dati_pubblici(d))


def dati_pubblici(d=None):
    d = d or _carica()
    liste = {}
    for nome, voci in d["liste"].items():
        liste[nome] = [dict(v, rep=(v.get("rep") or reparto(v["testo"])) if nome == "spesa" else "") for v in voci]
    note = sorted(d["note"], key=lambda n: (not n.get("fissata"), n.get("mod") or n.get("data") or ""), reverse=False)
    pin = [n for n in d["note"] if n.get("fissata")]
    altre = [n for n in d["note"] if not n.get("fissata")]
    pin.sort(key=lambda n: n.get("mod") or n.get("data") or "", reverse=True)
    altre.sort(key=lambda n: n.get("mod") or n.get("data") or "", reverse=True)
    return {"note": (pin + altre)[:200], "liste": liste, "reparti": REPARTI, "cestino_n": len(d.get("cestino", []))}


def dati():
    with _blocco:
        return dati_pubblici()


def _nuovo_id(d):
    d["prossimo"] += 1
    return d["prossimo"] - 1


def _ora():
    return datetime.datetime.now().isoformat(timespec="minutes")


def _cestina(d, tipo, elemento, lista=None):
    d["cestino"].append({"id": _nuovo_id(d), "tipo": tipo, "lista": lista, "elemento": elemento, "quando": _ora()})


def aggiungi_voci(lista, voci, qta="", scad="", cid=None):
    lista = (lista or "spesa").strip().lower()[:40] or "spesa"
    with _blocco:
        d = _carica()
        el = d["liste"].setdefault(lista, [])
        esistenti = {x["testo"].lower() for x in el if not x["fatto"]}
        nuove = [v for v in voci if v and v.lower() not in esistenti]
        if cid is not None and any(x["id"] == cid for x in el):
            return []          # gia' arrivata dal telefono: non duplicare
        for v in nuove:
            voce = {"id": cid if (cid is not None and len(nuove) == 1) else _nuovo_id(d), "testo": v, "fatto": False}
            if qta:
                voce["qta"] = str(qta)[:20]
            if scad:
                voce["scad"] = str(scad)[:10]
            if lista == "spesa":
                voce["rep"] = reparto(v)
                k = v.lower()[:60]
                d["abitudini"][k] = d["abitudini"].get(k, 0) + 1
            el.append(voce)
        _salva(d)
        return nuove


def modifica_voce(lista, identificativo, testo=None, qta=None, scad=None):
    with _blocco:
        d = _carica()
        for x in d["liste"].get(lista, []):
            if x["id"] == identificativo:
                if testo is not None and str(testo).strip():
                    x["testo"] = str(testo).strip()[:200]
                    if lista == "spesa":
                        x["rep"] = reparto(x["testo"])
                if qta is not None:
                    x["qta"] = str(qta)[:20]
                if scad is not None:
                    x["scad"] = str(scad)[:10]
        _salva(d)


def imposta_fatto(lista, identificativo, valore):
    with _blocco:
        d = _carica()
        for x in d["liste"].get(lista, []):
            if x["id"] == identificativo:
                x["fatto"] = bool(valore)
        _salva(d)


def alterna(lista, identificativo):
    with _blocco:
        d = _carica()
        for x in d["liste"].get(lista, []):
            if x["id"] == identificativo:
                x["fatto"] = not x["fatto"]
        _salva(d)


def rimuovi_voce(lista, identificativo):
    with _blocco:
        d = _carica()
        for x in d["liste"].get(lista, []):
            if x["id"] == identificativo:
                _cestina(d, "voce", x, lista)
        d["liste"][lista] = [x for x in d["liste"].get(lista, []) if x["id"] != identificativo]
        _salva(d)


def segna_fatte(lista, parola):
    """Segna come fatte le voci che contengono la parola. Restituisce quante."""
    with _blocco:
        d = _carica()
        n = 0
        for x in d["liste"].get(lista, []):
            if not x["fatto"] and parola.lower() in x["testo"].lower():
                x["fatto"] = True
                n += 1
        _salva(d)
        return n


def svuota(lista):
    with _blocco:
        d = _carica()
        for x in d["liste"].get(lista, []):
            _cestina(d, "voce", x, lista)
        d["liste"][lista] = []
        _salva(d)


def togli_fatte(lista):
    with _blocco:
        d = _carica()
        n = 0
        for x in d["liste"].get(lista, []):
            if x["fatto"]:
                _cestina(d, "voce", x, lista)
                n += 1
        d["liste"][lista] = [x for x in d["liste"].get(lista, []) if not x["fatto"]]
        _salva(d)
        return n


def crea_lista(nome):
    nome = (nome or "").strip().lower()[:40]
    if not nome:
        raise ValueError("Scrivi il nome della lista.")
    with _blocco:
        d = _carica()
        d["liste"].setdefault(nome, [])
        _salva(d)
    return nome


def elimina_lista(nome):
    with _blocco:
        d = _carica()
        if nome in d["liste"]:
            _cestina(d, "lista", d["liste"].pop(nome), nome)
        _salva(d)


def riordina(lista, ordine):
    """ordine: elenco di id nel nuovo ordine."""
    with _blocco:
        d = _carica()
        el = d["liste"].get(lista, [])
        per_id = {x["id"]: x for x in el}
        nuovo = [per_id[i] for i in ordine if i in per_id] + [x for x in el if x["id"] not in ordine]
        d["liste"][lista] = nuovo
        _salva(d)


def _titolo_auto(testo):
    prima = re.split(r"[.\n!?]", testo.strip())[0]
    parole = prima.split()
    return " ".join(parole[:6]) + ("..." if len(parole) > 6 else "")


def aggiungi_nota(testo):
    return nota_salva(None, "", testo)


def nota_salva(identificativo, titolo, testo, colore="", fissata=False):
    testo = str(testo or "").strip()[:8000]
    titolo = str(titolo or "").strip()[:80] or _titolo_auto(testo)
    if not testo and not titolo:
        raise ValueError("La nota e' vuota.")
    colore = colore if colore in ("", "arancio", "ciano", "verde", "rosa", "viola") else ""
    with _blocco:
        d = _carica()
        for n in d["note"]:
            if identificativo is not None and n["id"] == identificativo:
                n.update(titolo=titolo, testo=testo, colore=colore, fissata=bool(fissata), mod=_ora())
                _salva(d)
                return n["id"]
        nid = identificativo if (isinstance(identificativo, str) and identificativo.startswith("p")) else _nuovo_id(d)
        nuovo = {"id": nid, "titolo": titolo, "testo": testo, "colore": colore, "fissata": bool(fissata), "data": _ora(), "mod": _ora()}
        d["note"].append(nuovo)
        _salva(d)
        return nuovo["id"]


def elimina_nota(identificativo):
    with _blocco:
        d = _carica()
        for n in d["note"]:
            if n["id"] == identificativo:
                _cestina(d, "nota", n)
        d["note"] = [n for n in d["note"] if n["id"] != identificativo]
        _salva(d)


# ---------------- cestino ----------------
def cestino():
    with _blocco:
        d = _carica()
        _salva(d)
        return list(reversed(d["cestino"]))


def ripristina(identificativo):
    with _blocco:
        d = _carica()
        for x in d["cestino"]:
            if x["id"] != identificativo:
                continue
            if x["tipo"] == "nota":
                d["note"].append(x["elemento"])
            elif x["tipo"] == "voce":
                d["liste"].setdefault(x["lista"], []).append(x["elemento"])
            elif x["tipo"] == "lista":
                d["liste"][x["lista"]] = x["elemento"]
        d["cestino"] = [x for x in d["cestino"] if x["id"] != identificativo]
        _salva(d)


def svuota_cestino():
    with _blocco:
        d = _carica()
        d["cestino"] = []
        _salva(d)


# ---------------- ricerca, spesa, esportazione, promemoria, AI ----------------
def cerca(testo):
    t = (testo or "").strip().lower()
    if len(t) < 2:
        return {"note": [], "voci": []}
    d = dati()
    note = [n for n in d["note"] if t in (n.get("titolo", "") + " " + n.get("testo", "")).lower()]
    voci = [{"lista": nome, "voce": v} for nome, vv in d["liste"].items() for v in vv if t in v["testo"].lower()]
    return {"note": note[:30], "voci": voci[:60]}


def frequenti():
    """I prodotti che compri piu' spesso e che non sono gia' in lista."""
    d = _carica()
    in_lista = {x["testo"].lower() for x in d["liste"].get("spesa", []) if not x["fatto"]}
    ab = sorted(d["abitudini"].items(), key=lambda kv: -kv[1])
    return [k for k, n in ab if n >= 2 and k not in in_lista][:12]


def testo_lista(nome):
    d = dati()
    voci = [v for v in d["liste"].get(nome, []) if not v["fatto"]]
    righe = ["Lista " + nome + ":"]
    if nome == "spesa":
        for r in REPARTI:
            g = [v for v in voci if v["rep"] == r]
            if g:
                righe.append("")
                righe.append(r.upper())
                righe += ["- " + (v.get("qta", "") + " " if v.get("qta") else "") + v["testo"] for v in g]
    else:
        righe += ["- " + v["testo"] + (" (" + v["scad"] + ")" if v.get("scad") else "") + (" x" + v["qta"] if v.get("qta") else "") for v in voci]
    return "\n".join(righe)


def testo_nota(identificativo):
    for n in dati()["note"]:
        if n["id"] == identificativo:
            return n["titolo"] + "\n\n" + n["testo"]
    raise ValueError("Nota non trovata.")


def salva_file(tipo, nome):
    from pathlib import Path
    cart = Path.home() / "Documents" / "Jarvis" / "Note"
    cart.mkdir(parents=True, exist_ok=True)
    testo = testo_lista(nome) if tipo == "lista" else testo_nota(int(nome))
    base_nome = re.sub(r"[^\w\- ]", "", ("lista " + nome) if tipo == "lista" else testo.split("\n")[0])[:40].strip() or "nota"
    f = cart / (base_nome + ".txt")
    f.write_text(testo, encoding="utf-8")
    return str(f)


def promemoria(testo, quando):
    from agenti import agenda
    dt = datetime.datetime.fromisoformat(str(quando))
    if dt < datetime.datetime.now():
        raise ValueError("Quel momento e' gia' passato.")
    agenda._salva_voce(str(testo)[:120], dt)
    return dt.isoformat(timespec="minutes")


def ai_riassumi(identificativo):
    import motore
    t = testo_nota(identificativo)
    r, _ = motore.chiedi([{"role": "system", "content": "Riassumi in italiano la nota seguente in 2-4 frasi o punti brevi. Usa solo cio' che c'e' scritto. Niente markdown."},
                          {"role": "user", "content": t[:6000]}], 400, contesto=False)
    if not r:
        raise RuntimeError("Nessuna intelligenza disponibile adesso.")
    return r.strip()


def ai_ordina(lista):
    """Riordina le voci aperte di una lista per priorita' (spesa: per reparto, senza AI)."""
    d = dati()
    voci = d["liste"].get(lista, [])
    aperte = [v for v in voci if not v["fatto"]]
    if len(aperte) < 2:
        return 0
    if lista == "spesa":
        ordine = [v["id"] for r in REPARTI for v in aperte if v["rep"] == r]
    else:
        import motore
        elenco = "\n".join(f"{v['id']}: {v['testo']}" + (f" (scade {v['scad']})" if v.get("scad") else "") for v in aperte)
        r, _ = motore.chiedi([{"role": "system", "content": "Ordina queste voci di una lista dalla piu' urgente/importante alla meno. Considera le scadenze (oggi e' " + datetime.date.today().isoformat() + "). "
                               "Rispondi SOLO con un array JSON dei numeri id nel nuovo ordine, senza altro testo."}, {"role": "user", "content": elenco}], 200, contesto=False)
        m = re.search(r"\[[\d,\s]*\]", r or "")
        if not m:
            raise RuntimeError("Non sono riuscito a ordinare adesso.")
        ordine = [i for i in json.loads(m.group(0)) if isinstance(i, int)]
    riordina(lista, ordine + [v["id"] for v in voci if v["fatto"]])
    return len(aperte)


# ---------------- comandi vocali ----------------
def _nome_lista(c):
    if re.search(r"\b(spesa|comprare|supermercato)\b", c):
        return "spesa"
    if re.search(r"\b(da fare|cose da fare|todo|faccende)\b", c):
        return "da fare"
    m = re.search(r"\blista\s+" + NOMI_LISTA + r"([a-zà-ù ]{2,30})", c)
    if m:
        return m.group(1).strip()
    return "spesa"


def _voci(testo):
    testo = re.sub(r"^(il|lo|la|le|i|gli|un|una|dei|delle|degli)\s+", "", testo.strip())
    parti = re.split(r",|\s+e\s+", testo)
    return [p.strip(" .") for p in parti if p.strip(" .")]


def riconosce(c):
    return re.search(r"\b(lista|liste|nota|note|appunto|appunti|devo comprare|da fare|ho comprato|annota|appunta|spesa|spunta|depenna)\b", c) is not None \
        and not re.search(r"\b(file|documento|word|excel|mail|email)\b", c)


def _leggi_lista(lista):
    el = [x["testo"] for x in dati()["liste"].get(lista, []) if not x["fatto"]]
    if not el:
        return f"La lista {lista} e' vuota."
    elenco = ", ".join(el[:10])
    resto = f" e altre {len(el) - 10} voci" if len(el) > 10 else ""
    return f"Nella lista {lista} hai: {elenco}{resto}."


def esegui(c):
    eventi.emetti("agente", id="codex")
    # note
    m = re.search(r"(?:prendi nota|annota|appunta|nuova nota|segna una nota|scrivi (?:una )?(?:nota|appunto)|crea una nota)[:,]?\s*(?:che\s+)?(.+)", c)
    if m:
        aggiungi_nota(m.group(1).strip())
        return "Nota salvata."
    m = re.search(r"(?:cerca|trova|cercami)\s+(.+?)\s+(?:nelle|nei|tra le|tra i|negli)\s+(?:note|appunti|liste)", c)
    if m:
        r = cerca(m.group(1))
        eventi.emetti("codex_cerca", testo=m.group(1))
        if not r["note"] and not r["voci"]:
            return "Non ho trovato niente."
        return f"Ho trovato {len(r['note'])} note e {len(r['voci'])} voci. " + " ".join((n["titolo"] + ".") for n in r["note"][:3])
    if re.search(r"(ripristina|recupera|riprendi).{0,25}(cancellat|eliminat|cestino)", c):
        x = cestino()
        if not x:
            return "Il cestino e' vuoto."
        ripristina(x[0]["id"])
        return "Fatto, ho recuperato l'ultima cosa cancellata."
    if re.search(r"\b(leggi|leggimi|mostra|dimmi|quali sono)\b.*\b(note|appunti|nota)\b|\bultima nota\b", c):
        n = sorted(dati()["note"], key=lambda x: x.get("data", ""))[-3:]
        if not n:
            return "Non hai ancora nessuna nota."
        return "Le tue ultime note: " + " ".join(f"{x['titolo']}: {x['testo']}." if x.get("titolo") and x["titolo"] != x["testo"] else f"{x['testo']}." for x in reversed(n))
    if re.search(r"\b(cancella|elimina|togli)\b.*\b(ultima nota)\b", c):
        n = sorted(dati()["note"], key=lambda x: x.get("data", ""))
        if n:
            elimina_nota(n[-1]["id"])
            return "Ho cancellato l'ultima nota."
        return "Non ci sono note."
    # liste
    lista = _nome_lista(c)
    m = re.search(r"(?:svuota|cancella tutto da|azzera)\s+(?:la\s+)?lista", c)
    if m:
        svuota(lista)
        return f"Ho svuotato la lista {lista}."
    m = re.search(r"(?:ho comprato|ho preso|ho fatto|ho finito|spunta|depenna)\s+(.+)", c) if not re.search(r"\b(dalla|dal|dalle)\b", c) else None
    if m:
        tot = sum(segna_fatte(lista, v) for v in _voci(m.group(1)))
        return "Segnato come fatto." if tot else "Non l'ho trovato nella lista."
    m = re.search(r"(?:togli|rimuovi|cancella|elimina|depenna|spunta)\s+(.+?)\s+(?:dalla|dal|da)\s+(?:la\s+)?(?:lista|elenco|spesa)", c) \
        or re.search(r"(?:togli|rimuovi|cancella|elimina|depenna)\s+(.+?)\s+dalle cose da fare", c)
    if m:
        tot = sum(segna_fatte(lista, v) for v in _voci(m.group(1)))
        return "Fatto, l'ho tolto dalla lista." if tot else "Non l'ho trovato nella lista."
    m = re.search(r"(?:aggiungi|metti|segna|inserisci|scrivi|aggiungimi|mettimi)\s+(.+?)\s+(?:alla|nella|sulla|in|su|alle|nelle|al|nel)\s+(?:la\s+)?(?:lista|liste|spesa|cose da fare)", c) \
        or re.search(r"devo comprare\s+(.+)", c) \
        or re.search(r"(?:aggiungi|metti|segna)\s+(.+?)\s+(?:alle|nelle) cose da fare", c)
    if m:
        voci = _voci(m.group(1))
        if "da fare" in c and "comprare" not in c:
            lista = "da fare"
        nuove = aggiungi_voci(lista, voci)
        if not nuove:
            return "C'e' gia' nella lista."
        return f"Aggiunto alla lista {lista}: " + ", ".join(nuove) + "."
    if re.search(r"\b(cosa|che cosa|quali|leggi|leggimi|mostra|dimmi|elenca)\b", c):
        return _leggi_lista(lista)
    return "Dimmi cosa vuoi aggiungere alla lista, oppure di prendere una nota."
