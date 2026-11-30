import os
import queue
import re
import threading
import time

import base
import eventi
import memoria
import voce
from voce import parla, STATO
from agenti import babel as _babel_h
from agenti import agenda, codex, briefing, email_agent, file_agent, sistema, atlas, babel, ricerca, musica, chat, iris, video, svago, foto

NOMI = ["jarvis", "giarvis", "garvis", "jarvi", "giarvi", "jervis", "iarvis"]
eventi.sottoscrivi(memoria.ascolta)

AGENTI = [svago, atlas.AVVISI, iris, agenda, codex, briefing, email_agent, foto, file_agent, sistema, atlas, babel, video, ricerca, musica, chat]  # l'ordine conta: chat è l'ultimo
STOP = r"(basta|stop|fermati|ferma|zitto|silenzio)"

# nome interno dell'agente -> identificativo nella grafica
ID_GRAFICA = {"Agenda": "chronos", "Email": "hermes", "File": "forge",
              "Sistema": "sentinel", "Ricerca": "oracle", "Musica": "ent", "Chat": "nexus",
              "Note": "codex", "Briefing": "aurora", "Mercati": "atlas", "Traduttore": "babel", "WhatsApp": "iris", "Video": "ent", "Svago": "ent", "Foto": "ent"}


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
    for agente in AGENTI:
        try:
            if agente.riconosce(c):
                print(f"[agente: {agente.NOME}]")
                eventi.emetti("agente", id=ID_GRAFICA.get(agente.NOME, "nexus"))
                return agente.esegui(c)
        except Exception as e:
            return f"Errore nell'agente {agente.NOME}: {e}"
    return "Non so come aiutarti."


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
    threading.Thread(target=agenda.controlla_scadenze, args=(parla,), daemon=True).start()
    threading.Thread(target=email_agent.controlla_nuove, args=(parla,), daemon=True).start()
    threading.Thread(target=sistema.controlla_salute, args=(parla,), daemon=True).start()
    threading.Thread(target=atlas.controlla_avvisi, args=(parla,), daemon=True).start()
    threading.Thread(target=briefing.programmatore, args=(pronuncia, parla), daemon=True).start()
    threading.Thread(target=voce.prepara_voce, daemon=True).start()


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


def ciclo(coda):
    """Ascolta la coda dei comandi (voce o scrittura) e li esegue. Termina con 'spegni'."""
    parla("Sistemi attivi. Sono in ascolto.")
    try:
        mattino = briefing.automatico()
        if mattino:
            pronuncia(mattino)
    except Exception as e:
        print("(briefing automatico:", e, ")")
    while True:
        comando = coda.get()
        eventi.emetti("stato", stato="pensa")
        t1 = time.time()
        risposta = elabora(comando)
        print(f"[tempi] agente: {time.time() - t1:.1f}s")
        if risposta is None:
            parla("A presto.")
            return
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
