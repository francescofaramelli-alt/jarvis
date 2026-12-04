"""Ponte con WhatsApp per computer: legge le notifiche di Windows (solo lettura).

Non entra nel tuo account e non usa server esterni: guarda le notifiche che Windows
mostra quando l'app WhatsApp riceve un messaggio.
"""
import html
import json
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

import base
import eventi

DB = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Notifications" / "wpndatabase.db"
_f = {"attivo": False, "parla": None, "thread": None, "avvisato_errore": False}
_stato = {"stato": "spento", "n": 0, "chats": []}
STORIA = base.DATI / "whatsapp_storia.json"
_bl = threading.Lock()
_cont = {"scartate": 0}


_NO_MSG = re.compile(r"^(download (completed|complete)|scaricamento completato|download completato)|saved to [A-Za-z]:\\", re.I)


def _e_messaggio(testo):
    """Le notifiche di scaricamento file e simili non sono messaggi."""
    return bool(testo) and not _NO_MSG.search(testo)


def storia():
    try:
        return list(reversed(json.loads(STORIA.read_text(encoding="utf-8-sig"))))
    except Exception:
        return []


def chat():
    """Conversazioni come in WhatsApp: per ogni chat i messaggi ricevuti (dal piu' vecchio) e quanti sono ancora in attesa."""
    try:
        l = json.loads(STORIA.read_text(encoding="utf-8-sig"))
    except Exception:
        l = []
    attesa = {c["nome"]: c.get("n", 1) for c in _stato.get("chats", [])}
    gr = {}
    for x in l:
        if not _e_messaggio(x["testo"]):
            continue
        autore, testo = "", x["testo"]
        m = re.match(r"^([^:\n]{1,40}): (.+)$", testo, re.S)
        if m:
            autore, testo = m.group(1), m.group(2)
        gr.setdefault(x["nome"], []).append({"t": x["t"], "testo": testo, "autore": autore})
    out = [{"nome": n, "att": attesa.get(n, 0), "gruppo": any(m["autore"] for m in v), "msgs": v[-60:], "t": v[-1]["t"]} for n, v in gr.items()]
    out.sort(key=lambda c: c["t"], reverse=True)
    return out[:12]


def storia_svuota():
    with _bl:
        try:
            STORIA.write_text("[]", encoding="utf-8")
        except Exception:
            pass


def _registra(nuovi):
    try:
        with _bl:
            try:
                l = json.loads(STORIA.read_text(encoding="utf-8-sig"))
            except Exception:
                l = []
            viste = {(x["nome"], x["testo"], x["t"]) for x in l}
            for _, nome, testo, ts in nuovi:
                if (nome, testo, ts) not in viste:
                    l.append({"t": ts, "nome": nome, "testo": testo})
                    viste.add((nome, testo, ts))
            l.sort(key=lambda x: x["t"])
            STORIA.write_text(json.dumps(l[-600:], ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        print("(whatsapp storia:", e, ")")


def stato():
    return dict(_stato, scartate=_cont["scartate"])


def _pubblica():
    eventi.emetti("whatsapp", **_stato)


def _testo(payload):
    if isinstance(payload, bytes):
        for cod in ("utf-8", "utf-16"):
            try:
                payload = payload.decode(cod)
                break
            except Exception:
                continue
        else:
            return []
    testi = [html.unescape(t).strip() for t in re.findall(r"<text[^>]*>(.*?)</text>", str(payload), re.S)]
    return [t for t in testi if t]


def _firma():
    try:
        return tuple((p.stat().st_mtime_ns, p.stat().st_size) for p in
                     (DB, Path(str(DB) + "-wal")) if p.exists())
    except Exception:
        return None


def _leggi():
    """Restituisce l'elenco (id, mittente, testo) delle notifiche di WhatsApp presenti."""
    cartella = tempfile.mkdtemp(prefix="jarvis_wpn_")
    try:
        copia = os.path.join(cartella, "wpn.db")
        for suffisso in ("", "-wal", "-shm"):
            origine = str(DB) + suffisso
            if os.path.exists(origine):
                shutil.copy2(origine, copia + suffisso)
        con = sqlite3.connect(copia)
        try:
            gestori = [r[0] for r in con.execute("select RecordId, PrimaryId from NotificationHandler")
                       if "whatsapp" in (r[1] or "").lower()]
            if not gestori:
                return []
            segni = ",".join("?" * len(gestori))
            try:
                righe = con.execute(f"select Id, Payload, ArrivalTime from Notification where HandlerId in ({segni}) order by Id",
                                    gestori).fetchall()
            except Exception:
                righe = [(a, b, None) for a, b in con.execute(f"select Id, Payload from Notification where HandlerId in ({segni}) order by Id", gestori)]
        finally:
            con.close()
        risultato = []
        scartate = 0
        for i, payload, arrivo in righe:
            try:
                ts = int((int(arrivo) - 116444736000000000) / 10_000_000) if arrivo else int(time.time())
                if ts < 1_000_000_000 or ts > time.time() + 86400:
                    ts = int(time.time())
            except Exception:
                ts = int(time.time())
            t = _testo(payload)
            if not t:
                continue
            if t[0].lower() == "whatsapp" and len(t) > 1:
                t = t[1:]
            if _e_messaggio(" ".join(t[1:])):
                risultato.append((i, t[0], " ".join(t[1:])[:300], ts))
            else:
                scartate += 1
        _cont["scartate"] = scartate
        return risultato
    finally:
        shutil.rmtree(cartella, ignore_errors=True)


def _annuncia(testo):
    if _f["parla"] and base.CONFIG.get("whatsapp_avvisi", True) is not False:
        try:
            _f["parla"](testo)
        except Exception:
            pass


def _ciclo():
    ultimo_id = None
    firma = None
    while _f["attivo"]:
        time.sleep(3)
        nuova = _firma()
        if nuova is None:
            if _stato["stato"] != "errore":
                _stato.update(stato="errore", n=0, chats=[])
                _pubblica()
            continue
        if nuova == firma and _stato["stato"] == "collegato":
            continue
        try:
            righe = _leggi()
        except Exception as e:
            if not _f["avvisato_errore"]:
                print("(whatsapp: non leggo le notifiche:", e, ")")
                _f["avvisato_errore"] = True
            if _stato["stato"] != "errore":
                _stato.update(stato="errore", n=0, chats=[])
                _pubblica()
            continue
        firma = nuova
        gruppi = {}
        for _, nome, testo, _ts in righe:
            g = gruppi.setdefault(nome, {"nome": nome, "testo": "", "n": 0})
            g["n"] += 1
            g["testo"] = testo
        chats = list(gruppi.values())
        n = len(righe)
        nuovo_stato = dict(stato="collegato", n=n, chats=chats)
        cambiato = nuovo_stato != {k: _stato[k] for k in nuovo_stato}
        _stato.update(nuovo_stato)
        if cambiato:
            _pubblica()
        massimo = max([r[0] for r in righe], default=0)
        if ultimo_id is None:
            ultimo_id = massimo  # i messaggi gia' presenti non vengono annunciati
            _registra(righe)
            continue
        nuovi = [r for r in righe if r[0] > ultimo_id]
        ultimo_id = max(ultimo_id, massimo)
        if nuovi:
            _registra(nuovi)
            if base.CONFIG.get("whatsapp_telefono", True) is not False:
                try:
                    eventi.emetti("avviso", titolo="WhatsApp: " + nuovi[-1][1], testo=(nuovi[-1][2] or "Nuovo messaggio")[:140])
                except Exception:
                    pass
            mittenti = list(dict.fromkeys(r[1] for r in nuovi))
            try:
                from agenti import conosco
                caro = next((conosco.vip(r[1]) + (r[1],) for r in nuovi if conosco.vip(r[1])), None)
                urg = next((r for r in nuovi if re.search(conosco.URGENTE, r[2] or "", re.I)), None)
            except Exception:
                caro, urg = None, None
            if caro:
                _annuncia(f"Messaggio WhatsApp da {caro[2]}, {caro[1]}.")
            elif urg:
                _annuncia(f"Messaggio WhatsApp urgente da {urg[1]}.")
            elif len(mittenti) == 1:
                _annuncia(f"Nuovo messaggio WhatsApp da {mittenti[0]}.")
            else:
                _annuncia(f"Nuovi messaggi WhatsApp da {mittenti[0]} e da altri {len(mittenti) - 1}.")


def mostra():
    """Apre l'app WhatsApp per computer."""
    try:
        os.startfile("whatsapp:")
        return True
    except Exception:
        try:
            import subprocess
            subprocess.Popen(["cmd", "/c", "start", "", "whatsapp:"], creationflags=0x08000000)
            return True
        except Exception:
            return False


def imposta(attivo):
    if attivo and not _f["attivo"]:
        _f["attivo"] = True
        _f["avvisato_errore"] = False
        _stato.update(stato="collegato", n=0, chats=[])
        _pubblica()
        _f["thread"] = threading.Thread(target=_ciclo, daemon=True)
        _f["thread"].start()
    elif not attivo and _f["attivo"]:
        _f["attivo"] = False
        _stato.update(stato="spento", n=0, chats=[])
        _pubblica()


def avvia(parla):
    _f["parla"] = parla
    if base.CONFIG.get("whatsapp"):
        imposta(True)
    else:
        _pubblica()
