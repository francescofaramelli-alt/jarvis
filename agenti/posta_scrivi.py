"""Scrivere e inviare email: sceglie l'account, trova il destinatario, prepara la bozza e la spedisce solo dopo un si' esplicito."""
import os
import re
import time
import smtplib
import ssl
import urllib.parse
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import base
import outlook_com
from agenti import email_agent

_bozza = {}
_det = {"attiva": False, "t": 0.0, "testo": "", "oggetto": "", "setup": 0.0, "entry": None}


def _turno():
    from agenti import cervello
    return cervello._stato.get("turno", 0), cervello._stato.get("cmd", "")


def _account_tutti():
    """Tutti gli account da cui si puo' scrivere: [{'id','nome','indirizzo','tipo','raw'}]."""
    out = []
    for i, a in enumerate(email_agent._account()):
        out.append({"id": f"imap{i}", "nome": a.get("nome") or a["utente"], "indirizzo": a["utente"], "tipo": "imap", "raw": a})
    if email_agent._outlook_attivo():
        elenco = outlook_com.account_elenco()
        if elenco:
            for j, (n, ind) in enumerate(elenco):
                out.append({"id": f"outlook{j}", "nome": n, "indirizzo": ind, "tipo": "outlook", "raw": None})
        else:
            out.append({"id": "outlook0", "nome": "Outlook", "indirizzo": "", "tipo": "outlook", "raw": None})
    return out


def _parlato_in_indirizzo(t):
    """'marco punto rossi chiocciola gmail punto com' -> marco.rossi@gmail.com"""
    s = (t or "").strip().lower()
    if "@" in s:
        return re.sub(r"\s+", "", s)
    s = re.sub(r"\s*\b(chiocciola|at)\b\s*", "@", s)
    s = re.sub(r"\s*\bpunto\b\s*", ".", s)
    s = re.sub(r"\s*\b(trattino|meno)\b\s*", "-", s)
    s = re.sub(r"\s*\b(underscore|trattino basso)\b\s*", "_", s)
    return re.sub(r"\s+", "", s)


def t_email_account(a):
    acc = _account_tutti()
    if not acc:
        return "Nessun account di posta configurato: vanno aggiunti nelle impostazioni."
    return "\n".join(f"{x['id']} | {x['nome']} | {x['indirizzo']}" for x in acc)


def t_contatto(a):
    nome = str(a.get("nome", "")).strip().lower()
    if not nome:
        return "Dimmi il nome."
    trovati = []
    try:
        for m in email_agent.elenco_posta().get("messaggi", []):
            if nome in (m.get("da", "") + " " + m.get("indirizzo", "")).lower() and m.get("indirizzo"):
                trovati.append((m.get("da", "").split("<")[0].strip().strip('"'), m["indirizzo"]))
    except Exception:
        pass
    if email_agent._outlook_attivo():
        trovati += outlook_com.contatti(nome)
    visti, out = set(), []
    for n, ind in trovati:
        if ind.lower() not in visti:
            visti.add(ind.lower())
            out.append(f"{n} | {ind}")
    return "Nessun contatto trovato: chiedi l'indirizzo all'utente (puo' dettarlo a voce)." if not out else "\n".join(out[:6])


def _indirizzi_noti():
    noti = {x["indirizzo"].lower() for x in _account_tutti() if x["indirizzo"]}
    try:
        for m in email_agent.elenco_posta().get("messaggi", []):
            if m.get("indirizzo"):
                noti.add(m["indirizzo"].lower())
    except Exception:
        pass
    return noti


def t_email_bozza(a):
    tutti = _account_tutti()
    voce = str(a.get("account", "")).strip().lower()
    scelto = next((x for x in tutti if x["id"] == voce), None)
    if not scelto and voce:
        cand = [x for x in tutti if voce in (x["nome"] + " " + x["indirizzo"]).lower() or any(w and w in voce for w in re.split(r"[@.\s]+", x["indirizzo"].lower()) if len(w) > 4)]
        if len(cand) == 1:
            scelto = cand[0]
        elif len(cand) > 1:
            return "Piu' account corrispondono (" + "; ".join(f"{x['id']} = {x['indirizzo'] or x['nome']}" for x in cand) + "): chiedi all'utente quale, nominando gli indirizzi per esteso."
    if not scelto:
        return "Account non trovato. Quelli disponibili: " + "; ".join(f"{x['id']} = {x['indirizzo'] or x['nome']}" for x in tutti) + ". Chiedi all'utente quale usare."
    a_ = _parlato_in_indirizzo(a.get("a", ""))
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", a_):
        return "Indirizzo del destinatario non valido: chiedilo all'utente."
    import difflib
    noti = _indirizzi_noti()
    if a_.lower() not in noti:
        simili = difflib.get_close_matches(a_.lower(), list(noti), n=1, cutoff=0.82)
        if simili:
            return (f"L'indirizzo {a_} non lo conosco, ma ne conosco uno molto simile: {simili[0]}. "
                    "Chiedi all'utente se intende quello (il riconoscimento vocale spesso sbaglia una lettera).")
    ogg, testo = str(a.get("oggetto", "")).strip(), str(a.get("testo", "")).strip()
    if not ogg or not testo:
        return "Servono oggetto e testo."
    t, _ = _turno()
    _bozza.clear()
    _bozza.update(account=scelto, a=a_, cc=_parlato_in_indirizzo(a.get("cc", "")) if a.get("cc") else "", oggetto=ogg, testo=testo, turno=t, entry=None, anteprima="")
    try:
        _anteprima(_bozza)
    except Exception as e:
        return f"Non sono riuscito ad aprire la bozza ({e}). Riprova o proponi all'utente di scriverla lui."
    if _bozza["anteprima"] == "outlook":
        resto = "Dì all'utente che l'anteprima e' aperta in Outlook: puo' modificarla e inviarla lui, oppure dirti 'invia' e la spedisci tu."
    else:
        resto = "Dì all'utente che l'anteprima e' aperta nel browser (Gmail) o nel suo programma di posta: la controlla e preme Invia lui."
    return (f"BOZZA APERTA COME ANTEPRIMA. Da: {scelto['indirizzo'] or scelto['nome']}. A: {a_}. Oggetto: {ogg}. Testo:\n{testo}\n\n"
            f"{resto} Riassumi a voce destinatario e oggetto, senza rileggere tutto il testo.")


def _anteprima(b):
    """Apre la bozza: Outlook per gli account Outlook, Gmail nel browser per Gmail, altrimenti il programma di posta predefinito."""
    acc = b["account"]
    if acc["tipo"] == "outlook":
        b["entry"] = outlook_com.nuova(b["a"], b["oggetto"], b["testo"], b["cc"], acc["indirizzo"], invia=False)
        b["anteprima"] = "outlook"
        return
    srv = (acc["raw"].get("server") or "imap.gmail.com").lower()
    if "gmail" in srv:
        q = {"view": "cm", "fs": "1", "to": b["a"], "su": b["oggetto"], "body": b["testo"], "authuser": acc["indirizzo"]}
        if b["cc"]:
            q["cc"] = b["cc"]
        import webbrowser
        webbrowser.open("https://mail.google.com/mail/?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote))
        b["anteprima"] = "gmail"
        return
    url = "mailto:" + urllib.parse.quote(b["a"]) + "?subject=" + urllib.parse.quote(b["oggetto"]) + "&body=" + urllib.parse.quote(b["testo"]) + \
          (("&cc=" + urllib.parse.quote(b["cc"])) if b["cc"] else "")
    os.startfile(url)
    b["anteprima"] = "mailto"


def stato_testo():
    """Per il cervello: la mail in preparazione, cosi' non la dimentica tra un messaggio e l'altro."""
    if in_setup():
        return ("\nBOZZA VUOTA GIA' APERTA IN OUTLOOK (l'utente la vede): non dire di aprirla. Manca da sapere con quale account scrivere e a chi: chiedi solo cio' che manca, "
                "poi usa email_dettatura (imposta destinatario e account sulla bozza gia' aperta) e di' 'Dimmi pure il testo'.")
    if not _bozza:
        return ""
    b = _bozza
    return (f"\nEMAIL IN PREPARAZIONE (gia' aperta come anteprima): account {b['account']['indirizzo'] or b['account']['nome']}, a {b['a']}, "
            f"oggetto '{b['oggetto']}', testo: {b['testo'][:600]}")


def _smtp_host(a):
    srv = (a.get("server") or "imap.gmail.com").lower()
    if "office365" in srv or "outlook" in srv or "hotmail" in srv:
        return "smtp.office365.com", 587
    if "gmail" in srv:
        return "smtp.gmail.com", 465
    return srv.replace("imap.", "smtp.", 1).replace("imap-", "smtp-", 1), 465


def _spedisci(b):
    acc = b["account"]
    if acc["tipo"] == "outlook":
        outlook_com.nuova(b["a"], b["oggetto"], b["testo"], b["cc"], acc["indirizzo"], invia=True)
        return
    r = acc["raw"]
    m = EmailMessage()
    nome_ut = (base.CONFIG.get("nome_utente") or "").strip()
    m["From"] = f"{nome_ut} <{r['utente']}>" if nome_ut else r["utente"]
    m["To"] = b["a"]
    if b["cc"]:
        m["Cc"] = b["cc"]
    m["Subject"] = b["oggetto"]
    m["Date"] = formatdate(localtime=True)
    m["Message-ID"] = make_msgid()
    m.set_content(b["testo"])
    host, porta = _smtp_host(r)
    ctx = ssl.create_default_context()
    if porta == 465:
        with smtplib.SMTP_SSL(host, porta, context=ctx, timeout=25) as s:
            s.login(r["utente"], r["password"])
            s.send_message(m)
    else:
        with smtplib.SMTP(host, porta, timeout=25) as s:
            s.starttls(context=ctx)
            s.login(r["utente"], r["password"])
            s.send_message(m)


def t_email_invia(a):
    if not _bozza:
        return "Non c'e' nessuna bozza da inviare."
    t, cmd = _turno()
    if t <= _bozza["turno"]:
        return "Non puoi inviare nello stesso turno: prima fai approvare la bozza all'utente."
    if not re.search(r"\b(s[iì]|invia\w*|mand\w+|spedisci\w*|ok|vai|confermo|certo|perfetto|va bene)\b", cmd.lower()):
        return "L'utente non ha ancora confermato l'invio: chiedigli se la invii."
    b = dict(_bozza)
    if b.get("anteprima") in ("gmail", "mailto"):
        return "La bozza e' aperta nel programma di posta: dì all'utente di controllarla e premere Invia li'."
    try:
        if b.get("anteprima") == "outlook" and b.get("entry"):
            outlook_com.invia_bozza(b["entry"])
        else:
            _spedisci(b)
    except Exception as e:
        return f"Invio non riuscito: {e}. Proponi di aprirla nel programma di posta."
    _bozza.clear()
    return f"Inviata a {b['a']} da {b['account']['indirizzo'] or b['account']['nome']}."


def t_email_apri(a):
    if not _bozza:
        return "Non c'e' nessuna bozza."
    _anteprima(_bozza)
    return "Bozza riaperta nel programma di posta, da rivedere e inviare."


STR = {"email_account": t_email_account, "contatto": t_contatto, "email_bozza": t_email_bozza, "email_invia": t_email_invia, "email_apri": t_email_apri}


# ---------------- dettatura in diretta ----------------
def t_email_dettatura(a):
    """Apre la bozza vuota in Outlook: da ora in poi ogni frase dell'utente viene scritta nella bozza."""
    tutti = [x for x in _account_tutti() if x["tipo"] == "outlook"]
    if not tutti:
        return "La dettatura in diretta funziona solo con Outlook, che qui non c'e': proponi all'utente di dettarti tutto il testo e usa email_bozza."
    voce = str(a.get("account", "")).strip().lower()
    scelto = next((x for x in tutti if x["id"] == voce), None)
    if not scelto and voce:
        cand = [x for x in tutti if voce in (x["nome"] + " " + x["indirizzo"]).lower()]
        scelto = cand[0] if len(cand) == 1 else None
    if not scelto:
        if len(tutti) == 1:
            scelto = tutti[0]
        else:
            return "Account non chiaro. Disponibili: " + "; ".join(f"{x['id']} = {x['indirizzo'] or x['nome']}" for x in tutti) + ". Chiedi all'utente quale."
    a_ = _parlato_in_indirizzo(a.get("a", ""))
    if not re.fullmatch(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", a_):
        return "Indirizzo del destinatario non valido: chiedilo all'utente."
    import difflib
    noti = _indirizzi_noti()
    if a_.lower() not in noti:
        simili = difflib.get_close_matches(a_.lower(), list(noti), n=1, cutoff=0.82)
        if simili:
            return f"L'indirizzo {a_} non lo conosco, ma ne conosco uno molto simile: {simili[0]}. Chiedi all'utente se intende quello."
    ogg = str(a.get("oggetto", "")).strip()
    cc = _parlato_in_indirizzo(a.get("cc", "")) if a.get("cc") else ""
    try:
        if in_setup() and _det["entry"]:
            eid = _det["entry"]
            outlook_com.imposta(eid, a_, ogg, cc, scelto["indirizzo"])
        else:
            eid = outlook_com.nuova_vuota(a_, ogg, cc, scelto["indirizzo"])
    except Exception as e:
        return f"Non sono riuscito ad aprire la bozza ({e})."
    t, _ = _turno()
    _bozza.clear()
    _bozza.update(account=scelto, a=a_, cc=cc, oggetto=ogg, testo="", turno=t, entry=eid, anteprima="outlook")
    _det.update(attiva=True, t=time.time(), testo="", oggetto=ogg, setup=0.0, entry=eid)
    return ("DETTATURA ATTIVA: la bozza vuota e' aperta in Outlook. Rispondi in una frase breve: 'Bozza aperta, dimmi pure il testo.' "
            + ("" if ogg else "(L'oggetto non c'e': potra' dirlo con 'oggetto ...'.) ")
            + "Da ora ogni frase dell'utente viene scritta da sola nella bozza.")


def in_setup():
    return bool(_det["setup"]) and not _det["attiva"] and time.time() - _det["setup"] < 600


def apri_subito():
    """Appena l'utente dice 'scrivi una mail': apre subito Outlook con una bozza vuota; account e destinatario si completano a voce."""
    if in_setup() or _det["attiva"]:
        return True
    if not email_agent._outlook_attivo():
        return False
    try:
        eid = outlook_com.nuova_vuota("", "", "", "")
    except Exception:
        return False
    _det.update(setup=time.time(), entry=eid, attiva=False, testo="", oggetto="")
    return True


def annulla_setup():
    _det["setup"] = 0.0


def in_dettatura():
    if _det["attiva"] and time.time() - _det["t"] > 900:
        _det["attiva"] = False
    return _det["attiva"]


_SEGNI = [(r"\bpunto e virgola\b", ";"), (r"\bdue punti\b", ":"), (r"\bpunto interrogativo\b", "?"), (r"\bpunto esclamativo\b", "!"),
          (r"\bpunti di sospensione\b", "..."), (r"\bvirgola\b", ","), (r"\bpunto\b", "."),
          (r"\b(nuovo paragrafo)\b", "\n\n"), (r"\b(a capo|nuova riga)\b", "\n")]


def _formatta(c):
    s = c.strip()
    for rx, seg in _SEGNI:
        s = re.sub(rx, seg, s, flags=re.I)
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"[ \t]*\n[ \t]*", "\n", s).strip()
    if s and s[-1] not in ".!?:;\n":
        s += "."
    return re.sub(r"(^|[.!?]\s+|\n)([a-zà-ù])", lambda m: m.group(1) + m.group(2).upper(), s)


def _scrivi_bozza():
    outlook_com.aggiorna_testo(_bozza["entry"], _det["testo"], _det["oggetto"])
    _bozza["testo"] = _det["testo"]
    _bozza["oggetto"] = _det["oggetto"]


def gestisci(c):
    """Una frase detta durante la dettatura: comando oppure testo da aggiungere."""
    c0 = c.strip()
    cl = re.sub(r"^(jarvis[, ]+)", "", c0.lower()).strip(" .,!?")
    _det["t"] = time.time()
    try:
        if re.fullmatch(r"(invia|inviala|invialo|manda|mandala|spedisci|spediscila)( la mail| la bozza| il messaggio| pure| ora)?", cl):
            if not _det["testo"].strip():
                return "La bozza e' ancora vuota: dettami il testo."
            _det["attiva"] = False
            outlook_com.invia_bozza(_bozza["entry"])
            a, acc = _bozza["a"], _bozza["account"]
            _bozza.clear()
            return f"Inviata a {a} da {acc['indirizzo'] or acc['nome']}."
        if re.match(r"(ho finito|finito|fine( dettatura)?|basta cos[iì]|e' tutto|è tutto|chiudi la bozza|termina)\b", cl):
            _det["attiva"] = False
            _bozza["turno"] = _turno()[0]
            return "Bozza pronta nella finestra. Controllala: vuoi che la invii?"
        if re.match(r"(annulla|esci)( la)?( dettatura| bozza)?$", cl) or cl in ("annulla", "esci dalla dettatura"):
            _det["attiva"] = False
            return "Dettatura chiusa, la bozza resta aperta in Outlook."
        if re.match(r"(cancella|elimina|togli|rimuovi) (tutto|il testo)$", cl) or cl in ("ricomincia", "ricominciamo"):
            _det["testo"] = ""
            _scrivi_bozza()
            return "Ho svuotato il testo, ricominciamo."
        if re.match(r"(cancella|elimina|togli|rimuovi) l?'?(ultima|ultimo) (frase|riga|paragrafo)$", cl):
            tx = _det["testo"].rstrip()
            if "\n" in tx and "riga" in cl or "paragrafo" in cl:
                tx = tx.rsplit("\n", 1)[0] if "\n" in tx else ""
            else:
                parti = re.split(r"(?<=[.!?])\s+", tx)
                tx = " ".join(parti[:-1])
            _det["testo"] = tx
            _scrivi_bozza()
            return "Cancellata."
        m = re.match(r"(?:imposta |metti |cambia |scrivi )?(?:l')?oggetto(?: della mail)?(?: e'| è|:| sia)? (.+)", c0, re.I)
        if m:
            _det["oggetto"] = m.group(1).strip().rstrip(".").capitalize()
            _scrivi_bozza()
            return "Oggetto impostato."
        if re.match(r"(rileggi|rileggimi|leggi)( il)?( testo| la mail| tutto)?$", cl):
            return _det["testo"] or "La bozza e' ancora vuota."
        if re.match(r"(correggi|sistema|migliora|rivedi)( il)?( testo| la mail| la grammatica)?$", cl):
            import motore
            r, _n = motore.chiedi([{"role": "system", "content": "Correggi grammatica, punteggiatura e tono del testo di una email in italiano, senza cambiarne il significato ne' aggiungere fatti. Rispondi SOLO con il testo corretto."},
                                   {"role": "user", "content": _det["testo"]}], 700)
            if r and r.strip():
                _det["testo"] = re.sub(r"[*_#`]", "", r).strip()
                _scrivi_bozza()
                return "Testo corretto: guarda la bozza."
            return "Non riesco a correggerlo adesso."
        nuovo = _formatta(c0)
        if not nuovo:
            return "Non ho sentito nulla."
        sep = "" if (not _det["testo"] or _det["testo"].endswith("\n") or nuovo.startswith("\n")) else " "
        _det["testo"] += sep + nuovo
        _scrivi_bozza()
        return "Scritto."
    except Exception as e:
        return f"Problema con la bozza: {e}"


STR["email_dettatura"] = t_email_dettatura
