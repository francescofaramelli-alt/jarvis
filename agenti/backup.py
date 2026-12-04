"""Backup automatico: una copia al giorno di impostazioni, memoria, note, routine, scorciatoie, agenda...
Le copie stanno in <Jarvis>\\backup (le ultime 7). Chiavi API, password e certificati NON entrano mai nel backup.
A voce: "fai un backup", "quando e' stato l'ultimo backup", "ripristina il backup" (chiede conferma)."""
import json
import re
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

import base

NOME = "Backup"
DEST = base.CASA / "backup"
TENERE = 7
SEGRETI = ("ai_chiavi", "email_password_app", "proxy_chiave", "proxy_url")
SALTA = {"app.log", "mic.log", "indice.db", "indice.db-journal", "vapid.pem"}
SALTA_DIR = {"webview", "voce_cache", "backup", "__pycache__"}
_s = {"attesa": 0.0, "avviato": False}
_lock = threading.Lock()


def _norm(c):
    return re.sub(r"\s+", " ", c.lower().replace("è", "e").replace("é", "e").replace("à", "a").replace("ò", "o").replace("ù", "u").replace("ì", "i")).strip(" .!?,;:")


def _config_pulita():
    try:
        c = json.loads(base.FILE_CONFIG.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    for k in SEGRETI:
        c.pop(k, None)
    return c


def elenco():
    DEST.mkdir(exist_ok=True)
    return sorted(DEST.glob("jarvis_*.zip"), key=lambda p: p.name, reverse=True)


def fai(motivo="automatico"):
    """Crea la copia e toglie le piu' vecchie. Ritorna il Path oppure None."""
    with _lock:
        try:
            DEST.mkdir(exist_ok=True)
            nome = DEST / f"jarvis_{datetime.now():%Y-%m-%d_%H%M%S}_{motivo}.zip"
            n = 0
            with zipfile.ZipFile(nome, "w", zipfile.ZIP_DEFLATED) as z:
                c = _config_pulita()
                if c is not None:
                    z.writestr("config.json", json.dumps(c, ensure_ascii=False, indent=1))
                    n += 1
                for f in base.DATI.rglob("*"):
                    if not f.is_file() or f.name in SALTA or any(p in SALTA_DIR for p in f.relative_to(base.DATI).parts[:-1]):
                        continue
                    if f.stat().st_size > 30_000_000:
                        continue
                    try:
                        z.write(f, "dati/" + f.relative_to(base.DATI).as_posix())
                        n += 1
                    except Exception:
                        pass
            for vecchio in elenco()[TENERE:]:
                try:
                    vecchio.unlink()
                except Exception:
                    pass
            print(f"(backup: {nome.name}, {n} file)")
            return nome
        except Exception as e:
            print("(backup:", e, ")")
            return None


def stato():
    e = elenco()
    ultimo = None
    if e:
        try:
            ultimo = datetime.fromtimestamp(e[0].stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        except Exception:
            pass
    return {"copie": len(e), "ultimo": ultimo, "cartella": str(DEST)}


def ripristina():
    """Rimette impostazioni e dati dall'ultima copia. Le chiavi attuali restano. Prima fa una copia di sicurezza."""
    e = [p for p in elenco() if not p.name.endswith("_prima_ripristino.zip")]
    if not e:
        return False, "Non ho nessun backup da cui ripristinare."
    fai("prima_ripristino")
    n = 0
    with zipfile.ZipFile(e[0]) as z:
        for info in z.infolist():
            if info.filename == "config.json":
                try:
                    nuovo = json.loads(z.read(info).decode("utf-8"))
                    try:
                        att = json.loads(base.FILE_CONFIG.read_text(encoding="utf-8-sig"))
                    except Exception:
                        att = {}
                    for k in SEGRETI:
                        if k in att:
                            nuovo[k] = att[k]
                    base.FILE_CONFIG.write_text(json.dumps(nuovo, ensure_ascii=False, indent=1), encoding="utf-8")
                    n += 1
                except Exception:
                    pass
            elif info.filename.startswith("dati/") and ".." not in info.filename:
                dest = base.DATI / info.filename[5:]
                try:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(z.read(info))
                    n += 1
                except Exception:
                    pass
    return True, f"Ripristinati {n} file dal backup del {e[0].name[7:17]}."


def _ciclo():
    time.sleep(90)
    while True:
        try:
            e = elenco()
            if not e or time.time() - e[0].stat().st_mtime > 23 * 3600:
                fai()
        except Exception as ex:
            print("(backup:", ex, ")")
        time.sleep(3600)


def avvia():
    if _s["avviato"] or base.CONFIG.get("backup_automatico", True) is False:
        return
    _s["avviato"] = True
    threading.Thread(target=_ciclo, daemon=True).start()


RX_FAI = r"\b(fai|crea|salva|esegui|fammi|prepara)\w*\b.{0,12}\b(backup|copia di sicurezza)|^backup( adesso| ora)?$"
RX_QUANDO = r"\b(ultimo|quando).{0,25}\bbackup\b|\bbackup\b.{0,20}\b(ultimo|quando|stato)\b|\bstato del backup"
RX_RIPR = r"\bripristin\w+\b.{0,20}\b(backup|copia)\b|\b(backup|copia)\b.{0,15}\bripristin\w+"
RX_CONF = r"^confermo (il )?ripristino\b"


def riconosce(c):
    n = _norm(c)
    return bool(re.search(RX_FAI, n) or re.search(RX_QUANDO, n) or re.search(RX_RIPR, n) or re.match(RX_CONF, n))


def esegui(c):
    n = _norm(c)
    if re.match(RX_CONF, n):
        if time.time() > _s["attesa"]:
            return "Non c'e' nessun ripristino in attesa. Dimmi prima: ripristina il backup."
        _s["attesa"] = 0.0
        ok, msg = ripristina()
        return (msg + " Chiudi e riapri Jarvis per usare i dati ripristinati.") if ok else msg
    if re.search(RX_RIPR, n):
        e = [p for p in elenco() if not p.name.endswith("_prima_ripristino.zip")]
        if not e:
            return "Non ho nessun backup da cui ripristinare."
        _s["attesa"] = time.time() + 90
        return f"Sto per rimettere impostazioni e dati com'erano il {stato()['ultimo']}. Le chiavi attuali restano. Se vuoi, dimmi: confermo il ripristino."
    if re.search(RX_QUANDO, n):
        st = stato()
        return f"Ho {st['copie']} copie. L'ultima e' del {st['ultimo']}." if st["ultimo"] else "Non ho ancora fatto nessun backup. Dimmi: fai un backup."
    p = fai("manuale")
    return f"Backup fatto: {len(elenco())} copie in totale. Chiavi e password non sono incluse." if p else "Il backup non e' riuscito: guarda il file app.log."
