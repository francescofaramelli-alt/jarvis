import re

try:
    import pythoncom
    import win32com.client
except ImportError:
    pythoncom = None

NOME_ACCOUNT = "Outlook"


def _pulisci(t):
    t = re.sub(r"<?https?://\S+>?", " ", t or "")
    t = re.sub(r"[^\w\s,.;:!?'\-/&%]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def _cartelle():
    ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    cartelle = []
    for store in ns.Stores:
        try:
            cartelle.append(store.GetDefaultFolder(6))
        except Exception:
            continue
    return cartelle


def _non_lette_cartella(inbox, limite):
    items = inbox.Items.Restrict("[Unread] = True")
    items.Sort("[ReceivedTime]", True)
    risultato = []
    item = items.GetFirst()
    while item is not None and len(risultato) < limite:
        if getattr(item, "Class", 0) == 43:
            risultato.append(item)
        item = items.GetNext()
    return risultato


def non_lette(limite=10, corpo=True):
    """Restituisce (totale, elenco) delle email non lette di tutte le caselle Outlook."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        totale, elenco = 0, []
        for inbox in _cartelle():
            try:
                totale += inbox.UnReadItemCount
                for item in _non_lette_cartella(inbox, limite):
                    try:
                        ts = item.ReceivedTime.timestamp()
                    except Exception:
                        ts = 0.0
                    elenco.append({"da": _pulisci(item.SenderName) or "sconosciuto",
                                   "oggetto": _pulisci(item.Subject),
                                   "corpo": _pulisci(item.Body)[:300] if corpo else "",
                                   "account": NOME_ACCOUNT, "ts": ts})
            except Exception as e:
                print("(Outlook:", e, ")")
        return totale, elenco
    finally:
        pythoncom.CoUninitialize()


def ultime_non_lette(limite=30):
    """Restituisce [(id, mittente, oggetto)] per riconoscere le email nuove."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        risultato = []
        for inbox in _cartelle():
            try:
                for item in _non_lette_cartella(inbox, limite):
                    risultato.append((item.EntryID, _pulisci(item.SenderName) or "sconosciuto",
                                      _pulisci(item.Subject)))
            except Exception as e:
                print("(Outlook:", e, ")")
        return risultato
    finally:
        pythoncom.CoUninitialize()


def _formato_data():
    """Outlook vuole le date nel formato breve di Windows (da noi giorno/mese/anno)."""
    import locale
    try:
        locale.setlocale(locale.LC_TIME, "")
    except Exception:
        pass
    return "%x %H:%M"


def _eventi_cartella(cal, inizio, fine, limite):
    import datetime
    items = cal.Items
    items.IncludeRecurrences = True
    items.Sort("[Start]")
    fmt = _formato_data()
    filtro = "[Start] >= '%s' AND [Start] <= '%s'" % (inizio.strftime(fmt), fine.strftime(fmt))
    sel = items.Restrict(filtro)
    risultato = []
    item = sel.GetFirst()
    contati = 0
    while item is not None and len(risultato) < limite and contati < 2500:
        contati += 1
        try:
            if getattr(item, "MeetingStatus", 0) not in (5, 7):  # esclude riunioni annullate
                s, e = item.Start, item.End
                s = datetime.datetime(s.year, s.month, s.day, s.hour, s.minute)
                e = datetime.datetime(e.year, e.month, e.day, e.hour, e.minute)
                if inizio - datetime.timedelta(days=1) <= s <= fine:
                    privato = getattr(item, "Sensitivity", 0) == 2
                    risultato.append({"titolo": "Impegno privato" if privato else (_pulisci(item.Subject) or "Impegno"),
                                      "inizio": s.isoformat(), "fine": e.isoformat(),
                                      "tutto_giorno": bool(item.AllDayEvent), "fonte": "Outlook"})
        except Exception:
            pass
        item = sel.GetNext()
    return risultato


def calendario(giorni=14, limite=40, indietro=0):
    """Impegni dei prossimi giorni da tutti i calendari di Outlook."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    import datetime
    pythoncom.CoInitialize()
    try:
        inizio = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(days=indietro)
        fine = inizio + datetime.timedelta(days=giorni + indietro + 1)
        ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
        elenco = []
        for store in ns.Stores:
            try:
                cal = store.GetDefaultFolder(9)
            except Exception:
                continue
            try:
                elenco += _eventi_cartella(cal, inizio, fine, limite)
            except Exception as ex:
                print("(Outlook calendario:", ex, ")")
        elenco.sort(key=lambda x: x["inizio"])
        return elenco
    finally:
        pythoncom.CoUninitialize()


def crea_evento(titolo, inizio, durata_min=60, promemoria_min=15):
    """Scrive un appuntamento nel calendario predefinito di Outlook."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        outlook = win32com.client.Dispatch("Outlook.Application")
        it = outlook.CreateItem(1)  # 1 = appuntamento
        it.Subject = titolo
        it.Start = inizio.strftime("%Y-%m-%d %H:%M")
        it.Duration = int(durata_min)
        it.ReminderSet = True
        it.ReminderMinutesBeforeStart = int(promemoria_min)
        it.Save()
        return True
    finally:
        pythoncom.CoUninitialize()


# ---------------- elenco e lettura per la finestra di HERMES (sola lettura) ----------------
def elenco(limite=40):
    """Ultime email ricevute (lette e non) di tutte le caselle. Restituisce (non_lette, elenco)."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        non_lette, risultato = 0, []
        for inbox in _cartelle():
            try:
                non_lette += inbox.UnReadItemCount
                items = inbox.Items
                items.Sort("[ReceivedTime]", True)
                store = inbox.StoreID
                item, n = items.GetFirst(), 0
                while item is not None and n < limite:
                    if getattr(item, "Class", 0) == 43:
                        n += 1
                        try:
                            ts = item.ReceivedTime.timestamp()
                        except Exception:
                            ts = 0.0
                        ind = ""
                        try:
                            ind = item.SenderEmailAddress if "@" in (item.SenderEmailAddress or "") else ""
                        except Exception:
                            pass
                        try:
                            allegati = item.Attachments.Count
                        except Exception:
                            allegati = 0
                        risultato.append({"id": "o|%s|%s" % (item.EntryID, store), "da": _pulisci(item.SenderName) or "sconosciuto",
                                          "indirizzo": ind, "oggetto": _pulisci(item.Subject) or "(senza oggetto)", "ts": ts,
                                          "letta": not item.UnRead, "allegati": allegati, "account": NOME_ACCOUNT})
                    item = items.GetNext()
            except Exception as e:
                print("(Outlook elenco:", e, ")")
        return non_lette, risultato
    finally:
        pythoncom.CoUninitialize()


def _item(entryid, store):
    ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    return ns.GetItemFromID(entryid, store)


def leggi(entryid, store, massimo=6000):
    """Testo completo di una email, senza segnarla come letta."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        it = _item(entryid, store)
        corpo = (it.Body or "").replace("\r\n", "\n")
        corpo = re.sub(r"\n{3,}", "\n\n", corpo).strip()
        nomi = []
        try:
            nomi = [it.Attachments.Item(i).FileName for i in range(1, it.Attachments.Count + 1)]
        except Exception:
            pass
        pagina = None
        try:
            pagina = _html_con_immagini(it)
        except Exception as e:
            print("(Outlook html:", e, ")")
        return {"corpo": corpo[:massimo], "allegati": nomi, "html": pagina}
    finally:
        pythoncom.CoUninitialize()


def _html_con_immagini(it):
    """HTML del messaggio con le immagini incorporate (cid:) trasformate in dati, così si vedono."""
    import base64, os, tempfile
    h = it.HTMLBody or ""
    if not h.strip():
        return None
    cartella = tempfile.mkdtemp(prefix="jarvis_mail_")
    try:
        for i in range(1, min(it.Attachments.Count, 25) + 1):
            try:
                a = it.Attachments.Item(i)
                cid = a.PropertyAccessor.GetProperty("http://schemas.microsoft.com/mapi/proptag/0x3712001F")
                if not cid or ("cid:" + cid) not in h:
                    continue
                perc = os.path.join(cartella, "a%d" % i)
                a.SaveAsFile(perc)
                if os.path.getsize(perc) > 2_000_000:
                    continue
                with open(perc, "rb") as f:
                    dati = f.read()
                ext = os.path.splitext(a.FileName or "")[1].lower().strip(".")
                tipo = "image/" + {"jpg": "jpeg", "svg": "svg+xml"}.get(ext, ext or "png")
                h = h.replace("cid:" + cid, "data:%s;base64,%s" % (tipo, base64.b64encode(dati).decode()))
            except Exception:
                continue
    finally:
        try:
            import shutil
            shutil.rmtree(cartella, ignore_errors=True)
        except Exception:
            pass
    return h


def apri_risposta(entryid, store, testo):
    """Apre in Outlook una risposta con il testo preparato. Non la invia mai."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    import html
    pythoncom.CoInitialize()
    try:
        r = _item(entryid, store).Reply()
        blocco = "<p>" + html.escape(testo).replace("\n", "<br>") + "</p>"
        r.HTMLBody = blocco + (r.HTMLBody or "")
        r.Display()
        return True
    finally:
        pythoncom.CoUninitialize()


def elimina(entryid, store):
    """Sposta un messaggio in Posta eliminata (si può recuperare da lì)."""
    if pythoncom is None:
        raise RuntimeError("manca pywin32")
    pythoncom.CoInitialize()
    try:
        _item(entryid, store).Delete()
        return True
    finally:
        pythoncom.CoUninitialize()
