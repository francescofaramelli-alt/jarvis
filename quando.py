"""Capisce date e orari scritti o detti in italiano (senza librerie esterne)."""
import datetime
import re

NUMERI = {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7,
          "otto": 8, "nove": 9, "dieci": 10, "undici": 11, "dodici": 12, "quindici": 15, "venti": 20,
          "venticinque": 25, "trenta": 30, "quaranta": 40, "quarantacinque": 45, "cinquanta": 50, "sessanta": 60}
_N = r"(?:\d+|" + "|".join(sorted(NUMERI, key=len, reverse=True)) + r")"
GIORNI = ["lunedì|lunedi", "martedì|martedi", "mercoledì|mercoledi", "giovedì|giovedi", "venerdì|venerdi", "sabato", "domenica"]
_G = "(?:" + "|".join(GIORNI) + ")"
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
        "novembre", "dicembre"]
_M = "(?:" + "|".join(MESI) + ")"
PARTI = {"mattina": 9, "mattino": 9, "pomeriggio": 15, "sera": 21, "notte": 23}


def _num(s):
    s = (s or "").strip().lower()
    return int(s) if s.isdigit() else NUMERI.get(s, 1)


def _giorno_settimana(parola):
    p = parola.lower()
    for i, g in enumerate(GIORNI):
        if p in g.split("|"):
            return i
    return None


def analizza(testo, adesso=None):
    """Restituisce {'dt', 'ha_ora', 'ripeti', 'residuo'}; 'dt' e' None se non trova un quando."""
    adesso = (adesso or datetime.datetime.now()).replace(second=0, microsecond=0)
    t = " " + (testo or "").replace("’", "'") + " "
    st = {"giorno": None, "ora": None, "rel": None, "ripeti": None, "parte": None, "data_esplicita": False,
          "wd": None}

    def trova(pattern):
        nonlocal t
        m = re.search(pattern, t, re.I)
        if m:
            t = t[:m.start()] + " " + t[m.end():]
        return m

    # ripetizioni
    m = trova(r"\b(?:ogni|tutti i|tutte le)\s+(giorno|giorni|giornalmente|settimana|settimane|mese|mesi|anno|anni|mattina|mattine|sera|sere|"
              + _G + r")\b")
    if m:
        p = m.group(1).lower()
        wd = _giorno_settimana(p)
        if wd is not None:
            st["ripeti"], st["wd"] = "settimana", wd
        elif p.startswith("settiman"):
            st["ripeti"] = "settimana"
        elif p.startswith("mes"):
            st["ripeti"] = "mese"
        elif p.startswith("ann"):
            st["ripeti"] = "anno"
        else:
            st["ripeti"] = "giorno"
            if p.startswith("mattin"):
                st["parte"] = "mattina"
            elif p.startswith("ser"):
                st["parte"] = "sera"

    # date esplicite
    m = trova(r"\b(?:il\s+)?(\d{1,2})\s+(" + _M[3:-1] + r")(?:\s+(\d{4}))?\b")
    if m:
        mese = MESI.index(m.group(2).lower()) + 1
        anno = int(m.group(3)) if m.group(3) else adesso.year
        try:
            st["giorno"] = datetime.date(anno, mese, int(m.group(1)))
            st["data_esplicita"] = not m.group(3)
        except ValueError:
            pass
    else:
        m = trova(r"\b(?:il\s+)?(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
        if m:
            anno = int(m.group(3)) if m.group(3) else adesso.year
            anno += 2000 if anno < 100 else 0
            try:
                st["giorno"] = datetime.date(anno, int(m.group(2)), int(m.group(1)))
                st["data_esplicita"] = not m.group(3)
            except ValueError:
                pass

    # tra N minuti / ore / giorni
    m = trova(r"\b(?:tra|fra)\s+(?:mezz'?\s?ora|mezza\s+ora)")
    if m:
        st["rel"] = datetime.timedelta(minutes=30)
    else:
        m = trova(r"\b(?:tra|fra)\s+un\s+quarto\s+d'?\s?ora")
        if m:
            st["rel"] = datetime.timedelta(minutes=15)
        else:
            m = trova(r"\b(?:tra|fra)\s+(?:(" + _N + r")\s*'?\s*)?(minut[oi]|ora|ore|giorn[oi]|settiman[ae])\b")
            if m:
                n = _num(m.group(1)) if m.group(1) else 1
                u = m.group(2).lower()
                st["rel"] = (datetime.timedelta(minutes=n) if u.startswith("min") else
                             datetime.timedelta(hours=n) if u.startswith("or") else
                             datetime.timedelta(days=n) if u.startswith("giorn") else datetime.timedelta(weeks=n))
                st["rel_giorni"] = not (u.startswith("min") or u.startswith("or"))

    # parole del giorno
    if st["giorno"] is None and st["rel"] is None:
        if trova(r"\bdopodomani\b"):
            st["giorno"] = adesso.date() + datetime.timedelta(days=2)
        elif trova(r"\bdomani\b"):
            st["giorno"] = adesso.date() + datetime.timedelta(days=1)
        elif trova(r"\b(?:stasera|questa\s+sera)\b"):
            st["giorno"], st["parte"] = adesso.date(), "sera"
        elif trova(r"\b(?:stamattina|questa\s+mattina)\b"):
            st["giorno"], st["parte"] = adesso.date(), "mattina"
        elif trova(r"\bstanotte\b"):
            st["giorno"], st["parte"] = adesso.date(), "notte"
        elif trova(r"\boggi\b"):
            st["giorno"] = adesso.date()
        else:
            m = trova(r"\b(?:(?:il|di|per|questo|prossimo)\s+)*(" + _G + r")(?:\s+prossim[oa])?\b")
            if m:
                st["wd"] = _giorno_settimana(m.group(1))
        if st["giorno"] is None and st["wd"] is None:
            m = trova(r"\bil\s+(\d{1,2})\b(?!\s*[:.]\d)")
            if m and 1 <= int(m.group(1)) <= 31:
                st["dm"] = int(m.group(1))
            elif m:
                t = t + " " + m.group(0)
    elif st["wd"] is None:
        pass

    # orari
    if trova(r"\ball'una\b"):
        st["ora"] = (1, 0)
    if st["ora"] is None and trova(r"\b(?:a\s+)?mezzogiorno\b"):
        st["ora"] = (12, 0)
    if st["ora"] is None and trova(r"\b(?:a\s+)?mezzanotte\b"):
        st["ora"] = (0, 0)
    if st["ora"] is None:
        m = trova(r"\b(?:alle|all'|per le|verso le|ore)\s*(\d{1,2})(?:\s*[:.]\s*(\d{2})|\s+e\s+(mezza|mezzo|un quarto|\d{1,2}))?")
        if m:
            h = int(m.group(1))
            mi = 0
            if m.group(2):
                mi = int(m.group(2))
            elif m.group(3):
                g = m.group(3).lower()
                mi = 30 if g in ("mezza", "mezzo") else 15 if g == "un quarto" else int(g)
            if 0 <= h <= 24 and 0 <= mi < 60:
                st["ora"] = (h % 24, mi)
    m = trova(r"\b(?:di|del|nel|la|alla)?\s*(mattina|mattino|pomeriggio|sera|notte)\b")
    if m:
        st["parte"] = m.group(1).lower()

    # composizione
    dt, ha_ora = None, False
    if st["rel"] is not None:
        if st.get("rel_giorni"):
            base = adesso + st["rel"]
            h, mi = st["ora"] or (PARTI.get(st["parte"], 9), 0)
            dt = base.replace(hour=h, minute=mi)
            ha_ora = st["ora"] is not None or st["parte"] is not None
        else:
            dt, ha_ora = adesso + st["rel"], True
    else:
        giorno = st["giorno"]
        if giorno is None and st["wd"] is not None:
            delta = (st["wd"] - adesso.weekday()) % 7
            giorno = adesso.date() + datetime.timedelta(days=delta)
        if giorno is None and st.get("dm"):
            g, mese, anno = st["dm"], adesso.month, adesso.year
            for _ in range(14):
                try:
                    cand = datetime.date(anno, mese, g)
                    if cand >= adesso.date():
                        giorno = cand
                        break
                except ValueError:
                    pass
                mese += 1
                if mese > 12:
                    mese, anno = 1, anno + 1
        ora = st["ora"]
        parte = st["parte"]
        if ora is not None:
            h, mi = ora
            if parte in ("pomeriggio", "sera") and h < 12:
                h += 12
            elif parte == "notte" and 6 <= h < 12:
                h += 12
            elif parte is None and 1 <= h <= 6:
                h += 12  # "alle 3" nei promemoria e' quasi sempre il pomeriggio
            ora = (h % 24, mi)
        elif parte is not None:
            ora = (PARTI[parte], 0)
        if giorno is None and ora is not None:
            giorno = adesso.date()
        if giorno is not None:
            h, mi = ora if ora is not None else (9, 0)
            dt = datetime.datetime(giorno.year, giorno.month, giorno.day, h, mi)
            ha_ora = ora is not None
            if dt <= adesso:
                if st["wd"] is not None and st["giorno"] is None:
                    dt += datetime.timedelta(days=7)
                elif st["data_esplicita"] and st["giorno"] is not None:
                    try:
                        dt = dt.replace(year=dt.year + 1)
                    except ValueError:
                        pass
                elif st["giorno"] is not None and st["giorno"] == adesso.date() and st["parte"] is None and ora is not None:
                    dt += datetime.timedelta(days=1)
                elif st["giorno"] is None and st["wd"] is None and not st.get("dm"):
                    dt += datetime.timedelta(days=1)

    residuo = re.sub(r"\s+", " ", t).strip()
    for _ in range(3):
        residuo = re.sub(r"^(?:per favore|per piacere|ricordami|ricordarmi|ricordami di|ricorda(?:ti)?|promemoria|segna(?:mi)?|fissa(?:mi)?|"
                         r"metti in agenda|aggiungi(?: un)?(?: promemoria)?|crea(?: un)?(?: promemoria)?|imposta(?: un)?(?: promemoria)?|"
                         r"puoi|potresti|jarvis)\b[\s,:]*(?:di|che|a|per)?\b[\s,:]*", "", residuo, flags=re.I)
    residuo = re.sub(r"(?:\s+(?:alle|a|di|il|per|e|ogni|entro|verso|del|nel|la))?[\s,.:;-]*$", "", residuo, flags=re.I)
    residuo = re.sub(r"^(?:di|che|a|per|il|la)\s+", "", residuo, flags=re.I).strip(" ,.:;-")
    return {"dt": dt, "ha_ora": ha_ora, "ripeti": st["ripeti"], "residuo": residuo}


def prossima(dt, ripeti, adesso=None):
    """Prossima occorrenza di un promemoria che si ripete."""
    adesso = adesso or datetime.datetime.now()
    while dt <= adesso:
        if ripeti == "giorno":
            dt += datetime.timedelta(days=1)
        elif ripeti == "settimana":
            dt += datetime.timedelta(weeks=1)
        elif ripeti == "anno":
            try:
                dt = dt.replace(year=dt.year + 1)
            except ValueError:  # 29 febbraio
                dt = dt.replace(year=dt.year + 1, day=28)
        elif ripeti == "mese":
            mese = dt.month % 12 + 1
            anno = dt.year + (1 if dt.month == 12 else 0)
            giorno = dt.day
            while True:
                try:
                    dt = dt.replace(year=anno, month=mese, day=giorno)
                    break
                except ValueError:
                    giorno -= 1
        else:
            break
    return dt


def durata(testo):
    """Durata in minuti detta nella frase ('per un'ora', 'per 45 minuti'), altrimenti None."""
    m = re.search(r"\b(?:per|di|da)\s+(?:(" + _N + r")\s*'?\s*)?(minut[oi]|ora|ore)\b", testo, re.I)
    if m:
        n = _num(m.group(1)) if m.group(1) else 1
        return n if m.group(2).lower().startswith("min") else n * 60
    if re.search(r"\b(?:per|di|da)\s+mezz'?\s?ora\b", testo, re.I):
        return 30
    return None


def delta(testo):
    """'di 10 minuti', 'di mezz'ora', 'di due giorni' -> timedelta, altrimenti None."""
    if re.search(r"\bdi\s+(?:mezz'?\s?ora|mezza\s+ora)\b", testo, re.I):
        return datetime.timedelta(minutes=30)
    if re.search(r"\bdi\s+un\s+quarto\s+d'?\s?ora\b", testo, re.I):
        return datetime.timedelta(minutes=15)
    m = re.search(r"\bdi\s+(?:(" + _N + r")\s*'?\s*)?(minut[oi]|ora|ore|giorn[oi]|settiman[ae])\b", testo, re.I)
    if not m:
        return None
    n = _num(m.group(1)) if m.group(1) else 1
    u = m.group(2).lower()
    return (datetime.timedelta(minutes=n) if u.startswith("min") else datetime.timedelta(hours=n) if u.startswith("or")
            else datetime.timedelta(days=n) if u.startswith("giorn") else datetime.timedelta(weeks=n))
