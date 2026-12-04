"""Domande su documenti lunghi (PDF, Word, Excel, testi) e su foto/immagini/schermo, con le AI gratuite.
Documenti: Jarvis legge tutto, sceglie i brani che c'entrano con la domanda e risponde.
Immagini: servono Gemini o Mistral (gratuiti) perche' sanno "vedere"."""
import base64
import io
import re
from pathlib import Path

import base
import motore
from agenti import file_agent as F
from agenti import pc_ai

_IMG = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


def _percorso(a, estensioni=None):
    p = str(a.get("percorso", "")).strip()
    if p:
        q = pc_ai._ris(p)
        if Path(q).exists():
            return Path(q)
    # "questo file", "la foto": l'ultimo di cui si parlava
    for x in pc_ai._contesto():
        if estensioni is None or Path(x).suffix.lower() in estensioni:
            return Path(x)
    return None


def _testo_intero(p, massimo=120000):
    e = p.suffix.lower()
    if e == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            from PyPDF2 import PdfReader
        t = ""
        for pag in PdfReader(str(p)).pages[:80]:
            t += (pag.extract_text() or "") + "\n"
            if len(t) > massimo:
                break
        return t[:massimo]
    if e == ".docx":
        from docx import Document
        d = Document(str(p))
        t = "\n".join(x.text for x in d.paragraphs if x.text.strip())
        for tab in d.tables[:10]:
            for riga in tab.rows[:60]:
                t += "\n" + " | ".join(c.text.strip() for c in riga.cells)
        return t[:massimo]
    return F.leggi_testo(str(p), massimo)


def _brani(t, domanda, n=6, dim=2500):
    pezzi = [t[i:i + dim] for i in range(0, len(t), dim)]
    if len(pezzi) <= n:
        return pezzi
    parole = {w for w in re.findall(r"[\wàèéìòù]{4,}", domanda.lower())}
    generico = not parole or re.search(r"riassum|di cosa parla|sintesi|in breve|panoramica", domanda, re.I)
    if generico:
        passo = len(pezzi) / n
        return [pezzi[int(i * passo)] for i in range(n)]
    punti = sorted(range(len(pezzi)), key=lambda i: -sum(pezzi[i].lower().count(w) for w in parole))
    scelti = sorted(set(punti[:n - 1] + [0]))
    return [pezzi[i] for i in scelti]


def _vedi(img_bytes, domanda):
    """Chiede a un'AI con la vista (Gemini, poi Mistral) cosa c'e' nell'immagine."""
    from PIL import Image
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    im.thumbnail((1400, 1400))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    msgs = [{"role": "user", "content": [
        {"type": "text", "text": "Rispondi in italiano, in modo chiaro e breve (massimo 4 frasi), senza elenchi. Domanda: " + domanda},
        {"type": "image_url", "image_url": {"url": uri}}]}]
    chiavi = motore._chiavi()
    ultimo = None
    for m in motore.MOTORI:
        if m["id"] not in ("gemini", "mistral") or not chiavi.get(m["id"]):
            continue
        modelli = motore._candidati(m, chiavi[m["id"]]) if m["id"] == "gemini" else ["mistral-small-latest", "pixtral-large-latest"]
        for mod in modelli[:3]:
            try:
                return motore._una_volta(m, chiavi[m["id"]], mod, msgs, 700)
            except Exception as e:
                ultimo = e
    raise RuntimeError("Per guardare le immagini serve la chiave gratuita di Gemini o Mistral nelle Impostazioni" + (f" ({str(ultimo)[:60]})" if ultimo else ""))


def t_domanda_file(a):
    domanda = str(a.get("domanda", "")).strip() or "Riassumi il contenuto."
    p = _percorso(a)
    if not p or not p.exists():
        return "Non trovo il file: dimmi il nome o cercalo prima."
    if not F._dentro_casa(p):
        return "Posso leggere solo file nelle tue cartelle personali."
    e = p.suffix.lower()
    if e in _IMG:
        return "Risposta dalla foto: " + _vedi(p.read_bytes(), domanda)
    try:
        t = _testo_intero(p)
    except Exception as ex:
        t = ""
        err = str(ex)
    if not t.strip():
        if e == ".pdf":  # scansione: guardo le immagini delle prime pagine
            try:
                from pypdf import PdfReader
                imgs = []
                for pag in PdfReader(str(p)).pages[:3]:
                    imgs += [i.data for i in pag.images][:1]
                if imgs:
                    return "Risposta dalla scansione (prime pagine): " + _vedi(imgs[0], domanda)
            except Exception as ex:
                print("(pdf scansione:", ex, ")")
        return "Non riesco a leggere il testo di questo file."
    brani = _brani(t, domanda)
    ctx = "\n---\n".join(brani)
    r, _ = motore.chiedi([
        {"role": "system", "content": "Rispondi in italiano usando SOLO i brani del documento qui sotto. Se la risposta non c'e', dillo. Cita numeri, date e nomi esatti. Massimo 5 frasi, senza elenchi lunghi."},
        {"role": "user", "content": f"DOCUMENTO ({p.name}):\n{ctx[:16000]}\n\nDOMANDA: {domanda}"}], 700, contesto=False)
    return f"Dal documento {p.name}: " + (r or "non riesco a contattare l'AI adesso.")


def t_guarda_schermo(a):
    from PIL import ImageGrab
    domanda = str(a.get("domanda", "")).strip() or "Cosa c'e' sullo schermo?"
    buf = io.BytesIO()
    ImageGrab.grab(all_screens=True).save(buf, "PNG")
    return "Risposta dallo schermo: " + _vedi(buf.getvalue(), domanda)


STR = {"domanda_file": t_domanda_file, "guarda_schermo": t_guarda_schermo}
