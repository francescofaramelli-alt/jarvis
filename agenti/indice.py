"""Ricerca dentro i file: Jarvis legge in silenzio Word, PDF, Excel e testi di Documenti, Desktop e Download
e li tiene in un indice locale (SQLite). Poi "in quale file ho scritto..." risponde subito."""
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

import base
from agenti import file_agent as F

NOME = "Indice"
DB = base.DATI / "indice.db"
EXT = {".txt", ".md", ".csv", ".docx", ".xlsx", ".pdf", ".json", ".html", ".htm", ".log"}
_lock = threading.Lock()
_st = {"n": 0, "ultimo": 0.0}


def _db():
    c = sqlite3.connect(str(DB), timeout=20)
    c.execute("create table if not exists docs(path text primary key, mtime real)")
    c.execute("create virtual table if not exists fts using fts5(path unindexed, nome, testo, tokenize='unicode61 remove_diacritics 2')")
    return c


def _radici():
    r = F.radici()
    out = [v for k, v in r.items() if k in ("Documenti", "Desktop", "Download")]
    try:
        out.append(Path.home() / "Documents" / "Jarvis" / "Rilasciati")
    except Exception:
        pass
    return [Path(x) for x in out if x and Path(x).exists()]


def aggiorna(secondi=90):
    """Una passata (limitata nel tempo): legge i file nuovi o modificati, toglie quelli spariti."""
    if not _lock.acquire(blocking=False):
        return 0
    try:
        fine = time.time() + secondi
        c = _db()
        noti = dict(c.execute("select path, mtime from docs").fetchall())
        visti, fatti = set(), 0
        for r in _radici():
            for cur, dirs, files in os.walk(r):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("node_modules", "appdata", "__pycache__", "venv", ".git")]
                for fn in files:
                    p = Path(cur) / fn
                    if p.suffix.lower() not in EXT or fn.startswith("~$"):
                        continue
                    sp = str(p)
                    visti.add(sp)
                    try:
                        st = p.stat()
                    except Exception:
                        continue
                    if st.st_size > 15_000_000 or noti.get(sp) == st.st_mtime:
                        continue
                    if time.time() > fine:
                        continue
                    try:
                        t = F.leggi_testo(sp, 40000) or ""
                    except Exception:
                        t = ""
                    c.execute("delete from fts where path=?", (sp,))
                    c.execute("insert into fts(path, nome, testo) values (?,?,?)", (sp, p.stem.replace("_", " ").replace("-", " "), t))
                    c.execute("insert or replace into docs values (?,?)", (sp, st.st_mtime))
                    fatti += 1
                    if fatti % 20 == 0:
                        c.commit()
                    time.sleep(0.02)
        for sp in set(noti) - visti:
            c.execute("delete from fts where path=?", (sp,))
            c.execute("delete from docs where path=?", (sp,))
        c.commit()
        _st["n"] = c.execute("select count(*) from docs").fetchone()[0]
        _st["ultimo"] = time.time()
        c.close()
        return fatti
    except Exception as e:
        print("(indice:", e, ")")
        return 0
    finally:
        _lock.release()


def _ciclo():
    time.sleep(90)
    while True:
        try:
            while aggiorna(90) > 0:
                time.sleep(20)
        except Exception as e:
            print("(indice ciclo:", e, ")")
        time.sleep(1800)


def avvia():
    threading.Thread(target=_ciclo, daemon=True).start()


def cerca(q, limite=6):
    """[(percorso, frammento)] dei file che contengono tutte le parole, i piu' pertinenti per primi."""
    parole = [w for w in re.findall(r"[\wàèéìòù]+", q.lower()) if len(w) > 1]
    if not parole:
        return []
    try:
        c = _db()
        m = " ".join('"' + w + '"*' for w in parole)
        righe = c.execute("select path, snippet(fts, 2, '', '', ' ... ', 14) from fts where fts match ? order by rank limit ?", (m, limite)).fetchall()
        c.close()
        return [(p, re.sub(r"\s+", " ", s).strip()) for p, s in righe if os.path.exists(p)]
    except Exception as e:
        print("(indice cerca:", e, ")")
        return []


_RX = [
    r"in quale (?:file|documento|word|pdf|excel)\w* (?:ho scritto|c'e'|c'è|si parla di|parla di|ho|trovo|compare|appare|nomino|e' scritto|è scritto)\s+(.+)",
    r"(?:quale|quali) (?:file|documenti|documento)\w* (?:parla|parlano|contiene|contengono|nomina|nominano)\w*\s+(?:di\s+)?(.+)",
    r"dove (?:ho|avevo) (?:scritto|segnato|annotato|messo)\s+(.+)",
    r"(?:cerca|cercami|trova|trovami)\w*\s+(.+?)\s+(?:nei|dentro i|dentro ai|nei miei|tra i miei|nei documenti|dentro i miei)\s*(?:file|documenti)?\s*$",
    r"(?:cerca|cercami|trova|trovami)\w*\s+(?:nei|dentro i|nei miei|dentro i miei)\s+(?:file|documenti)\s+(?:la parola\s+|il testo\s+)?(.+)",
]


def _estrai(c):
    c = c.strip().rstrip("?!. ")
    for rx in _RX:
        m = re.search(rx, c, re.I)
        if m:
            return m.group(1).strip(" \"'")
    return None


def riconosce(c):
    return _estrai(c) is not None


def esegui(c):
    q = _estrai(c)
    if not q:
        return "Cosa devo cercare dentro i file?"
    r = cerca(q)
    if not r and _st["n"] == 0:
        aggiorna(40)
        r = cerca(q)
    if not r:
        return f"Non trovo '{q}' nei tuoi documenti." + ("" if _st["n"] else " Sto ancora leggendo i file: riprova tra qualche minuto.")
    try:
        from agenti import pc_ai
        pc_ai._ricorda([p for p, _ in r])
    except Exception:
        pass
    parti = [f"{Path(p).name}" + (f": {s.rstrip('. ')}" if s else "") for p, s in r[:3]]
    extra = f" Altri {len(r) - 3} file." if len(r) > 3 else ""
    return f"Ne ho trovato {len(r)}. " + " — ".join(parti) + "." + extra + " Dimmi 'apri il primo' per aprirlo."
