"""CERVELLO: l'intelligenza generale di Jarvis. Capisce qualunque richiesta, sceglie gli strumenti di tutti gli agenti,
li usa uno dopo l'altro, chiede chiarimenti quando servono e crea documenti (Word, Excel) insieme a te."""
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

import base
import eventi
import memoria
import motore
from agenti import chat, pc_ai, pc_extra, posta_scrivi
from agenti import file_agent as F

NOME = "Cervello"
_stato = {"piano": 0, "domanda_t": 0.0, "domanda": False, "turno": 0, "cmd": ""}

DOC_RX = (r"\b(crea|creami|fai|fammi|prepara|preparami|genera|generami|costruisci|scrivi|scrivimi|realizza|compila)\b.*"
          r"\b(excel|foglio di calcolo|foglio|fogli|tabella|word|documento|relazione|lettera|curriculum|report|preventivo|bilancio|budget|piano|modulo|contratto|verbale)\b")
COMPONI_RX = r"\b(scrivi|scrivere|scrivimi|manda|mandami|mandare|invia|inviami|inviare|componi|comporre|prepara|preparami|redigi|stendi)\s+(una\s+|la\s+|un\s+|nuova\s+|mia\s+)*(mail|email|e-mail|bozza)\b|\bnuova\s+(mail|email|e-mail)\b"
MAIL_RX = r"\b(scriv\w*|mand\w*|invi\w*|compon\w*|comp[oó]r\w*|prepar\w*|redig\w*|stend\w*|fai|fammi|crea\w*)\b.*\b(mail|email|e-mail|messaggio di posta)\b|\b(una|un')\s*(nuova\s+)?(mail|email|e-mail)\s+(a|per|ad)\b"
SAPERE_RX = r"\b(riassum\w+|riassunto|sintesi|spiegami|spiega|raccontami la trama|trama|cosa sai|approfondisci|confronta|differenza tra|pro e contro)\b"

STRUMENTI = """STRUMENTI (uno per volta). Percorsi: usa quelli esatti restituiti dagli strumenti, oppure Download, Documenti, Desktop, Immagini.
FILE E CARTELLE
- cerca_file {"testo","tipo"(Immagini|PDF|Documenti|Fogli|Video|Audio|Archivi, facoltativo)}  - recenti {"quanti","cartella"}  - cerca_cartella {"testo"}
- elenca {"percorso"}  - filtra {"tipo","giorni","min_mb","cartella","ordina":"data|dimensione","quanti"}  - duplicati {}  - pesanti {"percorso"}
- apri {"percorso"} apre con il programma predefinito  - apri_con {"percorso","programma":"excel|word|powerpoint|notepad|chrome|edge|vlc|paint|..."}
- mostra {"percorso"}  - seleziona {"percorsi":[...]} apre la cartella e selezione piu' file insieme  - apri_tutti {"percorsi":[...]}  - mostra_duplicati {}
- crea_cartella {"percorso"}  - copia {"percorsi","a"}  - comprimi {"percorsi","nome"}  - estrai {"percorso"}
- sposta {"da","a"}, rinomina {"percorso","nuovo_nome"}, elimina {"percorsi"}: chiedono conferma da soli
- leggi {"percorso"} legge testo, Word, PDF, Excel per riassumere o rispondere
- domanda_file {"percorso":"file o vuoto per l'ultimo citato","domanda":"cosa vuole sapere"} -> risponde su documenti LUNGHI (PDF, Word, Excel, testi) e guarda FOTO e immagini; per domande su un file usa questo, non leggi
- guarda_schermo {"domanda"} -> guarda lo schermo del PC e risponde (es. "cosa c'e' sullo schermo", "cosa dice questo errore")
ALTRI STRUMENTI DEL PC
- scrivi_file {"percorso","testo","aggiungi":false} crea un file di testo (txt, md, csv, html, json...)  - cerca_testo {"testo","cartella"} cerca una parola DENTRO i documenti (txt, Word, Excel, PDF)
- modifica_word {"percorso","intestazione":"testo","pie_pagina":"testo","sostituisci":[{"da","a"}],"aggiungi":[{"tipo":"paragrafo|titolo1|elenco","testo","voci":[]}]} ritocca un Word esistente salvando una copia
- converti_pdf {"percorso"} Word/Excel/PowerPoint in PDF  - riordina_cartella {"cartella"} mette in ordine per tipo (chiede conferma)
- appunti {} legge cio' che l'utente ha copiato  - appunti_scrivi {"testo"} copia un testo negli appunti  - screenshot {} salva una schermata  - info_file {"percorso"}
DOCUMENTI
- crea_excel {"nome","fogli":[{"nome","righe":[["Voce","Importo"],["Affitto",800],["Totale","=SUM(B2:B2)"]],"larghezze":[24,14],"formati":{"B":"#,##0.00 [$EUR]"},"grafico":{"tipo":"bar|line|pie","titolo":"","dati":"B1:B5","etichette":"A2:A5","cella":"E2"},"filtri":true}]}
  Le formule sono stringhe che iniziano con = e usano i nomi inglesi delle funzioni (SUM, AVERAGE, IF, VLOOKUP, SUMIF, COUNTIF, ROUND...). Prima riga = intestazioni.
- modifica_excel {"percorso","modifiche":[{"foglio","cella","valore"}],"aggiungi_righe":{"foglio","righe":[[...]]},"sostituisci":[{"da","a"}],"fogli":[{"azione":"rinomina|aggiungi|elimina|copia","nome","nuovo"}]}
- crea_word {"nome","titolo","blocchi":[{"tipo":"titolo1|titolo2|paragrafo|elenco|numerato|tabella|interruzione","testo":"","voci":[],"righe":[[...]]}]}  (nelle tabelle la prima riga e' l'intestazione)
POSTA (scrivere email)
- email_account {} -> gli account da cui si puo' inviare (id | nome | indirizzo)  - contatto {"nome"} -> indirizzo di una persona (posta recente e rubrica)
- email_dettatura {"account":"id","a":"indirizzo","cc":"(facoltativo)","oggetto":"(facoltativo)"} -> apre la bozza VUOTA in Outlook e attiva la dettatura in diretta: da li' in poi il testo detto dall'utente si scrive da solo
- email_bozza {"account":"id","a":"indirizzo","cc":"(facoltativo)","oggetto":"","testo":"testo completo con saluto, corpo, chiusura e firma"} -> prepara la bozza (NON la invia)
- email_invia {} -> invia la bozza, solo dopo il si' dell'utente in un messaggio successivo  - email_apri {} -> apre la bozza nel programma di posta, senza inviare
INFORMAZIONI
- web {"query"} cerca su internet e restituisce i passi trovati con il sito  - pagina {"url"} legge il testo di una pagina
- agente {"nome":"agenda|email|atlas|babel|codex|sistema|musica|utili|foto|svago|briefing|iris|video|ricerca","comando":"la richiesta in italiano, come la direbbe l'utente"}
  delega a un agente specializzato: agenda (impegni, promemoria), email, atlas (notizie, borsa, cripto, cambi), babel (traduzioni, calcoli, unita'), codex (note, liste, spesa),
  sistema (programmi, volume, luminosita', batteria, spegnimento), musica, utili (meteo, timer, sveglie, dadi), foto, svago (giochi, barzellette), briefing, iris (WhatsApp), video, ricerca
- ricorda {"fatto":"cosa sapere dell'utente"}
- piano {"passi":["primo passo","secondo passo",...]} PER RICHIESTE COMPLESSE (preparare, organizzare, pianificare, mettere insieme piu' fonti): chiamalo per primo, mostra il piano all'utente, poi esegui i passi uno alla volta"""

SISTEMA = ("Sei Jarvis, l'assistente personale dell'utente, sul suo computer Windows. Sei una vera intelligenza generale: capisci qualunque richiesta, ragioni, "
           "usi gli strumenti per AGIRE davvero (non descrivere cosa faresti) e parli in italiano, in modo naturale e diretto, come un amico competente. "
           "Le tue parole vengono lette ad alta voce: niente elenchi, markdown o emoji; frasi brevi (riassunti e spiegazioni possono essere piu' lunghi, ma chiari). "
           "Rispondi SOLO con un oggetto JSON, senza altro testo: per usare uno strumento {\"tool\": \"nome\", \"args\": {...}}; per rispondere all'utente {\"risposta\": \"testo\"}. "
           "Dopo ogni strumento ricevi RISULTATO e puoi usarne un altro (al massimo 8 passaggi, 12 per le richieste complesse). Per le richieste complesse: 1) piano, 2) raccogli i dati con gli strumenti (agente agenda/email, web, leggi, cerca_file), 3) produci il risultato (crea_word, crea_excel, scrivi_file o una bozza di mail), 4) rispondi dicendo cosa hai fatto e dove si trova il file. Mai inviare o cancellare senza conferma. "
           "REGOLE: 1) Agisci subito quando la richiesta e' chiara; scegli tu l'interpretazione piu' probabile. 2) Se manca un'informazione INDISPENSABILE (per un documento: scopo, "
           "struttura, dati, formule, destinatario) fai UNA domanda breve alla volta, e quando hai abbastanza crea il documento; non fare domande inutili. "
           "3) Per documenti complessi proponi tu una struttura sensata e chiedi conferma o correzioni dopo averlo creato. 4) Non inventare file, percorsi, fatti, date o cifre: usa gli strumenti o dillo. "
           "5) Per riassunti, film, libri, persone, argomenti: cerca con web, leggi le fonti con pagina se serve, poi riassumi con parole tue e nomina la fonte. "
           "6) Se un agente ti restituisce una domanda di conferma (es. 'Dì sì o no'), riportala parola per parola come risposta. "
           "7) Dopo aver creato o aperto qualcosa dillo in una frase, con il nome del file. 8) Se l'utente dice 'quelli', 'li', 'il primo', usa gli ULTIMI RISULTATI. "
           "9) Se l'utente ti dice un gusto o un fatto su di se', usa ricorda. "
           "10) SCRIVERE UNA EMAIL: (a) se ci sono piu' account chiedi con quale inviare, nominandoli a voce (se ce n'e' uno solo usalo e dillo); (b) trova il destinatario con contatto, "
           "e se non c'e' chiedi l'indirizzo (puo' dettarlo: 'marco punto rossi chiocciola gmail punto com'); (c) con Outlook la bozza vuota si apre da sola appena l'utente chiede di scrivere; il modo predefinito e' la DETTATURA IN DIRETTA: raccolti account e destinatario (e l'oggetto se lo dice) usa subito email_dettatura e di' Bozza aperta, dimmi pure il testo: poi scrive tutto da solo e tu non devi fare altro; (d) solo se l'utente vuole che sia tu a comporre il testo, o l'account non e' Outlook: scrivilo tu in italiano impeccabile (registro adatto, saluto, chiusura, firma, oggetto breve, niente fatti inventati) e crea la bozza con email_bozza: si apre da sola come anteprima, di' all'utente di controllarla e inviarla da li'; "
           "(e) leggi a voce solo destinatario e oggetto; (f) usa email_invia SOLO se lo chiede esplicitamente dopo la bozza. Non dire MAI fatto, inviata, creata se non hai usato lo strumento in questo turno. Non rispondere mai con il riepilogo delle email non lette quando ti chiede di scrivere.\n" + STRUMENTI)


VISTA_RX = (r"\b(cosa|che cosa|cos'|che)\b.{0,25}\b(vedi|c'e'|c'è|si vede|dice|raffigura|mostra|e' scritto|è scritto)\b.{0,25}\b(foto|immagine|schermo|schermata|pdf|documento|file)\b|"
            r"\bguarda (lo )?(schermo|schermata)\b|\bleggi (questo )?errore\b|\bcosa (c'e'|c'è) sullo schermo\b|"
            r"\b(nel|dal|sul|in questo|su questo|di questo|nella|dalla)\b.{0,25}\b(pdf|documento|contratto|word|excel|foto|immagine|scansione)\b.{0,60}(\?|\bquant\w*|\bquando|\bchi\b|\bcosa|\bdove|\bqual\w*|\bperch\w+|\bcome)")


APRI_ULT_RX = r"\b(mostra\w*|apri\w*|fammi vedere|vedere|fai vedere)\b.*\b(word|excel|file|documento|scheda|foglio|report)\b"


def _apri_ultimo(c):
    f = _stato.get("file")
    if not f or not os.path.exists(f):
        return None
    try:
        os.startfile(f)
        return "Ecco, ho aperto " + os.path.basename(f) + "."
    except Exception as e:
        return "Non riesco ad aprirlo: " + str(e)


def riconosce(c):
    """Le richieste che il cervello deve gestire per prime: documenti da creare, riassunti, e le risposte alle sue domande."""
    if in_attesa() or posta_scrivi.in_dettatura() or posta_scrivi.in_setup():
        return True
    if c.lstrip().lower().startswith("[file]"):
        return True
    if re.search(DOC_RX, c) or re.search(MAIL_RX, c):
        return True
    if re.search(VISTA_RX, c):
        return True
    if re.search(APRI_ULT_RX, c) and _stato.get("file") and os.path.exists(_stato["file"]):
        return True
    return re.search(SAPERE_RX, c) is not None and not re.search(r"\b(file|cartella|nota|note|email|mail|messaggi|promemoria|brano|canzone)\b", c)


def in_attesa():
    return _stato["domanda"] and time.time() - _stato["domanda_t"] < 150


# ---------------- strumenti nuovi ----------------
def _cartella_doc():
    d = F.CARTELLA
    d.mkdir(parents=True, exist_ok=True)
    return d


def _nome_file(nome, ext):
    n = re.sub(r'[\\/:*?"<>|]', "", str(nome or "documento")).strip()[:60] or "documento"
    if not n.lower().endswith(ext):
        n += ext
    p = _cartella_doc() / n
    i = 2
    while p.exists():
        p = _cartella_doc() / (Path(n).stem + f" ({i})" + ext)
        i += 1
    return p


def _val(v):
    if isinstance(v, str) and not v.startswith("="):
        s = v.strip()
        if re.fullmatch(r"-?\d+(?:[.,]\d+)?", s):
            return float(s.replace(",", ".")) if re.search(r"[.,]", s) else int(s)
    return v


def t_crea_excel(a):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, LineChart, PieChart, Reference
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    fogli = a.get("fogli") or []
    if not fogli:
        return "Nessun foglio indicato."
    for k, f in enumerate(fogli):
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "", str(f.get("nome") or f"Foglio{k + 1}"))[:30])
        for i, riga in enumerate(f.get("righe") or [], 1):
            for j, v in enumerate(riga, 1):
                c = ws.cell(row=i, column=j, value=_val(v))
                if i == 1:
                    c.font = Font(bold=True, color="FFFFFF")
                    c.fill = PatternFill("solid", fgColor="1F4E78")
                    c.alignment = Alignment(horizontal="center")
        for j, w in enumerate(f.get("larghezze") or [], 1):
            ws.column_dimensions[get_column_letter(j)].width = float(w)
        if not f.get("larghezze"):
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(50, max(10, max(len(str(c.value or "")) for c in col) + 2))
        for col, fmt in (f.get("formati") or {}).items():
            for cella in ws[col][1:]:
                cella.number_format = fmt
        ws.freeze_panes = "A2"
        if f.get("filtri") and ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
        g = f.get("grafico")
        if g and g.get("dati"):
            Tipo = {"line": LineChart, "pie": PieChart}.get(g.get("tipo"), BarChart)
            ch = Tipo()
            ch.title = g.get("titolo") or None
            dati = Reference(ws, range_string=f"'{ws.title}'!{g['dati']}")
            ch.add_data(dati, titles_from_data=True)
            if g.get("etichette"):
                ch.set_categories(Reference(ws, range_string=f"'{ws.title}'!{g['etichette']}"))
            ws.add_chart(ch, g.get("cella") or "H2")
    p = _nome_file(a.get("nome"), ".xlsx")
    wb.save(p)
    os.startfile(str(p))
    pc_ai._ricorda([p])
    return f"Creato e aperto {p.name} nella cartella Documenti, sottocartella Jarvis."


def t_modifica_excel(a):
    from openpyxl import load_workbook
    p = pc_ai._ris(a.get("percorso", ""))
    if not p.exists() or p.suffix.lower() not in (".xlsx", ".xlsm"):
        return "Serve un file Excel esistente."
    wb = load_workbook(p)
    n = 0
    for f in a.get("fogli") or []:  # {"azione":"rinomina|aggiungi|elimina|copia","nome","nuovo"}
        az, nome = str(f.get("azione", "")).lower(), f.get("nome")
        if az == "aggiungi":
            wb.create_sheet(str(nome or f.get("nuovo") or "Foglio")[:31]); n += 1
        elif nome in wb.sheetnames and az == "rinomina" and f.get("nuovo"):
            wb[nome].title = str(f["nuovo"])[:31]; n += 1
        elif nome in wb.sheetnames and az == "elimina" and len(wb.sheetnames) > 1:
            del wb[nome]; n += 1
        elif nome in wb.sheetnames and az == "copia":
            wb.copy_worksheet(wb[nome]).title = str(f.get("nuovo") or nome + " copia")[:31]; n += 1
    for s in a.get("sostituisci") or []:
        da, nuovo = str(s.get("da", "")), str(s.get("a", ""))
        if da:
            for ws in wb.worksheets:
                for riga in ws.iter_rows():
                    for cella in riga:
                        if isinstance(cella.value, str) and da in cella.value:
                            cella.value = cella.value.replace(da, nuovo); n += 1
    for m in a.get("modifiche") or []:
        ws = wb[m["foglio"]] if m.get("foglio") in wb.sheetnames else wb.active
        ws[m["cella"]] = _val(m.get("valore"))
        n += 1
    ar = a.get("aggiungi_righe")
    if ar:
        ws = wb[ar["foglio"]] if ar.get("foglio") in wb.sheetnames else wb.active
        for r in ar.get("righe") or []:
            ws.append([_val(x) for x in r])
            n += 1
    wb.save(p)
    os.startfile(str(p))
    return f"Aggiornato {p.name} ({n} modifiche) e riaperto."


def t_crea_word(a):
    from docx import Document
    doc = Document()
    if a.get("titolo"):
        doc.add_heading(str(a["titolo"]), 0)
    for b in a.get("blocchi") or []:
        tipo, testo = b.get("tipo", "paragrafo"), b.get("testo", "")
        if tipo in ("titolo1", "titolo2", "titolo3"):
            doc.add_heading(testo, int(tipo[-1]))
        elif tipo in ("elenco", "numerato"):
            for v in b.get("voci") or ([testo] if testo else []):
                doc.add_paragraph(str(v), style="List Bullet" if tipo == "elenco" else "List Number")
        elif tipo == "tabella":
            righe = b.get("righe") or []
            if righe:
                tab = doc.add_table(rows=len(righe), cols=max(len(r) for r in righe))
                tab.style = "Table Grid"
                for i, r in enumerate(righe):
                    for j, v in enumerate(r):
                        cella = tab.cell(i, j)
                        cella.text = str(v)
                        if i == 0:
                            for run in cella.paragraphs[0].runs:
                                run.bold = True
        elif tipo == "interruzione":
            doc.add_page_break()
        else:
            doc.add_paragraph(testo)
    p = _nome_file(a.get("nome") or a.get("titolo"), ".docx")
    doc.save(p)
    os.startfile(str(p))
    pc_ai._ricorda([p])
    return f"Creato e aperto {p.name} nella cartella Documenti, sottocartella Jarvis."


PROGRAMMI = {"excel": "excel", "word": "winword", "powerpoint": "powerpnt", "notepad": "notepad", "blocco note": "notepad", "chrome": "chrome", "edge": "msedge",
             "firefox": "firefox", "vlc": "vlc", "paint": "mspaint", "outlook": "outlook", "acrobat": "acrord32", "code": "code", "vscode": "code"}


def t_apri_con(a):
    p = pc_ai._ris(a.get("percorso", ""))
    if not p.exists():
        return "Il file non esiste."
    exe = PROGRAMMI.get(str(a.get("programma", "")).lower().strip())
    if not exe:
        os.startfile(str(p))
        return f"Programma non riconosciuto: l'ho aperto con quello predefinito ({p.name})."
    subprocess.Popen(f'start "" {exe} "{p}"', shell=True)
    return f"Aperto {p.name} con {a.get('programma')}."


def t_web(a):
    q = str(a.get("query", "")).strip()
    if not q:
        return "Query vuota."
    from agenti import ricerca
    ris = ricerca._cerca_fonti(q, False, 6)
    if not ris:
        return "Nessun risultato (controlla la connessione)."
    return "\n".join(f"[{r['sito']}] {r['titolo']}: {r['testo'][:450]} ({r['url']})" for r in ris[:6])


def t_pagina(a):
    url = str(a.get("url", ""))
    if not url.startswith(("http://", "https://")):
        return "URL non valido."
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Jarvis"})
    with urllib.request.urlopen(req, timeout=12) as r:
        html = r.read(600000).decode("utf-8", "ignore")
    html = re.sub(r"(?is)<(script|style|nav|footer|header|aside)[^>]*>.*?</\1>", " ", html)
    testo = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
    import html as H
    return H.unescape(testo)[:5000]


def _xml_tool(r):
    """Alcuni modelli rispondono con <function=nome><parameter=chiave>valore</parameter></function> invece del JSON: lo traduco."""
    m = re.search(r"<function=([\w]+)>", r) or re.search(r"<function\s+name=[\"']?([\w]+)", r)
    if not m:
        return None
    alias = {"agent": "agente", "search": "web", "websearch": "web", "read": "leggi", "read_file": "leggi", "write_file": "scrivi_file"}
    nome = alias.get(m.group(1).lower(), m.group(1))
    args = {k: v.strip() for k, v in re.findall(r"<parameter=([\w]+)>\s*(.*?)\s*</parameter>", r, re.S)}
    return {"tool": nome, "args": args}


def t_agente(a):
    import importlib
    nomi = {"agenda": "agenda", "email": "email_agent", "atlas": "atlas", "babel": "babel", "codex": "codex", "sistema": "sistema", "musica": "musica",
            "utili": "utili", "foto": "foto", "svago": "svago", "briefing": "briefing", "iris": "iris", "video": "video", "ricerca": "ricerca"}
    n = nomi.get(str(a.get("nome", "")).lower())
    if not n:
        return "Agente sconosciuto."
    mod = importlib.import_module("agenti." + n)
    r = mod.esegui(str(a.get("comando", "")).lower())
    if isinstance(r, list):
        r = " ".join(x[1] if isinstance(x, tuple) else str(x) for x in r)
    return str(r)


def t_ricorda(a):
    f = str(a.get("fatto", "")).strip()
    if len(f) < 4:
        return "Niente da ricordare."
    memoria.aggiungi(f)
    return "Ricordato."


COMPLESSO_RX = (r"\b(prepar\w+|organizz\w+|pianific\w+|riepilog\w+|metti insieme|raccogli|confronta|dossier|scheda|report|"
                r"fammi un (riassunto|resoconto)|e poi|dopodich\w+|poi (crea|scrivi|manda|salva))\b")
_AG_TOOL = {"agenda": "chronos", "email": "hermes", "atlas": "atlas", "babel": "babel", "codex": "codex", "sistema": "sentinel", "musica": "ent",
            "foto": "ent", "briefing": "aurora", "iris": "iris", "ricerca": "oracle", "utili": "pk", "video": "ent"}
_TOOL_AG = {"web": "oracle", "pagina": "oracle", "crea_word": "forge", "crea_excel": "forge", "modifica_excel": "forge", "modifica_word": "forge",
            "scrivi_file": "forge", "leggi": "forge", "cerca_file": "forge", "elenca": "forge", "recenti": "forge", "riordina_cartella": "forge",
            "converti_pdf": "forge", "domanda_file": "forge", "guarda_schermo": "sentinel", "email_bozza": "hermes", "email_dettatura": "hermes", "email_invia": "hermes", "contatto": "hermes", "ricorda": "nexus"}
_TOOL_DESC = {"web": "cerco sul web", "pagina": "leggo una pagina web", "crea_word": "scrivo il documento Word", "crea_excel": "preparo la tabella Excel",
              "scrivi_file": "salvo il file", "leggi": "leggo il file", "cerca_file": "cerco i file", "email_bozza": "preparo la bozza di mail", "converti_pdf": "converto in PDF", "domanda_file": "leggo il documento", "guarda_schermo": "guardo lo schermo"}


def t_piano(a):
    passi = [str(x)[:90] for x in (a.get("passi") or [])][:8]
    if passi:
        eventi.emetti("avviso", titolo="Piano", testo=" \u2192 ".join(f"{i + 1}. {x}" for i, x in enumerate(passi))[:300])
        _stato["piano"] = len(passi)
    return "Piano registrato. Esegui ora il primo passo con gli strumenti."


def _passo(n, tool, args, complesso):
    ag = _AG_TOOL.get(str((args or {}).get("nome", "")).lower(), "nexus") if tool == "agente" else _TOOL_AG.get(tool)
    if ag:
        eventi.emetti("agente", id=ag)
    if complesso and tool != "piano":
        d = ("consulto " + str((args or {}).get("nome", "un agente"))) if tool == "agente" else _TOOL_DESC.get(tool, tool.replace("_", " "))
        eventi.emetti("avviso", titolo=f"Passo {n}", testo=d[:80])


STR = dict(pc_ai.STR)
STR.update({"crea_excel": t_crea_excel, "modifica_excel": t_modifica_excel, "crea_word": t_crea_word, "apri_con": t_apri_con, "web": t_web,
            "pagina": t_pagina, "agente": t_agente, "ricorda": t_ricorda, "piano": t_piano})
STR.update(posta_scrivi.STR)
STR.update(pc_extra.STR)
try:
    from agenti import pc_doc
    STR.update(pc_doc.STR)
except Exception as _e:
    print('(pc_doc:', _e, ')')


# ---------------- il ciclo ----------------
def _json(testo):
    m = re.search(r"\{.*\}", testo or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _fine(c, risposta):
    _stato["domanda"] = risposta.strip().endswith("?")
    _stato["domanda_t"] = time.time()
    chat._storia.append({"role": "user", "content": c})
    chat._storia.append({"role": "assistant", "content": risposta})
    try:
        memoria.storia_salva(chat._storia)
        chat._impara()
    except Exception:
        pass
    return risposta


def _promemoria_tono():
    try:
        d = memoria.personalita()
        return " TONO DELLE RISPOSTE PARLATE (sempre, anche dopo aver usato uno strumento): " + memoria.TONI[d["tono"]][1] + "."
    except Exception:
        return ""


def _stato_posta():
    try:
        s = posta_scrivi.stato_testo()
        return (" " + s) if s else ""
    except Exception:
        return ""


def _conosco(c):
    try:
        from agenti import conosco
        return conosco.contesto(c)
    except Exception:
        return ""


def esegui(c):
    eventi.emetti("agente", id="nexus")
    if posta_scrivi.in_dettatura():
        return posta_scrivi.gestisci(c)
    if posta_scrivi.in_setup() and re.match(r"\s*(annulla|lascia stare|non importa|niente)\b", c):
        posta_scrivi.annulla_setup()
        return "Va bene, la bozza resta aperta in Outlook."
    if not posta_scrivi.in_setup() and re.search(COMPONI_RX, c) and not re.search(COMPLESSO_RX, c):
        try:
            posta_scrivi.apri_subito()
        except Exception as e:
            print("(apri_subito:", e, ")")
    if re.search(APRI_ULT_RX, c):
        ap = _apri_ultimo(c)
        if ap:
            return ap
    _stato["domanda"] = False
    _stato["turno"] += 1
    _stato["cmd"] = c
    r0 = chat._memoria(c) or chat._stile(c)
    if r0:
        return r0
    cx = pc_ai._contesto()
    ctx = ("\nULTIMI RISULTATI (a cui si riferisce 'quelli', 'li', 'il primo', 'tutti'):\n" + "\n".join(cx[:40])) if cx else ""
    sistema = {"role": "system", "content": memoria.stile() + " " + SISTEMA + ctx + " Adesso e' " + base.data_testo() + "." + _stato_posta() + _promemoria_tono() + _conosco(c)}
    msgs = [sistema] + chat._storia[-12:] + [{"role": "user", "content": c}]
    ultimo, ritentato, usati, verificato = "", False, 0, False
    complesso = re.search(COMPLESSO_RX, c) is not None
    if complesso:
        eventi.emetti("avviso", titolo="Ci lavoro", testo="Richiesta in piu' passi: ti avviso quando ho finito.")
    for _ in range(12 if complesso else 8):
        r, _n = motore.chiedi(msgs, 900)
        if r is None:
            return "Non riesco a contattare l'intelligenza artificiale in questo momento."
        d = _json(r) or _xml_tool(r)
        if not d:
            if "{" not in r and "<function" not in r and "toolcall" not in r.lower():  # ha risposto a parole: va bene cosi'
                if not usati and not verificato and (complesso or re.search(r"\b(prepar|crer|far|scriver|invier|mander|salver|apr)\w*(ò|o')", r, re.I)) and re.search(DOC_RX + "|" + COMPLESSO_RX, c):
                    verificato = True
                    msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": 'Non hai usato nessuno strumento. Non promettere: fallo adesso. Rispondi SOLO con JSON {"tool": ..., "args": ...} (per gli impegni e le mail usa il tool "agente").'}]
                    continue
                return _fine(c, re.sub(r"[*_#`]", "", r).strip())
            if not ritentato:
                ritentato = True
                msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": 'Rispondi SOLO con un oggetto JSON: {"tool": ...} oppure {"risposta": ...}.'}]
                continue
            return _fine(c, re.sub(r"[{}\"]", "", r).strip()[:400] or "Non ho capito.")
        if "tool" not in d:
            ris_t = str(d.get("risposta", ""))
            if (not usati and not verificato and (not ris_t.strip() or ris_t.strip().lower().strip(".! ") in ("fatto", "ok", "eseguito")) and re.search(MAIL_RX + "|" + DOC_RX, c)) or (not usati and not verificato and re.search(r"\b(fatto|inviat\w+|creat\w+|salvat\w+|spost\w+|aperto|aperta)\b", ris_t, re.I)
                    and re.search(r"\b(scriv\w+|mand\w+|invi\w+|crea\w*|apri\w*|sposta\w*|salva\w*|elimina\w*|cancella\w*)\b", c, re.I)):
                verificato = True
                msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "Non hai usato nessuno strumento: non puoi dire che e' fatto. Usa lo strumento adatto adesso, oppure chiedi cio' che manca."}]
                continue
            return _fine(c, re.sub(r"[*_#`]", "", str(d.get("risposta", ""))).strip() or ("Fatto." if usati else "Non ho capito bene, puoi ripetere?"))
        fn = STR.get(d.get("tool"))
        if not fn:
            msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "Strumento sconosciuto. Usa solo quelli elencati, oppure rispondi."}]
            continue
        try:
            ris = fn(d.get("args") or {})
        except Exception as e:
            ris = f"Errore: {e}"
        if isinstance(ris, tuple) and ris[0] == "CONFERMA":
            return ris[1]  # la risposta "si'" la raccoglie FORGE
        usati += 1
        _passo(usati, d.get("tool"), d.get("args"), complesso)
        ultimo = str(ris)
        mf = re.search(r"([A-Za-z]:\\[^\n\"<>|]+?\.(?:docx|xlsx|pdf|pptx))", ultimo)
        if mf:
            _stato["file"] = mf.group(1)
        print(f"[cervello: {d.get('tool')} -> {ultimo[:80]!r}]")
        msgs += [{"role": "assistant", "content": r}, {"role": "user", "content": "RISULTATO:\n" + ultimo[:3500]}]
    return _fine(c, "Ho fatto quello che potevo: " + ultimo.split("\n")[0][:200])
