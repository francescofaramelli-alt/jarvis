"""Agente FOTO: ritocchi, ridimensiona/converti, collage, PDF di foto, immagini con AI.
Non sovrascrive MAI gli originali: i risultati finiscono in Immagini\\Jarvis."""
import base64
import io
import math
import os
import random
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

import eventi
import motore
from agenti import file_agent

NOME = "Foto"
EST = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
PRESET = {"email": 1600, "whatsapp": 1280, "piccola": 800, "originale": None}
Image.MAX_IMAGE_PIXELS = 200_000_000
_ultima_ai = {"t": 0}


# ------------------------------------------------------------------ utilita'
def uscita():
    base = file_agent.radici().get("Immagini") or (Path.home() / "Pictures")
    d = Path(base) / "Jarvis"
    d.mkdir(parents=True, exist_ok=True)
    return d


def salva_da_telefono(nome, dati):
    """Foto arrivata dal telefono: va in Immagini\\Jarvis\\Dal telefono, senza toccare nulla di esistente."""
    nome = re.sub(r"[^\w .\-]", "_", str(nome or "foto"))[:80] or "foto"
    stem, ext = os.path.splitext(nome)
    ext = ext.lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".pdf"):
        raise ValueError("Formato non ammesso.")
    if len(dati) > 60_000_000:
        raise ValueError("File troppo grande.")
    if ext != ".pdf":
        Image.open(io.BytesIO(dati)).verify()
    elif not dati.startswith(b"%PDF"):
        raise ValueError("PDF non valido.")
    d = uscita() / "Dal telefono"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{stem}{ext}"
    n = 2
    while p.exists():
        if p.stat().st_size == len(dati):
            return str(p)          # gia' arrivata: non duplicare
        p = d / f"{stem}_{n}{ext}"
        n += 1
    p.write_bytes(dati)
    eventi.emetti("avviso", titolo="Foto dal telefono", testo=p.name)
    return str(p)


def _libero(nome, ext):
    d = uscita()
    p = d / f"{nome}{ext}"
    n = 2
    while p.exists():
        p = d / f"{nome}_{n}{ext}"
        n += 1
    return p


def _valida(percorso):
    p = Path(str(percorso))
    if not p.is_file() or p.suffix.lower() not in EST:
        raise ValueError("Non è un'immagine che posso aprire.")
    return p


def _apri(percorso, lato=None):
    p = _valida(percorso)
    im = Image.open(p)
    if lato and p.suffix.lower() in (".jpg", ".jpeg"):
        im.draft("RGB", (lato * 2, lato * 2))
    im = ImageOps.exif_transpose(im)
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "transparency" in im.info or im.mode in ("LA", "P") else "RGB")
    if lato:
        im.thumbnail((lato, lato))
    return im


def _uri(im, lato=None, q=80):
    im = im.copy()
    if lato:
        im.thumbnail((lato, lato))
    if im.mode != "RGB":
        fondo = Image.new("RGB", im.size, (255, 255, 255))
        fondo.paste(im, mask=im.split()[-1] if im.mode == "RGBA" else None)
        im = fondo
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def _kb(p):
    try:
        return round(Path(p).stat().st_size / 1024)
    except Exception:
        return 0


# ------------------------------------------------------------------ elenco e anteprime
def elenco(n=48):
    out = []
    for i in file_agent.recenti(limite=n, tipo="Immagini"):
        if Path(i["percorso"]).suffix.lower() not in EST:
            continue
        try:
            im = _apri(i["percorso"], 220)
            i["mini"] = _uri(im, 160, 70)
        except Exception:
            continue
        out.append(i)
    return out


_scelte = set()


def _dir_ok(p):
    p = Path(p)
    try:
        p = p.resolve()
    except Exception:
        return False
    return p.is_dir() and (file_agent._dentro_casa(p) or any(s == p or s in p.parents for s in _scelte))


def consenti(percorso):
    """Cartella scelta dall'utente con la finestra di Windows: da ora si puo' sfogliare."""
    p = Path(percorso).resolve()
    if p.is_dir():
        _scelte.add(p)
    return str(p)


def _con_mini(files, limite):
    out = []
    for f in files:
        if len(out) >= limite:
            break
        if Path(f["percorso"]).suffix.lower() not in EST:
            continue
        try:
            f = dict(f, mini=_uri(_apri(f["percorso"], 220), 160, 70))
        except Exception:
            continue
        out.append(f)
    return out


def sfoglia(percorso="", testo="", limite=80):
    """Foto di una cartella, risultati di ricerca oppure le piu' recenti. Include sottocartelle e cartelle principali."""
    radici = [{"nome": n, "percorso": str(r)} for n, r in file_agent.radici().items() if r]
    testo = (testo or "").strip()
    if testo:
        trovati, tot = file_agent.cerca(testo, "Immagini", 200)
        return {"titolo": f"Risultati per «{testo}» ({tot})", "percorso": "", "genitore": None, "cartelle": [], "radici": radici,
                "foto": _con_mini(trovati, limite)}
    if not percorso:
        return {"titolo": "Le più recenti", "percorso": "", "genitore": None, "cartelle": [], "radici": radici,
                "foto": _con_mini(file_agent.recenti(limite=limite * 2, tipo="Immagini"), limite)}
    if not _dir_ok(percorso):
        raise ValueError("Cartella non consentita.")
    p = Path(percorso).resolve()
    sub, files = [], []
    for e in p.iterdir():
        if e.name.startswith("."):
            continue
        if e.is_dir():
            sub.append({"nome": e.name, "percorso": str(e)})
        elif e.suffix.lower() in EST:
            i = file_agent._info(e)
            if i:
                files.append(i)
    files.sort(key=lambda x: x["ts"], reverse=True)
    sub.sort(key=lambda x: x["nome"].lower())
    gen = str(p.parent) if p.parent != p and _dir_ok(p.parent) else None
    return {"titolo": str(p), "percorso": str(p), "genitore": gen, "cartelle": sub[:80], "radici": radici,
            "foto": _con_mini(files, limite), "totale": len(files)}


def anteprima(percorso, ops=None, lato=900):
    im = _apri(percorso, lato)
    return _uri(applica_ops(im, ops or {}), None, 85)


# ------------------------------------------------------------------ ritocchi
def _num(v, a, b, d=0):
    try:
        return max(a, min(b, float(v)))
    except Exception:
        return d


def _col(v, d="#ffffff"):
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else d


def _font(px):
    for n in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(n, px)
        except Exception:
            continue
    try:
        return ImageFont.load_default(px)
    except Exception:
        return ImageFont.load_default()


def applica_ops(im, ops):
    rgba = im.mode == "RGBA"
    alfa = im.split()[-1] if rgba else None
    im = im.convert("RGB")
    r = int(_num(ops.get("ruota"), 0, 360)) % 360
    if r:
        im = im.rotate(-r, expand=True)
    if ops.get("h"):
        im = ImageOps.mirror(im)
    if ops.get("v"):
        im = ImageOps.flip(im)
    rt = ops.get("ritaglio")
    if rt and re.fullmatch(r"\d{1,2}:\d{1,2}", str(rt)):
        a, b = [int(x) for x in rt.split(":")]
        w, h = im.size
        if w / h > a / b:
            nw = int(h * a / b)
            im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w * b / a)
            im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    lum, con, sat, nit = (_num(ops.get(k), -100, 100) for k in ("lum", "con", "sat", "nit"))
    if lum:
        im = ImageEnhance.Brightness(im).enhance(1 + lum / 100)
    if con:
        im = ImageEnhance.Contrast(im).enhance(1 + con / 100)
    if sat:
        im = ImageEnhance.Color(im).enhance(1 + sat / 100)
    if nit > 0:
        im = ImageEnhance.Sharpness(im).enhance(1 + nit / 25)
    f = ops.get("filtro")
    if f == "bn":
        im = ImageOps.grayscale(im).convert("RGB")
    elif f == "seppia":
        im = ImageOps.colorize(ImageOps.grayscale(im), "#2b1a0a", "#f6e3c0").convert("RGB")
    elif f == "vintage":
        im = ImageEnhance.Color(ImageEnhance.Contrast(im).enhance(0.9)).enhance(0.7)
        im = Image.blend(im, Image.new("RGB", im.size, (222, 184, 135)), 0.18)
    elif f == "freddo":
        rr, gg, bb = im.split()
        im = Image.merge("RGB", (rr.point(lambda x: x * 0.9), gg, bb.point(lambda x: min(255, x * 1.12))))
    elif f == "caldo":
        rr, gg, bb = im.split()
        im = Image.merge("RGB", (rr.point(lambda x: min(255, x * 1.12)), gg, bb.point(lambda x: x * 0.88)))
    elif f == "sfuma":
        im = im.filter(ImageFilter.GaussianBlur(max(1, im.width / 400)))
    testo = str(ops.get("testo") or "").strip()[:120]
    if testo:
        d = ImageDraw.Draw(im)
        px = max(10, int(im.width * _num(ops.get("dim"), 2, 25, 8) / 100))
        fo = _font(px)
        bb = d.textbbox((0, 0), testo, font=fo)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pos = ops.get("pos")
        y = int(im.height * 0.04) if pos == "alto" else (im.height - th) // 2 if pos == "centro" else im.height - th - int(im.height * 0.06)
        x = (im.width - tw) // 2
        d.text((x + max(1, px // 14), y + max(1, px // 14)), testo, font=fo, fill=(0, 0, 0))
        d.text((x, y), testo, font=fo, fill=_col(ops.get("col")))
    cn = _num(ops.get("cornice"), 0, 12)
    if cn > 0:
        im = ImageOps.expand(im, border=max(2, int(min(im.size) * cn / 100)), fill=_col(ops.get("colc")))
    if rgba and not (r or ops.get("ritaglio") or cn):
        im.putalpha(alfa)
    return im


def salva_ritoccata(percorso, ops, formato="jpg"):
    p = _valida(percorso)
    im = applica_ops(_apri(p), ops)
    fmt = {"png": ".png", "webp": ".webp"}.get(formato, ".jpg")
    dest = _libero(p.stem + "_mod", fmt)
    if fmt == ".jpg" and im.mode != "RGB":
        im = im.convert("RGB")
    im.save(dest, quality=92) if fmt != ".png" else im.save(dest)
    eventi.emetti("foto_nuova", percorso=str(dest))
    return {"percorso": str(dest), "kb": _kb(dest)}


# ------------------------------------------------------------------ ridimensiona e converti
def converti(percorsi, preset="originale", lato=None, formato="jpg", qualita=85, unisci_pdf=False):
    lato = lato or PRESET.get(preset)
    risultati, ims = [], []
    for pr in percorsi[:60]:
        try:
            p = _valida(pr)
            im = _apri(p)
            if lato and max(im.size) > lato:
                im.thumbnail((lato, lato), Image.LANCZOS)
            if formato == "pdf":
                ims.append(im.convert("RGB"))
                if unisci_pdf:
                    continue
                dest = _libero(p.stem, ".pdf")
                im.convert("RGB").save(dest, "PDF", resolution=150)
            else:
                ext = {"jpg": ".jpg", "png": ".png", "webp": ".webp"}.get(formato, ".jpg")
                sfx = "_" + (preset if preset in PRESET and preset != "originale" else "conv")
                dest = _libero(p.stem + sfx, ext)
                if ext == ".jpg":
                    im.convert("RGB").save(dest, quality=int(_num(qualita, 40, 95, 85)), optimize=True)
                elif ext == ".webp":
                    im.save(dest, quality=int(_num(qualita, 40, 95, 85)))
                else:
                    im.save(dest, optimize=True)
            risultati.append({"origine": p.name, "percorso": str(dest), "prima": _kb(p), "dopo": _kb(dest)})
        except Exception as e:
            risultati.append({"origine": Path(str(pr)).name, "errore": str(e)[:100]})
    if formato == "pdf" and unisci_pdf and ims:
        dest = _libero("foto_unite", ".pdf")
        ims[0].save(dest, "PDF", save_all=True, append_images=ims[1:], resolution=150)
        risultati.append({"origine": f"{len(ims)} foto", "percorso": str(dest), "prima": 0, "dopo": _kb(dest)})
    if any(r.get("percorso") for r in risultati):
        eventi.emetti("foto_nuova", percorso="")
    return risultati


# ------------------------------------------------------------------ collage
def collage(percorsi, colonne=0, margine=24, sfondo="#ffffff", titolo="", larghezza=2400):
    ps = [_valida(x) for x in percorsi[:12]]
    if len(ps) < 2:
        raise ValueError("Per un collage servono almeno 2 foto.")
    n = len(ps)
    cols = int(_num(colonne, 0, 6)) or (1 if n == 1 else 2 if n <= 4 else 3)
    righe = math.ceil(n / cols)
    m = int(_num(margine, 0, 120, 24))
    cw = (larghezza - m * (cols + 1)) // cols
    ch = int(cw * 3 / 4)
    top = 0
    titolo = (titolo or "").strip()[:80]
    if titolo:
        top = int(larghezza * 0.07)
    H = m * (righe + 1) + ch * righe + top
    tela = Image.new("RGB", (larghezza, H), _col(sfondo))
    for i, p in enumerate(ps):
        im = ImageOps.fit(_apri(p, cw * 2).convert("RGB"), (cw, ch), Image.LANCZOS)
        r, c = divmod(i, cols)
        tela.paste(im, (m + c * (cw + m), top + m + r * (ch + m)))
    if titolo:
        d = ImageDraw.Draw(tela)
        fo = _font(int(top * 0.55))
        bb = d.textbbox((0, 0), titolo, font=fo)
        lum = sum(int(_col(sfondo)[i:i + 2], 16) for i in (1, 3, 5)) / 3
        d.text(((larghezza - (bb[2] - bb[0])) // 2, (top - (bb[3] - bb[1])) // 2 + m // 2), titolo, font=fo, fill=(20, 20, 20) if lum > 128 else (240, 240, 240))
    dest = _libero("collage", ".jpg")
    tela.save(dest, quality=90)
    eventi.emetti("foto_nuova", percorso=str(dest))
    return {"percorso": str(dest), "kb": _kb(dest)}


# ------------------------------------------------------------------ immagini con AI
def immagine_ai(descrizione, forma="quadrata"):
    descrizione = (descrizione or "").strip()[:400]
    if len(descrizione) < 3:
        raise ValueError("Descrivimi che immagine vuoi.")
    if time.time() - _ultima_ai["t"] < 16:
        raise ValueError("Il servizio gratuito permette una richiesta ogni 15 secondi: riprova tra poco.")
    en, _ = motore.chiedi([{"role": "system", "content": "Traduci in inglese e arricchisci in un prompt breve (max 50 parole) per un generatore di immagini. Rispondi SOLO con il prompt."},
                           {"role": "user", "content": descrizione}], 150, contesto=False)
    prompt = re.sub(r"\s+", " ", (en or descrizione)).strip()[:500]
    w, h = {"orizzontale": (1280, 720), "verticale": (720, 1280)}.get(forma, (1024, 1024))
    url = f"https://image.pollinations.ai/prompt/{quote(prompt)}?width={w}&height={h}&nologo=true&seed={random.randint(1, 99999)}"
    _ultima_ai["t"] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Jarvis/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            dati = r.read()
    except urllib.error.HTTPError as e:
        raise ValueError("Il servizio gratuito è occupato (errore %s): riprova fra un minuto." % e.code)
    except Exception:
        raise ValueError("Non riesco a raggiungere il servizio di immagini AI. Controlla la connessione e riprova.")
    try:
        im = Image.open(io.BytesIO(dati))
        im.load()
    except Exception:
        raise ValueError("Il servizio non ha restituito un'immagine valida. Riprova.")
    nome = re.sub(r"[^a-z0-9]+", "_", descrizione.lower())[:30].strip("_") or "immagine"
    dest = _libero("ai_" + nome, ".jpg")
    im.convert("RGB").save(dest, quality=92)
    eventi.emetti("foto_nuova", percorso=str(dest))
    return {"percorso": str(dest), "kb": _kb(dest), "mini": _uri(im, 640)}


def mostra(percorso):
    p = Path(str(percorso))
    if not p.exists() or p.parent.resolve() != uscita().resolve():
        raise ValueError("File non valido.")
    subprocess.Popen(["explorer", "/select,", str(p)])


def apri(percorso):
    os.startfile(str(_valida(percorso)))


# ------------------------------------------------------------------ voce
NUM = {"due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7, "otto": 8, "nove": 9}
R_OGG = r"(foto|fotografia|fotografie|immagine|immagini|screenshot|scatto|scatti)"
R_AI = r"\b(crea|genera|disegna|fammi|fai|inventa|realizza|creami|generami)\w*\s+(un'?\s*|una\s+|l'\s*)?(immagine|illustrazione|disegno|foto|logo|dipinto)\s+(di|del|della|con|che|dello|dei)\b"
R_MOD = (r"\b(ruota|ruotare|specchia|ritaglia|rimpicciolisci|ridimensiona|comprimi|alleggerisci|schiarisci|scurisci|converti|trasforma|rendi|rendila|rendimi)\b.*" + R_OGG +
         r"|" + R_OGG + r".*\b(bianco e nero|seppia|vintage|in pdf|per whatsapp|per email|per mail|pi[uù] (leggera|piccola|chiara|scura))\b")
R_AI = r"(?:" + R_AI + r")|^\s*(?:disegna|disegnami|dipingi|dipingimi)\s+(?:un'?\s*|una\s+|uno\s+|il\s+|la\s+|lo\s+)?(?!la foto|la mia|questa|quella)"
R_RIT = r"\b(ritocca|ritoccami|migliora|rimuovi|togli|elimina|cancella)\b.*\b(sfondo|foto|immagine)\b.*|\britocca\b"
R_COL = r"\bcollage\b|\bpdf\b.*\b(foto|immagini)\b|\b(foto|immagini)\b.*\bin un (solo )?pdf\b"


def riconosce(c):
    return re.search(R_AI, c) is not None or re.search(R_RIT, c) is not None or re.search(R_MOD, c) is not None or re.search(R_COL, c) is not None


def _ultime(c):
    n = 1
    m = re.search(r"ultime?\s+(\d+|due|tre|quattro|cinque|sei|sette|otto|nove)\b", c) or re.search(r"\b(\d+|due|tre|quattro|cinque|sei|sette|otto|nove)\s+(?:ultime\s+)?(?:foto|immagini|scatti|screenshot)", c)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else NUM[m.group(1)]
    sc = "screenshot" in c
    ls = [i for i in file_agent.recenti(limite=60, tipo="Immagini") if Path(i["percorso"]).suffix.lower() in EST]
    if sc:
        ls = [i for i in ls if "screenshot" in i["nome"].lower() or "screenshot" in i["cartella"].lower()]
    return [i["percorso"] for i in ls[:max(1, min(n, 12))]]


def esegui(c):
    try:
        if re.search(R_RIT, c) and not re.search(R_AI, c) and not re.search(R_MOD, c):
            if re.search(r"sfondo", c):
                return "Lo sfondo non so ancora toglierlo. Posso ruotare, ritagliare, ridimensionare, comprimere, schiarire, scurire o rendere la foto in bianco e nero."
            return "Dimmi cosa vuoi fare alla foto: ruotarla, ritagliarla, ridimensionarla, schiarirla, scurirla o renderla in bianco e nero."
        if re.search(R_AI, c):
            m = re.search(R_AI + r"\s*(.+)$", c)
            d = c[re.search(R_AI, c).end():].strip() or ""
            forma = "orizzontale" if "orizzontal" in c else "verticale" if "verticale" in c else "quadrata"
            r = immagine_ai(d, forma)
            return f"Fatto: l'immagine è in Immagini\\Jarvis ({Path(r['percorso']).name}). La vedi anche in ENTERTAINMENT, riquadro FOTO."
        ps = _ultime(c)
        if not ps:
            return "Non trovo foto recenti."
        if re.search(R_COL, c) and "collage" in c:
            r = collage(ps if len(ps) > 1 else _ultime("le ultime 4 foto"))
            return f"Collage creato: {Path(r['percorso']).name}, in Immagini\\Jarvis."
        if re.search(r"\bpdf\b", c) and re.search(r"(in un (solo )?pdf|unisci|unite)", c) or (len(ps) > 1 and "pdf" in c):
            r = converti(ps, formato="pdf", unisci_pdf=True)
            return f"Ho unito {len(ps)} foto in un solo PDF, in Immagini\\Jarvis."
        if re.search(r"in pdf|converti.*pdf", c):
            r = converti(ps, formato="pdf")
            return f"Convertita in PDF ({len(ps)} file), in Immagini\\Jarvis."
        m = re.search(r"\bin (jpg|jpeg|png|webp)\b", c)
        if m:
            converti(ps, formato="jpg" if m.group(1) == "jpeg" else m.group(1))
            return f"Convertita in {m.group(1).upper()}, in Immagini\\Jarvis."
        pre = "whatsapp" if "whatsapp" in c else "email" if re.search(r"\b(e-?mail|mail|posta)\b", c) else "piccola" if re.search(r"rimpicciol|comprim|alleggeris|pi[uù] (leggera|piccola)|ridimension", c) else None
        if pre:
            r = converti(ps, preset=pre, formato="jpg")
            ok = [x for x in r if x.get("percorso")]
            if not ok:
                return "Non sono riuscito a ridimensionarla."
            return f"Fatto: {ok[0]['prima']} KB → {ok[0]['dopo']} KB ({pre}), in Immagini\\Jarvis."
        ops = {}
        if re.search(r"bianco e nero", c):
            ops["filtro"] = "bn"
        elif "seppia" in c:
            ops["filtro"] = "seppia"
        elif "vintage" in c:
            ops["filtro"] = "vintage"
        if re.search(r"schiarisci|pi[uù] chiara|pi[uù] luminosa", c):
            ops["lum"] = 25
        if re.search(r"scurisci|pi[uù] scura", c):
            ops["lum"] = -25
        if re.search(r"\bruota|ruotare", c):
            ops["ruota"] = 270 if "sinistra" in c else 180 if "180" in c or "sotto" in c else 90
        if "specchia" in c:
            ops["h"] = True
        if not ops:
            return "Dimmi cosa fare: ruotare, bianco e nero, ridimensionare per WhatsApp, convertire in PDF, un collage…"
        r = salva_ritoccata(ps[0], ops)
        return f"Fatto: ho salvato una copia ritoccata in Immagini\\Jarvis ({Path(r['percorso']).name}). L'originale non è stato toccato."
    except Exception as e:
        return str(e) if isinstance(e, ValueError) else f"Non ci sono riuscito: {str(e)[:120]}"
