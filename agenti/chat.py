import json
import re
import threading

import base
import memoria
import motore

NOME = "Chat"
_storia = memoria.storia_carica()


def riconosce(c):
    return True


def _memoria(c):
    m = re.match(r"\s*(ricordati|ricorda|memorizza|tieni a mente|segnati)( che| di)?\s+(.+)", c, re.I)
    if m:
        fatto = m.group(3)
        fatto = re.sub(r"^(che\s+)", "", fatto, flags=re.I)
        memoria.aggiungi(fatto)
        return "Va bene, me lo ricordo."
    m = re.match(r"\s*(dimentica|cancella dalla memoria)\s+(.+)", c, re.I)
    if m:
        n = memoria.dimentica(re.sub(r"^(che|di|tutto quello su)\s+", "", m.group(2).strip(), flags=re.I))
        return f"Fatto, ho tolto {n} cose." if n else "Non ho trovato niente da dimenticare."
    if re.search(r"(cosa|che cosa) (sai|ricordi) (di me|su di me)|cosa ti ricordi", c, re.I):
        f = memoria.fatti()
        return "Ecco cosa so di te: " + " ".join(f) if f else "Non so ancora niente di te."
    return None


_TONI_V = (("scherzos|ironic|divertent|spiritos", "scherzoso"), ("seri[oa]|formale|professionale", "serio"), ("amichevole|informale|come un amico", "amichevole"),
           ("essenzial|diretto|asciutto", "essenziale"), ("cordiale|elegante|normale", "cordiale"))


def _stile(c):
    m = re.search(r"(parla|rispondi|comportati|sii)\w*\s+(in modo|da|come)?\s*(pi[uù]\s+)?(\w+)", c, re.I)
    if m:
        for rx, t in _TONI_V:
            if re.search(rx, m.group(4), re.I):
                memoria.personalita_salva(tono=t)
                return "Va bene, da adesso sono " + memoria.TONI[t][0].lower() + "."
    if re.search(r"\b(risposte?|rispondi)\b.{0,15}\b(pi[uù] )?(brev|corte)", c, re.I):
        memoria.personalita_salva(lunghezza="breve")
        return "Va bene, risposte brevi."
    if re.search(r"\b(risposte?|rispondi)\b.{0,15}\b(pi[uù] )?(lung|complet|dettagliat)", c, re.I):
        memoria.personalita_salva(lunghezza="estesa")
        return "Va bene, risposte più complete."
    m = re.match(r"\s*(chiamami|d'ora in poi chiamami|da ora chiamami)\s+(.{2,30})$", c, re.I)
    if m:
        n = m.group(2).strip(" .")
        memoria.personalita_salva(chiamami=n)
        return "D'accordo, ti chiamerò " + n + "."
    return None


_conta = {"n": 0, "occupato": False}


def _impara():
    """Ogni tanto rilegge gli ultimi messaggi: ne ricava gusti e fatti durevoli e aggiorna il riassunto delle conversazioni."""
    if memoria.personalita().get("impara") == "no":
        return
    _conta["n"] += 1
    if _conta["n"] % 5 or _conta["occupato"]:
        return
    _conta["occupato"] = True
    recenti = list(_storia[-10:])
    threading.Thread(target=_impara_ora, args=(recenti,), daemon=True).start()


def _impara_ora(recenti):
    try:
        testo = "\n".join(("Utente: " if m["role"] == "user" else "Jarvis: ") + m["content"] for m in recenti)
        noti = memoria.fatti()
        r, _ = motore.chiedi([{"role": "system", "content":
            "Dalla conversazione estrai SOLO fatti durevoli e utili sull'utente: gusti, preferenze, abitudini, famiglia, lavoro, hobby, cose che gli piacciono o non gli piacciono. "
            "Niente cose passeggere, niente richieste del momento, niente fatti gia' noti. Frasi brevi in terza persona (es. 'Gli piace il jazz.'). "
            "Rispondi SOLO con un array JSON di stringhe, anche vuoto []. Fatti gia' noti: " + " ".join(noti)[:1500]},
            {"role": "user", "content": testo}], 300, contesto=False)
        m = re.search(r"\[.*\]", r or "", re.S)
        if m:
            for f in json.loads(m.group(0))[:4]:
                if isinstance(f, str) and 6 < len(f) < 160:
                    memoria.aggiungi(f)
        vecchio = memoria.riassunto()
        r2, _ = motore.chiedi([{"role": "system", "content":
            "Aggiorna il riassunto delle conversazioni tra Jarvis e l'utente: argomenti trattati, progetti in corso, decisioni, cose da ricordare. "
            "Massimo 120 parole, in italiano, terza persona, solo testo. Unisci il vecchio riassunto con la nuova conversazione."},
            {"role": "user", "content": "Riassunto attuale: " + (vecchio or "(vuoto)") + "\n\nNuova conversazione:\n" + testo}], 400, contesto=False)
        if r2 and len(r2) > 20:
            memoria.riassunto_salva(r2.strip())
    except Exception as e:
        print("(apprendimento:", e, ")")
    finally:
        _conta["occupato"] = False


def esegui(c):
    r = _memoria(c) or _stile(c)
    if r:
        return r
    sistema = {"role": "system", "content":
               memoria.stile() + " Le tue parole vengono lette ad alta voce: niente elenchi, markdown ed emoji. "
               "Non puoi eseguire azioni: non dire mai di aver fatto, segnato, ricordato o aperto qualcosa. "
               "Se l'utente fa un commento breve ('fa schifo', 'bella questa', 'non ho riso') si riferisce alla TUA ULTIMA risposta: rispondi a quello, con autoironia, senza cambiare argomento e senza proporre musica o altro se non l'ha chiesto. "
               "Parla come un amico: naturale, caloroso, con battute leggere quando ci stanno, rispondi sempre a quello che l'utente ha appena detto "
               "tenendo conto della conversazione, e se ti ha fatto una domanda rispondi. Il testo arriva da un riconoscimento vocale e puo' avere piccole storpiature: "
               "capisci dal contesto cosa intendeva, senza chiedere di ripetere. Se davvero non si capisce, fai UNA domanda precisa su cosa intendeva (mai solo 'ripeti'). "
               "Se sembra un promemoria, un appuntamento o un comando, chiedi i dettagli che mancano. "
               "Non inventare date, orari, nomi o fatti: se non sei sicuro, dillo chiaramente. "
               + " Adesso e' " + base.data_testo() + "."}
    _storia.append({"role": "user", "content": c})
    r, _ = motore.chiedi([sistema] + _storia[-12:])  # la memoria viene aggiunta da motore
    if r is None:
        _storia.pop()
        return "Non riesco a contattare nessuna intelligenza. Controlla internet e che Ollama sia acceso."
    _storia.append({"role": "assistant", "content": r})
    memoria.storia_salva(_storia)
    _impara()
    return r
