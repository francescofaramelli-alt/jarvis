"""CHRONOS: agenda e promemoria. Legge tutti i calendari, gestisce i promemoria, crea eventi in Outlook."""
import datetime
import json
import math
import re
import threading
import time

import base
import eventi
import quando

NOME = "Agenda"
FILE = base.DATI / "agenda.json"
AVVISATI = base.DATI / "agenda_avvisati.json"
CONFLITTI_NOTI = base.DATI / "agenda_conflitti.json"
_blocco = threading.RLock()
_in_attesa = {"titolo": None, "ripeti": None, "evento": False, "durata": None, "giorno": None,
              "conferma": None, "tutti": False, "t": 0.0}
_ultimo = {"id": None, "t": 0.0}

PAROLE = ["compleanno", "anniversario", "onomastico", "appuntament", "promemoria", "ricordami", "ricordarmi", "agenda", "impegni", "impegno"]
CREA = r"\b(fissa|fissami|segna|segnami|metti|mettimi|crea|aggiungi|prenota|programma|organizza|inserisci|pianifica)\b"
EVENTO = r"\b(riunione|riunioni|appuntamento|incontro|meeting|call|videochiamata|colloquio|visita|conferenza)\b"
INTERR = (r"^\s*(?:jarvis\s*,?\s*)?(?:cosa|che|qual\w*|quanti|quante|quando|dimmi|elenca|leggi|mostra\w*|ho|sono|c'è|"
          r"ci sono|il prossimo|i prossimi|i miei|le mie|l'agenda|agenda)\b")
CONFLITTI = r"sovrappos|sovrappon|accavall|conflitt|si incrocia|doppion|impegni? in contemporanea|due cose (allo stesso|nello stesso)"
LIBERO = (r"(spazio|slot|buco|finestra|momento|tempo)\s+(libero|disponibile)|trovami\s+(uno\s+)?(spazio|slot|tempo|un'ora|mezz'ora)|"
          r"quando\s+(sono|ho)\s+(libero|libera|tempo)|quando\s+posso\s+(fissare|mettere|organizzare|inserire)|"
          r"ho\s+(un'ora|mezz'ora|del tempo)\s+(libera|libero)")
CARICO = (r"(quanto|come)\s+(sono|e'|è)\s+(carico|carica|impegnat\w+|pien\w+)|giorno\s+pi[uù]\s+(libero|pieno|carico)|"
          r"(carico|pieno|piena)\s+(di lavoro|il calendario|la settimana)|settimana\s+(è\s+)?(piena|carica)|"
          r"come\s+(è|e')\s+(la\s+)?settimana")
SPOSTA = r"\b(posticipa|rimanda|rimandamelo|ripetimelo|snooze|sposta|rinvia|anticipa|ricordamelo)\b"
SI = r"\b(s[iì]|sì|conferma|confermo|ok|certo|va bene|procedi|vai|esatto|perfetto)\b"
NO = r"\b(no|annulla|lascia stare|niente|stop|non)\b"
STOP = {"promemoria", "appuntamento", "appuntamenti", "impegno", "impegni", "cancella", "elimina", "togli", "rimuovi",
        "cancellami", "eliminami", "sposta", "posticipa", "rimanda", "anticipa", "rinvia", "oggi", "domani", "alle",
        "ogni", "del", "della", "dei", "delle", "per", "che", "con", "una", "uno", "mio", "mia", "tutti", "tutto",
        "quello", "quella", "questo", "questa", "fatto", "completato", "segna", "come", "sul", "nel", "lunedì",
        "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica", "minuti", "minuto", "ora", "ore"}


def _attesa():
    """C'e' una domanda in sospeso? Dopo due minuti senza risposta la dimentica."""
    if any(_in_attesa[k] for k in ("titolo", "conferma", "tutti")):
        if time.time() - _in_attesa.get("t", 0) > 120:
            _in_attesa.update(titolo=None, ripeti=None, evento=False, durata=None, giorno=None, conferma=None, tutti=False)
            return False
        return True
    return False


ANTICIPO_RX = r"\b(avvisami|avvertimi|ricordamelo|ricordami)\b.*\b(\d{1,3}|cinque|dieci|quindici|venti|trenta|quaranta|sessanta)\s*(minut|ora|ore)\w*\s+prima\b.*\b(event|impegn|appuntament|riunion)|\banticipo\b.*\b(event|avvis)"
_NUM = {"cinque": 5, "dieci": 10, "quindici": 15, "venti": 20, "trenta": 30, "quaranta": 40, "sessanta": 60}


def _imposta_anticipo(c):
    m = re.search(r"(\d{1,3}|cinque|dieci|quindici|venti|trenta|quaranta|sessanta)\s*(minut|ora|ore)", c)
    if not m:
        return "Quanti minuti prima vuoi essere avvisato?"
    n = int(m.group(1)) if m.group(1).isdigit() else _NUM[m.group(1)]
    if m.group(2).startswith("or"):
        n *= 60
    n = max(1, min(120, n))
    try:
        import impostazioni
        impostazioni.salva({"agenda_anticipo": n})
    except Exception:
        base.CONFIG["agenda_anticipo"] = n
    return f"Va bene, ti avviso {n} minuti prima degli eventi."


def riconosce(c):
    if _attesa():
        return True
    if re.search(r"\b(disco|dischi|ram|gigabyte|giga|archiviazione)\b", c):
        return False
    if re.search(r"\b(nota|note|appunto|appunti|lista della spesa|spesa)\b", c):
        return False
    if re.search(ANTICIPO_RX, c):
        return True
    if re.match(r"\s*ripeti\b.*\bogni\s+(giorno|settimana|mese|anno|luned|marted|mercoled|gioved|venerd|sabato|domenica)", c):
        return True
    if any(p in c for p in PAROLE) or _sembra_promemoria(c):
        return True
    if re.search(EVENTO, c) and re.search(CREA, c):
        return True
    if re.search(SPOSTA, c) and _ultimo["id"] and time.time() - _ultimo["t"] < 1800 and \
            not re.search(r"\b(musica|canzone|brano|file|cartella)\b", c):
        return True
    if re.search(CONFLITTI, c) or re.search(LIBERO, c) or re.search(CARICO, c):
        return True
    if re.search(r"\b(cosa ho|che ho|ho qualcosa|ho impegni|sono libero|sono libera|libero|libera|cosa mi aspetta)\b", c) and \
            re.search(r"\b(oggi|domani|dopodomani|stasera|settimana|luned|marted|mercoled|gioved|venerd|sabato|domenica)", c):
        return True
    return False


# ---------------- archivio dei promemoria ----------------
def _carica():
    if not FILE.exists():
        return []
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return []


def _salva(voci):
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(voci, f, ensure_ascii=False, indent=2)


def _dopo_modifica(calendari=False):
    eventi.emetti("agenda")
    try:
        import live
        live.aggiorna_impegni(calendari)
    except Exception:
        pass


# ---------------- parole per la voce ----------------
def _ora_voce(dt):
    if dt.hour == 12 and dt.minute == 0:
        return "mezzogiorno"
    if dt.hour == 0 and dt.minute == 0:
        return "mezzanotte"
    return str(dt.hour) if dt.minute == 0 else f"{dt.hour} e {dt.minute}"


def _alle(dt):
    t = _ora_voce(dt)
    return "a " + t if t in ("mezzogiorno", "mezzanotte") else "alle " + t


def _etichetta_giorno(d):
    oggi = datetime.date.today()
    if d == oggi:
        return "oggi"
    if d == oggi + datetime.timedelta(days=1):
        return "domani"
    if d == oggi + datetime.timedelta(days=2):
        return "dopodomani"
    n = f"{base.GIORNI[d.weekday()]} {d.day}"
    return n if (d - oggi).days < 7 else f"{n} {base.MESI[d.month - 1]}"


def _descrivi(dt):
    return f"{_etichetta_giorno(dt.date())} {_alle(dt)}"


def _pulisci_t(t):
    t = re.sub(r"[_/|]+", " ", t or "")
    return re.sub(r"\s+", " ", t).strip()


def _titolo(t):
    t = re.sub(r"^(?:una|un|uno|l')\s*", "", t.strip(), flags=re.I).strip(" ,.")
    return (t[:1].upper() + t[1:]) if t else "Promemoria"


_RIPETI = {"giorno": "ogni giorno", "settimana": "ogni settimana", "mese": "ogni mese", "anno": "ogni anno"}


# ---------------- creazione ----------------
def _prepara(c):
    """Estrae titolo, data, durata. Restituisce un dizionario."""
    c = re.sub(r"^\s*(?:jarvis\s*,?\s*)?ripeti\s+", "", c)
    dur = quando.durata(c)
    c2 = re.sub(r"\bper\s+(?:(?:\d+|un|uno|una|due|tre|quattro|cinque|sei|dieci|quindici|venti|trenta|quaranta|quarantacinque)\s*'?\s*)?"
                r"(?:minut[oi]|ora|ore)\b|\bper\s+mezz'?\s?ora\b", " ", c, flags=re.I)
    if re.search(r"\b(compleanno|anniversario|onomastico)\b", c2, re.I) and not re.search(r"\bogni anno\b", c2, re.I):
        c2 += " ogni anno"
    r = quando.analizza(c2)
    if re.search(r"\b(compleanno|anniversario|onomastico)\b", r["residuo"], re.I):
        r["residuo"] = re.sub(r"\b(di|del|della)\s+(\w)", lambda m: m.group(1) + " " + m.group(2).upper(), r["residuo"])
    return {"titolo": _titolo(r["residuo"]), "dt": r["dt"], "ha_ora": r["ha_ora"], "ripeti": r["ripeti"], "durata": dur}


def _outlook_attivo():
    return base.CONFIG.get("usa_outlook") is True


def _salva_voce(titolo, dt, ripeti=None, ha_ora=True):
    with _blocco:
        voci = _carica()
        nuovo_id = int(time.time() * 1000)
        voci.append({"id": nuovo_id, "titolo": titolo, "quando": dt.isoformat(), "avvisato": False,
                     "ripeti": ripeti, "fatto": False})
        _salva(voci)
    _dopo_modifica()
    msg = f"Fatto. Ho segnato {titolo} per {_descrivi(dt)}"
    gia = _sovrapposti(dt, 1)
    if ripeti:
        msg += ", " + _RIPETI[ripeti]
    msg += "."
    if gia and ha_ora:
        msg += f" Attenzione: a quell'ora hai già {_pulisci_t(gia[0][2].get('titolo', 'un impegno'))}."
    if not ha_ora:
        msg += " Non hai detto l'ora, ho messo le nove. Dimmi se vuoi cambiarla."
    return msg


def _crea_evento_outlook(titolo, dt, durata):
    import outlook_com
    gia = _sovrapposti(dt, durata)
    outlook_com.crea_evento(titolo, dt, durata, int(base.CONFIG.get("agenda_anticipo", 10)) or 15)
    _dopo_modifica(True)
    msg = f"Fatto. Ho inserito {titolo} in Outlook per {_descrivi(dt)}."
    if gia:
        msg += f" Attenzione: si sovrappone a {_pulisci_t(gia[0][2].get('titolo', 'un impegno'))}."
    return msg


def _durata_predefinita():
    try:
        return int(base.CONFIG.get("evento_durata_minuti", 60))
    except Exception:
        return 60


def _descr_durata(m):
    if m % 60 == 0:
        return "un'ora" if m == 60 else f"{m // 60} ore"
    return f"{m} minuti"


def _crea(c):
    p = _prepara(c)
    evento = (_outlook_attivo() and re.search(EVENTO, c) is not None and re.search(CREA, c) is not None
              and re.search(r"\bricord\w*", c) is None)
    if p["dt"] is None:
        _in_attesa.update(titolo=p["titolo"], ripeti=p["ripeti"], evento=bool(evento), durata=p["durata"], giorno=None)
        _in_attesa["t"] = time.time()
        return f"Quando vuoi che ti ricordi di {p['titolo']}?" if not evento else f"Quando? Dimmi giorno e ora per {p['titolo']}."
    if p["dt"] < datetime.datetime.now():
        return "Quella data è già passata."
    if evento:
        if not p["ha_ora"]:
            _in_attesa.update(titolo=p["titolo"], ripeti=None, evento=True, durata=p["durata"], giorno=p["dt"].date())
            _in_attesa["t"] = time.time()
            return "A che ora?"
        return _chiedi_conferma(p["titolo"], p["dt"], p["durata"] or _durata_predefinita())
    return _salva_voce(p["titolo"], p["dt"], p["ripeti"], p["ha_ora"])


def _chiedi_conferma(titolo, dt, durata):
    _in_attesa["conferma"] = {"titolo": titolo, "dt": dt, "durata": durata}
    gia = _sovrapposti(dt, durata)
    _in_attesa["t"] = time.time()
    avviso = ""
    if gia:
        i0, f0, e0 = gia[0]
        avviso = f" Attenzione: in quel momento hai già {_pulisci_t(e0.get('titolo', 'un impegno'))}, {_alle(i0)}."
    return f"Inserisco in Outlook {titolo}, {_descrivi(dt)}, per {_descr_durata(durata)}?{avviso} Dì sì o no."


def _risposta_conferma(c):
    dati = _in_attesa["conferma"]
    if re.search(NO, c) and not re.search(SI, c):
        _in_attesa["conferma"] = None
        return "Va bene, non l'ho inserito."
    if re.search(SI, c):
        _in_attesa["conferma"] = None
        try:
            return _crea_evento_outlook(dati["titolo"], dati["dt"], dati["durata"])
        except Exception as e:
            print("(Outlook crea evento:", e, ")")
            return "Non sono riuscito a scrivere in Outlook. Controlla che il programma sia installato e aperto."
    return "Dì sì per inserirlo in Outlook, oppure no."


def _completa_attesa(c):
    titolo = _in_attesa["titolo"]
    if re.search(r"\b(annulla|lascia stare|niente)\b", c):
        _in_attesa.update(titolo=None, evento=False, giorno=None)
        return "Va bene, annullato."
    r = quando.analizza(c)
    if _in_attesa["giorno"] is not None:  # mancava solo l'ora di un evento
        if not r["ha_ora"] or r["dt"] is None:
            return "Non ho capito l'ora. Dimmi ad esempio: alle 15, oppure annulla."
        dt = datetime.datetime.combine(_in_attesa["giorno"], r["dt"].time())
    else:
        dt = r["dt"]
        if dt is None or dt < datetime.datetime.now():
            return "Non ho capito quando. Dimmi ad esempio: domani alle 15, oppure tra due ore. Oppure dì annulla."
    evento, durata, ripeti = _in_attesa["evento"], _in_attesa["durata"], r["ripeti"] or _in_attesa["ripeti"]
    _in_attesa.update(titolo=None, evento=False, giorno=None, ripeti=None, durata=None)
    if evento:
        return _chiedi_conferma(titolo, dt, durata or _durata_predefinita())
    return _salva_voce(titolo, dt, ripeti, r["ha_ora"])


def esegui(c):
    c = c.strip()
    _attesa()
    if re.search(ANTICIPO_RX, c.lower()) and _in_attesa["conferma"] is None and _in_attesa["titolo"] is None and not _in_attesa["tutti"]:
        return _imposta_anticipo(c.lower())
    if _in_attesa["conferma"] is not None:
        return _risposta_conferma(c)
    if _in_attesa["tutti"]:
        _in_attesa["tutti"] = False
        if re.search(SI, c) and not re.search(r"\bnon\b", c):
            return _elimina_tutti()
        return "Va bene, non ho cancellato niente."
    if _in_attesa["titolo"] is not None:
        return _completa_attesa(c)
    if re.search(CONFLITTI, c):
        return _riepilogo_conflitti(c)
    if re.search(LIBERO, c):
        return _trova_slot(c)
    if re.search(CARICO, c):
        return _carico_cmd(c)
    if re.search(SPOSTA, c):
        return _sposta(c)
    if re.search(r"\b(cancella|elimina|togli|rimuovi|cancellami|eliminami)\b", c):
        return _elimina(c)
    if re.search(r"\b(fatto|completato|completa|spunta)\b", c) and re.search(r"promemoria|impegn", c):
        return _completa(c)
    if _e_domanda(c):
        return _elenco(c)
    return _crea(c)


def _e_domanda(c):
    if re.search(CREA, c) or re.search(r"\bricord\w*", c) or _sembra_promemoria(c):
        return False
    if re.search(INTERR, c):
        return True
    return len(c) <= 25 and re.search(r"\b(agenda|impegni|appuntamenti|promemoria)\b", c) is not None


# ---------------- lettura (tutti i calendari) ----------------
def _tutti_eventi():
    try:
        import live
        d = live._ultimo.get("impegni")
        if d and d.get("calendario") is not None:
            return d["calendario"]
    except Exception:
        pass
    try:
        import calendari
        return calendari.jarvis_locale(True)
    except Exception:
        return []


def _leggi_evento(ev):
    try:
        return datetime.datetime.fromisoformat(ev["inizio"]), datetime.datetime.fromisoformat(ev["fine"])
    except Exception:
        return None, None


def _eventi_tra(da, a, da_ora=None):
    risultato = []
    for ev in _tutti_eventi():
        i, f = _leggi_evento(ev)
        if i is None:
            continue
        tutto = ev.get("tutto_giorno")
        inizio_g = i.date() if tutto else i
        if tutto:
            ultimo_g = (f - datetime.timedelta(days=1)).date() if f > i else i.date()
            if not (inizio_g <= (a - datetime.timedelta(microseconds=1)).date() and ultimo_g >= da.date()):
                continue
        elif not (da <= i < a):
            continue
        if da_ora is not None and not tutto and f < da_ora and i < da_ora:
            continue
        risultato.append((i, f, ev))
    risultato.sort(key=lambda x: (x[0].date(), not x[2].get("tutto_giorno"), x[0], x[2].get("titolo", "")))
    return risultato


def _frase_ev(i, ev):
    t = _pulisci_t(ev.get("titolo", "Impegno"))
    return f"tutto il giorno, {t}" if ev.get("tutto_giorno") else f"{_alle(i)}, {t}"


def _elenco_promemoria():
    voci = [v for v in dati()["promemoria"]]
    if not voci:
        return "Non hai promemoria."
    righe = [f"{v['titolo']}, {_descrivi(datetime.datetime.fromisoformat(v['quando']))}" for v in voci[:8]]
    return f"Hai {'un promemoria' if len(voci) == 1 else f'{len(voci)} promemoria'}. " + ". ".join(righe) + "."


def _elenco(c):
    if re.search(r"\bpromemoria\b", c) and not re.search(r"\b(agenda|impegn\w+|appuntament\w+|calendario)\b", c):
        return _elenco_promemoria()
    adesso = datetime.datetime.now()
    r = quando.analizza(c, adesso)
    libero = re.search(r"\b(libero|libera)\b", c) is not None
    if re.search(r"\bprossim[oi]\b", c) and re.search(r"\b(impegn\w+|appuntament\w+|evento|eventi)\b", c):
        evs = _eventi_tra(adesso, adesso + datetime.timedelta(days=90))
        evs = [e for e in evs if not e[2].get("tutto_giorno") and e[0] >= adesso]
        if not evs:
            return "Non hai impegni in programma."
        if re.search(r"\bprossimi\b", c):
            righe = [f"{_etichetta_giorno(i.date())} {_frase_ev(i, ev)}" for i, f, ev in evs[:5]]
            return "I prossimi impegni: " + ". ".join(righe) + "."
        i, f, ev = evs[0]
        return f"Il prossimo impegno è {_etichetta_giorno(i.date())} {_frase_ev(i, ev)}."
    if re.search(r"\bsettimana\b", c):
        inizio = adesso
        fine = adesso.replace(hour=0, minute=0) + datetime.timedelta(days=7)
        evs = _eventi_tra(inizio, fine, adesso)
        etich = "Nei prossimi sette giorni"
    elif r["dt"] is not None and re.search(r"\b(oggi|domani|dopodomani|stasera|stamattina|luned|marted|mercoled|gioved|venerd|sabato|domenica|\d)", c):
        g = r["dt"].date()
        inizio = datetime.datetime.combine(g, datetime.time.min)
        fine = inizio + datetime.timedelta(days=1)
        evs = _eventi_tra(inizio, fine, adesso if g == adesso.date() else None)
        etich = _etichetta_giorno(g).capitalize()
    else:
        inizio = adesso
        fine = adesso.replace(hour=0, minute=0) + datetime.timedelta(days=8)
        evs = _eventi_tra(inizio, fine, adesso)
        etich = "Nei prossimi giorni"
    if not evs:
        return (f"{etich}: sì, sei libero." if libero else f"{etich} non hai impegni.")
    n = len(evs)
    testa = f"{etich} hai {'un impegno' if n == 1 else f'{n} impegni'}. "
    righe = []
    for i, f, ev in evs[:8]:
        riga = _frase_ev(i, ev)
        if etich in ("Nei prossimi giorni", "Nei prossimi sette giorni"):
            riga = f"{_etichetta_giorno(i.date())} {riga}"
        righe.append(riga)
    resto = f" E altri {n - 8}." if n > 8 else ""
    return (("No, " if libero else "") + testa + ". ".join(righe) + "." + resto)


# ---------------- sovrapposizioni, carico, spazi liberi ----------------
def _num_cfg(chiave, predefinito):
    try:
        return int(base.CONFIG.get(chiave, predefinito))
    except Exception:
        return predefinito


def _eventi_reali(da, a):
    """Impegni con un orario vero (niente tutto-il-giorno, niente promemoria Jarvis, niente eventi lunghissimi)."""
    risultato = []
    for ev in _tutti_eventi():
        if ev.get("fonte") == "Jarvis" or ev.get("tutto_giorno"):
            continue
        i, f = _leggi_evento(ev)
        if i is None or f <= i or (f - i) > datetime.timedelta(hours=10):
            continue
        if f <= da or i >= a:
            continue
        risultato.append((i, f, ev))
    risultato.sort(key=lambda x: (x[0], x[1]))
    unici = []
    for x in risultato:  # lo stesso impegno presente in due calendari conta una volta sola
        if any(u[0] == x[0] and u[1] == x[1] and _simili(u[2].get("titolo", ""), x[2].get("titolo", "")) for u in unici):
            continue
        unici.append(x)
    return unici


def _simili(t1, t2):
    a, b = _tok(t1), _tok(t2)
    if not a or not b:
        return (t1 or "").strip().lower() == (t2 or "").strip().lower()
    return len(a & b) / min(len(a), len(b)) >= 0.6


def _conflitti(da, a):
    evs = _eventi_reali(da, a)
    coppie = []
    for x in range(len(evs)):
        for y in range(x + 1, len(evs)):
            i1, f1, e1 = evs[x]
            i2, f2, e2 = evs[y]
            if i2 >= f1:
                break
            if i1 == i2 and f1 == f2 and _simili(e1.get("titolo", ""), e2.get("titolo", "")):
                continue  # lo stesso impegno presente in due calendari
            coppie.append((evs[x], evs[y]))
    return coppie


def _sovrapposti(dt, durata_min):
    fine = dt + datetime.timedelta(minutes=max(1, durata_min))
    return [e for e in _eventi_reali(dt - datetime.timedelta(hours=12), fine + datetime.timedelta(hours=12))
            if e[0] < fine and dt < e[1]]


def _chiave_ev(ev):
    return f"{ev.get('fonte')}|{ev.get('inizio')}|{ev.get('titolo')}"


def _slot_liberi(giorno, durata_min, escludi=None):
    """Spazi liberi di almeno durata_min minuti nell'orario di lavoro di quel giorno."""
    ora = datetime.datetime.now()
    inizio = datetime.datetime.combine(giorno, datetime.time(max(0, min(23, _num_cfg("agenda_inizio", 9)))))
    fine = datetime.datetime.combine(giorno, datetime.time(max(1, min(23, _num_cfg("agenda_fine", 18)))))
    if giorno == ora.date():
        resto = (ora.minute % 15)
        arrot = ora.replace(second=0, microsecond=0) + datetime.timedelta(minutes=(15 - resto) if resto else 0)
        inizio = max(inizio, arrot)
    if fine <= inizio:
        return []
    occupati = [(max(i, inizio), min(f, fine)) for i, f, ev in _eventi_reali(inizio, fine)
                if _chiave_ev(ev) != escludi]
    if base.CONFIG.get("agenda_pranzo", True) is not False:
        p1 = datetime.datetime.combine(giorno, datetime.time(13))
        p2 = datetime.datetime.combine(giorno, datetime.time(14))
        if p1 < fine and p2 > inizio:
            occupati.append((max(p1, inizio), min(p2, fine)))
    occupati.sort()
    liberi, cursore = [], inizio
    for i, f in occupati:
        if i > cursore and (i - cursore) >= datetime.timedelta(minutes=durata_min):
            liberi.append((cursore, i))
        cursore = max(cursore, f)
    if fine > cursore and (fine - cursore) >= datetime.timedelta(minutes=durata_min):
        liberi.append((cursore, fine))
    return liberi


def _suggerimento(coppia):
    (i1, f1, e1), (i2, f2, e2) = coppia
    spostabile = e2 if i2 >= i1 else e1
    s, f = (i2, f2) if spostabile is e2 else (i1, f1)
    durata = max(15, int((f - s).total_seconds() / 60))
    liberi = _slot_liberi(s.date(), durata, _chiave_ev(spostabile))
    liberi = [l for l in liberi if not (l[0] < f1 and l[1] > i2 and l[0] <= i2)] or liberi
    if not liberi:
        return f"Quel giorno non trovo uno spazio libero per {_pulisci_t(spostabile.get('titolo', 'l impegno'))}."
    migliore = min(liberi, key=lambda l: abs((l[0] - s).total_seconds()))
    return f"Potresti spostare {_pulisci_t(spostabile.get('titolo', 'l impegno'))} {_alle(migliore[0])}: sei libero."


def _conflitti_json(giorni):
    ora = datetime.datetime.now()
    risultato = []
    for a, b in _conflitti(ora.replace(hour=0, minute=0), ora + datetime.timedelta(days=giorni)):
        i = max(a[0], b[0])
        f = min(a[1], b[1])
        risultato.append({"giorno": a[0].date().isoformat(), "dalle": i.isoformat(), "alle": f.isoformat(),
                          "a": {"titolo": _pulisci_t(a[2].get("titolo", "")), "fonte": a[2].get("fonte"), "inizio": a[0].isoformat(), "fine": a[1].isoformat()},
                          "b": {"titolo": _pulisci_t(b[2].get("titolo", "")), "fonte": b[2].get("fonte"), "inizio": b[0].isoformat(), "fine": b[1].isoformat()},
                          "suggerimento": _suggerimento((a, b))})
    return risultato


def _ore_occupate(giorno):
    inizio = datetime.datetime.combine(giorno, datetime.time.min)
    fine = inizio + datetime.timedelta(days=1)
    intervalli = sorted((max(i, inizio), min(f, fine)) for i, f, ev in _eventi_reali(inizio, fine))
    totale, cursore = datetime.timedelta(), None
    for i, f in intervalli:
        if cursore is None or i > cursore:
            totale += f - i
            cursore = f
        elif f > cursore:
            totale += f - cursore
            cursore = f
    return totale.total_seconds() / 3600, len(intervalli)


def _carico_json(giorni):
    oggi = datetime.date.today()
    risultato = {}
    for n in range(giorni):
        g = oggi + datetime.timedelta(days=n)
        ore, num = _ore_occupate(g)
        risultato[g.isoformat()] = {"ore": round(ore, 1), "n": num}
    return risultato


def _riepilogo_conflitti(c):
    adesso = datetime.datetime.now()
    r = quando.analizza(c, adesso)
    if r["dt"] is not None and re.search(r"\b(oggi|domani|dopodomani|luned|marted|mercoled|gioved|venerd|sabato|domenica)", c):
        g = r["dt"].date()
        da = datetime.datetime.combine(g, datetime.time.min)
        a = da + datetime.timedelta(days=1)
        quale = _etichetta_giorno(g)
    else:
        da, a, quale = adesso, adesso + datetime.timedelta(days=14), "nei prossimi quattordici giorni"
    coppie = _conflitti(da, a)
    if not coppie:
        return f"Non vedo impegni che si sovrappongono {quale}." if quale.startswith("nei") else f"{quale.capitalize()} non hai impegni che si sovrappongono."
    righe = []
    for coppia in coppie[:4]:
        (i1, f1, e1), (i2, f2, e2) = coppia
        righe.append(f"{_etichetta_giorno(max(i1, i2).date())} {_alle(max(i1, i2))}: {_pulisci_t(e1.get('titolo'))} e {_pulisci_t(e2.get('titolo'))}. {_suggerimento(coppia)}")
    n = len(coppie)
    testa = f"Attenzione, hai {'una sovrapposizione' if n == 1 else f'{n} sovrapposizioni'}. "
    resto = f" E altre {n - 4}." if n > 4 else ""
    return testa + " ".join(righe) + resto


def _trova_slot(c):
    adesso = datetime.datetime.now()
    durata = quando.durata(c) or 60
    r = quando.analizza(c, adesso)
    if r["dt"] is not None and re.search(r"\b(oggi|domani|dopodomani|luned|marted|mercoled|gioved|venerd|sabato|domenica|\d)", c):
        giorni = [r["dt"].date()]
    else:
        giorni, g = [], adesso.date()
        while len(giorni) < 5:
            if g.weekday() < 5:
                giorni.append(g)
            g += datetime.timedelta(days=1)
    frasi = []
    for g in giorni:
        liberi = _slot_liberi(g, durata)
        if liberi:
            pezzi = [f"dalle {_ora_voce(a)} alle {_ora_voce(b)}" for a, b in liberi[:2]]
            frasi.append(f"{_etichetta_giorno(g).capitalize()} {' e '.join(pezzi)}")
        if len(frasi) == 3:
            break
    if not frasi:
        return f"Non trovo uno spazio libero di {_descr_durata(durata)} nell'orario di lavoro."
    return f"Per {_descr_durata(durata)} sei libero. " + ". ".join(frasi) + "."


def _carico_cmd(c):
    oggi = datetime.date.today()
    giorni = [oggi + datetime.timedelta(days=n) for n in range(7)]
    dati_g = [(g, *_ore_occupate(g)) for g in giorni]
    lavorativi = dati_g
    totale = sum(x[1] for x in dati_g)
    num = sum(x[2] for x in dati_g)
    if num == 0:
        return "Nei prossimi sette giorni non hai impegni con un orario."
    pieno = max(lavorativi, key=lambda x: x[1])
    libero = min(lavorativi, key=lambda x: x[1])
    n_conf = len(_conflitti(datetime.datetime.now(), datetime.datetime.now() + datetime.timedelta(days=7)))
    t = (f"Nei prossimi sette giorni hai {num} impegni per circa {round(totale)} ore. "
         f"Il giorno più pieno è {_etichetta_giorno(pieno[0])} con {str(round(pieno[1], 1)).replace('.', ',')} ore, "
         f"il più libero è {_etichetta_giorno(libero[0])}")
    t += f" con {str(round(libero[1], 1)).replace('.', ',')} ore." if libero[1] else ", senza impegni."
    if n_conf:
        t += f" Attenzione: hai {n_conf} sovrapposizioni."
    return t


# ---------------- gestione dei promemoria ----------------
def _tok(s):
    return {w for w in re.findall(r"[a-zàèéìòù]{3,}", s.lower()) if w not in STOP}


def _trova(c, voci):
    parole = _tok(c)
    migliore, punti = None, 0
    for v in voci:
        p = len(parole & _tok(v["titolo"]))
        if p > punti:
            migliore, punti = v, p
    return migliore


def _attive():
    return [v for v in _carica() if not v.get("fatto")]


def _elenco_titoli(voci):
    return ", ".join(v["titolo"] for v in voci[:5])


def _elimina_tutti():
    with _blocco:
        voci = _carica()
        n = sum(1 for v in voci if not v.get("fatto"))
        _salva([v for v in voci if v.get("fatto")])
    _dopo_modifica()
    return f"Fatto, ho cancellato {n} promemoria."


def _elimina(c):
    attive = _attive()
    if re.search(r"\b(tutti|tutte|tutto)\b", c):
        if not attive:
            return "Non ci sono promemoria da cancellare."
        _in_attesa["tutti"] = True
        _in_attesa["t"] = time.time()
        return f"Cancello tutti i {len(attive)} promemoria? Dì sì per confermare."
    v = _trova(c, attive)
    if v is None:
        if not attive:
            return "Non hai promemoria. Posso cancellare solo quelli creati con Jarvis, non gli eventi di Outlook o Google."
        return f"Non ho capito quale. I tuoi promemoria sono: {_elenco_titoli(attive)}. Posso cancellare solo quelli creati con Jarvis."
    with _blocco:
        voci = [x for x in _carica() if x["id"] != v["id"]]
        _salva(voci)
    _dopo_modifica()
    return f"Fatto, ho cancellato {v['titolo']}."


def _completa(c):
    v = _trova(c, _attive())
    if v is None:
        return "Non ho capito quale promemoria hai completato."
    segna_fatto(v["id"])
    return f"Bene, ho segnato {v['titolo']} come fatto."


def _sposta(c):
    attive = _attive()
    v = _trova(c, attive)
    recente = None
    if v is None and _ultimo["id"] and time.time() - _ultimo["t"] < 6 * 3600:
        recente = next((x for x in _carica() if x["id"] == _ultimo["id"]), None)
        v = recente
    if v is None and len(attive) == 1:
        v = attive[0]
    if v is None:
        return "Non ho capito quale promemoria spostare." + (f" Hai: {_elenco_titoli(attive)}." if attive else "")
    adesso = datetime.datetime.now()
    d = quando.delta(c)
    if d is not None:
        if re.search(r"\banticipa\b", c):
            d = -d
        base_t = adesso if (v is recente or v.get("avvisato")) and not re.search(r"\banticipa\b", c) else datetime.datetime.fromisoformat(v["quando"])
        nuovo = base_t + d
    else:
        r = quando.analizza(c)
        if r["dt"] is None:
            return "Dimmi di quanto o a quando: ad esempio, posticipa di dieci minuti, oppure sposta a domani alle 10."
        nuovo = r["dt"]
    if nuovo <= adesso:
        return "Quel momento è già passato."
    with _blocco:
        voci = _carica()
        for x in voci:
            if x["id"] == v["id"]:
                x["quando"], x["avvisato"] = nuovo.isoformat(), False
        _salva(voci)
    _dopo_modifica()
    return f"Fatto. {v['titolo']} ora è per {_descrivi(nuovo)}."


# ---------------- usate dalla finestra di CHRONOS ----------------
def dati():
    adesso = datetime.datetime.now()
    voci = []
    for v in _attive():
        try:
            dt = datetime.datetime.fromisoformat(v["quando"])
        except Exception:
            continue
        if dt < adesso - datetime.timedelta(hours=1) and not v.get("ripeti"):
            continue
        voci.append({"id": v["id"], "titolo": v["titolo"], "quando": dt.isoformat(), "ripeti": v.get("ripeti"),
                     "scaduto": dt < adesso})
    voci.sort(key=lambda x: x["quando"])
    return {"promemoria": voci, "anticipo": int(base.CONFIG.get("agenda_anticipo", 10)),
            "outlook": _outlook_attivo(), "conflitti": _conflitti_json(14), "carico": _carico_json(7),
            "avvisi_conflitti": base.CONFIG.get("agenda_conflitti", True) is not False}


def aggiungi_da_finestra(testo, outlook=False):
    p = _prepara(testo)
    if p["dt"] is None:
        return {"ok": False, "msg": "Scrivi anche quando, ad esempio: domani alle 10."}
    if p["dt"] < datetime.datetime.now():
        return {"ok": False, "msg": "Quella data è già passata."}
    if outlook:
        if not _outlook_attivo():
            return {"ok": False, "msg": "Attiva Outlook nelle Impostazioni."}
        if not p["ha_ora"]:
            return {"ok": False, "msg": "Per un evento serve anche l'ora, ad esempio: venerdì alle 15."}
        try:
            return {"ok": True, "msg": _crea_evento_outlook(p["titolo"], p["dt"], p["durata"] or _durata_predefinita())}
        except Exception as e:
            print("(Outlook crea evento:", e, ")")
            return {"ok": False, "msg": "Non riesco a scrivere in Outlook."}
    return {"ok": True, "msg": _salva_voce(p["titolo"], p["dt"], p["ripeti"], p["ha_ora"])}


def elimina(identificativo):
    with _blocco:
        _salva([v for v in _carica() if v["id"] != identificativo])
    _dopo_modifica()


def segna_fatto(identificativo):
    with _blocco:
        voci = _carica()
        for v in voci:
            if v["id"] == identificativo:
                v["fatto"] = True
        _salva(voci)
    _dopo_modifica()


def posticipa(identificativo, minuti):
    with _blocco:
        voci = _carica()
        for v in voci:
            if v["id"] == identificativo:
                v["quando"] = (datetime.datetime.now() + datetime.timedelta(minutes=int(minuti))).isoformat()
                v["avvisato"] = False
        _salva(voci)
    _dopo_modifica()


# ---------------- avvisi in background ----------------
def _carica_avvisati():
    try:
        with open(AVVISATI, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return []


def _avvisi_calendari(parla, avvisati):
    try:
        anticipo = int(base.CONFIG.get("agenda_anticipo", 10))
    except Exception:
        anticipo = 10
    if anticipo <= 0:
        return
    ora = datetime.datetime.now()
    limite = ora + datetime.timedelta(minutes=anticipo)
    nuovi = []
    for ev in _tutti_eventi():
        if ev.get("fonte") not in ("Outlook", "Google") or ev.get("tutto_giorno"):
            continue
        i, _ = _leggi_evento(ev)
        if i is None or not (ora < i <= limite):
            continue
        chiave = f"{ev.get('fonte')}|{ev['inizio']}|{ev.get('titolo')}"
        if chiave in avvisati:
            continue
        avvisati.append(chiave)
        nuovi.append((i, ev))
    if nuovi:
        with open(AVVISATI, "w", encoding="utf-8") as f:
            json.dump(avvisati[-400:], f, ensure_ascii=False)
    for i, ev in nuovi:
        minuti = max(1, math.ceil((i - datetime.datetime.now()).total_seconds() / 60))
        titolo = _pulisci_t(ev.get("titolo", "Impegno"))
        eventi.emetti("agente", id="chronos")
        eventi.emetti("avviso", titolo=titolo, testo=f"Tra {minuti} min · {ev.get('fonte')}", fonte=ev.get("fonte"))
        parla(f"Tra {'un minuto' if minuti == 1 else f'{minuti} minuti'}: {titolo}.")


def _avvisi_conflitti(parla, notificati):
    if base.CONFIG.get("agenda_conflitti", True) is False:
        return
    ora = datetime.datetime.now()
    nuovi = []
    for coppia in _conflitti(ora, ora + datetime.timedelta(days=7)):
        chiave = _chiave_ev(coppia[0][2]) + "||" + _chiave_ev(coppia[1][2])
        if chiave not in notificati:
            notificati.append(chiave)
            nuovi.append(coppia)
    if not nuovi:
        return
    with open(CONFLITTI_NOTI, "w", encoding="utf-8") as f:
        json.dump(notificati[-400:], f, ensure_ascii=False)
    for coppia in nuovi[:5]:
        (i1, f1, e1), (i2, f2, e2) = coppia
        quando_c = max(i1, i2)
        eventi.emetti("avviso", titolo=f"{_pulisci_t(e1.get('titolo'))} / {_pulisci_t(e2.get('titolo'))}",
                      testo=f"Sovrapposizione · {_etichetta_giorno(quando_c.date())} {quando_c:%H:%M}", fonte="conflitto")
    eventi.emetti("agente", id="chronos")
    eventi.emetti("agenda")
    vicini = [c for c in nuovi if max(c[0][0], c[1][0]) < ora + datetime.timedelta(hours=48)]
    if len(nuovi) > 2 and not vicini[:2]:
        parla(f"Attenzione: nei prossimi giorni hai {len(nuovi)} impegni che si sovrappongono. Chiedimi di leggerli.")
    else:
        for coppia in (vicini or nuovi)[:2]:
            (i1, f1, e1), (i2, f2, e2) = coppia
            q = max(i1, i2)
            parla(f"Attenzione: {_etichetta_giorno(q.date())} {_alle(q)} hai due impegni che si sovrappongono: "
                  f"{_pulisci_t(e1.get('titolo'))} e {_pulisci_t(e2.get('titolo'))}. {_suggerimento(coppia)}")
        if len(nuovi) > 2:
            parla(f"E altre {len(nuovi) - 2} sovrapposizioni nei prossimi giorni.")


def controlla_scadenze(parla):
    """Gira in background: promemoria a voce, avvisi prima degli eventi dei calendari."""
    time.sleep(10)
    avvisati = _carica_avvisati()
    try:
        with open(CONFLITTI_NOTI, encoding="utf-8-sig") as f:
            notificati = json.load(f)
    except Exception:
        notificati = None
    ultimo_controllo = 0.0
    while True:
        da_dire = []
        try:
            ora = datetime.datetime.now()
            with _blocco:
                voci = _carica()
                cambiato = False
                for v in voci:
                    if v.get("fatto"):
                        continue
                    dt = datetime.datetime.fromisoformat(v["quando"])
                    if not v["avvisato"] and dt <= ora:
                        v["avvisato"] = True
                        cambiato = True
                        if (ora - dt).total_seconds() < 3600:
                            da_dire.append(v)
                            _ultimo.update(id=v["id"], t=time.time())
                        if v.get("ripeti"):
                            v["quando"] = quando.prossima(dt, v["ripeti"], ora).isoformat()
                            v["avvisato"] = False
                if cambiato:
                    _salva(voci)
        except Exception as e:
            print("(errore agenda:", e, ")")
        for v in da_dire:
            eventi.emetti("agente", id="chronos")
            eventi.emetti("avviso", titolo=v["titolo"], testo="Promemoria", fonte="Jarvis")
            parla(f"Promemoria: {v['titolo']}")
        if da_dire:
            eventi.emetti("agenda")
        try:
            _avvisi_calendari(parla, avvisati)
        except Exception as e:
            print("(avvisi calendari:", e, ")")
        if time.time() - ultimo_controllo > 60:
            ultimo_controllo = time.time()
            try:
                if notificati is None:
                    # primo avvio assoluto: le sovrapposizioni gia' presenti vengono annunciate una volta sola
                    notificati = []
                _avvisi_conflitti(parla, notificati)
            except Exception as e:
                print("(avvisi sovrapposizioni:", e, ")")
        time.sleep(15)


def _sembra_promemoria(c):
    """Verbo all'infinito + 'tra/fra N minuti/ore', es. 'chiamare Mario tra 2 minuti'."""
    infinito = re.match(r"\s*\w+(are|ere|ire)\b", c) is not None
    tempo = re.search(r"\b(tra|fra)\s+(\d+|un|una|due|tre|quattro|cinque|dieci|quindici|venti|trenta|mezz)\s*(minut|or|giorn)", c) is not None
    return infinito and tempo
