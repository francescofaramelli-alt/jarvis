"""Altri strumenti del cervello: scrivere file, cercare nel contenuto, ritoccare Word, PDF, appunti, schermo, riordino."""
import datetime
import os
import re
import subprocess
import time
from pathlib import Path

from agenti import file_agent as F
from agenti import pc_ai

_EXT_TESTO = {".txt", ".md", ".csv", ".html", ".htm", ".json", ".py", ".js", ".css", ".xml", ".log", ".ini", ".yaml", ".yml", ".tex", ".srt"}
_NO_SCRIVERE = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".msi", ".scr", ".lnk", ".dll", ".reg", ".com", ".jar"}


def _unico(p):
    p = Path(p)
    if not p.exists():
        return p
    n = 2
    while True:
        q = p.with_name(f"{p.stem}_{n}{p.suffix}")
        if not q.exists():
            return q
        n += 1


def _nascosto():
    return 0x08000000 if os.name == "nt" else 0


def t_scrivi_file(a):
    nome = str(a.get("percorso") or a.get("nome") or "").strip()
    testo = str(a.get("testo", ""))
    if not nome:
        return "Dimmi il nome del file."
    p = pc_ai._ris(nome)
    if not p.suffix:
        p = p.with_suffix(".txt")
    if p.suffix.lower() in _NO_SCRIVERE:
        return "Non scrivo programmi o script eseguibili: scegli un altro tipo di file."
    if not F._dentro_casa(p.parent):
        return "Posso scrivere solo nelle tue cartelle personali (Documenti, Desktop, Download...)."
    p.parent.mkdir(parents=True, exist_ok=True)
    if a.get("aggiungi") and p.exists():
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n" + testo)
        return f"Ho aggiunto il testo a {p.name} ({p})."
    p = _unico(p)
    with open(p, "w", encoding="utf-8-sig" if p.suffix.lower() == ".csv" else "utf-8") as f:
        f.write(testo)
    return f"Creato {p.name} in {p.parent.name}: {p}"


def _testo_di(p):
    try:
        return F.leggi_testo(str(p), 30000) or ""
    except Exception:
        return ""


def t_cerca_testo(a):
    q = str(a.get("testo", "")).strip().lower()
    if len(q) < 2:
        return "Dimmi cosa cercare dentro i file."
    try:
        from agenti import indice
        rr = indice.cerca(q, 8)
        if rr:
            pc_ai._ricorda([p for p, _ in rr])
            return "Trovati:\n" + "\n".join(f"{p} | ...{s}..." for p, s in rr)
    except Exception as e:
        print("(indice:", e, ")")
    base_ = str(a.get("cartella", "")).strip()
    radici = [pc_ai._ris(base_)] if base_ else [v for k, v in F.radici().items() if k in ("Documenti", "Desktop", "Download")]
    estensioni = _EXT_TESTO | {".docx", ".xlsx", ".pdf"}
    fine, visti, trovati = time.time() + 25, 0, []
    for r in radici:
        for cur, dirs, files in os.walk(r):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in ("node_modules", "appdata", "__pycache__")]
            for fn in files:
                if time.time() > fine or visti > 600 or len(trovati) >= 12:
                    break
                p = Path(cur) / fn
                if p.suffix.lower() not in estensioni:
                    continue
                try:
                    if p.stat().st_size > 15_000_000:
                        continue
                except Exception:
                    continue
                visti += 1
                t = _testo_di(p)
                i = t.lower().find(q)
                if i >= 0:
                    pezzo = re.sub(r"\s+", " ", t[max(0, i - 50): i + 90]).strip()
                    trovati.append(f"{p} | ...{pezzo}...")
    if not trovati:
        return f"Nessun file contiene '{q}' tra i {visti} controllati nelle cartelle personali."
    return "Trovati:\n" + "\n".join(trovati)


def t_modifica_word(a):
    p = pc_ai._ris(a.get("percorso", ""))
    if not p.exists() or p.suffix.lower() != ".docx":
        return "Mi serve il percorso di un file Word (.docx) esistente."
    if not F._dentro_casa(p):
        return "Non posso modificare file fuori dalle tue cartelle personali."
    from docx import Document
    d = Document(str(p))
    n = 0
    for sost in (a.get("sostituisci") or []):
        da, a_ = str(sost.get("da", "")), str(sost.get("a", ""))
        if not da:
            continue
        pezzi = list(d.paragraphs)
        for t in d.tables:
            for r in t.rows:
                for c in r.cells:
                    pezzi += c.paragraphs
        for par in pezzi:
            if da in par.text:
                fatto = False
                for run in par.runs:
                    if da in run.text:
                        run.text = run.text.replace(da, a_)
                        fatto = True
                        n += 1
                if not fatto and par.runs:   # la frase e' spezzata su piu' pezzi di testo
                    par.runs[0].text = par.text.replace(da, a_)
                    for run in par.runs[1:]:
                        run.text = ""
                    n += 1
    for b in (a.get("aggiungi") or []):
        tipo, testo = str(b.get("tipo", "paragrafo")), str(b.get("testo", ""))
        if tipo.startswith("titolo"):
            d.add_heading(testo, level=2 if tipo.endswith("2") else 1)
        elif tipo == "elenco":
            for v in b.get("voci", []):
                d.add_paragraph(str(v), style="List Bullet")
        elif tipo == "interruzione":
            d.add_page_break()
        else:
            d.add_paragraph(testo)
        n += 1
    for chiave, attr in (("intestazione", "header"), ("pie_pagina", "footer")):
        if a.get(chiave) is not None:
            for sez in d.sections:
                parte = getattr(sez, attr)
                parte.is_linked_to_previous = False
                if parte.paragraphs:
                    parte.paragraphs[0].text = str(a[chiave])
                    for extra in parte.paragraphs[1:]:
                        extra.text = ""
                else:
                    parte.add_paragraph(str(a[chiave]))
            n += 1
    copia = bool(a.get("copia", True))
    if re.search(r"[\\/]Rilasciati[\\/]", str(p)):
        copia = False  # e' gia' una copia di lavoro
    dest = _unico(p.with_name(p.stem + "_modificato.docx")) if copia else p
    d.save(str(dest))
    return f"Fatto: {n} modifiche, salvate in {dest.name} ({dest})." + (" L'originale e' intatto." if copia else "")


def t_converti_pdf(a):
    p = pc_ai._ris(a.get("percorso", ""))
    if not p.exists() or not F._dentro_casa(p):
        return "Non trovo il file."
    out = _unico(p.with_suffix(".pdf"))
    ext = p.suffix.lower()
    try:
        import pythoncom
        import win32com.client as wc
        pythoncom.CoInitialize()
        try:
            if ext in (".docx", ".doc", ".rtf", ".txt"):
                app = wc.DispatchEx("Word.Application"); app.Visible = False
                doc = app.Documents.Open(str(p), ReadOnly=True)
                doc.ExportAsFixedFormat(str(out), 17); doc.Close(False); app.Quit()
            elif ext in (".xlsx", ".xls", ".csv"):
                app = wc.DispatchEx("Excel.Application"); app.Visible = False; app.DisplayAlerts = False
                wb = app.Workbooks.Open(str(p), ReadOnly=True)
                wb.ExportAsFixedFormat(0, str(out)); wb.Close(False); app.Quit()
            elif ext in (".pptx", ".ppt"):
                app = wc.DispatchEx("PowerPoint.Application")
                pr = app.Presentations.Open(str(p), WithWindow=False)
                pr.SaveAs(str(out), 32); pr.Close(); app.Quit()
            else:
                return "Posso convertire in PDF Word, Excel e PowerPoint."
        finally:
            pythoncom.CoUninitialize()
    except Exception as e:
        return f"Non sono riuscito a creare il PDF (serve Office installato): {e}"
    return f"PDF creato: {out}"


def t_appunti(a):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True, timeout=8, creationflags=_nascosto())
        t = (r.stdout or "").strip()
        return t[:6000] if t else "Gli appunti sono vuoti."
    except Exception as e:
        return f"Non riesco a leggere gli appunti: {e}"


def t_appunti_scrivi(a):
    t = str(a.get("testo", ""))
    if not t:
        return "Dimmi cosa copiare."
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", "$input | Set-Clipboard"], input=t, text=True, timeout=8, creationflags=_nascosto())
        return "Copiato negli appunti: lo puoi incollare dove vuoi."
    except Exception as e:
        return f"Non riesco a scrivere negli appunti: {e}"


def t_screenshot(a):
    try:
        from PIL import ImageGrab
        d = F.radici().get("Immagini") or F.CASA
        p = Path(d) / f"Screenshot_{datetime.datetime.now():%Y%m%d_%H%M%S}.png"
        ImageGrab.grab(all_screens=True).save(str(p))
        return f"Schermata salvata: {p}"
    except Exception as e:
        return f"Non riesco a fare la schermata: {e}"


def t_info_file(a):
    p = pc_ai._ris(a.get("percorso", ""))
    if not p.exists():
        return "Non trovo il file o la cartella."
    st = p.stat()
    mod = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d/%m/%Y %H:%M")
    if p.is_dir():
        n = sum(1 for _ in p.iterdir())
        return f"Cartella {p.name}: {n} elementi, modificata il {mod}. Percorso: {p}"
    return f"{p.name}: {st.st_size / 1_000_000:.2f} MB, modificato il {mod}, tipo {p.suffix or 'sconosciuto'}. Percorso: {p}"


def t_riordina_cartella(a):
    c = pc_ai._ris(a.get("cartella", "Download"))
    try:
        piano = F.piano_riordino(c)
    except Exception as e:
        return f"Non posso riordinare quella cartella: {e}"
    if not piano:
        return f"In {c.name} non c'e' niente da riordinare."
    conta = F.riepilogo_riordino(piano)
    F._att.clear()
    F._att.update({"cartella": str(c), "t": time.time(), "nome": c.name})
    parti = ", ".join(f"{n} {cat.lower()}" for cat, n in sorted(conta.items(), key=lambda x: -x[1])[:4])
    return ("CONFERMA", f"In {c.name} ho {len(piano)} file da mettere in cartelle per tipo: {parti}. Non cancello niente e posso annullare. Procedo? Dì sì o no.")


STR = {"scrivi_file": t_scrivi_file, "cerca_testo": t_cerca_testo, "modifica_word": t_modifica_word, "converti_pdf": t_converti_pdf,
       "appunti": t_appunti, "appunti_scrivi": t_appunti_scrivi, "screenshot": t_screenshot, "info_file": t_info_file, "riordina_cartella": t_riordina_cartella}
