import email
import email.utils
import datetime
import html as _html
import imaplib
import json
import os
import re
import threading
import time
import urllib.parse
from email.header import decode_header, make_header

import requests

import base
import eventi
import motore
import outlook_com

NOME = "Email"
STATO_FILE = base.DATI / "mail_stato.json"
CATEGORIE = ["lavoro", "personale", "fatture", "newsletter", "altro"]
_pos = {"offset": 0}


def _account():
    return [a for a in base.CONFIG.get("account_email", []) if a.get("utente") and a.get("password")]


def _outlook_attivo():
    return base.CONFIG.get("usa_outlook") is True


_bozza_att = {}


def riconosce(c):
    if _conferma_attesa(c):
        return True
    if re.search(r"\bspam\b|posta indesiderata", c):
        return True
    if _bozza_att and re.search(r"\bbozza\b", c):
        return True
    if re.search(r"\b(apri|avvia)\b", c):
        return False
    if _pos["offset"] > 0 and re.fullmatch(r"(altre|altri|continua|prossime|avanti|vai avanti)( email| mail)?", c):
        return True
    if re.search(r"\b(scriv\w*|mand\w*|invi\w*|compon\w*|prepar\w*|nuov[ao]|redig\w*|crea\w*|fai|fammi)\b.*\b(email|e-mail|mail)\b", c) and \
            not re.search(r"\b(risposta|rispondi|bozza)\b", c):
        return False  # scrivere una mail nuova lo fa il cervello, chiedendo account e contenuto
    if re.search(r"\b(email|e-mail|mail|posta)\b", c):
        return True
    if re.match(r"\s*(rispondi|rispondigli|rispondile)\b", c) and not re.search(r"whats|messaggio|in modo|pi[uù] (breve|lung|formal|informal)|corto|meno", c):
        return True
    if re.search(r"\b(prepara|scrivi)\b.*\b(risposta|bozza)\b|\brispondi a\b", c):
        return _mittente_noto(c)
    return False


def _dec(h):
    try:
        return str(make_header(decode_header(h or "")))
    except Exception:
        return str(h or "")


def _pulisci(t):
    t = re.sub(r"[^\w\s,.;:!?'\-/&%]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _nome_mittente(da):
    da = _dec(da)
    m = re.match(r'\s*"?([^"<]+?)"?\s*<', da)
    return _pulisci((m.group(1) if m else da)) or "sconosciuto"


def _ts(msg):
    try:
        return email.utils.parsedate_to_datetime(msg.get("Date")).timestamp()
    except Exception:
        return 0.0


_INVISIBILI = re.compile("[\u200b-\u200f\u2060-\u2064\u00ad\u034f\ufeff\u180e]")


def _ripulisci(t):
    """Toglie entità HTML rimaste (anche doppie) e i caratteri invisibili usati dalle newsletter."""
    for _ in range(2):
        t = _html.unescape(t)
    return _INVISIBILI.sub("", t)


def _testo(parte):
    dati = parte.get_payload(decode=True) or b""
    t = dati.decode(parte.get_content_charset() or "utf-8", errors="replace")
    if parte.get_content_type() == "text/html":
        t = re.sub(r"<[^>]+>", " ", t)
    t = _ripulisci(t)
    t = re.sub(r"<?https?://\S+>?", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _corpo(msg):
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() == "text/plain" and not p.get_filename():
                return _testo(p)
        for p in msg.walk():
            if p.get_content_type() == "text/html":
                return _testo(p)
        return ""
    return _testo(msg)


def _connetti(a, sola_lettura=True):
    m = imaplib.IMAP4_SSL(a.get("server", "imap.gmail.com"))
    m.login(a["utente"], a["password"])
    m.select("INBOX", readonly=sola_lettura)
    return m


def _cerca(m, a, solo_non_lette=True):
    """Gmail: solo la scheda Principale (niente Promozioni, Social, Aggiornamenti, Forum). Altri server: tutta la posta in arrivo."""
    if "gmail" in a.get("server", "imap.gmail.com").lower() and base.CONFIG.get("posta_solo_principale", True) is not False:
        try:
            q = "in:inbox category:primary" + (" is:unread" if solo_non_lette else "")
            t, d = m.uid("search", None, "X-GM-RAW", '"' + q + '"')
            if t == "OK":
                return t, d
        except Exception as e:
            print("(posta: filtro Principale non disponibile:", e, ")")
    return m.uid("search", None, "UNSEEN" if solo_non_lette else "ALL")


def _non_lette(a, limite=10, corpo=True):
    """Restituisce (totale, elenco di email) per un account IMAP."""
    m = _connetti(a)
    _, d = _cerca(m, a)
    uids = d[0].split()
    campi = "(BODY.PEEK[])" if corpo else "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"
    elenco = []
    for u in reversed(uids[-limite:]):
        _, dati = m.uid("fetch", u, campi)
        msg = email.message_from_bytes(dati[0][1])
        elenco.append({"da": _nome_mittente(msg.get("From")),
                       "oggetto": _pulisci(_dec(msg.get("Subject"))),
                       "corpo": _corpo(msg)[:300] if corpo else "",
                       "account": a.get("nome", a["utente"]), "ts": _ts(msg)})
    m.logout()
    return len(uids), elenco


def _raccogli(limite, corpo=True):
    totale, tutte, errori = 0, [], []
    for a in _account():
        try:
            n, el = _non_lette(a, limite, corpo)
            totale += n
            tutte += el
        except imaplib.IMAP4.error:
            errori.append(f"accesso rifiutato per {a.get('nome', a['utente'])}")
        except Exception as e:
            errori.append(f"{a.get('nome', a['utente'])}: {e}")
    if _outlook_attivo():
        try:
            n, el = outlook_com.non_lette(limite, corpo)
            totale += n
            tutte += el
        except Exception as e:
            errori.append(f"Outlook: {e}")
    tutte.sort(key=lambda m: m.get("ts", 0.0), reverse=True)
    return totale, tutte, errori


def esegui(c):
    if _conferma_attesa(c):
        return _risposta_eliminazione(c)
    if re.search(r"\bspam\b|posta indesiderata", c):
        return _cmd_spam(c)
    if _bozza_att and re.search(r"\bbozza\b", c) and re.search(r"\b(apri|aprila|mostra|mostrami|inviala|manda)\b", c):
        return _apri_bozza_voce(c)
    if not _account() and not _outlook_attivo():
        return "La posta non è ancora configurata."
    if re.search(r"\b(rispondi|risposta|bozza)\b", c):
        return _cmd_bozza(c)
    if re.search(r"organizz|ordina|classific|smista", c):
        return _organizza()
    if re.search(r"\b(altre|altri|continua|prossime|successive|avanti)\b", c) and _pos["offset"] > 0:
        return _leggi(True)
    if re.search(r"quante", c):
        return _cmd_quante()
    if re.search(r"allegat|\b(?:mail|email|posta|messaggi)\s+(?:di|da)\s+\w|\b(ieri|oggi|settimana|mese)\b|\bcerca|\btrova|\bparlano|\briguardo", c):
        return _cmd_cerca(c)
    if re.search(r"riassum|dettagli|sintesi", c):
        return _riassunto()
    return _leggi(False)


def _leggi(avanti):
    """Lettura breve e sicura: solo mittente e titolo, a gruppi di 5."""
    if not avanti:
        _pos["offset"] = 0
    inizio = _pos["offset"]
    totale, mail, errori = _raccogli(inizio + 5, corpo=False)
    if totale == 0:
        if errori:
            return "Non riesco a leggere la posta: " + "; ".join(errori)
        return "Non hai email non lette."
    blocco = mail[inizio:inizio + 5]
    if not blocco:
        return "Non ci sono altre email da leggere."
    _pos["offset"] = inizio + len(blocco)
    righe = [f"Da {m['da']}: {m['oggetto']}." for m in blocco]
    testo = " ".join(righe)
    if not avanti:
        testo = f"Hai {totale} email non lette. Le più recenti. " + testo
    if totale > _pos["offset"]:
        testo += " Dì altre per continuare, oppure riassumi le email."
    else:
        _pos["offset"] = 0
    if errori:
        testo += " Attenzione: " + "; ".join(errori)
    return testo


def _riassunto():
    totale, mail, errori = _raccogli(5, corpo=True)
    if totale == 0:
        return "Non hai email non lette."
    mail = mail[:5]
    blocchi = [f"{i + 1}. Da {m['da']}. Titolo: {m['oggetto']}. Contenuto: {m['corpo']}"
               for i, m in enumerate(mail)]
    r = base.chiedi_llm([
        {"role": "system", "content":
            "Riassumi a voce, in italiano, queste email in massimo 4 frasi in tutto. "
            "Cita chi scrive e il punto principale solo di quelle importanti; le pubblicità "
            "citale insieme in mezza frase. Non copiare i testi, non inventare nulla, "
            "niente elenchi e niente simboli."},
        {"role": "user", "content": "\n".join(blocchi)}])
    if r is None:
        return "Il modello non risponde. Controlla che Ollama sia acceso."
    frasi = re.split(r"(?<=[.!?])\s+", r.strip())
    return f"Hai {totale} email non lette. Ecco il riassunto delle ultime {len(mail)}. " + " ".join(frasi[:4])


def _organizza():
    totale, mail, errori = _raccogli(12, corpo=False)
    if totale == 0:
        return "Non hai email non lette da organizzare."
    mail = mail[:12]
    righe = [f"{i + 1}. Da: {m['da']} | Oggetto: {m['oggetto']}" for i, m in enumerate(mail)]
    r = base.chiedi_llm([
        {"role": "system", "content":
            "Classifica ogni email in UNA sola categoria tra: lavoro, personale, fatture, "
            "newsletter, altro. Pubblicità e offerte sono newsletter. Rispondi SOLO con JSON, "
            "ad esempio: {\"mail\": [{\"n\": 1, \"categoria\": \"newsletter\", \"urgente\": false}, "
            "{\"n\": 2, \"categoria\": \"fatture\", \"urgente\": true}]}. "
            "'urgente' è true solo se serve agire a breve (scadenze, pagamenti, avvisi di sicurezza)."},
        {"role": "user", "content": "\n".join(righe)}], come_json=True)
    if r is None:
        return "Il modello non risponde. Controlla che Ollama sia acceso."
    try:
        voci = json.loads(r)["mail"]
        conta, urgenti = {}, []
        for v in voci:
            m = mail[int(v["n"]) - 1]
            parole = re.findall(r"[a-zà]+", str(v.get("categoria", "altro")).lower())
            cat = next((p for p in parole if p in CATEGORIE), "altro")
            conta[cat] = conta.get(cat, 0) + 1
            if v.get("urgente") is True:
                urgenti.append(f"{m['da']}, {m['oggetto']}")
    except Exception:
        return "Non sono riuscito a classificare le email. Riprova."
    parti = ", ".join(f"{n} {c}" for c, n in conta.items())
    testo = f"Hai {totale} email non lette. Ne ho esaminate {len(mail)}: {parti}."
    if urgenti:
        testo += " Da guardare subito: " + ". ".join(urgenti[:3]) + "."
    else:
        testo += " Nessuna sembra urgente."
    return testo


def _carica_stato():
    try:
        with open(STATO_FILE, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return {}


def _notifica(titolo, testo):
    eventi.emetti("agente", id="hermes")
    try:
        from winotify import Notification
        Notification(app_id="Jarvis", title=titolo, msg=testo).show()
    except Exception:
        pass
    topic = base.CONFIG.get("ntfy_topic", "")
    if topic:
        try:
            requests.post(f"https://ntfy.sh/{topic}", data=testo.encode("utf-8"),
                          headers={"Title": "Jarvis"}, timeout=10)
        except Exception:
            pass


def _controlla_outlook(parla):
    """In background: avvisa quando arriva una nuova email su Outlook."""
    time.sleep(25)
    visti = None
    while True:
        try:
            attuali = outlook_com.ultime_non_lette(30)
            ids = {x[0] for x in attuali}
            if visti is None:
                visti = ids
            else:
                nuovi = [x for x in attuali if x[0] not in visti]
                visti |= ids
                if nuovi:
                    eventi.emetti("posta")
                nuovi = [x for x in nuovi if _avviso_ok(x[1], x[2])]
                for _, da, ogg in nuovi[:3]:
                    _notifica("Nuova email (Outlook)", f"{da}: {ogg}")
                    parla(f"Nuova email su Outlook da {da}: {ogg}")
                if len(nuovi) > 3:
                    parla(f"E altre {len(nuovi) - 3} email su Outlook.")
        except Exception as e:
            print(f"(controllo Outlook: {e})")
        time.sleep(base.CONFIG.get("controllo_mail_secondi", 60))


def controlla_nuove(parla):
    """In background: avvisa quando arriva una nuova email."""
    if _outlook_attivo():
        threading.Thread(target=_controlla_outlook, args=(parla,), daemon=True).start()
    time.sleep(20)
    ultimi = _carica_stato()
    while True:
        for a in _account():
            nome = a.get("nome", a["utente"])
            try:
                m = _connetti(a)
                _, d = _cerca(m, a)
                uids = [int(x) for x in d[0].split()]
                if nome not in ultimi:
                    ultimi[nome] = max(uids) if uids else 0
                else:
                    nuovi = sorted(u for u in uids if u > ultimi[nome])
                    if nuovi:
                        ultimi[nome] = max(nuovi)
                        annunci = []
                        for u in nuovi[:3]:
                            _, dati = m.uid("fetch", str(u), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                            msg = email.message_from_bytes(dati[0][1])
                            annunci.append((_nome_mittente(msg.get("From")),
                                            _pulisci(_dec(msg.get("Subject")))))
                        eventi.emetti("posta")
                        for da, ogg in annunci:
                            if not _avviso_ok(da, ogg):
                                continue
                            _notifica(f"Nuova email ({nome})", f"{da}: {ogg}")
                            parla(f"Nuova email da {da}: {ogg}")
                        if len(nuovi) > 3:
                            parla(f"E altre {len(nuovi) - 3} email.")
                with open(STATO_FILE, "w", encoding="utf-8") as f:
                    json.dump(ultimi, f)
                m.logout()
            except Exception as e:
                print(f"(controllo posta {nome}: {e})")
        time.sleep(base.CONFIG.get("controllo_mail_secondi", 60))


# ======================================================================
# HERMES: elenco, ricerca, riassunti e bozze (sola lettura: non invia e non cancella mai)
# ======================================================================
PAROLE_IMPORTANTI = ["urgente", "scadenza", "fattura", "pagamento", "sicurezza", "accesso non riconosciuto"]
_cache_inv = {"t": 0.0, "dati": None}


def _cartella_inviata(m):
    """Il nome della cartella 'Posta inviata' di una casella IMAP."""
    try:
        _, el = m.list()
        for riga in el or []:
            s = riga.decode("latin-1") if isinstance(riga, bytes) else str(riga)
            mm = re.match(r'\((.*?)\)\s+(?:"[^"]*"|NIL)\s+(.+)$', s)
            if mm and re.search(r"\\Sent", mm.group(1), re.I):
                return mm.group(2).strip().strip('"')
    except Exception:
        pass
    for n in ("[Gmail]/Sent Mail", "[Gmail]/Posta inviata", "Sent", "INBOX.Sent", "Posta inviata", "Sent Items", "Elementi inviati"):
        try:
            if m.select('"' + n + '"', readonly=True)[0] == "OK":
                return n
        except Exception:
            continue
    return None


def _inviate_imap(a, limite):
    m = _connetti(a)
    try:
        cart = _cartella_inviata(m)
        if not cart:
            return []
        m.select('"' + cart + '"', readonly=True)
        _, d = m.uid("search", None, "ALL")
        uids = d[0].split()[-limite:]
        if not uids:
            return []
        _, dati = m.uid("fetch", b",".join(uids), "(UID BODY.PEEK[HEADER.FIELDS (TO SUBJECT DATE)])")
        voci = []
        for el in dati:
            if isinstance(el, tuple):
                voci.append([el[0], el[1]])
        nome = a.get("nome", a["utente"])
        out = []
        for meta, head in voci:
            mu = re.search(rb"UID (\d+)", meta)
            msg = email.message_from_bytes(head)
            a_ = _pulisci(_dec(msg.get("To"))) or "(nessun destinatario)"
            out.append({"a": a_, "oggetto": _pulisci(_dec(msg.get("Subject"))) or "(senza oggetto)", "ts": _ts(msg),
                        "account": a["utente"], "id": f"i|{nome}|{mu.group(1).decode() if mu else ''}|sent"})
        return out
    finally:
        try:
            m.logout()
        except Exception:
            pass


def inviate(forza=False, limite=15):
    """Le ultime email inviate (dalle caselle IMAP e da Outlook), con l'account usato. {messaggi, errori}."""
    if not forza and _cache_inv["dati"] is not None and time.time() - _cache_inv["t"] < 60:
        return _cache_inv["dati"]
    tutte, errori = [], []
    for a in _account():
        try:
            tutte += _inviate_imap(a, limite)
        except Exception as e:
            errori.append(f"{a.get('nome', a['utente'])}: {e}")
    if _outlook_attivo():
        try:
            tutte += outlook_com.inviate(limite)
        except Exception as e:
            errori.append(f"Outlook: {e}")
    tutte.sort(key=lambda m: m.get("ts", 0.0), reverse=True)
    dati = {"messaggi": tutte[:limite], "errori": errori}
    _cache_inv.update(t=time.time(), dati=dati)
    return dati


_cache = {"t": 0.0, "dati": None}
_MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
_ESCLUSE = ("rispondi", "prepara", "scrivi", "risposta", "bozza", "una", "alla", "all", "mail", "email", "posta", "per", "con", "dicendo", "che")


def _extra_importanti():
    v = base.CONFIG.get("mail_importanti", [])
    if isinstance(v, str):
        v = v.split(",")
    return [str(x).strip().lower() for x in v if str(x).strip()]


def _importante(m):
    testo = (m.get("da", "") + " " + m.get("indirizzo", "") + " " + m.get("oggetto", "")).lower()
    if any(p in testo for p in _extra_importanti() + PAROLE_IMPORTANTI):
        return True
    try:
        from agenti import conosco
        return conosco.vip(m.get("da", "") + " " + m.get("indirizzo", "")) is not None
    except Exception:
        return False


_SPAM_OGG = re.compile(r"\b(offert\w*|sconti?|scontat\w*|saldi|promo\w*|gratis|gratuit\w*|black friday|cyber monday|ultimi giorni|solo oggi|"
                       r"vinci|vincere|coupon|approfitta\w*|iscriviti|newsletter|novit\w|catalogo|risparmia\w*|regalo)\b|\d+\s?%|[€$]\s?\d", re.I)
_SPAM_MITT = re.compile(r"no-?reply|newsletter|marketing|promo|offert|mailer|news@|deals|notizie@|info@", re.I)


def _spam(m):
    """Riconoscimento semplice di pubblicità e posta indesiderata. Le email importanti non lo sono mai."""
    if m.get("importante"):
        return False
    return bool(m.get("lista") or _SPAM_OGG.search(m.get("oggetto", "")) or _SPAM_MITT.search(m.get("indirizzo", "")))


def _avviso_ok(da, oggetto):
    modo = base.CONFIG.get("mail_avvisi", "tutte")
    if modo == "nessuna":
        return False
    if modo == "importanti":
        return _importante({"da": da, "oggetto": oggetto})
    return True


def _indirizzo(da):
    d = _dec(da)
    m = re.search(r"<([^>]+@[^>]+)>", d) or re.search(r"([\w.+-]+@[\w-]+\.[\w.-]+)", d)
    return m.group(1).strip() if m else ""


def _elenco_imap(a, limite):
    m = _connetti(a)
    try:
        _, u = _cerca(m, a)
        non_lette = len(u[0].split())
        _, d = _cerca(m, a, False)
        uids = d[0].split()[-limite:]
        if not uids:
            return non_lette, []
        _, dati = m.uid("fetch", b",".join(uids), "(UID FLAGS BODYSTRUCTURE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE LIST-UNSUBSCRIBE)])")
        voci = []
        for el in dati:
            if isinstance(el, tuple):
                voci.append([el[0], el[1]])
            elif isinstance(el, (bytes, bytearray)) and voci:
                voci[-1][0] += el
        nome = a.get("nome", a["utente"])
        risultato = []
        for meta, head in voci:
            mu = re.search(rb"UID (\d+)", meta)
            if not mu:
                continue
            msg = email.message_from_bytes(head)
            ml = meta.lower()
            risultato.append({"id": f"i|{nome}|{mu.group(1).decode()}", "da": _nome_mittente(msg.get("From")),
                              "indirizzo": _indirizzo(msg.get("From")), "oggetto": _pulisci(_dec(msg.get("Subject"))) or "(senza oggetto)",
                              "ts": _ts(msg), "letta": b"\\seen" in ml,
                              "allegati": 1 if (b'"attachment"' in ml or b'"filename"' in ml) else 0, "account": nome,
                              "lista": bool(msg.get("List-Unsubscribe"))})
        return non_lette, risultato
    finally:
        try:
            m.logout()
        except Exception:
            pass


def elenco_posta(forza=False, limite=40):
    """Ultime email di tutte le caselle. {contatori, messaggi, errori}; tenuto in memoria 30 secondi."""
    if not forza and _cache["dati"] is not None and time.time() - _cache["t"] < 30:
        return _cache["dati"]
    contatori, messaggi, errori = [], [], []
    for a in _account():
        nome = a.get("nome", a["utente"])
        try:
            n, el = _elenco_imap(a, limite)
            contatori.append({"nome": nome, "non_lette": n})
            messaggi += el
        except imaplib.IMAP4.error:
            errori.append(f"accesso rifiutato per {nome}")
        except Exception as e:
            errori.append(f"{nome}: {e}")
    if _outlook_attivo():
        try:
            n, el = outlook_com.elenco(limite)
            contatori.append({"nome": outlook_com.NOME_ACCOUNT, "non_lette": n})
            messaggi += el
        except Exception as e:
            errori.append(f"Outlook: {e}")
    messaggi.sort(key=lambda m: m.get("ts", 0.0), reverse=True)
    for m in messaggi:
        m["importante"] = _importante(m)
        m["spam"] = _spam(m)
    dati = {"contatori": contatori, "messaggi": messaggi, "errori": errori}
    _cache["t"], _cache["dati"] = time.time(), dati
    return dati


def _testo_lungo(parte):
    dati = parte.get_payload(decode=True) or b""
    t = dati.decode(parte.get_content_charset() or "utf-8", errors="replace")
    if parte.get_content_type() == "text/html":
        t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
        t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", t)
        t = re.sub(r"<[^>]+>", " ", t)
    t = _ripulisci(t)
    t = t.replace("\r\n", "\n")
    t = re.sub(r"<?https?://\S+>?", "[link]", t)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r"\n\s*\n(\s*\n)+", "\n\n", t)
    return t.strip()


def _corpo_lungo(msg):
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() == "text/plain" and not p.get_filename():
                return _testo_lungo(p)
        for p in msg.walk():
            if p.get_content_type() == "text/html" and not p.get_filename():
                return _testo_lungo(p)
        return ""
    return _testo_lungo(msg)


def _pulisci_html(h):
    h = re.sub(r"(?is)<(script|iframe|object|embed|form|applet|frameset|frame)\b.*?</\1\s*>", " ", h)
    h = re.sub(r"(?is)</?(script|iframe|object|embed|form|applet|frameset|frame|link|base|meta)\b[^>]*>", " ", h)
    h = re.sub(r"(?is)\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", " ", h)
    h = re.sub(r"(?i)(href|src)\s*=\s*([\"'])\s*javascript:[^\"']*\2", r"\1=\2#\2", h)
    return h


def _pagina_html(h):
    """Pagina sicura (niente script) per mostrare l'email com'è, con le immagini."""
    h = _pulisci_html(h)[:600000]
    return ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src https: http: data:; style-src \'unsafe-inline\'">'
            '<meta charset="utf-8"><base target="_blank"><body style="margin:10px;background:#fff;color:#111;font:14px Arial,sans-serif">' + h)


def _html_imap(msg):
    html, cid = None, {}
    for p in msg.walk():
        tipo = p.get_content_type()
        if tipo == "text/html" and not p.get_filename() and html is None:
            dati = p.get_payload(decode=True) or b""
            html = dati.decode(p.get_content_charset() or "utf-8", errors="replace")
        elif tipo.startswith("image/") and p.get("Content-ID") and len(cid) < 15:
            dati = p.get_payload(decode=True) or b""
            if 0 < len(dati) < 2_000_000:
                import base64
                cid[p.get("Content-ID").strip("<> \r\n")] = f"data:{tipo};base64," + base64.b64encode(dati).decode()
    if html is None:
        return None
    for k, v in cid.items():
        html = html.replace("cid:" + k, v)
    return _pagina_html(html)


def _trova_in_cache(identificativo):
    for m in (_cache["dati"] or {}).get("messaggi", []):
        if m["id"] == identificativo:
            return m
    return None


def leggi_messaggio(identificativo, massimo=6000):
    """Testo completo di una email. Non la segna come letta."""
    parti = str(identificativo).split("|")
    if parti[0] == "o" and len(parti) >= 3:
        r = outlook_com.leggi(parti[1], parti[2], massimo)
        return {"corpo": _ripulisci(r["corpo"]), "allegati": r["allegati"], "html": _pagina_html(r["html"]) if r.get("html") else None}
    if parti[0] == "i" and len(parti) >= 3:
        a = next((x for x in _account() if x.get("nome", x["utente"]) == parti[1]), None)
        if not a:
            raise RuntimeError("account non trovato")
        m = _connetti(a)
        try:
            _, dati = m.uid("fetch", parti[2], "(BODY.PEEK[])")
            msg = email.message_from_bytes(dati[0][1])
            nomi = [_pulisci(_dec(p.get_filename())) for p in msg.walk() if p.get_filename()]
            try:
                pagina = _html_imap(msg)
            except Exception:
                pagina = None
            return {"corpo": _corpo_lungo(msg)[:massimo], "allegati": nomi, "html": pagina}
        finally:
            try:
                m.logout()
            except Exception:
                pass
    raise RuntimeError("messaggio non valido")


def riassumi_messaggio(identificativo):
    m = _trova_in_cache(identificativo) or {}
    t = leggi_messaggio(identificativo, 3000)
    if not t["corpo"].strip():
        return "Il messaggio non ha testo da riassumere."
    r, _ = motore.chiedi([
        {"role": "system", "content": "Riassumi in italiano, in al massimo tre frasi semplici, questa email: chi scrive, cosa vuole, "
         "e se c'è una scadenza o qualcosa da fare. Non inventare nulla, niente elenchi e niente simboli."},
        {"role": "user", "content": f"Da: {m.get('da', '')}\nOggetto: {m.get('oggetto', '')}\n\n{t['corpo']}"}])
    return r.strip() if r else "Nessun motore AI risponde in questo momento."


def prepara_bozza(identificativo, istruzione=""):
    """Scrive una bozza di risposta. Non viene mai inviata."""
    m = _trova_in_cache(identificativo) or {}
    t = leggi_messaggio(identificativo, 2500)
    firma = (base.CONFIG.get("nome_utente") or "").strip()
    istruzione = (istruzione or "").strip() or "rispondi in modo cortese e breve"
    r, _ = motore.chiedi([
        {"role": "system", "content": "Scrivi la risposta a questa email, nella stessa lingua del messaggio (di norma italiano), "
         "in massimo 70 parole, cortese e diretta. Segui l'indicazione dell'utente. Non inventare fatti, date, importi o impegni "
         "che non siano nel messaggio o nell'indicazione. Scrivi solo il testo della risposta: niente oggetto, niente commenti"
         + (f", e firma con il nome {firma}." if firma else ", senza firma.")},
        {"role": "user", "content": f"Email ricevuta da {m.get('da', '')}, oggetto {m.get('oggetto', '')}:\n{t['corpo']}\n\nIndicazione: {istruzione}"}])
    if not r:
        raise RuntimeError("nessun motore AI risponde in questo momento")
    return r.strip()


def apri_bozza(identificativo, testo):
    """Apre la risposta nel programma di posta, pronta da rivedere. Non invia nulla."""
    parti = str(identificativo).split("|")
    if parti[0] == "o" and len(parti) >= 3:
        outlook_com.apri_risposta(parti[1], parti[2], testo)
        return "Ho aperto la bozza in Outlook. Controllala e inviala tu."
    m = _trova_in_cache(identificativo) or {}
    ogg = m.get("oggetto", "")
    if not re.match(r"(?i)re:", ogg):
        ogg = "Re: " + ogg
    url = "mailto:" + urllib.parse.quote(m.get("indirizzo", "")) + "?subject=" + urllib.parse.quote(ogg) + "&body=" + urllib.parse.quote(testo)
    os.startfile(url)
    return "Ho aperto la bozza nel tuo programma di posta. Controllala e inviala tu."


# ---------------- comandi a voce ----------------
def _data_voce(ts):
    if not ts:
        return ""
    d = datetime.datetime.fromtimestamp(ts)
    oggi = datetime.date.today()
    if d.date() == oggi:
        return f"oggi alle {d.hour} e {d.minute:02d}" if d.minute else f"oggi alle {d.hour}"
    if d.date() == oggi - datetime.timedelta(days=1):
        return "ieri"
    return f"il {d.day} {_MESI[d.month - 1]}"


def _mittente_noto(c):
    parole = [w for w in re.findall(r"[a-zàèéìòù]{3,}", c) if w not in _ESCLUSE]
    nomi = " ".join(m["da"].lower() for m in (_cache["dati"] or {}).get("messaggi", []))
    return any(w in nomi for w in parole)


def _errore_posta(d):
    return "Non riesco a leggere la posta: " + "; ".join(d["errori"]) if d["errori"] else "Non ho trovato email."


def _cmd_quante():
    d = elenco_posta(True)
    if not d["contatori"]:
        return _errore_posta(d)
    tot = sum(x["non_lette"] for x in d["contatori"])
    if tot == 0:
        return "Non hai email non lette."
    parti = ", ".join(f"{x['non_lette']} su {x['nome']}" for x in d["contatori"] if x["non_lette"])
    return f"Hai {tot} email non lette: {parti}."


def _filtra_voce(c, messaggi):
    c = c.lower()
    ora = datetime.datetime.now()
    zero = ora.replace(hour=0, minute=0, second=0, microsecond=0)
    inizio = None
    if "ieri" in c:
        inizio = (zero - datetime.timedelta(days=1), zero)
    elif "oggi" in c:
        inizio = (zero, ora + datetime.timedelta(days=1))
    elif "settimana" in c:
        inizio = (ora - datetime.timedelta(days=7), ora + datetime.timedelta(days=1))
    elif re.search(r"\bmese\b", c):
        inizio = (ora - datetime.timedelta(days=30), ora + datetime.timedelta(days=1))
    resto = re.sub(r"\b(ieri|oggi|questa settimana|settimana|questo mese|mese|scorsa|scorso)\b", " ", c)
    mittente, argomento = None, None
    ma = re.search(r"\b(?:riguardo a?|parlano di|contengono|oggetto)\s+([a-zàèéìòù0-9' ]+)", resto)
    if ma:
        argomento = ma.group(1).strip()
        resto = resto[:ma.start()]
    mm = re.search(r"\b(?:mail|email|posta|messaggi|scritto)\s+(?:di|da)\s+([a-zàèéìòù0-9.@' ]+?)\s*(?:\bcon\b|\bnon\b|\bche\b|$)", resto)
    if mm:
        mittente = mm.group(1).strip()
    risultato = []
    for m in messaggi:
        if inizio and not (inizio[0].timestamp() <= m["ts"] < inizio[1].timestamp()):
            continue
        if "allegat" in c and not m["allegati"]:
            continue
        if re.search(r"non lett", c) and m["letta"]:
            continue
        if mittente:
            nomi = (m["da"] + " " + m.get("indirizzo", "")).lower()
            if not all(t in nomi for t in mittente.split() if len(t) > 1):
                continue
        if argomento and argomento not in m["oggetto"].lower():
            continue
        risultato.append(m)
    return risultato


def _cmd_cerca(c):
    d = elenco_posta(True, 60)
    if not d["messaggi"]:
        return _errore_posta(d)
    trovate = _filtra_voce(c, d["messaggi"])
    if not trovate:
        return "Non ho trovato email con questi criteri."
    if re.search(r"\b(leggi|leggimi|riassumi|riassunto|dimmi)\b", c) and re.search(r"\b(?:mail|email|posta|messaggi)\s+(?:di|da)\s+\w", c):
        m = trovate[0]
        try:
            return f"L'ultima email di {m['da']}, {_data_voce(m['ts'])}, oggetto {m['oggetto']}. " + riassumi_messaggio(m["id"])
        except Exception as e:
            return f"Non riesco a leggerla: {e}"
    eventi.emetti("agente", id="hermes")
    testo = f"Ho trovato {len(trovate)} email. " + " ".join(f"Da {m['da']}, {_data_voce(m['ts'])}: {m['oggetto']}." for m in trovate[:4])
    if len(trovate) > 4:
        testo += f" E altre {len(trovate) - 4} nella finestra di Hermes."
    return testo


def _cmd_bozza(c):
    d = elenco_posta(False, 60)
    mi = re.search(r"\b(?:dicendo(?: che)?|che)\s+(.+)$", c)
    istr = mi.group(1).strip() if mi else ""
    prima = c[:mi.start()] if mi else c
    parole = [w for w in re.findall(r"[a-zàèéìòù']{3,}", prima) if w not in _ESCLUSE]
    scelta = None
    for m in d["messaggi"]:
        nomi = (m["da"] + " " + m.get("indirizzo", "")).lower()
        if parole and all(w in nomi for w in parole):
            scelta = m
            break
    if scelta is None and parole:
        for m in d["messaggi"]:
            if parole[-1] in (m["da"] + " " + m.get("indirizzo", "")).lower():
                scelta = m
                break
    if scelta is None and not parole and d["messaggi"]:
        scelta = next((m for m in d["messaggi"] if not m["letta"]), d["messaggi"][0])
    if scelta is None:
        return "Non trovo l'email a cui rispondere. Dimmi il nome di chi ha scritto."
    try:
        testo = prepara_bozza(scelta["id"], istr)
    except Exception as e:
        return f"Non riesco a preparare la bozza: {e}"
    _bozza_att.clear()
    _bozza_att.update({"id": scelta["id"], "testo": testo, "da": scelta["da"]})
    eventi.emetti("posta_bozza", id=scelta["id"], testo=testo)
    eventi.emetti("agente", id="hermes")
    return f"Ecco la bozza per {scelta['da']}. {testo} Se ti va, dì apri la bozza: la apro nel programma di posta e l'invio resta a te."


def _apri_bozza_voce(c):
    if re.search(r"\b(inviala|manda)\b", c):
        return "Non invio mai le email da sola. Dì apri la bozza e la invii tu."
    try:
        return apri_bozza(_bozza_att["id"], _bozza_att["testo"])
    except Exception as e:
        return f"Non riesco ad aprire la bozza: {e}"


# ---------------- eliminazione (le email vanno nel cestino: si possono recuperare) ----------------
def _cestino_imap(m):
    try:
        _, righe = m.list()
        for r in righe or []:
            t = r.decode("utf-8", "replace") if isinstance(r, bytes) else str(r)
            if "\\Trash" in t:
                nome = t.rsplit(' "/" ', 1)[-1].strip() if ' "/" ' in t else t.split(" ")[-1]
                return nome.strip('"')
    except Exception:
        pass
    for n in ("[Gmail]/Trash", "[Google Mail]/Trash", "Trash", "Deleted Items", "INBOX.Trash"):
        try:
            if m.select(f'"{n}"', readonly=True)[0] == "OK":
                m.select("INBOX")
                return n
        except Exception:
            continue
    return None


def elimina_messaggi(ids):
    """Sposta nel cestino le email indicate. Restituisce {eliminate, errori}."""
    per_account, outlook, errori, fatte = {}, [], [], 0
    for i in ids:
        p = str(i).split("|")
        if p[0] == "i" and len(p) >= 3:
            per_account.setdefault(p[1], []).append(p[2])
        elif p[0] == "o" and len(p) >= 3:
            outlook.append((p[1], p[2]))
    for nome, uids in per_account.items():
        a = next((x for x in _account() if x.get("nome", x["utente"]) == nome), None)
        if not a:
            errori.append(f"account {nome} non trovato")
            continue
        try:
            m = _connetti(a, sola_lettura=False)
            try:
                cest = _cestino_imap(m)
                if not cest:
                    errori.append(f"{nome}: cestino non trovato")
                    continue
                insieme = ",".join(uids)
                if m.uid("copy", insieme, f'"{cest}"')[0] != "OK":
                    errori.append(f"{nome}: spostamento non riuscito")
                    continue
                m.uid("store", insieme, "+FLAGS", "(\\Deleted)")
                m.expunge()
                fatte += len(uids)
            finally:
                try:
                    m.logout()
                except Exception:
                    pass
        except Exception as e:
            errori.append(f"{nome}: {e}")
    for entry, store in outlook:
        try:
            outlook_com.elimina(entry, store)
            fatte += 1
        except Exception as e:
            errori.append(f"Outlook: {e}")
    _cache["t"] = 0.0
    if fatte:
        eventi.emetti("posta")
    return {"eliminate": fatte, "errori": errori}


# ---------------- spam a voce ----------------
_att_del = {}


def _scaduta():
    return not _att_del or time.time() - _att_del.get("t", 0) > 120


def _conferma_attesa(c):
    return not _scaduta() and re.fullmatch(r"(sì|si|certo|ok|va bene|conferma|confermo|no|annulla|lascia stare|lascia perdere)", c.strip(" .!"))


def _cmd_spam(c):
    d = elenco_posta(True, 60)
    spam = [m for m in d["messaggi"] if m.get("spam")]
    if not spam:
        return "Non vedo posta indesiderata tra le ultime email." if d["messaggi"] else _errore_posta(d)
    esempi = ", ".join(dict.fromkeys(m["da"] for m in spam[:3]))
    if not re.search(r"\b(elimina|cancella|svuota|butta|togli|rimuovi|pulisci)\b", c):
        return f"Tra le ultime email ne vedo {len(spam)} che sembrano spam, per esempio da {esempi}. Dì elimina lo spam per spostarle nel cestino."
    _att_del.clear()
    _att_del.update({"ids": [m["id"] for m in spam], "t": time.time()})
    return f"Ho trovato {len(spam)} email che sembrano spam, per esempio da {esempi}. Le sposto nel cestino? Dì sì o no. Dal cestino si possono recuperare."


def _risposta_eliminazione(c):
    ids = _att_del.get("ids", [])
    _att_del.clear()
    if re.match(r"(no|annulla|lascia)", c.strip()):
        return "Va bene, non tocco niente."
    r = elimina_messaggi(ids)
    t = f"Fatto. Ho spostato {r['eliminate']} email nel cestino."
    if r["errori"]:
        t += " Attenzione: " + "; ".join(r["errori"])
    return t
