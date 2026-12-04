"""Aggiornamenti di Jarvis: controlla se su GitHub c'e' una versione nuova, la scarica e sostituisce SOLO il programma.
Impostazioni, memoria, chiavi, backup e modelli non vengono mai toccati. Prima di sostituire salva una copia del programma attuale."""
import io
import json
import re
import shutil
import tempfile
import threading
import time
import urllib.request
import zipfile

import base
import eventi

NOME = "Aggiornamenti"
REPO_PREDEFINITO = "francescofaramelli-alt/jarvis"
RX = r"\b(aggiorna|aggiornami|aggiornamento|aggiornamenti)\b.{0,20}\b(jarvis|programma|versione|software)\b|\b(c'?e|ci sono|esiste|cerca|controlla)\b.{0,20}\b(aggiornament\w+|versione nuova|nuova versione)\b|\bche versione (sei|hai)\b"
_s = {"avviato": False, "ultimo": 0.0, "nuova": None, "occupato": False}
_lock = threading.Lock()
SALVA = ("*.py", "agenti", "ui", "cloudflare", "jarvis.ico", "versione.txt")


def repo():
    return str(base.CONFIG.get("aggiornamenti_repo") or REPO_PREDEFINITO).strip().strip("/")


def versione():
    try:
        return (base.RADICE / "versione.txt").read_text(encoding="utf-8").strip() or "sviluppo"
    except Exception:
        return "sviluppo"


def automatici():
    """Sulle copie installate gli aggiornamenti sono automatici (si puo' spegnere); sulla tua copia di lavoro no, per non sovrascrivere i file che modifichi."""
    v = base.CONFIG.get("aggiornamenti_auto")
    if v is None:
        return base.EDIZIONE == "distribuzione"
    return bool(v)


def _num(v):
    return [int(x) for x in re.findall(r"\d+", v or "")] or [0]


def controlla():
    """Ritorna {'nuova': bool, 'versione': tag, 'attuale': str, 'url': zip, 'errore': str}."""
    att = versione()
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo()}/releases/latest", headers={"User-Agent": "Jarvis", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=12) as r:
            d = json.loads(r.read().decode("utf-8"))
        tag = d.get("tag_name", "")
        url = next((a["browser_download_url"] for a in d.get("assets", []) if a.get("name") == "Jarvis-app.zip"), "")
        nuova = bool(url) and (att == "sviluppo" or _num(tag) > _num(att))
        if att == "sviluppo":
            nuova = bool(url)
        _s["ultimo"] = time.time()
        _s["nuova"] = {"versione": tag.lstrip("v"), "url": url} if nuova else None
        return {"nuova": nuova, "versione": tag.lstrip("v"), "attuale": att, "url": url, "errore": ""}
    except Exception as e:
        msg = "Il progetto su GitHub non e' raggiungibile o non e' pubblico." if "404" in str(e) else "Non riesco a controllare: " + str(e)[:60]
        return {"nuova": False, "versione": "", "attuale": att, "url": "", "errore": msg}


def _copia_attuale():
    """Salva il programma di adesso: se un aggiornamento non va, si torna indietro."""
    cartella = base.CASA / "backup"
    cartella.mkdir(exist_ok=True)
    percorso = cartella / f"programma_{versione()}_{time.strftime('%Y%m%d_%H%M')}.zip"
    with zipfile.ZipFile(percorso, "w", zipfile.ZIP_DEFLATED) as z:
        for p in base.RADICE.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix in (".py", ".js", ".html", ".ico", ".txt", ".json") and not any(x in p.parts for x in ("dati", "modelli", "backup", "python")):
                if p.name in ("config.json",):
                    continue
                z.write(p, p.relative_to(base.RADICE))
    vecchi = sorted(cartella.glob("programma_*.zip"))
    for v in vecchi[:-3]:
        try:
            v.unlink()
        except OSError:
            pass
    return percorso


def installa(url=None):
    """Scarica e sostituisce il programma. Ritorna (ok, messaggio)."""
    with _lock:
        if _s["occupato"]:
            return False, "Un aggiornamento e' gia' in corso."
        _s["occupato"] = True
    try:
        c = {"url": url, "versione": ""} if url else None
        if not c:
            r = controlla()
            if not r["nuova"]:
                return False, r["errore"] or "Sei gia' alla versione piu' recente."
            c = r
        req = urllib.request.Request(c["url"], headers={"User-Agent": "Jarvis"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dati = resp.read()
        z = zipfile.ZipFile(io.BytesIO(dati))
        nomi = z.namelist()
        if not any(n.endswith("app.py") for n in nomi) or not any(n.endswith("jarvis.py") for n in nomi):
            return False, "Il pacchetto scaricato non e' valido: non cambio niente."
        _copia_attuale()
        tmp = tempfile.mkdtemp(prefix="jarvis_agg_")
        z.extractall(tmp)
        from pathlib import Path
        sorg = Path(tmp)
        # se lo zip ha una cartella unica in cima, scendo li'
        figli = list(sorg.iterdir())
        if len(figli) == 1 and figli[0].is_dir() and not (sorg / "app.py").exists():
            sorg = figli[0]
        n = 0
        for p in sorg.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(sorg)
            if rel.name in ("config.json", "installato.flag") or rel.parts[0] in ("dati", "modelli", "backup", "python"):
                continue
            dest = base.RADICE / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            n += 1
        shutil.rmtree(tmp, ignore_errors=True)
        _s["nuova"] = None
        return True, f"Aggiornato alla versione {c.get('versione') or 'nuova'} ({n} file). Riavvia Jarvis per usarla."
    except Exception as e:
        return False, "Aggiornamento non riuscito: " + str(e)[:80] + ". Il programma di prima e' intatto."
    finally:
        _s["occupato"] = False


def stato():
    return {"attuale": versione(), "repo_ok": bool(repo()), "automatici": automatici(), "nuova": _s["nuova"]}


def _ciclo():
    time.sleep(90)
    while True:
        try:
            if base.CONFIG.get("aggiornamenti_controlla", True) is not False and versione() != "sviluppo" and time.time() - _s["ultimo"] > 5 * 3600:
                r = controlla()
                if r["nuova"]:
                    if automatici():
                        ok, msg = installa(r["url"])
                        eventi.emetti("avviso", titolo="Jarvis aggiornato" if ok else "Aggiornamento non riuscito", testo=msg[:200], fonte="Jarvis")
                    else:
                        eventi.emetti("avviso", titolo="Aggiornamento disponibile", testo=f"C'e' la versione {r['versione']}. Dì: aggiorna Jarvis.", fonte="Jarvis")
        except Exception as e:
            print("(aggiornamenti:", e, ")")
        time.sleep(1800)


def avvia():
    if _s["avviato"]:
        return
    _s["avviato"] = True
    threading.Thread(target=_ciclo, daemon=True).start()


def riconosce(c):
    return re.search(RX, c.lower()) is not None


def esegui(c):
    c = c.lower()
    if re.search(r"che versione", c):
        return f"Sono alla versione {versione()}."
    r = controlla()
    if r["errore"]:
        return r["errore"]
    if not r["nuova"]:
        return f"Sei gia' alla versione piu' recente, la {versione()}."
    if re.search(r"\b(aggiorna|aggiornami)\b", c):
        ok, msg = installa(r["url"])
        return msg
    return f"C'e' la versione {r['versione']}. Dì: aggiorna Jarvis, e la installo."
