"""AURORA: il briefing del mattino (e di ogni momento): meteo, impegni, posta e notizie."""
import datetime
import json
import re
import threading
import time
import urllib.parse
import urllib.request

import base
import eventi
import memoria

NOME = "Briefing"
GIORNI = ["lunedi'", "martedi'", "mercoledi'", "giovedi'", "venerdi'", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
        "ottobre", "novembre", "dicembre"]


def riconosce(c):
    return re.search(r"\b(briefing|riepilogo (della )?giornata|riassunto (della )?giornata|com'?è la giornata|"
                     r"programma di oggi|cosa mi aspetta oggi|com'?è la mia giornata)\b", c) is not None \
        or re.match(r"\s*(buongiorno|buon giorno|buon pomeriggio|buonasera|buona sera)\b", c) is not None


def _nome():
    for f in memoria.fatti():
        m = re.search(r"[Ss]i chiama (\w+)", f)
        if m:
            return m.group(1)
    return ""


def _saluto(ora):
    return "Buongiorno" if ora < 13 else "Buon pomeriggio" if ora < 18 else "Buonasera"


def _attendi_dati(secondi=18):
    """All'accensione i calendari e il meteo arrivano qualche secondo dopo: aspetto invece di dire che non li leggo."""
    fine = time.time() + secondi
    while time.time() < fine:
        l = _live()
        if l.get("impegni") and l.get("meteo"):
            return
        time.sleep(1)


def _live():
    try:
        import live
        return live._ultimo
    except Exception:
        return {}


def _meteo(l):
    m, p = l.get("meteo"), l.get("posizione", {})
    if not m:
        return None
    dove = f"A {p['citta']}" if p.get("citta") else "Qui"
    t = f"{dove} ci sono {m['temp']} gradi, {m['desc'].lower()}, con minime di {m['tmin']} e massime di {m['tmax']}."
    if m.get("pioggia", 0) >= 40:
        t += f" La probabilita' di pioggia e' del {m['pioggia']} per cento: porta l'ombrello."
    return t


def _impegni(l, domani=False):
    imp = l.get("impegni")
    if not imp:
        return "Non riesco ancora a leggere i tuoi calendari."
    ora = datetime.datetime.now()
    oggi = ora.date()
    if domani:
        ora = datetime.datetime.combine(oggi + datetime.timedelta(days=1), datetime.time(0, 0))
        oggi = oggi + datetime.timedelta(days=1)
    vivi = []
    for ev in (imp.get("calendario") or imp.get("elenco") or []):
        try:
            ini = datetime.datetime.fromisoformat(ev["inizio"])
            fin = datetime.datetime.fromisoformat(ev["fine"])
        except Exception:
            continue
        if ev.get("tutto_giorno"):
            if ini.date() <= oggi < max(fin.date(), ini.date() + datetime.timedelta(days=1)):
                vivi.append((datetime.datetime.combine(oggi, datetime.time(0, 0)), ev, True))
        elif ini.date() == oggi and fin >= ora:
            vivi.append((ini, ev, False))
    vivi.sort(key=lambda x: x[0])
    if not vivi:
        return "Domani non hai impegni." if domani else "Oggi non hai altri impegni."
    n = len(vivi)
    parti = []
    for ini, ev, tutto in vivi[:5]:
        parti.append(f"{ev['titolo'][:70]}, tutto il giorno" if tutto else f"alle {ini.hour}:{ini.minute:02d} {ev['titolo'][:70]}")
    resto = f" e altri {n - 5}" if n > 5 else ""
    quando = "Domani hai" if domani else "Hai"
    return (f"{quando} un impegno: {parti[0]}." if n == 1 else f"{quando} {n} impegni: " + "; ".join(parti) + resto + ".")


def _posta():
    try:
        from agenti import email_agent
        if not email_agent._account() and not email_agent._outlook_attivo():
            return None
        tot, tutte, _ = email_agent._raccogli(3, False)
    except Exception as e:
        print("(briefing posta:", e, ")")
        return None
    if tot == 0:
        return "Non hai email non lette."
    mitt = []
    for m in tutte:
        if m["da"] not in mitt:
            mitt.append(m["da"])
    return f"Hai {tot} email non lette. Le piu' recenti sono di " + ", ".join(mitt[:3]) + "."


def _promemoria(domani=False):
    """I promemoria di Jarvis che cadono oggi (o domani, la sera)."""
    try:
        from agenti import agenda
        giorno = (datetime.datetime.now() + datetime.timedelta(days=1 if domani else 0)).date()
        voci = []
        for v in agenda._attive():
            try:
                dt = datetime.datetime.fromisoformat(v["quando"])
            except Exception:
                continue
            if dt.date() == giorno and (domani or dt >= datetime.datetime.now() - datetime.timedelta(hours=1)):
                voci.append((dt, v["titolo"]))
        voci.sort()
    except Exception as e:
        print("(briefing promemoria:", e, ")")
        return None
    if not voci:
        return None
    return ("Domani hai " if domani else "Oggi hai ") + str(len(voci)) + (" promemoria: " if len(voci) > 1 else " promemoria: ") + "; ".join(f"{d:%H:%M} {t}" for d, t in voci[:5]) + "."


def _scadenze():
    """Voci delle liste con scadenza oggi o domani, e quante cose ci sono sulla lista della spesa."""
    try:
        from agenti import codex
        d = codex._carica()
        oggi = datetime.date.today().isoformat()
        domani = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        scad, spesa = [], 0
        for nome, voci in (d.get("liste") or {}).items():
            for v in voci:
                if v.get("fatto"):
                    continue
                if nome == "spesa":
                    spesa += 1
                if v.get("scad") in (oggi, domani):
                    scad.append(f"{v['testo']} ({'oggi' if v['scad'] == oggi else 'domani'})")
    except Exception as e:
        print("(briefing scadenze:", e, ")")
        return None
    t = []
    if scad:
        t.append("Da fare: " + ", ".join(scad[:5]) + ".")
    if spesa:
        t.append(f"Nella lista della spesa hai {spesa} {'voce' if spesa == 1 else 'voci'}.")
    return " ".join(t) or None


def _whatsapp():
    try:
        import wa_ponte
        st = wa_ponte.stato()
        if st.get("stato") in ("spento", "errore"):
            return None
        chats = st.get("chats") or []
        n = sum(int(c.get("n", 1) or 1) for c in chats)
    except Exception:
        return None
    return f"Hai {n} messaggi WhatsApp da {len(chats)} chat." if n else None


def _notizie():
    if base.CONFIG.get("briefing_notizie", True) is False:
        return None
    try:
        from agenti import atlas
        t = atlas.titoli(None, 3)
    except Exception as e:
        print("(briefing notizie:", e, ")")
        return None
    if not t:
        return None
    return "Dalle notizie: " + " ".join(x["titolo"].rstrip(".") + "." for x in t)




# ---------------- impostazioni di AURORA ----------------
FILE = base.DATI / "aurora.json"
_bl = threading.Lock()
TITOLI = {"meteo": "Meteo", "impegni": "Impegni di oggi", "domani": "Impegni di domani", "posta": "Posta", "notizie": "Notizie", "mercati": "Mercati", "promemoria": "Promemoria", "liste": "Liste e scadenze", "whatsapp": "WhatsApp"}
STANDARD = [{"id": "meteo", "m": True, "s": True}, {"id": "impegni", "m": True, "s": False}, {"id": "domani", "m": False, "s": True},
            {"id": "posta", "m": True, "s": True}, {"id": "notizie", "m": True, "s": False}, {"id": "mercati", "m": False, "s": True},
            {"id": "promemoria", "m": True, "s": True}, {"id": "liste", "m": True, "s": False}, {"id": "whatsapp", "m": False, "s": False}]
GIORNI_BR = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]


def config():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        d = {}
    ids = [x.get("id") for x in d.get("sezioni", [])]
    sez = [x for x in d.get("sezioni", []) if x.get("id") in TITOLI]
    for x in STANDARD:
        if x["id"] not in ids:
            sez.append(dict(x))
    orari = []
    for o in d.get("orari", [])[:12]:
        try:
            h, m = str(o["ora"]).split(":")
            orari.append({"id": str(o.get("id") or int(time.time() * 1000))[:20], "ora": f"{int(h) % 24:02d}:{int(m) % 60:02d}", "genere": "sera" if o.get("genere") == "sera" else "mattino",
                          "giorni": [g for g in o.get("giorni", range(7)) if g in range(7)] or list(range(7)), "voce": o.get("voce") is not False, "attivo": o.get("attivo") is not False})
        except Exception:
            continue
    return {"sezioni": [{"id": x["id"], "m": bool(x.get("m")), "s": bool(x.get("s"))} for x in sez], "orari": orari, "notizie_n": max(1, min(6, int(d.get("notizie_n", 3))))}


def config_salva(cfg):
    c = {"sezioni": cfg.get("sezioni", []), "orari": cfg.get("orari", []), "notizie_n": cfg.get("notizie_n", 3)}
    with _bl:
        FILE.write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
    return config()


# ---------------- previsioni ----------------
_prev = {"t": 0, "d": None}


def previsioni():
    """Le previsioni dei prossimi giorni (Open-Meteo, gratis)."""
    if _prev["d"] and time.time() - _prev["t"] < 1200:
        return _prev["d"]
    import live
    pos = live._posizione
    if not pos:
        raise RuntimeError("Posizione non ancora disponibile.")
    q = urllib.parse.urlencode({"latitude": pos["lat"], "longitude": pos["lon"], "timezone": "auto", "forecast_days": 7,
                                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max"})
    with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?" + q, timeout=10) as r:
        d = json.loads(r.read().decode("utf-8"))["daily"]
    out = []
    for i, g in enumerate(d["time"]):
        dt = datetime.date.fromisoformat(g)
        out.append({"data": g, "giorno": "Oggi" if i == 0 else "Domani" if i == 1 else GIORNI[dt.weekday()].rstrip("'").capitalize() + " " + str(dt.day),
                    "desc": live.METEO.get(d["weather_code"][i], "Variabile"), "codice": d["weather_code"][i], "tmax": round(d["temperature_2m_max"][i]),
                    "tmin": round(d["temperature_2m_min"][i]), "pioggia": d["precipitation_probability_max"][i] or 0, "vento": round(d["wind_speed_10m_max"][i])})
    res = {"citta": pos.get("citta", ""), "giorni": out}
    _prev.update(t=time.time(), d=res)
    return res


def _meteo_domani():
    try:
        g = previsioni()["giorni"][1]
    except Exception:
        return None
    t = f"Domani previsto {g['desc'].lower()}, tra {g['tmin']} e {g['tmax']} gradi."
    if g["pioggia"] >= 40:
        t += f" Pioggia al {g['pioggia']} per cento."
    return t


def _mercati():
    try:
        from agenti import atlas
        voci = [(x["simbolo"], x["nome"]) for x in atlas.listino()] or atlas.STANDARD["mercati"][:3]
        q = [x for x in atlas.quote_gruppo(voci[:5]) if not x.get("errore")]
    except Exception as e:
        print("(briefing mercati:", e, ")")
        return None, []
    if not q:
        return None, []
    def f(x):
        v = x["var"]
        return f"{x['nome']} {'+' if v >= 0 else ''}{v:.1f}%".replace(".", ",")
    return "Mercati: " + ", ".join(f(x) for x in q) + ".", q


def _passati_oggi(l):
    imp = l.get("impegni") or {}
    adesso = datetime.datetime.now()
    n = 0
    for ev in (imp.get("calendario") or imp.get("elenco") or []):
        try:
            fin = datetime.datetime.fromisoformat(ev["fine"])
            ini = datetime.datetime.fromisoformat(ev["inizio"])
        except Exception:
            continue
        if not ev.get("tutto_giorno") and ini.date() == adesso.date() and fin < adesso:
            n += 1
    return n


def costruisci(genere="mattino"):
    """Il briefing come elenco di sezioni: servono sia per la voce sia per lo schermo."""
    sera = genere == "sera"
    adesso = datetime.datetime.now()
    nome = _nome()
    saluto = f"{_saluto(adesso.hour) if not sera else 'Buonasera'}{' ' + nome if nome else ''}. Oggi e' {GIORNI[adesso.weekday()]} {adesso.day} {MESI[adesso.month - 1]}."
    cfg = config()
    l = _live()
    out = []
    for x in cfg["sezioni"]:
        if not x["s" if sera else "m"]:
            continue
        k, testo, extra = x["id"], None, {}
        try:
            if k == "meteo":
                eventi.emetti("agente", id="aurora")
                testo = _meteo_domani() if sera else _meteo(l)
                if not testo and not sera:
                    testo = None
            elif k == "impegni":
                eventi.emetti("agente", id="chronos")
                testo = _impegni(l)
            elif k == "domani":
                eventi.emetti("agente", id="chronos")
                passati = _passati_oggi(l) if sera else 0
                testo = (f"Oggi hai avuto {passati} impegn{'o' if passati == 1 else 'i'}. " if passati else "") + _impegni(l, True)
            elif k == "promemoria":
                eventi.emetti("agente", id="chronos")
                testo = _promemoria(sera)
            elif k == "liste":
                eventi.emetti("agente", id="codex")
                testo = _scadenze()
            elif k == "whatsapp":
                eventi.emetti("agente", id="iris")
                testo = _whatsapp()
            elif k == "posta":
                eventi.emetti("agente", id="hermes")
                testo = _posta()
            elif k == "notizie":
                eventi.emetti("agente", id="atlas")
                from agenti import atlas
                t = atlas.titoli(None, cfg["notizie_n"])
                if t:
                    testo = "Dalle notizie: " + " ".join(y["titolo"].rstrip(".") + "." for y in t)
                    extra = {"notizie": [{"titolo": y["titolo"], "fonte": y.get("fonte", ""), "url": y.get("url", "")} for y in t]}
            elif k == "mercati":
                eventi.emetti("agente", id="atlas")
                testo, q = _mercati()
                extra = {"quote": [{"nome": y["nome"], "prezzo": y["prezzo"], "var": y["var"], "valuta": y.get("valuta", "")} for y in q]}
        except Exception as e:
            print("(briefing", k, ":", e, ")")
        if testo:
            out.append(dict({"id": k, "titolo": TITOLI[k], "testo": testo}, **extra))
    return {"genere": genere, "saluto": saluto, "sezioni": out, "ora": adesso.strftime("%H:%M")}


def esegui(c=""):
    c = (c or "").lower()
    m = re.search(r"(?:programma|imposta|metti|fissa|attiva)\w*.{0,30}briefing.{0,25}\balle?\s+(\d{1,2})(?:[:.e\s]+(\d{2}))?", c)
    if m:
        ora = int(m.group(1)) % 24
        mi = int(m.group(2) or 0) % 60
        cfg = config()
        genere = "sera" if ora >= 16 else "mattino"
        cfg["orari"] = [o for o in cfg["orari"] if o["genere"] != genere] + [{"id": genere, "ora": f"{ora:02d}:{mi:02d}", "genere": genere, "giorni": list(range(7)), "voce": True, "attivo": True}]
        config_salva(cfg)
        eventi.emetti("aurora_config")
        return f"Fatto: il briefing {'della sera' if genere == 'sera' else 'del mattino'} parte ogni giorno alle {ora}:{mi:02d}."
    if re.search(r"(disattiva|spegni|togli|annulla|cancella)\w*.{0,25}briefing.{0,20}(automatic|orari)", c):
        cfg = config()
        for o in cfg["orari"]:
            o["attivo"] = False
        config_salva(cfg)
        eventi.emetti("aurora_config")
        return "Va bene, ho spento i briefing automatici."
    genere = "sera" if re.search(r"\b(sera|serale|buonasera|buona sera)\b", c) else "mattino"
    eventi.emetti("agente", id="aurora")
    _attendi_dati()
    b = costruisci(genere)
    eventi.emetti("aurora_briefing", genere=b["genere"], saluto=b["saluto"], sezioni=b["sezioni"], ora=b["ora"])
    return [b["saluto"]] + [x["testo"] for x in b["sezioni"]]


# ---------------- briefing programmati ----------------
FATTI = base.DATI / "aurora_fatti.json"


def _fatti():
    try:
        return json.loads(FATTI.read_text(encoding="utf-8"))
    except Exception:
        return {}


def programmatore(pronuncia, parla):
    """Controlla ogni 20 secondi se e' l'ora di un briefing. Se il PC si accende fino a 90 minuti dopo, lo fa partire lo stesso."""
    while True:
        try:
            adesso = datetime.datetime.now()
            oggi = adesso.date().isoformat()
            fatti = _fatti()
            for o in config()["orari"]:
                if not o["attivo"] or adesso.weekday() not in o["giorni"] or fatti.get(o["id"]) == oggi:
                    continue
                h, m = map(int, o["ora"].split(":"))
                ritardo = (adesso - adesso.replace(hour=h, minute=m, second=0, microsecond=0)).total_seconds() / 60
                if 0 <= ritardo <= (240 if o["genere"] == "mattino" else 90):
                    fatti[o["id"]] = oggi
                    FATTI.write_text(json.dumps(fatti), encoding="utf-8")
                    _attendi_dati()
                    b = costruisci(o["genere"])
                    eventi.emetti("aurora_briefing", genere=b["genere"], saluto=b["saluto"], sezioni=b["sezioni"], ora=b["ora"])
                    eventi.emetti("avviso", titolo="AURORA", testo="Il tuo briefing " + ("della sera" if o["genere"] == "sera" else "del mattino") + " e' pronto.")
                    if o["voce"]:
                        pronuncia([b["saluto"]] + [x["testo"] for x in b["sezioni"]])
        except Exception as e:
            print("(programmatore briefing:", e, ")")
        time.sleep(20)


def automatico():
    """Una volta al giorno, al primo avvio del mattino, se attivato in config.json."""
    if not base.CONFIG.get("briefing_automatico"):
        return None
    try:
        # se c'e' un orario fisso per il mattino, ci pensa il programmatore: due briefing insieme si sovrapponevano
        if any(o["attivo"] and o["genere"] == "mattino" for o in config()["orari"]):
            return None
    except Exception:
        pass
    adesso = datetime.datetime.now()
    if not 5 <= adesso.hour < 12:
        return None
    f = base.DATI / "briefing_data.txt"
    try:
        if f.read_text(encoding="utf-8").strip() == adesso.date().isoformat():
            return None
    except Exception:
        pass
    f.write_text(adesso.date().isoformat(), encoding="utf-8")
    return esegui()
