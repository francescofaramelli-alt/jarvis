"""UTILITA': meteo a voce, timer e sveglie, dado e moneta. Cio' che nella finestra si fa con un tocco, qui si fa con la voce."""
import datetime
import random
import re
import threading
import time

import eventi

NOME = "Utilita"

METEO_RX = r"\b(che tempo fa|com'?è il tempo|come è il tempo|meteo|previsioni|pioverà|pioverebbe|piove|ombrello|che tempo (farà|fara)|fa freddo|fa caldo|nevicherà)\b"
TIMER_RX = r"\b(timer|cronometro|sveglia|svegliami|svegliarmi)\b"
DADO_RX = r"\b(dado|dadi|moneta|testa o croce|croce o testa|d\d{1,3})\b"
_NUM = {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9, "dieci": 10,
        "quindici": 15, "venti": 20, "trenta": 30, "quaranta": 40, "quarantacinque": 45, "sessanta": 60, "mezz": 0.5}
_GIORNI = ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"]
_TIMERS = []  # {"id","fine","etichetta","stop"}
_LOCK = threading.Lock()


CITTA_RX = r"\b(?:a|ad|in|per|di)\s+(?!domani|dopodomani|oggi|stasera|stanotte|casa|me|noi|questo|questa|queste|quel|quella|settimana|weekend|fine|luned|marted|mercoled|gioved|venerd|sabato|domenica)[a-z']{3,}"


def riconosce(c):
    if re.search(TIMER_RX, c) or re.search(DADO_RX, c):
        return True
    return bool(re.search(METEO_RX, c))


def _num(s):
    s = s.strip().lower()
    return int(s) if s.isdigit() else _NUM.get(s)


# ---------------- meteo ----------------
def _giorno_chiesto(c):
    if re.search(r"\bdopodomani\b", c):
        return 2
    if re.search(r"\bdomani\b", c):
        return 1
    for i, g in enumerate(_GIORNI):
        if re.search(r"\b" + g[:-1] + r"[iì]\b", c.replace("ì", "i")) or g in c.replace("ì", "i"):
            oggi = datetime.date.today().weekday()
            return (i - oggi) % 7 or 7
    return 0


_NON_CITTA = r"(?:domani|dopodomani|oggi|stasera|stanotte|adesso|ora|qui|qua|casa|settimana|weekend|fine|luned|marted|mercoled|gioved|venerd|sabato|domenica|prossim|di|a|in|per|che|come|com|e|il|la|lo|le|un|una|mi|dimmi|dammi|dai|fammi|fa|fara|sara|sar|oggi|tempo|meteo)"


def _citta_chiesta(c):
    # forma breve: 'meteo roma', 'meteo di roma domani', 'che tempo fa roma'
    mb = re.search(r"\b(?:meteo|previsioni|tempo fa|tempo)\s+(?:di\s+|a\s+|per\s+|in\s+)?((?!" + _NON_CITTA + r"\b)[a-z']{3,}(?:\s+(?!" + _NON_CITTA + r"\b)[a-z']{3,})?)", c)
    if mb and not re.search(CITTA_RX, c):
        return mb.group(1).strip()
    m = re.search(CITTA_RX, c) or re.search(r"\b(?:a|ad|in|per|di)\s+(?:la|le|il|lo)\s+(?!fine|settimana|weekend|prossim|giorn|mattin|pomerigg|sera|notte|week)[a-z']{3,}", c)
    if not m:
        return ""
    nome = re.sub(r"^(?:a|ad|in|per|di)\s+(?:(?:la|le|il|lo)\s+)?", "", m.group(0))
    # prendo anche i nomi di piu' parole (es. 'la spezia', 'new york', 'san marino')
    resto = c[m.end():]
    mm = re.match(r"((?:\s+(?!domani|dopodomani|oggi|stasera|stanotte|settimana|weekend|luned|marted|mercoled|gioved|venerd|sabato|domenica|che|come|se|o\b|e\b)[a-z']{2,}){0,2})", resto)
    return (nome + (mm.group(1) if mm else "")).strip()


def _previsioni_citta(nome):
    import json, urllib.parse, urllib.request
    q = urllib.parse.urlencode({"name": nome, "count": 1, "language": "it"})
    with urllib.request.urlopen("https://geocoding-api.open-meteo.com/v1/search?" + q, timeout=8) as r:
        ris = (json.loads(r.read().decode("utf-8")).get("results") or [None])[0]
    if not ris:
        return None
    import live
    q = urllib.parse.urlencode({"latitude": ris["latitude"], "longitude": ris["longitude"], "timezone": "auto", "forecast_days": 7,
                                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
    with urllib.request.urlopen("https://api.open-meteo.com/v1/forecast?" + q, timeout=10) as r:
        d = json.loads(r.read().decode("utf-8"))["daily"]
    giorni = [{"giorno": "", "desc": live.METEO.get(d["weather_code"][i], "Variabile"), "tmax": round(d["temperature_2m_max"][i]),
               "tmin": round(d["temperature_2m_min"][i]), "pioggia": d["precipitation_probability_max"][i] or 0} for i in range(len(d["time"]))]
    for i, g in enumerate(d["time"]):
        giorni[i]["giorno"] = _GIORNI[datetime.date.fromisoformat(g).weekday()].capitalize()
    return {"citta": ris.get("name", nome), "giorni": giorni}


def _meteo(c):
    from agenti import briefing
    try:
        citta = _citta_chiesta(c)
        p = _previsioni_citta(citta) if citta else None
        if citta and not p:
            return f"Non trovo la città {citta}: me la ripeti?"
        if not p:
            p = briefing.previsioni()
    except Exception:
        return "Non riesco a leggere le previsioni in questo momento."
    n = _giorno_chiesto(c)
    g = p["giorni"][min(n, len(p["giorni"]) - 1)]
    quando = {0: "Oggi", 1: "Domani", 2: "Dopodomani"}.get(n, g["giorno"])
    luogo = f" a {p['citta']}" if p.get("citta") else ""
    t = f"{quando}{luogo}: {g['desc'].lower()}, tra {g['tmin']} e {g['tmax']} gradi."
    if g["pioggia"] >= 40:
        t += f" Pioggia probabile, al {g['pioggia']} per cento: porta l'ombrello."
    elif re.search(r"ombrello|piov", c):
        t += f" Probabilita di pioggia {g['pioggia']} per cento: non serve l'ombrello."
    return t


# ---------------- timer e sveglie ----------------
def _durata(c):
    """Secondi in 'timer di 10 minuti', 'tra mezz'ora', 'un'ora e mezza'. None se non c'e' una durata."""
    c = c.replace("mezz'ora", "mezz ora").replace("un'ora", "un ora")
    tot, trovato = 0.0, False
    for m in re.finditer(r"(\d+(?:[.,]\d+)?|[a-z]+)\s*(second\w*|secondi|sec|minut\w*|min|ore|ora|h)\b", c):
        v = m.group(1).replace(",", ".")
        try:
            x = float(v)
        except ValueError:
            x = _NUM.get(v)
        if x is None:
            continue
        u = m.group(2)
        tot += x * (1 if u.startswith("sec") else 60 if u.startswith("min") else 3600)
        trovato = True
    if re.search(r"\be mezza\b|\be mezzo\b", c) and trovato:
        tot += 1800 if re.search(r"\bor[ae]\b", c) else 30
    if re.search(r"\bmezz ora\b", c) and not trovato:
        tot, trovato = 1800, True
    return int(tot) if trovato and tot > 0 else None


def _ora_sveglia(c):
    m = re.search(r"\b(?:alle|per le|all')\s*(\d{1,2})(?:\s*(?:[:.]|e)\s*(\d{2}))?", c)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2) or 0)
    if h > 23 or mi > 59:
        return None
    if re.search(r"\b(del pomeriggio|di sera|di pomeriggio|stasera|di notte)\b", c) and h < 12:
        h += 12
    adesso = datetime.datetime.now()
    d = adesso.replace(hour=h, minute=mi, second=0, microsecond=0)
    if d <= adesso:
        d += datetime.timedelta(days=1)
    return d


def _parla(testo):
    try:
        import voce
        voce.parla(testo)
    except Exception as e:
        print("(utili parla:", e, ")")


def _suona(t):
    for _ in range(3):
        if t["stop"].is_set():
            break
        eventi.emetti("avviso", titolo=t["etichetta"], testo="Timer", fonte="Jarvis")
        _parla(("Il tuo " + t["etichetta"].lower() + " è scaduto.") if t["tipo"] == "timer" else "Sveglia! " + t["etichetta"] + ".")
        if t["stop"].wait(20):
            break


def _avvia(secondi, etichetta, tipo):
    t = {"fine": time.time() + secondi, "etichetta": etichetta, "tipo": tipo, "stop": threading.Event()}

    def corpo():
        if not t["stop"].wait(secondi):
            _suona(t)
        with _LOCK:
            if t in _TIMERS:
                _TIMERS.remove(t)
    with _LOCK:
        _TIMERS.append(t)
    threading.Thread(target=corpo, daemon=True).start()


def _a_voce(s):
    if s < 60:
        return f"{s} secondi"
    m, sec = divmod(s, 60)
    if m < 60:
        return f"{m} minuti" + (f" e {sec} secondi" if sec else "")
    h, m = divmod(m, 60)
    return f"{h} " + ("ora" if h == 1 else "ore") + (f" e {m} minuti" if m else "")


def _cmd_timer(c):
    if re.search(r"\b(annulla|cancella|elimina|togli|ferma|stop|basta|spegni)\b", c):
        with _LOCK:
            n = len(_TIMERS)
            for t in _TIMERS:
                t["stop"].set()
            _TIMERS.clear()
        return "Fatto, ho fermato timer e sveglie." if n else "Non c'è nessun timer attivo."
    if re.search(r"\b(quanto manca|quanto resta|a che punto|che timer|timer attiv)", c):
        with _LOCK:
            att = [(t["etichetta"], int(t["fine"] - time.time())) for t in _TIMERS if t["fine"] > time.time()]
        if not att:
            return "Non hai timer attivi."
        return " ".join(f"{e}: mancano {_a_voce(max(s, 1))}." for e, s in att)
    if re.search(r"\bsveglia|svegliami|svegliarmi", c):
        d = _ora_sveglia(c)
        if d is None:
            s = _durata(c)
            if s:
                _avvia(s, "Sveglia", "sveglia")
                return f"Ok, ti sveglio tra {_a_voce(s)}."
            return "A che ora vuoi la sveglia?"
        _avvia((d - datetime.datetime.now()).total_seconds(), "Sveglia delle %02d:%02d" % (d.hour, d.minute), "sveglia")
        giorno = "domani" if d.date() != datetime.date.today() else "oggi"
        return f"Sveglia impostata per {giorno} alle {d.hour:02d}:{d.minute:02d}."
    s = _durata(c)
    if not s:
        return "Per quanto tempo? Ad esempio: timer di dieci minuti."
    _avvia(s, "Timer di " + _a_voce(s), "timer")
    return f"Timer di {_a_voce(s)} avviato."


# ---------------- dado e moneta ----------------
def _cmd_dado(c):
    if re.search(r"\b(moneta|testa o croce|croce o testa)\b", c):
        return "È uscita " + random.choice(["testa", "croce"]) + "."
    m = re.search(r"\b(\d+)\s*dadi\b", c) or re.search(r"\b(due|tre|quattro)\s+dadi\b", c)
    n = (_num(m.group(1)) if m else 1) or 1
    n = max(1, min(n, 6))
    f = re.search(r"\b[dD](\d{1,3})\b|\b(\d{1,3}) facce\b", c)
    facce = int(f.group(1) or f.group(2)) if f else 6
    facce = max(2, min(facce, 100))
    usc = [random.randint(1, facce) for _ in range(n)]
    if n == 1:
        return f"È uscito {usc[0]}."
    return "Sono usciti " + ", ".join(map(str, usc)) + f". Totale {sum(usc)}."


def esegui(c):
    if re.search(TIMER_RX, c):
        return _cmd_timer(c)
    if re.search(DADO_RX, c):
        return _cmd_dado(c)
    return _meteo(c)
