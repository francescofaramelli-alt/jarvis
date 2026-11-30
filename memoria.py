"""Memoria condivisa: chi e' l'utente e cosa ha detto di ricordare. Vale per tutte le AI."""
import json
import threading

import base

FILE = base.DATI / "memoria.json"
STORIA = base.DATI / "conversazione.json"
_blocco = threading.Lock()

INIZIALI = ["Si chiama Francesco.", "Vive a Gubbio, in Italia.", "Parla italiano e usa Windows 11.",
            "Ha un account Gmail personale e un account Outlook di lavoro."]


def _leggi(f, predefinito):
    try:
        with open(f, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception:
        return predefinito


def fatti():
    d = _leggi(FILE, None)
    if d is None:
        d = {"fatti": list(INIZIALI)}
        _scrivi(FILE, d)
    return d["fatti"]


def _scrivi(f, dati):
    with open(f, "w", encoding="utf-8") as fh:
        json.dump(dati, fh, ensure_ascii=False, indent=2)


def aggiungi(fatto):
    fatto = fatto.strip(" .,;")
    if not fatto:
        return False
    with _blocco:
        lista = fatti()
        if fatto.lower() not in [x.lower().strip(".") for x in lista]:
            lista.append(fatto + ".")
            _scrivi(FILE, {"fatti": lista})
    return True


def dimentica(parola):
    """Toglie i fatti che contengono la parola. 'tutto' svuota la memoria."""
    with _blocco:
        lista = fatti()
        if parola.strip().lower() == "tutto":
            nuovi = []
        else:
            nuovi = [x for x in lista if parola.strip().lower() not in x.lower()]
        _scrivi(FILE, {"fatti": nuovi})
        return len(lista) - len(nuovi)


def profilo():
    """Testo da dare a qualunque AI come conoscenza dell'utente."""
    lista = fatti()
    t = ""
    if lista:
        t = "Cio' che sai dell'utente (frasi sue o tue note; 'io' e 'mio' indicano lui): " + " ".join(lista[-60:])
    r = riassunto()
    if r:
        t += " Riassunto delle conversazioni passate con lui: " + r
    return t


RIASSUNTO = base.DATI / "riassunto.json"


def riassunto():
    return _leggi(RIASSUNTO, {}).get("testo", "")


def riassunto_salva(testo):
    _scrivi(RIASSUNTO, {"testo": str(testo)[:1500]})


def storia_carica():
    return _leggi(STORIA, [])[-20:]


def storia_salva(storia):
    try:
        _scrivi(STORIA, storia[-20:])
    except Exception:
        pass


# ---------------- gestione dei fatti (per la finestra di NEXUS) ----------------
def modifica_fatto(i, testo):
    testo = (testo or "").strip(" .,;")
    with _blocco:
        lista = fatti()
        if not 0 <= i < len(lista) or not testo:
            return False
        lista[i] = testo + "."
        _scrivi(FILE, {"fatti": lista})
    return True


def rimuovi_fatto(i):
    with _blocco:
        lista = fatti()
        if not 0 <= i < len(lista):
            return False
        del lista[i]
        _scrivi(FILE, {"fatti": lista})
    return True


# ---------------- personalita' ----------------
PERS = base.DATI / "personalita.json"
TONI = {"cordiale": ("Cordiale", "elegante, cordiale e un po' spiritoso"),
        "serio": ("Serio", "formale, serio e professionale"),
        "scherzoso": ("Scherzoso", "brillante, ironico e scherzoso"),
        "amichevole": ("Amichevole", "caloroso e informale, dando del tu"),
        "essenziale": ("Essenziale", "asciutto e diretto, senza fronzoli")}
LUNGHEZZE = {"breve": ("Breve", "Rispondi in modo breve, massimo tre frasi."),
             "media": ("Media", "Rispondi in modo chiaro, massimo sei frasi."),
             "estesa": ("Estesa", "Rispondi in modo completo e ben spiegato, ma sempre in prosa e senza elenchi.")}


def personalita():
    d = {"tono": "cordiale", "lunghezza": "breve", "chiamami": "", "extra": "", "impara": "si"}
    d.update({k: v for k, v in _leggi(PERS, {}).items() if k in d})
    if d["tono"] not in TONI:
        d["tono"] = "cordiale"
    if d["lunghezza"] not in LUNGHEZZE:
        d["lunghezza"] = "breve"
    return d


def personalita_salva(**nuovi):
    d = personalita()
    for k in d:
        if k in nuovi and nuovi[k] is not None:
            d[k] = str(nuovi[k]).strip()[:400]
    if d["tono"] not in TONI:
        d["tono"] = "cordiale"
    if d["lunghezza"] not in LUNGHEZZE:
        d["lunghezza"] = "breve"
    _scrivi(PERS, d)
    return d


def stile():
    """Frasi sul carattere di Jarvis, da inserire nel messaggio di sistema."""
    d = personalita()
    t = "Sei Jarvis, assistente personale " + TONI[d["tono"]][1] + ". Rispondi sempre in italiano. " + LUNGHEZZE[d["lunghezza"]][1]
    if d["chiamami"]:
        t += " Chiama l'utente " + d["chiamami"] + "."
    if d["extra"]:
        t += " Istruzioni dell'utente sul tuo modo di essere: " + d["extra"]
    return t


# ---------------- cronologia completa ----------------
CRONO = base.DATI / "cronologia.json"
_MAX = 3000


def registra(ruolo, testo):
    testo = (testo or "").strip()
    if not testo:
        return
    import time
    with _blocco:
        lista = _leggi(CRONO, [])
        lista.append({"ts": int(time.time()), "ruolo": ruolo, "testo": testo[:4000]})
        try:
            _scrivi(CRONO, lista[-_MAX:])
        except Exception:
            pass


def ascolta(tipo, dati):
    """Si iscrive al canale degli eventi: tutto cio' che dici e che risponde Jarvis finisce in cronologia."""
    if tipo == "utente":
        registra("tu", dati.get("testo", ""))
    elif tipo == "jarvis":
        registra("jarvis", dati.get("testo", ""))


def cronologia(testo="", limite=300):
    lista = _leggi(CRONO, [])
    testo = (testo or "").strip().lower()
    if testo:
        lista = [x for x in lista if testo in x["testo"].lower()]
    return lista[-limite:]


def cancella_cronologia():
    with _blocco:
        _scrivi(CRONO, [])
    return True


def esporta_cronologia():
    import time
    from pathlib import Path
    cartella = Path.home() / "Documents" / "Jarvis"
    cartella.mkdir(parents=True, exist_ok=True)
    f = cartella / "conversazioni.txt"
    righe = []
    for x in _leggi(CRONO, []):
        righe.append(time.strftime("%d/%m/%Y %H:%M", time.localtime(x["ts"])) + "  " + ("TU" if x["ruolo"] == "tu" else "JARVIS") + ": " + x["testo"])
    f.write_text("\n".join(righe), encoding="utf-8")
    return str(f)
