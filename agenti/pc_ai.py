"""PC-AI: l'intelligenza che opera sul computer. Capisce una richiesta libera sui file e sulle cartelle,
sceglie gli strumenti (cerca, elenca, apri, mostra, duplicati, spazio, sposta, rinomina, elimina) e li usa uno dopo l'altro.
Apre e mostra da sola; per spostare, rinominare o eliminare chiede sempre conferma."""
import json
import os
import re
import subprocess
import time
from pathlib import Path

import eventi
import motore
from agenti import file_agent as F

NOME = "PC"
GATE = (r"\b(file|cartella|cartelle|directory|documento|documenti|download|scaricati|desktop|scrivania|duplicat\w+|rinomina\w*|"
        r"sposta\w*|selezion\w+|comprim\w+|zip|estrai|decomprim\w+|copiali|copia\w* (?:i |le |il |la |quest\w+|quell\w+)|spazio|pesant\w+|nel pc|sul pc|nel computer|sul computer|nel disco|sul disco)\b")

STRUMENTI = """Strumenti (uno per volta):
- cerca_file {"testo": "parole del nome", "tipo": "Immagini|PDF|Documenti|Fogli|Video|Audio|Archivi (facoltativo)"} -> file trovati (piu' recenti per primi)
- recenti {"quanti": 8, "cartella": "Download (facoltativa)"} -> ultimi file creati o modificati
- cerca_cartella {"testo": "parte del nome"} -> cartelle con quel nome
- elenca {"percorso": "Download | Documenti | Desktop | Immagini | un percorso"} -> contenuto di una cartella
- apri {"percorso": "file o cartella"} -> lo apre sullo schermo
- mostra {"percorso": "file o cartella"} -> apre la cartella e lo evidenzia
- duplicati {} -> cerca i file ripetuti in Download, Documenti, Desktop e Immagini
- mostra_duplicati {} -> apre la cartella del primo file ripetuto trovato
- pesanti {"percorso": "cartella (facoltativa)"} -> le sottocartelle che occupano piu' spazio
- filtra {"tipo": "Immagini|PDF|Documenti|Fogli|Video|Audio|Archivi (facoltativo)", "giorni": N (modificati negli ultimi N giorni, facoltativo), "min_mb": N (dimensione minima, facoltativo), "cartella": "Download|Documenti|Desktop|Immagini (facoltativa)", "ordina": "data|dimensione", "quanti": 10} -> file che rispettano i criteri
- seleziona {"percorsi": ["file", ...]} -> apre la cartella e SELEZIONA tutti quei file insieme in Esplora file
- apri_tutti {"percorsi": ["file", ...]} -> apre fino a 5 file
- copia {"percorsi": ["file", ...], "a": "cartella"} -> copia (non sovrascrive)
- comprimi {"percorsi": ["file o cartelle"], "nome": "nome dello zip"} -> crea uno zip
- estrai {"percorso": "file zip"} -> estrae in una cartella accanto
- leggi {"percorso": "file di testo, Word, PDF, Excel"} -> contenuto, per riassumerlo o rispondere a domande
- crea_cartella {"percorso": "nome o percorso"}
- sposta {"da": "percorso", "a": "cartella"}  (chiede conferma)
- rinomina {"percorso": "file", "nuovo_nome": "nome"}  (chiede conferma)
- elimina {"percorsi": ["file", ...]}  (chiede conferma, va nel cestino)"""

SISTEMA = ("Sei il modulo che opera sul computer di Jarvis. Capisci richieste libere sui file e sulle cartelle e usi gli strumenti per eseguirle davvero. "
           "Rispondi SOLO con un oggetto JSON, senza altro testo. Per usare uno strumento: {\"tool\": \"nome\", \"args\": {...}}. "
           "Quando hai finito, o se non serve nessuno strumento: {\"risposta\": \"frase breve in italiano, da leggere ad alta voce, senza elenchi\"}. "
           "Dopo ogni strumento ricevi il risultato e puoi usarne un altro (al massimo 7 passaggi). Non inventare file o percorsi: usa solo quelli che gli strumenti ti hanno dato. "
           "Se l'utente vuole VEDERE o APRIRE qualcosa, aprilo davvero con apri o mostra, poi dillo. Se trovi piu' risultati, apri il piu' probabile e nomina gli altri. "
           "Nei percorsi usa quelli esatti restituiti dagli strumenti. Se l'utente dice 'quelli', 'questi', 'il primo', 'tutti' si riferisce agli ULTIMI RISULTATI che trovi sotto. Per selezionare piu' file usa seleziona con tutti i percorsi.\n" + STRUMENTI)


def riconosce(c):
    return re.search(GATE, c) is not None


# ---------------- strumenti ----------------
def _ris(p):
    """Percorso dalla voce dell'utente o dagli strumenti: alias, oppure un percorso dentro la cartella personale."""
    p = (p or "").strip().strip('"')
    r = F.radici()
    for k, v in F.CARTELLE_VOCE.items():
        if p.lower() == k and v in r:
            return r[v]
    for nome, pth in r.items():
        if p.lower() == nome.lower():
            return pth
    q = Path(p)
    if not q.is_absolute():
        q = F.CASA / p
    if not F._dentro_casa(q):
        raise ValueError("percorso non consentito")
    if not q.exists():
        trovato = _simile(q)
        if trovato:
            return trovato
    return q


def _norma(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _simile(q):
    """Il nome detto a voce perde trattini e maiuscole ('SpaghettiallaCarbonara' per 'Spaghetti_alla_Carbonara'): cerco il file con lo stesso nome normalizzato."""
    voluto = _norma(q.name)
    if len(voluto) < 4:
        return None
    cartelle = [q.parent] if q.parent.exists() and q.parent != F.CASA else []
    cartelle += [v for k, v in F.radici().items() if k in ("Documenti", "Desktop", "Download", "Immagini", "Jarvis")]
    fine, visti = time.time() + 6, 0
    migliore = None
    for r in cartelle:
        for cur, dirs, files in os.walk(r):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("appdata", "node_modules", "__pycache__")]
            if cur[len(str(r)):].count(os.sep) > 3:
                dirs[:] = []
            for n in files + dirs:
                visti += 1
                if _norma(n) == voluto or (_norma(Path(n).stem) == _norma(q.stem) and Path(n).suffix.lower() == q.suffix.lower() and q.suffix):
                    p = Path(cur) / n
                    if migliore is None or p.stat().st_mtime > migliore.stat().st_mtime:
                        migliore = p
            if time.time() > fine or visti > 20000:
                return migliore
        if migliore:
            return migliore
    return migliore


def _riga(v):
    return f"{'[cartella] ' if v.get('dir') else ''}{v['nome']} | {v['percorso']}" + ("" if v.get("dir") else f" | {v.get('tipo', '')} | {F._data_breve(v['ts'])}")


def t_cerca_file(a):
    voci, tot = F.cerca(a.get("testo", ""), a.get("tipo") or None, 8)
    _ricorda(v["percorso"] for v in voci)
    return "Nessun file trovato." if not voci else f"{tot} trovati. Primi:\n" + "\n".join(_riga(v) for v in voci)


def t_recenti(a):
    solo = a.get("cartella") or None
    if solo:
        solo = next((v for k, v in F.CARTELLE_VOCE.items() if k == solo.lower()), solo)
    voci = F.recenti(int(a.get("quanti") or 8), solo, None)
    _ricorda(v["percorso"] for v in voci)
    return "Nessun file recente." if not voci else "\n".join(_riga(v) for v in voci[:12])


def t_cerca_cartella(a):
    t = (a.get("testo") or "").lower().strip()
    if not t:
        return "Dimmi il nome della cartella."
    trovate = []
    for rad in F.radici().values():
        for cart, dirs, _ in os.walk(rad):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in F.SALTA]
            if len(Path(cart).parts) - len(Path(rad).parts) >= 4:
                dirs[:] = []
            for d in dirs:
                if t in d.lower():
                    trovate.append(os.path.join(cart, d))
            if len(trovate) >= 10:
                break
    trovate = list(dict.fromkeys(trovate))
    trovate.sort(key=lambda x: len(x))
    return "Nessuna cartella trovata." if not trovate else "\n".join("[cartella] " + Path(x).name + " | " + x for x in trovate[:8])


def t_elenca(a):
    p = _ris(a.get("percorso", ""))
    voci = F.sfoglia(str(p))
    voci = voci if isinstance(voci, list) else voci.get("voci", [])
    if not voci:
        return "La cartella è vuota."
    return f"{len(voci)} elementi. Primi:\n" + "\n".join(_riga(v) for v in voci[:20])


def t_apri(a):
    p = _ris(a.get("percorso", ""))
    if not p.exists():
        return "Non esiste."
    if p.is_dir():
        os.startfile(str(p))
        return f"Aperta la cartella {p.name}."
    return F.apri(str(p))


def t_mostra(a):
    p = _ris(a.get("percorso", ""))
    if not p.exists():
        return "Non esiste."
    if p.is_dir():
        os.startfile(str(p))
    else:
        subprocess.Popen(["explorer", "/select,", str(p)])
    return f"Mostrato {p.name}."


_ult = {"dup": None}


def t_duplicati(a):
    g = F._duplicati()
    if not g:
        _ult["dup"] = None
        return "Nessun duplicato."
    g.sort(key=lambda x: -x[0] * (len(x[1]) - 1))
    _ult["dup"] = g
    sprecati = sum(d * (len(x) - 1) for d, x in g)
    _ricorda(str(p) for d, x in g[:6] for p in x)
    righe = []
    for d, x in g[:6]:
        righe.append(f"{len(x)} copie da {d / 1e6:.1f} MB: " + " ; ".join(str(p) for p in x))
    return f"{len(g)} gruppi di file ripetuti, {sprecati / 1e6:.0f} MB in più.\n" + "\n".join(righe)


def t_mostra_duplicati(a):
    if _ult["dup"] is None:
        t_duplicati({})
    if not _ult["dup"]:
        return "Nessun duplicato da mostrare."
    x = sorted(_ult["dup"][0][1], key=lambda p: p.stat().st_mtime)
    for p in x[:2]:
        subprocess.Popen(["explorer", "/select,", str(p)])
    return f"Aperto il primo gruppo: {x[0].name}, presente in {len(x)} copie."


def t_pesanti(a):
    p = _ris(a.get("percorso") or "Documenti") if a.get("percorso") else None
    radici = [p] if p else list(F.radici().values())
    out = []
    for r in radici:
        try:
            for sub in Path(r).iterdir():
                if sub.is_dir() and not sub.name.startswith(".") and sub.name.lower() not in F.SALTA:
                    tot = 0
                    for cart, _, files in os.walk(sub):
                        for f in files:
                            try:
                                tot += os.path.getsize(os.path.join(cart, f))
                            except Exception:
                                pass
                    out.append((tot, str(sub)))
        except Exception:
            continue
    out.sort(reverse=True)
    return "Nessuna cartella." if not out else "\n".join(f"{t / 1e9:.2f} GB | {pth}" for t, pth in out[:8])


_ult["lista"] = []


def _ricorda(paths):
    _ult["lista"] = list(dict.fromkeys(str(p) for p in paths))[:40]
    _ult["t"] = time.time()


def _contesto():
    """I file di cui si sta parlando: quelli appena elencati da FORGE o trovati dagli strumenti (ultimi 15 minuti)."""
    out = []
    if F._ultimo_elenco["voci"] and time.time() - F._ultimo_elenco["t"] < 900:
        out += [v["percorso"] for v in F._ultimo_elenco["voci"]]
    if _ult.get("lista") and time.time() - _ult.get("t", 0) < 900:
        out += _ult["lista"]
    return list(dict.fromkeys(out))


_VERBI = r"\b(apri\w*|mostra\w*|seleziona\w*|sposta\w*|copia\w*|comprim\w*|elimina\w*|cancella\w*|butta\w*|rinomina\w*|riassumi\w*|leggi\w*|dove|vedere|fammi vedere)"
_RIFER = r"\b(li|le|lo|la|quelli|quelle|quello|quella|questi|queste|questo|questa|tutti|tutte|primo|secondo|terzo|quarto|quinto|ultimo)\b|\w+(arli|arle|arlo|arla|irli|irle|irlo|etli|etle)\b|cartella dove"


def seguito(c):
    """Una richiesta che si riferisce ai file appena elencati ('apri la cartella dove li trovo', 'selezionali', 'comprimili')."""
    if re.fullmatch(r"\s*(?:apri|riassumi|mostra|dove si trova)\s+(?:il\s+|lo\s+)?(?:primo|secondo|terzo|quarto|quinto)\s*", c):
        return False  # questi li gestisce gia' FORGE, piu' in fretta
    return bool(_contesto()) and re.search(_VERBI, c) is not None and re.search(_RIFER, c) is not None


def _seleziona_win(paths):
    """Apre Esplora file con piu' file selezionati (una finestra per cartella)."""
    import ctypes
    from collections import defaultdict
    from ctypes import wintypes
    per = defaultdict(list)
    for p in paths:
        per[str(Path(p).parent)].append(str(p))
    shell32, ole32 = ctypes.windll.shell32, ctypes.windll.ole32
    ole32.CoInitialize(None)
    shell32.ILCreateFromPathW.restype = ctypes.c_void_p
    shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
    shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD]
    shell32.ILFree.argtypes = [ctypes.c_void_p]
    shell32.ILFindLastID.restype = ctypes.c_void_p
    shell32.ILFindLastID.argtypes = [ctypes.c_void_p]
    for cart, files in per.items():
        cpid = shell32.ILCreateFromPathW(cart)
        pidls = [shell32.ILCreateFromPathW(f) for f in files]
        pidls = [x for x in pidls if x]
        if cpid and pidls:
            figli = [shell32.ILFindLastID(x) for x in pidls]  # gli elementi vanno passati relativi alla cartella
            arr = (ctypes.c_void_p * len(figli))(*figli)
            shell32.SHOpenFolderAndSelectItems(cpid, len(figli), arr, 0)
        for x in pidls:
            shell32.ILFree(x)
        if cpid:
            shell32.ILFree(cpid)
    return len(per)


def _lista_da(a, chiave="percorsi"):
    v = a.get(chiave) or a.get("percorso") or []
    if isinstance(v, str):
        v = [v]
    out = []
    for x in v:
        q = _ris(x)
        if q.exists():
            out.append(q)
    return out


def t_filtra(a):
    ext = F.TIPI.get(a.get("tipo")) if a.get("tipo") else None
    giorni, minmb = a.get("giorni"), float(a.get("min_mb") or 0)
    limite_t = time.time() - float(giorni) * 86400 if giorni else 0
    radici = F.radici()
    if a.get("cartella"):
        r = radici.get(next((v for k, v in F.CARTELLE_VOCE.items() if k == str(a["cartella"]).lower()), a["cartella"]))
        radici = {"x": r} if r else radici
    trovati = []
    for r in radici.values():
        for f in F._scandisci(r, 4, 8000):
            try:
                pth = Path(f)
                if ext and pth.suffix.lower() not in ext:
                    continue
                st = pth.stat()
                if st.st_mtime < limite_t or st.st_size < minmb * 1e6:
                    continue
                trovati.append(F._info(pth, st))
            except Exception:
                continue
    trovati = [x for x in trovati if x]
    trovati.sort(key=(lambda x: -x["dim"]) if a.get("ordina") == "dimensione" else (lambda x: -x["ts"]))
    q = max(1, min(int(a.get("quanti") or 10), 30))
    _ricorda(x["percorso"] for x in trovati[:q])
    if not trovati:
        return "Nessun file con questi criteri."
    return f"{len(trovati)} file. Primi {min(q, len(trovati))}:\n" + "\n".join(_riga(x) + f" | {x['dim'] / 1e6:.1f} MB" for x in trovati[:q])


def t_seleziona(a):
    ps = _lista_da(a)
    if not ps:
        return "Nessun file valido da selezionare."
    try:
        n = _seleziona_win([str(p) for p in ps])
    except Exception as e:
        print("(seleziona:", e, ")")
        for cart in dict.fromkeys(str(p.parent) for p in ps):
            os.startfile(cart)
        return f"Ho aperto la cartella ma non sono riuscito a selezionare i {len(ps)} file insieme."
    return f"Selezionati {len(ps)} file in {n} cartell{'a' if n == 1 else 'e'}."


def t_apri_tutti(a):
    ps = [p for p in _lista_da(a) if p.is_file()][:5]
    for p in ps:
        F.apri(str(p))
    return f"Aperti {len(ps)} file." if ps else "Nessun file da aprire."


def t_copia(a):
    import shutil
    ps = _lista_da(a)
    dest = _ris(a.get("a", ""))
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in ps:
        nuovo = dest / p.name
        if nuovo.exists():
            continue
        shutil.copytree(p, nuovo) if p.is_dir() else shutil.copy2(p, nuovo)
        n += 1
    return f"Copiati {n} elementi in {dest.name}."


def t_comprimi(a):
    import zipfile
    ps = _lista_da(a)
    if not ps:
        return "Niente da comprimere."
    nome = re.sub(r'[\\/:*?"<>|]', "", a.get("nome") or "archivio").strip() or "archivio"
    if not nome.lower().endswith(".zip"):
        nome += ".zip"
    dest = ps[0].parent / nome
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for p in ps:
            if p.is_dir():
                for cart, _, files in os.walk(p):
                    for f in files:
                        fp = Path(cart) / f
                        z.write(fp, fp.relative_to(p.parent))
            else:
                z.write(p, p.name)
    subprocess.Popen(["explorer", "/select,", str(dest)])
    return f"Creato {dest.name} ({dest.stat().st_size / 1e6:.1f} MB) in {dest.parent.name}."


def t_estrai(a):
    import zipfile
    p = _ris(a.get("percorso", ""))
    if p.suffix.lower() != ".zip" or not p.exists():
        return "Serve un file zip."
    dest = p.with_suffix("")
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(p) as z:
        for m in z.namelist():
            if m.startswith("/") or ".." in Path(m).parts:
                continue
            z.extract(m, dest)
    os.startfile(str(dest))
    return f"Estratto in {dest.name}."


def t_leggi(a):
    p = _ris(a.get("percorso", ""))
    return F.leggi_testo(str(p), 4000) or "Non riesco a leggere questo file."


def t_crea_cartella(a):
    p = _ris(a.get("percorso", "")) if os.path.isabs(a.get("percorso", "")) else (F.radici().get("Documenti") or F.CASA / "Documents") / re.sub(r"[^\w \-]", "", a.get("percorso", "")).strip()
    p.mkdir(parents=True, exist_ok=True)
    os.startfile(str(p))
    return f"Creata e aperta la cartella {p.name}."


def t_sposta(a):
    src, dst = _ris(a.get("da", "")), a.get("a", "")
    try:
        dest = _ris(dst)
    except Exception:
        dest = (F.radici().get("Documenti") or F.CASA / "Documents") / re.sub(r"[^\w \-]", "", dst).strip()
    if not src.exists():
        return "Il file da spostare non esiste."
    F._att.clear()
    F._att.update({"tipo": "sposta", "percorso": str(src), "dest": str(dest), "t": time.time()})
    return ("CONFERMA", f"Sposto {src.name} in {dest.name}? Dì sì o no.")


def t_rinomina(a):
    src = _ris(a.get("percorso", ""))
    nuovo = re.sub(r'[\\/:*?"<>|]', "", a.get("nuovo_nome", "")).strip()
    if not src.exists() or not nuovo:
        return "File o nome non validi."
    if src.is_file() and not Path(nuovo).suffix:
        nuovo += src.suffix
    F._att.clear()
    F._att.update({"tipo": "rinomina", "percorso": str(src), "nuovo": nuovo, "t": time.time()})
    return ("CONFERMA", f"Rinomino {src.name} in {nuovo}? Dì sì o no.")


def t_elimina(a):
    ps = [str(_ris(x)) for x in (a.get("percorsi") or [])][:50]
    if not ps:
        return "Nessun file indicato."
    F._att.clear()
    F._att.update({"tipo": "elimina", "percorsi": ps, "t": time.time()})
    n = len(ps)
    return ("CONFERMA", (f"Metto nel cestino {Path(ps[0]).name}?" if n == 1 else f"Metto nel cestino {n} file?") + " Li puoi recuperare dal cestino. Dì sì o no.")


STR = {"cerca_file": t_cerca_file, "recenti": t_recenti, "cerca_cartella": t_cerca_cartella, "elenca": t_elenca, "apri": t_apri, "mostra": t_mostra,
       "duplicati": t_duplicati, "mostra_duplicati": t_mostra_duplicati, "pesanti": t_pesanti, "crea_cartella": t_crea_cartella,
       "filtra": t_filtra, "seleziona": t_seleziona, "apri_tutti": t_apri_tutti, "copia": t_copia, "comprimi": t_comprimi, "estrai": t_estrai, "leggi": t_leggi,
       "sposta": t_sposta, "rinomina": t_rinomina, "elimina": t_elimina}


def _json(testo):
    m = re.search(r"\{.*\}", testo or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def esegui(c):
    """Le richieste sui file passano al cervello generale, che usa questi stessi strumenti."""
    from agenti import cervello
    return cervello.esegui(c)


def esegui_solo_file(c):
    eventi.emetti("agente", id="forge")
    cx = _contesto()
    ctx = ("\nULTIMI RISULTATI (a cui si riferisce 'quelli', 'questi', 'li', 'tutti'):\n" + "\n".join(cx[:40])) if cx else ""
    msgs = [{"role": "system", "content": SISTEMA + ctx + " Adesso e' " + __import__("base").data_testo() + "."},
            {"role": "user", "content": c}]
    ultimo = ""
    ritentato = False
    for _ in range(7):
        r, _n = motore.chiedi(msgs, 500)
        if r is None:
            return "Non riesco a contattare l'intelligenza artificiale in questo momento."
        d = _json(r)
        if not d:
            if not ritentato:
                ritentato = True
                msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "Rispondi SOLO con un oggetto JSON: {\"tool\": ...} oppure {\"risposta\": ...}."}]
                continue
            return re.sub(r"[{}\"]", "", r).strip()[:300] or "Non ho capito."
        if "risposta" in d and "tool" not in d:
            return str(d["risposta"])
        nome = d.get("tool")
        fn = STR.get(nome)
        if not fn:
            msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "Strumento sconosciuto. Usa solo quelli elencati, oppure rispondi."}]
            continue
        try:
            ris = fn(d.get("args") or {})
        except Exception as e:
            ris = f"Errore: {e}"
        if isinstance(ris, tuple) and ris[0] == "CONFERMA":
            return ris[1]
        ultimo = str(ris)
        msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "RISULTATO:\n" + ultimo[:1800]}]
    return "Ho fatto quello che potevo: " + ultimo.split("\n")[0][:200]
