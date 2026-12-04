"""IRIS: avvisa dei messaggi WhatsApp in arrivo (solo lettura)."""
import re

import base
import wa_ponte

NOME = "WhatsApp"


def riconosce(c):
    if re.search(r"\b(mail|email|posta|sms)\b", c):
        return False
    return re.search(r"\b(whats\s?app|watsapp|what'?s\s?app|uozap|wazzap)\b", c) is not None or \
        re.search(r"\bmessaggi (non letti|in attesa|nuovi|ricevuti)\b|\bchi mi ha scritto\b|\bho (nuovi |dei )?messaggi\b|\b(leggi|leggimi)\b.*\b(ultimo|ultimi) messagg", c) is not None


def _elenco():
    s = wa_ponte.stato()
    if s["stato"] == "spento":
        return "L'avviso dei messaggi WhatsApp non è attivo. Attivalo dalle impostazioni."
    if s["stato"] == "errore":
        return "Non riesco a leggere le notifiche di Windows. Controlla che WhatsApp abbia le notifiche attive."
    chats = s["chats"]
    if not chats:
        return "Nessun messaggio WhatsApp in attesa."
    pezzi = []
    for ch in chats[:5]:
        n = ch.get("n", 1)
        t = f"{ch['nome']}" + (f", {n} messaggi" if n > 1 else "")
        if ch.get("testo"):
            t += f": {ch['testo']}"
        pezzi.append(t)
    return f"Hai messaggi WhatsApp da {len(chats)} chat. " + ". ".join(pezzi) + "."


def esegui(c):
    if re.search(r"\b(rispondi|scrivi|manda|invia|inoltra)\b", c):
        return "Per ora posso solo avvisarti dei messaggi in arrivo, non posso scrivere né rispondere."
    if re.search(r"\b(apri|avvia|collega|connetti|configura|mostra)\b", c):
        wa_ponte.mostra()
        return ("Ho aperto WhatsApp. Perché io possa avvisarti, le notifiche di WhatsApp devono essere attive, "
                "sia nelle sue impostazioni sia in quelle di Windows.")
    if re.search(r"\b(disattiva|spegni|ferma|silenzia)\b.*\b(avvisi|notifiche)\b|\b(avvisi|notifiche)\b.*\b(disattiva|spegni)", c):
        base.CONFIG["whatsapp_avvisi"] = False
        return "Va bene, non ti avviso più a voce dei messaggi WhatsApp. Li vedrai comunque nel pannello."
    if re.search(r"\b(attiva|riattiva|accendi)\b.*\b(avvisi|notifiche)\b", c):
        base.CONFIG["whatsapp_avvisi"] = True
        return "Perfetto, ti avviso a voce quando arriva un messaggio WhatsApp."
    return _elenco()
