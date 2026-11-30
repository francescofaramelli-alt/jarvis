"""Impegni da Outlook, Google Calendar (indirizzo segreto iCal) e promemoria di Jarvis."""
import datetime
import json
import urllib.request

import base


def _locale(dt):
    """Porta una data (con o senza fuso) all'ora locale senza fuso."""
    if isinstance(dt, datetime.datetime):
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return dt
    return datetime.datetime(dt.year, dt.month, dt.day)


def google(giorni=14, indietro=0):
    """Legge i calendari Google indicati in config.json sotto 'google_ical'."""
    urls = base.CONFIG.get("google_ical") or []
    if isinstance(urls, str):
        urls = [urls]
    if not urls:
        return None, "non collegato"
    try:
        import icalendar
        import recurring_ical_events
    except ImportError:
        return [], "manca icalendar"
    inizio = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(days=indietro)
    fine = inizio + datetime.timedelta(days=giorni + indietro + 1)
    risultato, errori = [], 0
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                cal = icalendar.Calendar.from_ical(r.read())
            for ev in recurring_ical_events.of(cal).between(inizio, fine):
                if str(ev.get("STATUS", "")).upper() == "CANCELLED":
                    continue
                s = ev.get("DTSTART").dt
                e = ev.get("DTEND").dt if ev.get("DTEND") else s
                tutto = not isinstance(s, datetime.datetime)
                risultato.append({"titolo": str(ev.get("SUMMARY", "Impegno")).strip() or "Impegno",
                                  "inizio": _locale(s).isoformat(), "fine": _locale(e).isoformat(),
                                  "tutto_giorno": tutto, "fonte": "Google"})
        except Exception as ex:
            errori += 1
            print("(Google Calendar:", ex, ")")
    return risultato, ("errore" if errori == len(urls) else "ok")


def jarvis_locale(tutto=False):
    """Promemoria creati con Jarvis (agenda.json)."""
    f = base.DATI / "agenda.json"
    if not f.exists():
        return []
    try:
        with open(f, encoding="utf-8-sig") as fh:
            voci = json.load(fh)
    except Exception:
        return []
    ora = datetime.datetime.now()
    risultato = []
    for v in voci:
        if v.get("fatto"):
            continue
        try:
            dt = datetime.datetime.fromisoformat(v["quando"])
        except Exception:
            continue
        if tutto or dt >= ora - datetime.timedelta(hours=1):
            risultato.append({"titolo": v.get("titolo", "Promemoria"), "inizio": dt.isoformat(),
                              "fine": dt.isoformat(), "tutto_giorno": False, "fonte": "Jarvis", "id": v.get("id")})
    return risultato
