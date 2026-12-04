import os
import queue
import random
import re
import threading
import time

import base
import eventi
import memoria
import sfera
import voce
from voce import parla, STATO
from agenti import babel as _babel_h
from agenti import proattivo, routine, agenda, codex, briefing, email_agent, file_agent, sistema, atlas, babel, ricerca, musica, chat, iris, video, svago, foto, utili, pc_ai, cervello, conosco, indice, finestre, riunione, scorciatoie, backup, ricapitolo
import diagnosi
import aggiorna

NOMI = ["jarvis", "giarvis", "garvis", "jarvi", "giarvi", "jervis", "iarvis"]
eventi.sottoscrivi(memoria.ascolta)

AGENTI = [proattivo, scorciatoie, backup, ricapitolo, diagnosi, aggiorna, routine, riunione, finestre, svago, utili, atlas.AVVISI, iris, agenda, codex, briefing, email_agent, foto, file_agent, sistema, atlas, babel, video, ricerca, musica]  # l'ordine conta: chat è l'ultimo
STOP = r"(basta|stop|fermati|ferma|zitto|silenzio)"

# nome interno dell'agente -> identificativo nella grafica
ID_GRAFICA = {"Avvisi": "chronos", "Routine": "chronos", "Agenda": "chronos", "Email": "hermes", "File": "forge",
              "Sistema": "sentinel", "Ricerca": "oracle", "Musica": "ent", "Chat": "nexus",
              "Note": "codex", "Briefing": "aurora", "Mercati": "atlas", "Traduttore": "babel", "WhatsApp": "iris", "Video": "ent", "Svago": "ent", "Foto": "ent", "Utilita": "pk", "PC": "forge", "Cervello": "nexus", "Memoria": "nexus", "Indice": "forge", "Finestre": "sentinel", "Riunione": "chronos", "Ricapitolo": "chronos", "Controllo": "sentinel", "Aggiornamenti": "sentinel"}


def elabora(comando):
    """Il cuore: sceglie l'agente giusto. Restituisce None per spegnersi."""
    c = comando.lower().strip()
    if c == "__chiamata__":
        return "Dimmi pure."
    if re.fullmatch(r"(spegni|spegniti|esci|chiuditi|spegni jarvis)", c) or \
            re.search(r"\b(spegniti|arrivederci|chiudi jarvis)\b", c):
        return None
    try:
        _r = _babel_h.hook_interprete(c)
        if _r is not None:
            return _r
    except Exception as e:
        print("(interprete:", e, ")")
    if re.fullmatch(r"(grazie|grazie mille|ok grazie|basta così|basta cosi|va bene così|va bene cosi|a dopo)", c):
        STATO["chiudi_sessione"] = True
        return "Va bene. Chiamami quando vuoi."
    if re.fullmatch(STOP, c):
        return "Va bene."
    if "silenzios" in c:
        STATO["silenzioso"] = True
        return "Va bene, da ora rispondo solo con il testo."
    if re.search(r"modalit[aà] (voce|vocale)", c):
        STATO["silenzioso"] = False
        return "Perfetto, torno a parlare."
    if re.search(r"voce (maschile|di diego)|usa diego", c):
        base.CONFIG["voce"] = "it-IT-DiegoNeural"
        return "Va bene, uso la voce di Diego."
    if re.search(r"voce (femminile|di isabella)|usa isabella", c):
        base.CONFIG["voce"] = "it-IT-IsabellaNeural"
        return "Va bene, uso la voce di Isabella."
    try:
        _sf = sfera.comando(c)
        if _sf:
            return _sf
    except Exception as e:
        print("(sfera:", e, ")")
    try:
        if indice.riconosce(c):
            print("[agente: INDICE]")
            eventi.emetti("agente", id="forge")
            return indice.esegui(c)
    except Exception as e:
        print("(indice:", e, ")")
        return f"Ho avuto un problema: {e}"
    try:
        if conosco.riconosce(c):
            print("[agente: MEMORIA]")
            eventi.emetti("agente", id="nexus")
            STATO["no_tono"] = True
            return conosco.esegui(c)
    except Exception as e:
        print("(memoria:", e, ")")
    if _commento(c):
        print("[agente: CHAT (commento)]")
        eventi.emetti("agente", id="nexus")
        return chat.esegui(c)
    try:
        if cervello.riconosce(c) or (pc_ai.seguito(c) and not any(w in c for w in ("musica", "canzone", "brano"))):
            print("[agente: CERVELLO]")
            return cervello.esegui(c)
    except Exception as e:
        print("(cervello:", e, ")")
        return f"Ho avuto un problema: {e}"
    for agente in AGENTI:
        try:
            if agente.riconosce(c):
                print(f"[agente: {agente.NOME}]")
                eventi.emetti("agente", id=ID_GRAFICA.get(agente.NOME, "nexus"))
                if agente.NOME != "Chat":
                    memoria.osserva("agenti", ID_GRAFICA.get(agente.NOME, agente.NOME))
                    _h = time.localtime().tm_hour
                    memoria.osserva("momenti", "la mattina" if 5 <= _h < 12 else "il pomeriggio" if 12 <= _h < 18 else "la sera" if 18 <= _h < 23 else "di notte")
                return agente.esegui(c)
        except Exception as e:
            return f"Errore nell'agente {agente.NOME}: {e}"
    try:
        if _chiacchiera(c):
            print("[agente: CHAT (conversazione)]")
            eventi.emetti("agente", id="nexus")
            return chat.esegui(c)
        print("[agente: CERVELLO (generale)]")
        r = cervello.esegui(c)
        if isinstance(r, str) and r.startswith("Non ho capito bene"):
            print("[cervello senza risposta -> conversazione]")
            return chat.esegui(c)
        return r
    except Exception as e:
        return f"Ho avuto un problema: {e}"


def leggi_tastiera(coda):
    while True:
        try:
            testo = input("> ").strip()
        except (EOFError, RuntimeError):
            return
        if not testo:
            continue
        if re.fullmatch(STOP, testo.lower()):
            STATO["interrompi"] = True
        else:
            coda.put(testo)


def avvia_thread(coda, tastiera=True):
    """Avvia ascolto, agenda, posta e preparazione della voce."""
    threading.Thread(target=voce.ascolta_continuo, args=(coda, NOMI), daemon=True).start()
    if tastiera:
        threading.Thread(target=leggi_tastiera, args=(coda,), daemon=True).start()
    avviso = proattivo.avviso_voce(parla)  # ore di silenzio e "non disturbare" valgono per tutti gli avvisi in background
    threading.Thread(target=agenda.controlla_scadenze, args=(avviso,), daemon=True).start()
    threading.Thread(target=email_agent.controlla_nuove, args=(avviso,), daemon=True).start()
    threading.Thread(target=sistema.controlla_salute, args=(avviso,), daemon=True).start()
    threading.Thread(target=atlas.controlla_avvisi, args=(avviso,), daemon=True).start()
    proattivo.avvia(parla)
    routine.avvia(coda)
    scorciatoie.avvia(coda)
    indice.avvia()
    backup.avvia()
    ricapitolo.avvia()
    aggiorna.avvia()
    threading.Thread(target=briefing.programmatore, args=(pronuncia, parla), daemon=True).start()
    threading.Thread(target=voce.prepara_voce, daemon=True).start()


_AZIONI = (r"\b(apri|aprimi|chiudi|crea|creami|scrivi|scrivimi|invia|inviami|manda|mandami|cerca|cercami|trova|trovami|metti|mettimi|sposta|salva|elimina|cancella|mostra|mostrami|leggi|leggimi|"
           r"prepara|preparami|aggiungi|imposta|ricordami|avvisami|svegliami|promemoria|appuntamento|riunione|mail|email|file|cartella|documento|excel|word|pdf|foto|volume|"
           r"chi ha vinto|quanto costa|ultime|notizie|risultat\w+|prezzo|quotazion\w+|meteo|che tempo|temperatura|classifica|accendi|spegni|riavvia|scarica|installa|calcola|converti|traduci|rispondi a|inoltra|stampa|comprimi|rinomina|copia|incolla|chiama|telefona|sveglia|timer)\b")


_COMMENTO = (r"\b(schifo|faceva schifo|fa schifo|non fa ridere|non faceva ridere|non mi fa ridere|non ho riso|che noia|noios\w+|bellissim\w+|divertent\w+|simpatic\w+|geniale|"
             r"bravo|brava|stupid\w+|scadente|pessim\w+|ridicol\w+|non mi piace|mi e piaciut\w+|mi è piaciut\w+|che bella|che brutta|bell[ao] (questa|battuta|barzelletta)|brutt[ao] (questa|battuta|barzelletta)|mi hai fatto ridere|ahah\w*)\b")


def _commento(c):
    """Un giudizio su cio' che Jarvis ha appena detto ("fa schifo", "bella questa"): si risponde a parole, non si lancia un comando."""
    t = c.lower().strip()
    if len(t.split()) > 14:
        return False
    if re.search(r"\b(musica|canzone|brano|playlist|spotify|youtube|cambia|metti|raccontami|dimmi|fammi|cerca|apri|prossim\w+)\b", t):
        return False
    return re.search(_COMMENTO, t) is not None


def _chiacchiera(c):
    """Battute, saluti, commenti, domande personali: nessuna azione da eseguire, quindi si conversa invece di usare gli strumenti."""
    t = c.lower().strip()
    return len(t.split()) <= 30 and re.search(_AZIONI, t) is None


def _con_tono(r):
    """Le risposte secche degli agenti (orari, meteo, conferme) prendono il tono scelto in NEXUS. Mai a scapito dei fatti: se qualcosa non torna resta l'originale."""
    try:
        if not isinstance(r, str) or not (12 <= len(r.strip()) <= 320) or "\n" in r.strip():
            return r
        d = memoria.personalita()
        if d["tono"] == "cordiale":
            return r
        if re.search(r"s[iì] o no|[A-Za-z]:\\|\.(docx|xlsx|pdf|zip|txt)\b|https?://|@", r, re.I):
            return r
        import motore
        nome = d.get("chiamami") or ""
        guida = {"scherzoso": "Aggiungi una battuta breve e leggera (una sola), come un amico simpatico.",
                 "amichevole": "Parla come un amico, dai del tu, aggiungi una frase calorosa.",
                 "serio": "Resta formale e composto.", "essenziale": "Sii asciutto, poche parole."}.get(d["tono"], "")
        msgs = [{"role": "system", "content": "Sei Jarvis, assistente personale. Riscrivi la frase in italiano con tono " + memoria.TONI[d["tono"]][1] + ". " + guida +
                 " Mantieni ESATTAMENTE tutti i fatti, numeri, nomi, orari e luoghi, senza inventare nulla. " + ("Puoi usare il nome " + nome + " una volta, solo come richiamo diretto a lui (mai in terza persona). " if nome and random.random() < 0.45 else "Non usare il nome della persona. ") + "Parla SEMPRE direttamente alla persona dandole del tu: mai in terza persona e mai frasi come 'se <nome> non e\' ancora sveglio' o 'se stai ascoltando'; non commentare se sia sveglia, presente o occupata. Massimo due frasi. Rispondi SOLO con il testo finale, parlato, senza virgolette ne' emoji."}, {"role": "user", "content": r}]
        esito = {}

        def lavoro():
            try:
                esito["r"] = motore.chiedi(msgs, 160, contesto=False, ritardo=0.8)[0]
            except Exception as e:
                esito["e"] = str(e)
        th = threading.Thread(target=lavoro, daemon=True)
        th.start()
        th.join(float(base.CONFIG.get("tono_attesa", 3.5)))
        n = (esito.get("r") or "").strip().strip('"')
        n = re.sub(r"[*_#`]", "", n)
        if not n:
            print("[tono] scartata: nessuna risposta in tempo")
            return r
        if len(n) > max(4.5 * len(r), 200) or "\n" in n:
            print("[tono] scartata: troppo lunga")
            return r
        if not set(re.findall(r"\d+", r)) <= set(re.findall(r"\d+", n)):
            print("[tono] scartata: numero mancante")
            return r
        return n
    except Exception:
        return r


def pronuncia(risposta):
    """Una risposta e' un testo, oppure un elenco di pezzi: testo, o (voce, testo) per le altre lingue."""
    pezzi = risposta if isinstance(risposta, list) else [risposta]
    for i, p in enumerate(pezzi):
        if i and STATO["interrompi"]:
            break
        if isinstance(p, tuple):
            parla(p[1], p[0])
        else:
            parla(p)


_ultima_attesa = {"i": -1}


def _attesa(comando, pronta):
    """Se la risposta tarda, una breve frase ("Un attimo.") evita il silenzio. Niente per comandi rapidi, musica o stop."""
    try:
        if pronta.is_set() or STATO["silenzioso"] or STATO["parlando"] or STATO["interrompi"] or base.CONFIG.get("risposta_immediata", True) is False:
            return
        c = str(comando or "").strip().lower()
        if len(c) < 5 or c == "__chiamata__" or re.search(r"\b(stop|zitto|basta|taci|silenzio|metti|musica|riproduci|pausa|volume|riunione)\b", c):
            return
        if memoria.personalita().get("tono") == "essenziale":
            return
        import random
        frasi = voce.FRASI_ATTESA if memoria.personalita().get("tono") == "scherzoso" else voce.FRASI_ATTESA[:6]
        i = random.choice([k for k in range(len(frasi)) if k != _ultima_attesa["i"]])
        _ultima_attesa["i"] = i
        if not pronta.is_set():
            parla(frasi[i], mostra=False)
    except Exception as e:
        print("(attesa:", e, ")")


def ciclo(coda):
    """Ascolta la coda dei comandi (voce o scrittura) e li esegue. Termina con 'spegni'."""
    parla("Sistemi attivi. Sono in ascolto.")
    try:
        mattino = briefing.automatico()
        if mattino:
            eventi.emetti("avviso", titolo="Buongiorno", testo=str(mattino)[:300])
            pronuncia(mattino)
    except Exception as e:
        print("(briefing automatico:", e, ")")
    while True:
        comando = coda.get()
        eventi.emetti("stato", stato="pensa")
        t1 = time.time()
        pronta = threading.Event()
        threading.Timer(1.4, _attesa, args=(comando, pronta)).start()
        try:
            risposta = elabora(comando)
        finally:
            pronta.set()
        print(f"[tempi] agente: {time.time() - t1:.1f}s")
        if risposta is None:
            parla("A presto.")
            return
        try:
            routine.risultato(comando, risposta)
        except Exception:
            pass
        try:
            # ogni scambio entra nella conversazione: cosi' "fa schifo" dopo una barzelletta si riferisce alla barzelletta
            if isinstance(risposta, str) and risposta.strip() and str(comando).strip() and comando != "__chiamata__":
                h = chat._storia
                if not (len(h) >= 2 and h[-2].get("content") == comando and h[-1].get("content") == risposta):
                    h.append({"role": "user", "content": str(comando)})
                    h.append({"role": "assistant", "content": risposta[:600]})
                    del h[:-40]
                    memoria.storia_salva(h)
        except Exception:
            pass
        if STATO.pop("no_tono", False):
            pass
        else:
            risposta = _con_tono(risposta)
        pronuncia(risposta)


def main():
    coda = queue.Queue()
    avvia_thread(coda)
    try:
        ciclo(coda)
    except KeyboardInterrupt:
        print("\nChiuso.")
    os._exit(0)


if __name__ == "__main__":
    main()
