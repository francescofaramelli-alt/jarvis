"""Agente VIDEO: cerca su YouTube (senza chiavi) e apre il video in una finestra di Jarvis."""
import json
import re
import threading
import urllib.request
import webbrowser
from urllib.parse import quote

NOME = "Video"
PAROLE = (r"\byoutube\b|\bvideo\b|\bvideoclip\b|\btutorial\b|fammi vedere un|mostrami un")
ORD = {"primo": 0, "prima": 0, "uno": 0, "1": 0, "secondo": 1, "seconda": 1, "due": 1, "2": 1, "terzo": 2, "terza": 2, "tre": 2, "3": 2,
       "quarto": 3, "quattro": 3, "4": 3, "quinto": 4, "cinque": 4, "5": 4}

_ultimi = {"lista": []}
apri_hook = None  # impostato da app.py: funzione(url, titolo) che apre una finestra


def _parola(c):
    return re.search(PAROLE, c) is not None


def riconosce(c):
    if re.search(r"\b(apri|guarda|metti|fammi vedere)\b.{0,12}\b(primo|secondo|terzo|quarto|quinto)\b", c) and _ultimi["lista"]:
        return True
    return _parola(c)


def _scarica(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "it-IT,it;q=0.9", "Cookie": "CONSENT=YES+1; SOCS=CAI"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode("utf-8", errors="replace")


def _testo(x):
    if not x:
        return ""
    if "simpleText" in x:
        return x["simpleText"]
    return "".join(r.get("text", "") for r in x.get("runs", []))


def _cerca_nodi(o, trovati):
    if isinstance(o, dict):
        if "videoRenderer" in o:
            trovati.append(o["videoRenderer"])
        else:
            for v in o.values():
                _cerca_nodi(v, trovati)
    elif isinstance(o, list):
        for v in o:
            _cerca_nodi(v, trovati)


def cerca(q, n=8):
    """Lista di {id, titolo, canale, durata, viste, img}. Solleva Exception se YouTube non risponde."""
    html = _scarica("https://www.youtube.com/results?hl=it&gl=IT&search_query=" + quote(q))
    i = html.find("ytInitialData")
    if i < 0:
        raise RuntimeError("YouTube non ha risposto come previsto.")
    i = html.find("{", i)
    dati, _ = json.JSONDecoder().raw_decode(html[i:])
    nodi = []
    _cerca_nodi(dati, nodi)
    out = []
    for v in nodi:
        vid = v.get("videoId")
        if not vid or any(o["id"] == vid for o in out):
            continue
        out.append({"id": vid, "titolo": _testo(v.get("title")) or "?",
                    "canale": _testo(v.get("ownerText") or v.get("longBylineText")),
                    "durata": _testo(v.get("lengthText")) or "diretta",
                    "viste": _testo(v.get("viewCountText")),
                    "img": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg"})
        if len(out) >= n:
            break
    _ultimi["lista"] = out
    return out


def apri(vid, titolo="Video"):
    url = "https://www.youtube.com/watch?v=" + vid
    if apri_hook:
        try:
            apri_hook(url, titolo)
            return True
        except Exception:
            pass
    webbrowser.open(url)
    return False


def _query(c):
    q = re.sub(r"\b(per favore|cerca|cercami|trova|trovami|mostrami|fammi vedere|guarda|apri|metti|su youtube|youtube|"
               r"un video|una video|dei video|i video|video|videoclip|di|sul|un|una|il|lo|la)\b", " ", c)
    return re.sub(r"\s+", " ", q).strip()


def esegui(c):
    m = re.search(r"\b(primo|secondo|terzo|quarto|quinto)\b", c)
    if m and _ultimi["lista"] and re.search(r"\b(apri|guarda|metti|fammi vedere)\b", c):
        i = ORD[m.group(1)]
        if i < len(_ultimi["lista"]):
            v = _ultimi["lista"][i]
            apri(v["id"], v["titolo"])
            return f"Apro «{v['titolo']}»."
    q = _query(c)
    if not q:
        return "Che video cerco?"
    try:
        r = cerca(q)
    except Exception:
        webbrowser.open("https://www.youtube.com/results?search_query=" + quote(q))
        return f"Non riesco a leggere i risultati, ti apro la ricerca di {q} su YouTube."
    if not r:
        return f"Non ho trovato video per {q}."
    try:
        import eventi
        eventi.emetti("video", risultati=r, query=q)
    except Exception:
        pass
    righe = [f"{i + 1}. {v['titolo']} ({v['durata']}) – {v['canale']}" for i, v in enumerate(r[:5])]
    return f"Ecco cosa ho trovato per {q}. Dimmi «apri il primo» (o secondo, terzo…).\n" + "\n".join(righe)
