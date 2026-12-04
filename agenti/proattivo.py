"""Avvisi proattivi: Jarvis ti parla per primo, ma senza disturbare. Preavviso lungo sugli impegni, meteo importante,
ore di silenzio e modalita' 'non disturbare' per tutti gli avvisi in background."""
import datetime
import json
import re
import threading
import time

import base
import eventi

NOME = "Avvisi"
VISTI = base.DATI / "proattivo_visti.json"
_stato = {"dnd_fino": 0.0}
_NUM = {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "otto": 8, "dieci": 10, "mezz": 0.5}


def _salva_cfg(k, v):
    try:
        with open(base.FILE_CONFIG, encoding="utf-8-sig") as f:
            cfg = json.load(f)
        cfg[k] = v
        with open(base.FILE_CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("(proattivo salva:", e, ")")
    base.CONFIG[k] = v


def _in_fascia(adesso, fascia):
    try:
        a, b = fascia.split("-")
        h1, m1 = (int(x) for x in a.split(":"))
        h2, m2 = (int(x) for x in b.split(":"))
    except Exception:
        return False
    t = adesso.hour * 60 + adesso.minute
    i, f = h1 * 60 + m1, h2 * 60 + m2
    return (i <= t < f) if i <= f else (t >= i or t < f)


def silenzioso():
    """True se in questo momento non devo parlare a voce (ore di silenzio o 'non disturbare')."""
    if time.time() < _stato["dnd_fino"]:
        return True
    try:
        import voce
        if voce.STATO.get("riunione") is not None:
            return True  # durante la riunione Jarvis non parla
    except Exception:
        pass
    fascia = base.CONFIG.get("proattivo_silenzio", "22:30-07:30")
    return bool(fascia) and _in_fascia(datetime.datetime.now(), str(fascia))


def avviso_voce(parla):
    """Avvolge parla(): in silenzio la voce non parte, l'avviso a schermo resta."""
    def f(testo, *a, **k):
        if silenzioso():
            print("[proattivo] in silenzio, non dico:", str(testo)[:80])
            return
        return parla(testo, *a, **k)
    return f


def _visti():
    try:
        with open(VISTI, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return []


def _segna(visti, chiave):
    visti.append(chiave)
    try:
        with open(VISTI, "w", encoding="utf-8") as f:
            json.dump(visti[-500:], f, ensure_ascii=False)
    except Exception:
        pass


def _preavviso(visti):
    lungo = int(base.CONFIG.get("proattivo_preavviso", 30) or 0)
    if lungo <= 0:
        return
    breve = int(base.CONFIG.get("agenda_anticipo", 10) or 0)
    from agenti import agenda
    ora = datetime.datetime.now()
    for ev in agenda._tutti_eventi():
        if ev.get("tutto_giorno"):
            continue
        i, _ = agenda._leggi_evento(ev)
        if i is None:
            continue
        minuti = (i - ora).total_seconds() / 60
        if not (breve < minuti <= lungo):
            continue
        chiave = f"pre|{ev.get('fonte')}|{ev['inizio']}|{ev.get('titolo')}"
        if chiave in visti:
            continue
        _segna(visti, chiave)
        eventi.emetti("agente", id="chronos")
        eventi.emetti("avviso", titolo=agenda._pulisci_t(ev.get("titolo", "Impegno")),
                      testo=f"Tra {round(minuti)} min · {ev.get('fonte') or 'Agenda'}", fonte=ev.get("fonte"))


def _meteo(visti, parla):
    ora = datetime.datetime.now()
    if ora.hour < 8 or (ora.hour == 8 and ora.minute < 30) or ora.hour >= 21:
        return
    chiave = "meteo|" + ora.strftime("%Y-%m-%d")
    if chiave in visti:
        return
    try:
        import live
        m = live._ultimo.get("meteo")
    except Exception:
        m = None
    if not m:
        return
    testo = None
    if (m.get("pioggia") or 0) >= 70:
        testo = f"Oggi la pioggia e' molto probabile, {m['pioggia']} per cento. Porta l'ombrello."
    elif (m.get("tmin") or 99) <= 0:
        testo = f"Stanotte c'e' il gelo, minime di {m['tmin']} gradi. Copriti bene."
    elif (m.get("tmax") or 0) >= 34:
        testo = f"Oggi fa molto caldo, fino a {m['tmax']} gradi. Bevi molta acqua."
    _segna(visti, chiave)
    if testo:
        eventi.emetti("agente", id="aurora")
        eventi.emetti("avviso", titolo="Meteo", testo=testo)
        parla(testo)


def _ciclo(parla):
    time.sleep(20)
    voce = avviso_voce(parla)
    while True:
        try:
            if base.CONFIG.get("proattivo", True) is not False:
                visti = _visti()
                _preavviso(visti)
                _meteo(visti, voce)
        except Exception as e:
            print("(proattivo:", e, ")")
        time.sleep(30)


def avvia(parla):
    threading.Thread(target=_ciclo, args=(parla,), daemon=True).start()


# ---------------- comandi a voce ----------------
RX = (r"non disturbar\w*|non rompere|silenzio per|puoi (pure )?disturbarmi|avvisi proattivi|"
      r"^\s*(attiva|disattiva|spegni|accendi|riattiva) (gli )?avvisi\s*[.!]?\s*$")


def riconosce(c):
    return re.search(RX, c) is not None


def _durata(c):
    if re.search(r"fino a domani|per tutto il giorno|tutto il giorno|stanotte", c):
        dom = (datetime.datetime.now() + datetime.timedelta(days=1)).replace(hour=7, minute=30, second=0, microsecond=0)
        return (dom - datetime.datetime.now()).total_seconds() / 60, "fino a domani mattina"
    m = re.search(r"(\d+|un|uno|una|due|tre|quattro|cinque|sei|otto|dieci|mezz)\w*[' ]*(ora|ore|minut\w*)", c)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NUM.get(m.group(1), 1)
        if m.group(2).startswith("ora") or m.group(2).startswith("ore"):
            return n * 60, ("un'ora" if n == 1 else f"{n:g} ore" if n >= 1 else "mezz'ora")
        return n, f"{int(n)} minuti"
    return 120, "due ore"


def esegui(c):
    if re.search(r"(disattiva|spegni) (gli )?avvisi( proattivi)?", c):
        _salva_cfg("proattivo", False)
        return "Va bene, niente piu' avvisi proattivi. Per riattivarli dimmi: attiva gli avvisi."
    if re.search(r"puoi (pure )?disturbarmi|\b(attiva|accendi|riattiva) (gli )?avvisi", c):
        _stato["dnd_fino"] = 0.0
        _salva_cfg("proattivo", True)
        return "Va bene, riprendo ad avvisarti."
    if re.search(r"non disturbar|non rompere|silenzio per", c):
        minuti, testo = _durata(c)
        _stato["dnd_fino"] = time.time() + minuti * 60
        return f"Va bene, non ti disturbo {testo}. Gli avvisi restano a schermo, senza voce."
    stato = "attivi" if base.CONFIG.get("proattivo", True) is not False else "spenti"
    return f"Gli avvisi proattivi sono {stato}. Silenzio automatico dalle {base.CONFIG.get('proattivo_silenzio', '22:30-07:30')}."
