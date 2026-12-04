"""FORGE: crea, cerca, apre, riassume, riordina e (con conferma) sposta nel cestino i file."""
import datetime
import json
import os
import re
import time
from pathlib import Path

import base
import eventi
import motore

NOME = "File"
CASA = Path.home()
CARTELLA = CASA / "Documents" / "Jarvis"
PREPOSIZIONI = r"(?:sull'\s*|(?:sullo|sulla|sulle|sugli|sul|sui|su)\s+)"
LOG_RIORDINO = base.DATI / "forge_riordino.json"

TIPI = {
    "Documenti": {".doc", ".docx", ".odt", ".rtf", ".txt", ".md"},
    "PDF": {".pdf"},
    "Fogli": {".xls", ".xlsx", ".csv", ".ods"},
    "Presentazioni": {".ppt", ".pptx", ".odp"},
    "Immagini": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".svg", ".tif", ".tiff"},
    "Video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"},
    "Audio": {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac"},
    "Archivi": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Programmi": {".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jar", ".lnk", ".scr", ".com"},
}
PERICOLOSI = TIPI["Programmi"]
TEMPORANEI = {".crdownload", ".part", ".tmp", ".partial", ".download"}
SALTA = {"node_modules", "__pycache__", "appdata", "venv", ".venv", "site-packages", "$recycle.bin"}


def _esiste(*p):
    return next((x for x in p if x.exists()), None)


def radici():
    od = [x for x in CASA.glob("OneDrive*") if x.is_dir()]
    def cand(*nomi):
        out = []
        for n in nomi:
            out.append(CASA / n)
            out += [o / n for o in od]
        return out
    r = {
        "Documenti": _esiste(*cand("Documents", "Documenti")),
        "Download": _esiste(*cand("Downloads", "Download")),
        "Desktop": _esiste(*cand("Desktop", "Scrivania")),
        "Immagini": _esiste(*cand("Pictures", "Immagini")),
        "Jarvis": CARTELLA if CARTELLA.exists() else None,
    }
    return {k: v for k, v in r.items() if v}


def _dentro_casa(p):
    try:
        p = Path(p).resolve()
        casa = CASA.resolve()
        if casa != p and casa not in p.parents:
            return False
        return not any(part.lower() in ("appdata", ".ssh", ".aws", ".gnupg") for part in p.relative_to(casa).parts)
    except Exception:
        return False


def _categoria(p):
    e = Path(p).suffix.lower()
    for nome, est in TIPI.items():
        if e in est:
            return nome
    return "Altro"


def _info(p, st=None):
    p = Path(p)
    try:
        st = st or p.stat()
    except Exception:
        return None
    return {"percorso": str(p), "nome": p.name, "cartella": str(p.parent), "dir": p.is_dir(),
            "dim": 0 if p.is_dir() else st.st_size, "ts": st.st_mtime, "tipo": "Cartella" if p.is_dir() else _categoria(p)}


def _scandisci(radice, profondita=3, massimo=6000):
    """Genera i file (non nascosti) di una cartella fino a una certa profondità."""
    contati = 0
    base_liv = len(Path(radice).parts)
    for cartella, dirs, files in os.walk(radice):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in SALTA]
        if len(Path(cartella).parts) - base_liv >= profondita:
            dirs[:] = []
        for f in files:
            if f.startswith(".") or f.startswith("~$") or Path(f).suffix.lower() in TEMPORANEI or f.lower() == "desktop.ini":
                continue
            contati += 1
            if contati > massimo:
                return
            yield os.path.join(cartella, f)


def recenti(limite=30, solo=None, tipo=None):
    elenco = []
    for nome, r in radici().items():
        if solo and nome != solo:
            continue
        for f in _scandisci(r, 2):
            if tipo and _categoria(f) != tipo:
                continue
            i = _info(f)
            if i:
                elenco.append(i)
    elenco.sort(key=lambda x: x["ts"], reverse=True)
    visti, out = set(), []
    for i in elenco:
        if i["percorso"] in visti:
            continue
        visti.add(i["percorso"])
        out.append(i)
        if len(out) >= limite:
            break
    return out


def cerca(testo, tipo=None, limite=60):
    parole = [w for w in re.findall(r"[\wàèéìòù]+", (testo or "").lower()) if len(w) > 1]
    trovati = []
    for nome, r in radici().items():
        for f in _scandisci(r, 5, 20000):
            n = Path(f).name.lower()
            if parole and not all(w in n for w in parole):
                continue
            if tipo and _categoria(f) != tipo:
                continue
            i = _info(f)
            if i:
                trovati.append(i)
    trovati.sort(key=lambda x: x["ts"], reverse=True)
    visti, out = set(), []
    for i in trovati:
        if i["percorso"] not in visti:
            visti.add(i["percorso"])
            out.append(i)
    return out[:limite], len(out)


def sfoglia(percorso):
    p = Path(percorso)
    if not _dentro_casa(p) or not p.is_dir():
        raise ValueError("cartella non consentita")
    voci = []
    for e in p.iterdir():
        if e.name.startswith(".") or e.name.lower() == "desktop.ini" or e.name.startswith("~$"):
            continue
        i = _info(e)
        if i:
            voci.append(i)
    voci.sort(key=lambda x: (not x["dir"], x["nome"].lower()))
    genitore = str(p.parent) if _dentro_casa(p.parent) and p.resolve() != CASA.resolve() else None
    return {"percorso": str(p), "genitore": genitore, "voci": voci[:400], "troncato": len(voci) > 400}


def apri(percorso):
    p = Path(percorso)
    if not _dentro_casa(p) or not p.exists():
        raise ValueError("file non trovato o non consentito")
    if p.suffix.lower() in PERICOLOSI:
        raise ValueError("per sicurezza non apro programmi o script")
    os.startfile(str(p))
    return f"Ho aperto {p.name}."


def mostra(percorso):
    p = Path(percorso)
    if not _dentro_casa(p) or not p.exists():
        raise ValueError("file non trovato o non consentito")
    import subprocess
    if p.is_dir():
        os.startfile(str(p))
    else:
        subprocess.Popen(["explorer", "/select,", str(p)])
    return "Fatto."


# ---------------- creazione ----------------
PROMPT_DOC = ("Sei un assistente che scrive documenti completi in italiano. Esegui la richiesta dell'utente scrivendo il contenuto vero e proprio, "
              "ben strutturato, concreto e utile, della lunghezza adatta (una ricetta: ingredienti con le quantità, procedimento in passi, tempi e consigli; "
              "una lettera: formule corrette; una relazione: sezioni chiare). Usa solo questa semplice formattazione: la prima riga è '# Titolo'; "
              "le sezioni iniziano con '## Nome sezione'; gli elenchi puntati con '- '; gli elenchi numerati con '1. '; il grassetto con **testo**. "
              "Niente tabelle, niente codice, niente altro markdown. Non scrivere commenti prima o dopo il documento.")
PROMPT_TAB = ("Sei un assistente che prepara tabelle per fogli Excel. Rispondi SOLO con una tabella in formato markdown con le barre verticali: "
              "prima riga le intestazioni, seconda riga '|---|---|', poi le righe di dati realistiche e utili (almeno 8 righe se ha senso). "
              "Se servono totali, mettili in una riga finale. Nessun testo prima o dopo la tabella.")


def _segmenti(testo):
    """Divide '**grassetto**' in pezzi (testo, grassetto)."""
    out = []
    for i, pezzo in enumerate(re.split(r"\*\*", testo)):
        if pezzo:
            out.append((pezzo, i % 2 == 1))
    return out or [("", False)]


def _titolo_da_testo(testo):
    m = re.match(r"\s*#\s+(.+)", testo or "")
    return re.sub(r"[*_`]", "", m.group(1)).strip() if m else ""


def _scrivi_docx(percorso, titolo, testo):
    from docx import Document
    doc = Document()
    righe = (testo or "").replace("\r\n", "\n").split("\n")
    if righe and re.match(r"\s*#\s+", righe[0]):
        righe = righe[1:]
    doc.add_heading(titolo, 0)
    for r in righe:
        r = r.rstrip()
        if not r.strip():
            continue
        m = re.match(r"\s*(#{2,4})\s+(.*)", r)
        if m:
            doc.add_heading(re.sub(r"[*_`]", "", m.group(2)), min(len(m.group(1)) - 1, 3))
            continue
        mb = re.match(r"\s*[-*•]\s+(.*)", r)
        mn = re.match(r"\s*\d+[.)]\s+(.*)", r)
        par = doc.add_paragraph(style="List Bullet" if mb else "List Number" if mn else None)
        for pezzo, grassetto in _segmenti((mb or mn).group(1) if (mb or mn) else r):
            run = par.add_run(pezzo)
            run.bold = grassetto
    doc.save(percorso)


def _scrivi_xlsx(percorso, titolo, testo):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    righe = []
    for r in (testo or "").split("\n"):
        r = r.strip()
        if "|" not in r or re.fullmatch(r"[|\-:\s]+", r):
            continue
        celle = [c.strip().replace("**", "") for c in r.strip("|").split("|")]
        righe.append(celle)
    if not righe:
        ws["A1"] = titolo
    for i, celle in enumerate(righe, 1):
        for j, v in enumerate(celle, 1):
            try:
                val = float(v.replace(",", ".")) if re.fullmatch(r"-?\d+(?:[.,]\d+)?", v) else v
            except ValueError:
                val = v
            c = ws.cell(row=i, column=j, value=val)
            if i == 1:
                c.font = Font(bold=True)
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(48, max(10, max(len(str(c.value or "")) for c in col) + 2))
    wb.save(percorso)


def crea(tipo, richiesta="", nome="", con_ai=True):
    """tipo: docx, xlsx, txt. 'richiesta' è ciò che il file deve contenere (anche complesso). Lo apre e restituisce il percorso."""
    tipo = tipo if tipo in ("docx", "xlsx", "txt") else "docx"
    richiesta = (richiesta or "").strip()[:1500]
    testo = ""
    if richiesta and con_ai:
        r, _ = motore.chiedi([{"role": "system", "content": PROMPT_TAB if tipo == "xlsx" else PROMPT_DOC},
                              {"role": "user", "content": richiesta}], token=3500 if tipo != "xlsx" else 2000)
        if not r:
            raise RuntimeError("nessun motore AI risponde in questo momento")
        testo = r.strip()
    titolo = _titolo_da_testo(testo) or (richiesta[:60].capitalize() if richiesta else "")
    base_nome = re.sub(r"[^\w\- ]", "", nome or titolo or "documento").strip().replace(" ", "_")[:40] or "documento"
    CARTELLA.mkdir(parents=True, exist_ok=True)
    percorso = CARTELLA / (base_nome + "." + tipo)
    n = 2
    while percorso.exists():
        percorso = CARTELLA / f"{base_nome}_{n}.{tipo}"
        n += 1
    if tipo == "xlsx":
        _scrivi_xlsx(percorso, titolo or "Foglio", testo)
    elif tipo == "txt":
        t = re.sub(r"\*\*", "", testo)
        t = re.sub(r"(?m)^\s*#{1,4}\s*", "", t)
        percorso.write_text(((titolo + "\n\n") if (titolo and not testo) else "") + t, encoding="utf-8")
    else:
        _scrivi_docx(percorso, titolo or base_nome.replace("_", " ").capitalize(), testo)
    os.startfile(str(percorso))
    return percorso


# ---------------- lettura e riassunto ----------------
def leggi_testo(percorso, massimo=12000):
    p = Path(percorso)
    if not _dentro_casa(p) or not p.is_file():
        raise ValueError("file non trovato o non consentito")
    e = p.suffix.lower()
    if e in (".txt", ".md", ".csv", ".log", ".json", ".xml", ".html", ".htm"):
        dati = p.read_bytes()[:200000]
        try:
            return dati.decode("utf-8-sig")[:massimo]
        except UnicodeDecodeError:
            return dati.decode("cp1252", errors="replace")[:massimo]
    if e == ".docx":
        from docx import Document
        d = Document(str(p))
        t = "\n".join(x.text for x in d.paragraphs if x.text.strip())
        for tab in d.tables[:3]:
            for riga in tab.rows[:20]:
                t += "\n" + " | ".join(c.text.strip() for c in riga.cells)
        return t[:massimo]
    if e in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(str(p), read_only=True, data_only=True)
        righe = []
        for ws in wb.worksheets[:3]:
            righe.append(f"[Foglio {ws.title}]")
            for r in ws.iter_rows(min_row=1, max_row=60, values_only=True):
                v = [str(x) for x in r if x is not None]
                if v:
                    righe.append(" | ".join(v))
        return "\n".join(righe)[:massimo]
    if e == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            try:
                from PyPDF2 import PdfReader
            except ImportError:
                raise ValueError("per i PDF serve un componente in più: nel terminale scrivi  py -3.11 -m pip install pypdf")
        t = ""
        try:
            for pag in PdfReader(str(p)).pages[:15]:
                t += (pag.extract_text() or "") + "\n"
                if len(t) > massimo:
                    break
        except Exception:
            raise ValueError("non riesco a leggere questo PDF")
        if not t.strip():
            raise ValueError("questo PDF non contiene testo leggibile (forse è una scansione)")
        return t[:massimo]
    raise ValueError("non so leggere questo tipo di file")


def riassumi(percorso):
    t = leggi_testo(percorso, 9000)
    if not t.strip():
        return "Il file è vuoto."
    r, _ = motore.chiedi([
        {"role": "system", "content": "Riassumi in italiano, in massimo cinque frasi semplici, il contenuto di questo documento: di cosa parla, "
         "punti principali e eventuali scadenze o cifre importanti. Non inventare nulla, niente elenchi e niente simboli."},
        {"role": "user", "content": t}])
    return r.strip() if r else "Nessun motore AI risponde in questo momento."


# ---------------- cestino e riordino ----------------
def _nel_cestino(p):
    import ctypes
    from ctypes import wintypes

    class OP(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("annullata", wintypes.BOOL), ("mappe", ctypes.c_void_p), ("titolo", wintypes.LPCWSTR)]
    op = OP()
    op.wFunc = 3  # elimina
    op.pFrom = str(p) + "\0"
    op.fFlags = 0x40 | 0x10 | 0x4 | 0x400  # nel cestino, senza conferme né errori a video
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.annullata


def elimina(percorsi):
    """Sposta nel cestino di Windows (recuperabile). Rifiuta le cartelle principali."""
    fatte, errori = 0, []
    protette = {str(Path(x).resolve()) for x in radici().values()} | {str(CASA.resolve())}
    for x in percorsi:
        p = Path(x)
        try:
            if not _dentro_casa(p) or not p.exists():
                errori.append(f"{p.name}: non consentito")
            elif str(p.resolve()) in protette:
                errori.append(f"{p.name}: cartella principale, non la tocco")
            elif _nel_cestino(p):
                fatte += 1
            else:
                errori.append(f"{p.name}: non riuscito")
        except Exception as e:
            errori.append(f"{p.name}: {e}")
    return {"eliminati": fatte, "errori": errori}


def piano_riordino(cartella):
    p = Path(cartella)
    if not _dentro_casa(p) or not p.is_dir():
        raise ValueError("cartella non consentita")
    ora = time.time()
    piano = []
    for e in p.iterdir():
        if not e.is_file() or e.name.startswith(".") or e.suffix.lower() in TEMPORANEI or e.name.lower() == "desktop.ini":
            continue
        if ora - e.stat().st_mtime < 600:
            continue  # probabilmente ancora in scaricamento
        cat = _categoria(e)
        piano.append((str(e), str(p / cat / e.name), cat))
    return piano


def riordina(cartella):
    piano = piano_riordino(cartella)
    fatti = []
    for src, dst, cat in piano:
        d = Path(dst)
        d.parent.mkdir(exist_ok=True)
        n = 2
        while d.exists():
            d = d.with_name(f"{Path(dst).stem}_{n}{Path(dst).suffix}")
            n += 1
        try:
            os.rename(src, d)
            fatti.append([src, str(d)])
        except Exception:
            continue
    try:
        with open(LOG_RIORDINO, "w", encoding="utf-8") as f:
            json.dump({"cartella": str(cartella), "spostati": fatti, "quando": time.time()}, f)
    except Exception:
        pass
    return len(fatti)


def annulla_riordino():
    try:
        with open(LOG_RIORDINO, encoding="utf-8-sig") as f:
            log = json.load(f)
    except Exception:
        return 0
    n = 0
    for src, dst in log.get("spostati", []):
        try:
            if os.path.exists(dst) and not os.path.exists(src):
                os.rename(dst, src)
                n += 1
        except Exception:
            continue
    for cat in list(TIPI) + ["Altro"]:
        d = Path(log.get("cartella", "")) / cat
        try:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        except Exception:
            pass
    try:
        os.remove(LOG_RIORDINO)
    except Exception:
        pass
    return n


def riepilogo_riordino(piano):
    conta = {}
    for _, _, cat in piano:
        conta[cat] = conta.get(cat, 0) + 1
    return conta


# ======================================================================
# comandi a voce
# ======================================================================
_att = {}
_ultimo_elenco = {"voci": [], "t": 0.0}
CARTELLE_VOCE = {"download": "Download", "scaricati": "Download", "documenti": "Documenti", "desktop": "Desktop", "scrivania": "Desktop",
                 "immagini": "Immagini", "foto": "Immagini", "jarvis": "Jarvis"}
TIPI_VOCE = [(r"\bpdf\b", "PDF"), (r"\b(excel|fogli|foglio)\b", "Fogli"), (r"\b(word|documenti|documento)\b", "Documenti"),
             (r"\b(foto|immagini|immagine|fotografie)\b", "Immagini"), (r"\b(video|filmati)\b", "Video"), (r"\b(canzoni|audio|mp3)\b", "Audio"),
             (r"\b(zip|archivi)\b", "Archivi"), (r"\b(presentazioni|powerpoint)\b", "Presentazioni")]
DOCWORD = r"\b(fattura|fatture|bolletta|bollette|contratto|ricevuta|relazione|curriculum|cv|modulo|preventivo|report|bilancio|scontrino|certificato)\b"
FILEWORD = r"\b(file|documento|documenti|pdf|excel|word|cartella)\b"


def _attesa_valida():
    return _att and time.time() - _att.get("t", 0) < 120


def _tipo_voce(c):
    for rx, t in TIPI_VOCE:
        if re.search(rx, c):
            return t
    return None


def riconosce(c):
    if _attesa_valida() and re.fullmatch(r"(sì|si|certo|ok|va bene|conferma|confermo|no|annulla|lascia stare|lascia perdere)", c.strip(" .!")):
        return True
    if re.search(r"\b(annulla|ripristina)\b.*\b(riordino|riordinato|organizzazione)\b", c):
        return True
    if re.search(r"\b(organizza|riordina|ordina|sistema|pulisci)\b.*\b(download|scaricati|desktop|scrivania)\b", c):
        return True
    if re.search(r"\bduplicat[oiae]\b", c):
        return True
    if re.search(r"\b(elimina|cancella|butta|rimuovi|getta)\b.*\b(file|documento|pdf|foto|immagine)\b", c):
        return True
    if re.search(r"\b(sposta|spostami)\b.*\b(file|documento|pdf|foto|immagine)\b.*\b(in|nella|nei|su|sul)\b", c):
        return True
    if re.search(r"\b(crea|creami|fai|nuova)\b.*\bcartella\b", c) and not re.search(r"\b(apri)\b", c):
        return True
    if re.search(r"\bapri\b.*\b(file|documento|pdf)\b", c):
        return True
    verbo = re.search(r"\b(crea|creami|genera|generami|fai|scrivi|prepara)\b", c)
    tipo = re.search(r"\b(word|excel|documento|foglio|tabella|file)\b", c)
    if verbo and tipo:
        return True
    if re.search(r"\b(trova|trovami|cerca|cercami)\b", c) and not re.search(r"internet|\bweb\b|online|google|wikipedia", c) and \
            (re.search(FILEWORD, c) or re.search(DOCWORD, c) or re.search(r"\b(mie|miei)\b.*\b(foto|immagini|video)\b", c)):
        return True
    if re.search(r"\bultim[oi]\b.*\b(file|pdf|foto|immagin\w+|document\w+|scaricat\w+)\b", c) or re.search(r"\b(file|pdf)\s+(recenti|scaricati)\b", c):
        return True
    if re.search(r"\bapri\b.*\b(cartella|download|documenti|desktop)\b", c) and re.search(r"\bcartella\b|\bdownload\b", c):
        return True
    if _ultimo_elenco["voci"] and time.time() - _ultimo_elenco["t"] < 300 and re.search(r"\b(apri|riassumi|mostra|dove)\b.*\b(primo|secondo|terzo|quarto|quinto|file)\b", c):
        return True
    if re.search(r"\briassumi\b", c) and re.search(r"\b(file|pdf|documento|word|excel)\b", c):
        return True
    return False


def _data_breve(ts):
    d = datetime.datetime.fromtimestamp(ts)
    oggi = datetime.date.today()
    if d.date() == oggi:
        return "oggi"
    if d.date() == oggi - datetime.timedelta(days=1):
        return "ieri"
    return f"il {d.day}/{d.month}"


def _nome_parlato(n):
    return re.sub(r"[_\-]+", " ", Path(n).stem)[:50]


def _elenco_voce(voci, intro):
    _ultimo_elenco.update(voci=list(voci), t=time.time())
    eventi.emetti("agente", id="forge")
    parti = [f"{_nome_parlato(v['nome'])}, {_data_breve(v['ts'])}" for v in voci[:4]]
    t = f"{intro} " + ". ".join(parti) + "."
    return t + " Dì apri il primo, oppure riassumi il primo."


def _ordinale(c):
    for i, w in enumerate(["primo", "secondo", "terzo", "quarto", "quinto"]):
        if re.search(rf"\b{w}\b", c):
            return i
    return 0


def esegui(c):
    if _attesa_valida() and re.fullmatch(r"(sì|si|certo|ok|va bene|conferma|confermo|no|annulla|lascia stare|lascia perdere)", c.strip(" .!")):
        return _conferma(c)
    if re.search(r"\b(annulla|ripristina)\b.*\b(riordino|riordinato|organizzazione)\b", c):
        n = annulla_riordino()
        return f"Ho rimesso a posto {n} file." if n else "Non c'è un riordino da annullare."
    if re.search(r"\b(organizza|riordina|ordina|sistema|pulisci)\b.*\b(download|scaricati|desktop|scrivania)\b", c):
        return _cmd_riordina(c)
    if _ultimo_elenco["voci"] and time.time() - _ultimo_elenco["t"] < 300 and re.search(r"\b(apri|riassumi|mostra|dove)\b.*\b(primo|secondo|terzo|quarto|quinto)\b", c):
        return _cmd_su_elenco(c)
    if re.search(r"\briassumi\b", c):
        return _cmd_riassumi(c)
    if re.search(r"\bduplicat[oiae]\b", c):
        return _cmd_duplicati(c)
    if re.search(r"\b(elimina|cancella|butta|rimuovi|getta)\b.*\b(file|documento|pdf|foto|immagine)\b", c):
        return _cmd_elimina_file(c)
    if re.search(r"\b(sposta|spostami)\b.*\b(file|documento|pdf|foto|immagine)\b.*\b(in|nella|nei|su|sul)\b", c):
        return _cmd_sposta_file(c)
    if re.search(r"\b(crea|creami|fai|nuova)\b.*\bcartella\b", c) and not re.search(r"\bapri\b", c):
        return _cmd_nuova_cartella(c)
    if re.search(r"\bapri\b.*\b(file|documento|pdf)\b", c):
        return _cmd_apri_file(c)
    if re.search(r"\bapri\b", c) and re.search(r"\bcartella\b|\bdownload\b", c) and not re.search(r"\bultim", c):
        return _cmd_apri_cartella(c)
    if re.search(r"\b(trova|trovami|cerca|cercami)\b", c):
        return _cmd_cerca(c)
    if re.search(r"\bultim[oi]\b|recenti|scaricati", c) and not re.search(r"\b(crea|genera|scrivi|prepara)\b", c):
        return _cmd_ultimi(c)
    return _cmd_crea(c)


def _cmd_crea(c):
    if re.search(r"\b(excel|foglio|tabella)\b", c):
        tipo = "xlsx"
    elif re.search(r"\b(testo|txt|appunti)\b", c) and not re.search(r"\b(word|documento)\b", c):
        tipo = "txt"
    else:
        tipo = "docx"
    nome = None
    m2 = re.search(r"\b(?:chiamato|chiamata|di nome|intitolato|intitolata)\s+(\w+(?:\s(?!con\b|su\b|sul\b|sulla\b|per\b|che\b|di\b|e\b)\w+){0,2})", c)
    resto = c
    if m2:
        nome = m2.group(1).strip()
        resto = c[:m2.start()] + " " + c[m2.end():]
    resto = re.sub(r"\b(crea|creami|genera|generami|fai|fammi|scrivi|scrivimi|prepara|preparami)\b", " ", resto)
    resto = re.sub(r"\b(un|una|uno|il|lo|la|documento|file|word|excel|foglio|tabella|testo|txt|di testo|di|nuovo|nuova)\b(?=.*\S)", " ", resto, count=6)
    resto = re.sub(r"^\W*(?:(?:che )?(?:contiene|contenente|con|su|sul|sulla|sullo|sulle|sui|sugli|riguardo|riguardante|per)\b\s*)+", "", resto.strip())
    richiesta = re.sub(r"\s+", " ", resto).strip()
    try:
        p = crea(tipo, richiesta, nome or "")
    except Exception as e:
        return f"Non sono riuscito a creare il file: {e}"
    return f"Ho creato il file {p.name} nella cartella Documenti, sottocartella Jarvis, e l'ho aperto."


def _cmd_ultimi(c):
    tipo = _tipo_voce(c)
    solo = "Download" if re.search(r"scaricat|download", c) else None
    voci = recenti(8, solo, tipo)
    if not voci:
        return "Non trovo file recenti."
    if re.search(r"\bultimo\b", c) and re.search(r"\b(apri|aprimi)\b", c):
        try:
            return apri(voci[0]["percorso"]).replace("Ho aperto", "Ho aperto l'ultimo file:")
        except Exception as e:
            return f"Non riesco ad aprirlo: {e}"
    return _elenco_voce(voci, "Gli ultimi file sono")


def _cmd_cerca(c):
    tipo = _tipo_voce(c)
    resto = re.sub(r"\b(trova|trovami|cerca|cercami|il|lo|la|le|i|gli|un|una|file|documento|documenti|di|del|della|dei|delle|che|si|chiama|chiamato|nome|nel|nella|sul|sul pc|miei|mio|mia|mie|pdf|foto|immagini|excel|word|video|ottobre|novembre)\b", " ", c)
    # i mesi servono come parole utili: li rimetto se presenti nel comando
    mesi = re.findall(r"\b(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)\b", c)
    parole = [w for w in re.findall(r"[a-zàèéìòù0-9]{2,}", resto)] + mesi
    voci, tot = cerca(" ".join(parole), tipo, 8)
    if not voci:
        return "Non ho trovato file con questo nome."
    return _elenco_voce(voci, f"Ho trovato {tot} file. I più recenti:" if tot > 1 else "Ho trovato questo file:")


def _cmd_su_elenco(c):
    v = _ultimo_elenco["voci"]
    i = min(_ordinale(c), len(v) - 1)
    try:
        if re.search(r"\briassumi\b", c):
            return f"{_nome_parlato(v[i]['nome'])}. " + riassumi(v[i]["percorso"])
        if re.search(r"\b(dove|mostra)\b", c):
            mostra(v[i]["percorso"])
            return f"Ti ho mostrato dove si trova: nella cartella {Path(v[i]['cartella']).name}."
        return apri(v[i]["percorso"])
    except Exception as e:
        return f"Non riesco: {e}"


def _cmd_riassumi(c):
    if _ultimo_elenco["voci"] and time.time() - _ultimo_elenco["t"] < 300 and re.search(r"\b(primo|quello)\b", c):
        return _cmd_su_elenco(c if "primo" in c else c + " primo")
    tipo = _tipo_voce(c)
    if re.search(r"\bultimo\b", c):
        voci = [v for v in recenti(10, "Download" if "scaric" in c else None, tipo) if Path(v["percorso"]).suffix.lower() in
                (".pdf", ".docx", ".txt", ".md", ".xlsx", ".csv")]
    else:
        resto = re.sub(r"\b(riassumi|riassumimi|il|lo|la|file|documento|pdf|word|excel|di|del|che|si|chiama|chiamato)\b", " ", c)
        voci, _ = cerca(" ".join(re.findall(r"[a-zàèéìòù0-9]{2,}", resto)), tipo, 3)
    if not voci:
        return "Non trovo il file da riassumere."
    try:
        return f"{_nome_parlato(voci[0]['nome'])}. " + riassumi(voci[0]["percorso"])
    except Exception as e:
        return f"Non riesco a leggerlo: {e}"


def _cmd_apri_cartella(c):
    nome = next((v for k, v in CARTELLE_VOCE.items() if re.search(rf"\b{k}\b", c)), None)
    r = radici().get(nome or "")
    if not r:
        from agenti import pc_ai
        return pc_ai.esegui(c)  # una cartella con un altro nome: la cerca l'AI
    os.startfile(str(r))
    return f"Ho aperto la cartella {nome}."


def _cmd_riordina(c):
    nome = "Desktop" if re.search(r"desktop|scrivania", c) else "Download"
    r = radici().get(nome)
    if not r:
        return f"Non trovo la cartella {nome}."
    piano = piano_riordino(r)
    if not piano:
        return f"In {nome} non c'è niente da riordinare."
    conta = riepilogo_riordino(piano)
    _att.clear()
    _att.update({"cartella": str(r), "t": time.time(), "nome": nome})
    parti = ", ".join(f"{n} {cat.lower()}" for cat, n in sorted(conta.items(), key=lambda x: -x[1])[:4])
    return f"In {nome} ho {len(piano)} file da mettere in cartelle per tipo: {parti}. Non cancello niente e posso annullare. Procedo? Dì sì o no."


def _conferma(c):
    cartella, nome = _att.get("cartella"), _att.get("nome", "")
    az = dict(_att)
    _att.clear()
    if re.match(r"(no|annulla|lascia)", c.strip()):
        return "Va bene, non tocco niente."
    if az.get("tipo") == "elimina":
        r = elimina(az["percorsi"])
        return f"Fatto, ho messo {r['eliminati']} " + ("file" if r["eliminati"] != 1 else "file") + " nel cestino. Puoi recuperarlo da lì." if r["eliminati"] else \
            "Non sono riuscito a eliminarlo."
    if az.get("tipo") == "rinomina":
        try:
            src = Path(az["percorso"]); dst = src.with_name(az["nuovo"])
            if dst.exists():
                return "Esiste già un file con quel nome, non rinomino."
            src.rename(dst)
        except Exception as e:
            return f"Non sono riuscito a rinominarlo: {e}"
        return f"Fatto, ora si chiama {az['nuovo']}."
    if az.get("tipo") == "sposta":
        import shutil
        try:
            dest = Path(az["dest"]); dest.mkdir(parents=True, exist_ok=True)
            nuovo = dest / Path(az["percorso"]).name
            if nuovo.exists():
                return "Nella cartella di destinazione c'è già un file con lo stesso nome, non sposto niente."
            shutil.move(az["percorso"], str(nuovo))
        except Exception as e:
            return f"Non sono riuscito a spostarlo: {e}"
        return f"Fatto, ho spostato {Path(az['percorso']).name} in {dest.name}."
    n = riordina(cartella)
    return f"Fatto. Ho riordinato {n} file in {nome}. Se cambi idea dì annulla il riordino."


def _cmd_nuova_cartella(c):
    m = re.search(r"cartella\s+(?:chiamata\s+|di nome\s+|nuova\s+)?(.+)$", c)
    nome = re.sub(r"[^\w \-]", "", (m.group(1) if m else "")).strip()[:40]
    if not nome:
        return "Come vuoi chiamare la cartella?"
    base_dir = radici().get("Documenti") or Path.home() / "Documents"
    dest = Path(base_dir) / nome
    try:
        dest.mkdir(parents=True, exist_ok=True)
        os.startfile(str(dest))
    except Exception as e:
        return f"Non sono riuscito a creare la cartella: {e}"
    return f"Ho creato la cartella {nome} in Documenti."


def _cmd_apri_file(c):
    resto = re.sub(r"\b(apri|aprimi|il|lo|la|un|file|documento|pdf|di|del|della|chiamato|nome|per favore)\b", " ", c)
    parole = re.findall(r"[a-zàèéìòù0-9]{2,}", resto)
    if not parole:
        return "Quale file vuoi aprire?"
    voci, tot = cerca(" ".join(parole), None, 5)
    voci = [v for v in voci if not v.get("dir")]
    if not voci:
        return "Non ho trovato nessun file con questo nome."
    try:
        apri(voci[0]["percorso"])
    except Exception as e:
        return f"Non riesco ad aprirlo: {e}"
    return f"Ho aperto {voci[0]['nome']}." + (f" Ne ho trovati altri {tot - 1}, dimmi se vuoi vederli." if tot > 1 else "")


def _trova_uno(c, togli):
    resto = re.sub(togli, " ", c)
    parole = re.findall(r"[a-zàèéìòù0-9]{2,}", resto)
    if not parole:
        return None, "Quale file?"
    voci, tot = cerca(" ".join(parole), None, 5)
    voci = [v for v in voci if not v.get("dir")]
    if not voci:
        return None, "Non ho trovato nessun file con questo nome."
    return voci, tot


def _cmd_elimina_file(c):
    voci, tot = _trova_uno(c, r"\b(elimina|eliminami|cancella|butta|rimuovi|getta|il|lo|la|un|file|documento|pdf|foto|immagine|di|del|della|chiamato|nome|per favore)\b")
    if voci is None:
        return tot
    v = voci[0]
    _att.clear()
    _att.update({"tipo": "elimina", "percorsi": [v["percorso"]], "t": time.time()})
    return f"Metto nel cestino {v['nome']}? Lo puoi recuperare dal cestino. Dì sì o no." + (f" Ne ho trovati altri {tot - 1} simili." if tot > 1 else "")


def _cmd_sposta_file(c):
    m = re.search(r"\b(?:in|nella|nei|su|sul)\s+(?:cartella\s+)?(\w+)\s*$", c)
    dest_nome = m.group(1) if m else ""
    r = radici()
    dest = next((r[v] for k, v in CARTELLE_VOCE.items() if k == dest_nome and v in r), None)
    if dest is None:
        for nome, pth in r.items():
            if nome.lower() == dest_nome:
                dest = pth
    if dest is None and dest_nome and dest_nome not in ("cartella",):
        dest = (r.get("Documenti") or Path.home() / "Documents") / dest_nome
    if dest is None:
        return "In quale cartella lo sposto? Per esempio: Documenti, Download o Desktop."
    cerca_c = c[:m.start()] if m else c
    voci, tot = _trova_uno(cerca_c, r"\b(sposta|spostami|il|lo|la|un|file|documento|pdf|foto|immagine|di|del|della|chiamato|nome|per favore)\b")
    if voci is None:
        return tot
    v = voci[0]
    _att.clear()
    _att.update({"tipo": "sposta", "percorso": v["percorso"], "dest": str(dest), "t": time.time()})
    return f"Sposto {v['nome']} in {Path(dest).name}? Dì sì o no."


def _duplicati():
    import hashlib
    from collections import defaultdict
    per_dim = defaultdict(list)
    n = 0
    for nome in ("Download", "Documenti", "Desktop", "Immagini"):
        rad = radici().get(nome)
        if not rad:
            continue
        for p in map(Path, _scandisci(rad, 4, 6000)):
            if n > 20000:
                break
            try:
                if p.is_file() and p.stat().st_size > 20000 and p.suffix.lower() not in TEMPORANEI:
                    per_dim[p.stat().st_size].append(p)
                    n += 1
            except Exception:
                continue
    gruppi = []
    for dim, lista in per_dim.items():
        if len(lista) < 2:
            continue
        per_hash = defaultdict(list)
        for p in lista:
            try:
                h = hashlib.md5()
                with open(p, "rb") as f:
                    h.update(f.read(1 << 20))
                per_hash[h.hexdigest()].append(p)
            except Exception:
                continue
        gruppi += [(dim, g) for g in per_hash.values() if len(g) > 1]
    return gruppi


def _cmd_duplicati(c):
    if re.search(r"\b(mostra\w*|fammi vedere|apri|vedere|visualizza)\b", c):
        from agenti import pc_ai
        return pc_ai.esegui(c)  # li cerca e apre la cartella dove si trovano
    try:
        g = _duplicati()
    except Exception as e:
        return f"Non sono riuscito a cercare i duplicati: {e}"
    if not g:
        return "Non ho trovato file duplicati in Download, Documenti, Desktop e Immagini."
    sprecati = sum(d * (len(x) - 1) for d, x in g)
    extra = []
    for d, x in g:
        x.sort(key=lambda p: p.stat().st_mtime)
        extra += [str(p) for p in x[1:]]
    spazio = f"{sprecati / 1e6:.0f} megabyte" if sprecati >= 1e6 else f"{sprecati / 1e3:.0f} kilobyte"
    t = (f"Ho trovato {len(g)} file ripetuti" if len(g) != 1 else "Ho trovato un file ripetuto") + f", che occupano {spazio} in più."
    if re.search(r"\b(elimina|cancella|togli|butta|rimuovi)\b", c):
        _att.clear()
        _att.update({"tipo": "elimina", "percorsi": extra, "t": time.time()})
        return t + f" Metto nel cestino {len(extra)} copie, le più recenti, e tengo gli originali? Dì sì o no."
    return t + " Dimmi elimina i duplicati se vuoi metterli nel cestino, tenendo l'originale."
