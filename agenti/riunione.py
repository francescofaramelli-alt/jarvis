"""Riunione: Jarvis ascolta e scrive tutto, poi prepara il verbale in Word (sintesi, decisioni, cose da fare).
Si registra solo il TESTO di cio' che viene detto vicino al microfono: l'audio non viene salvato."""
import datetime
import json
import re
import time
from pathlib import Path

import base
import eventi
import motore
import voce
from agenti import file_agent as F

NOME = "Riunione"
_r = {"titolo": "", "inizio": 0.0}

RX_INIZIA = r"\b(inizia|avvia|comincia|iniziamo|partiamo con)\w*\b.{0,15}\briunione\b|\bprendi (gli )?appunti\b.{0,25}\briunione\b|\bregistra (la |questa )?riunione\b|\bmodalit[aà] riunione\b"
RX_FINE = r"\b(fine|termina\w*|chiudi\w*|finita|conclud\w+|stop)\b.{0,15}\briunione\b|\briunione (e'|è) (finita|conclusa|terminata)\b|\b(fai|prepara|scrivi|crea)(mi)? il verbale\b"
RX_PUNTO = r"\b(riassumi|riepiloga|a che punto)\b.{0,20}\briunione\b|\briunione\b.{0,15}\b(finora|fin qui)\b"
RX_ANNULLA = r"\b(annulla|cancella|scarta)\b.{0,12}\briunione\b"


def in_corso():
    return voce.STATO.get("riunione") is not None


def riconosce(c):
    if re.search(RX_INIZIA, c) or re.search(RX_ANNULLA, c):
        return True
    return in_corso() and (re.search(RX_FINE, c) is not None or re.search(RX_PUNTO, c) is not None)


def _titolo(c):
    m = re.search(r"riunione\s+(?:con|di|su|per|del|della|sul|sulla)\s+(.{3,60})$", c.strip().rstrip(".!?"))
    return m.group(1).strip().title() if m else ""


def _testo():
    return "\n".join(f for _, f in (voce.STATO.get("riunione") or []))


def _chiedi_json(sistema, testo):
    r, _ = motore.chiedi([{"role": "system", "content": sistema}, {"role": "user", "content": testo[:14000]}], 1400, contesto=False)
    m = re.search(r"\{.*\}", r or "", re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except Exception:
        return None


_ISTR = ('Sei un segretario. Dal testo grezzo di una riunione (parlato riconosciuto, con errori e senza punteggiatura) ricava SOLO JSON: '
         '{"sintesi":"3-5 frasi","decisioni":["..."],"azioni":[{"chi":"persona o ?","cosa":"...","quando":"scadenza o ?"}],"aperti":["domande o temi rimasti aperti"]}. '
         'Non inventare nulla: se manca un dato scrivi "?". Italiano.')


def _analizza(t):
    if len(t) <= 12000:
        return _chiedi_json(_ISTR, t)
    # riunione lunga: prima appunti per blocchi, poi il verbale sugli appunti
    blocchi = [t[i:i + 9000] for i in range(0, len(t), 9000)]
    note = []
    for b in blocchi[:10]:
        r, _ = motore.chiedi([{"role": "system", "content": "Riassumi in elenco puntato breve (max 8 punti) cio' che si e' detto, le decisioni e chi deve fare cosa. Italiano, nessuna invenzione."},
                              {"role": "user", "content": b}], 700, contesto=False)
        note.append(r or "")
    return _chiedi_json(_ISTR, "\n".join(note))


def _cartella():
    base_ = F.radici().get("Documenti") or (F.CASA / "Documents")
    c = Path(base_) / "Jarvis" / "Verbali"
    c.mkdir(parents=True, exist_ok=True)
    return c


def _word(titolo, durata_min, d, trascrizione):
    from docx import Document
    doc = Document()
    doc.add_heading("Verbale: " + (titolo or "riunione"), 0)
    doc.add_paragraph(f"Data: {datetime.date.today().strftime('%d/%m/%Y')}   Durata: circa {max(1, durata_min)} minuti")
    doc.add_heading("Sintesi", 1)
    doc.add_paragraph(str(d.get("sintesi", "")) or "—")
    for chiave, nome in (("decisioni", "Decisioni"), ("aperti", "Punti rimasti aperti")):
        doc.add_heading(nome, 1)
        v = d.get(chiave) or []
        if not v:
            doc.add_paragraph("Nessuno.")
        for x in v:
            doc.add_paragraph(str(x), style="List Bullet")
    doc.add_heading("Cose da fare", 1)
    az = d.get("azioni") or []
    if az:
        tab = doc.add_table(rows=1 + len(az), cols=3)
        tab.style = "Table Grid"
        for j, h in enumerate(("Chi", "Cosa", "Entro quando")):
            tab.cell(0, j).text = h
            for run in tab.cell(0, j).paragraphs[0].runs:
                run.bold = True
        for i, a in enumerate(az, 1):
            if isinstance(a, dict):
                tab.cell(i, 0).text, tab.cell(i, 1).text, tab.cell(i, 2).text = str(a.get("chi", "?")), str(a.get("cosa", "")), str(a.get("quando", "?"))
            else:
                tab.cell(i, 1).text = str(a)
    else:
        doc.add_paragraph("Nessuna.")
    nome = re.sub(r"[^\w \-]", "", titolo or "riunione").strip().replace(" ", "_")
    p = _cartella() / f"Verbale_{nome}_{datetime.date.today().isoformat()}.docx"
    n = 2
    while p.exists():
        p = p.with_name(f"Verbale_{nome}_{datetime.date.today().isoformat()}_{n}.docx")
        n += 1
    doc.save(str(p))
    p.with_suffix(".txt").write_text(trascrizione, encoding="utf-8")
    return p


def esegui(c):
    if re.search(RX_ANNULLA, c):
        if not in_corso():
            return "Non c'e' nessuna riunione in corso."
        voce.STATO["riunione"] = None
        return "Ho annullato la riunione, niente salvato."
    if re.search(RX_INIZIA, c):
        if in_corso():
            return "La riunione e' gia' in corso: ti ascolto."
        voce.STATO["riunione"] = []
        _r.update(titolo=_titolo(c), inizio=time.time())
        eventi.emetti("avviso", titolo="Riunione in corso", testo="Registro il testo di cio' che si dice. 'Jarvis, fine riunione' per il verbale.")
        return "Riunione iniziata" + (f": {_r['titolo']}" if _r["titolo"] else "") + ". Ti ascolto in silenzio. Alla fine dimmi 'Jarvis, fine riunione'."
    if not in_corso():
        return "Non c'e' nessuna riunione in corso."
    t = _testo()
    if re.search(RX_PUNTO, c):
        if len(t) < 80:
            return "Per ora ho sentito troppo poco."
        r, _ = motore.chiedi([{"role": "system", "content": "Riassumi in 3 frasi italiane cio' che si e' detto finora nella riunione. Nessuna invenzione."}, {"role": "user", "content": t[-9000:]}], 400, contesto=False)
        return r or "Non riesco a contattare l'AI adesso."
    # fine riunione
    voce.STATO["riunione"] = None
    durata = int((time.time() - _r["inizio"]) / 60)
    if len(t) < 120:
        return "Ho sentito troppo poco per fare un verbale."
    d = _analizza(t)
    if not d:
        p = _cartella() / f"Trascrizione_{datetime.date.today().isoformat()}.txt"
        p.write_text(t, encoding="utf-8")
        return f"Non riesco a fare il verbale adesso, ma ho salvato il testo completo: {p.name}."
    p = _word(_r["titolo"], durata, d, t)
    try:
        from agenti import cervello
        cervello._stato["file"] = str(p)
    except Exception:
        pass
    eventi.emetti("avviso", titolo="Verbale pronto", testo=p.name)
    n_az = len(d.get("azioni") or [])
    return f"Verbale pronto in Documenti, cartella Jarvis, Verbali. Decisioni: {len(d.get('decisioni') or [])}, cose da fare: {n_az}. Dimmi 'mostrami il word' per aprirlo."
