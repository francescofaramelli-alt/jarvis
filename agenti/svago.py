"""Agente SVAGO: barzellette, favole, curiosita', film e serie, giochi (quiz, indovinelli, 20 domande, impiccato)."""
import difflib
import json
import random
import re
import time
import webbrowser
from urllib.parse import quote

import eventi
import memoria
import motore

NOME = "Svago"
SCADENZA = 600  # secondi senza risposte: il gioco finisce da solo

_g = {"tipo": None, "t": 0}
_recenti = {"barzelletta": [], "curiosita": []}

R_STORIE = r"barzelletta|\b(raccontami|dimmi|leggimi)\s+(una\s+)?(storia|fiaba)|favola|storiella|racconto per bambini|curiosit[aà]|lo sapevi|fammi ridere"
R_FILM = (r"\b(film|serie tv|serie|telefilm)\b.{0,30}(consigli|guard|trama|dove|stasera|vedere)|consigli\w* (un |una )?(film|serie)|"
          r"dove (posso )?(guard|vedere)\w* |trama di|cosa (c.?[eè]|danno|fanno) (in tv|alla tv|in televisione)|programmi? (tv|di stasera)")
R_GIOCO = r"\b(giochiamo|gioco|giocare|quiz|indovinello|indovinelli|20 domande|venti domande|impiccato)\b"


def attivo():
    if _g["tipo"] and time.time() - _g["t"] > SCADENZA:
        _chiudi(False)
    return _g["tipo"] is not None


def riconosce(c):
    if attivo():
        if re.search(r"basta (giocare|col gioco|gioco)|esci dal gioco|smetti di giocare|fine (del )?gioco|non voglio pi[uù] giocare", c):
            return True
        return len(c.split()) <= 6 or re.search(R_GIOCO, c) is not None
    return re.search(R_STORIE, c) is not None or re.search(R_FILM, c) is not None or re.search(R_GIOCO, c) is not None


def _norm(t):
    t = t.lower()
    for a, b in (("à", "a"), ("è", "e"), ("é", "e"), ("ì", "i"), ("ò", "o"), ("ù", "u")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9 ]", "", t).strip()


def _ai(sistema, utente, token=400):
    r, _ = motore.chiedi([{"role": "system", "content": sistema}, {"role": "user", "content": utente}], token, contesto=False)
    return r


def _json(testo):
    if not testo:
        return None
    a, b = testo.find("{"), testo.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        return json.loads(testo[a:b + 1])
    except Exception:
        return None


def _mostra(titolo, testo, opzioni=None, stato="", fine=False, tipo=None):
    eventi.emetti("gioco", attivo=not fine, genere=tipo or _g.get("tipo"), titolo=titolo, testo=testo,
                  opzioni=opzioni or [], stato=stato)


def _chiudi(avviso=True):
    if _g["tipo"] and avviso:
        _mostra("", "", fine=True)
    elif _g["tipo"]:
        eventi.emetti("gioco", attivo=False, genere=None, titolo="", testo="", opzioni=[], stato="")
    _g.clear()
    _g.update({"tipo": None, "t": 0})


# ------------------------------------------------------------------ storie
def _storia(c):
    if "favola" in c or "racconto" in c or "storiella" in c or re.search(r"\b(storia|fiaba)\b", c):
        m = re.search(r"(?:su|di|con|sul|sulla|sui)\s+(.+)$", c)
        tema = m.group(1).strip() if m else "un animale coraggioso"
        r = _ai("Racconta in italiano una favola breve (circa 220 parole) per bambini, con inizio, un problema e un lieto fine "
                "con una piccola morale. Stile caldo, adatto a essere letto ad alta voce: paragrafi scorrevoli, senza titoli, trattini, elenchi o grassetto; i dialoghi con 'dice' e 'risponde'.", "Tema: " + tema, 600)
        return r or "Adesso non riesco a inventare una favola."
    if re.search(r"curiosit|lo sapevi", c):
        tipo, ist = "curiosita", "Dimmi UNA curiosita' sorprendente e vera, in 2-3 frasi, in italiano. Non inventare."
    else:
        tipo, ist = "barzelletta", "Racconta UNA barzelletta breve in italiano, pulita e adatta a tutti, con una battuta finale chiara. Raccontala come si fa a voce: un unico paragrafo scorrevole, senza trattini, elenchi, grassetto, titoli o righe di dialogo; i dialoghi con 'dice' e 'risponde'; frasi corte e naturali; finisci con la battuta, senza commentarla."
    m = re.search(r"(?:su|sui|sulle|sulla|sullo|di)\s+([a-z' ]{3,30})$", c)
    arg = " Argomento: " + m.group(1) if m and tipo == "curiosita" else (" Tema: " + m.group(1) if m else "")
    ev = _recenti[tipo]
    if ev:
        arg += " Deve essere DIVERSA da queste gia' dette: " + " | ".join(x[:60] for x in ev[-4:])
    r = _ai(ist + arg, "Vai.", 250)
    if not r:
        return "Adesso non riesco a pensarne una. Riprova fra poco."
    ev.append(r)
    return r


# ------------------------------------------------------------------ film
def _film(c):
    if re.search(r"dove .{0,20}(guard|vedere)|streaming", c):
        m = re.search(r"(?:guardare|vedere|guardo|vedo)\s+(.+)$", c)
        titolo = (m.group(1) if m else "").strip(" ?")
        if not titolo:
            return "Di quale film o serie vuoi sapere dove vederlo?"
        webbrowser.open("https://www.justwatch.com/it/cerca?q=" + quote(titolo))
        return (f"Ti apro JustWatch con la ricerca di {titolo}: lì vedi su quali piattaforme è disponibile in Italia. "
                "Io non posso verificarlo in diretta, quindi non te lo dico a memoria.")
    if re.search(r"in tv|alla tv|in televisione|di stasera|programmi? tv", c):
        webbrowser.open("https://www.google.com/search?q=" + quote("programmi tv stasera"))
        return "Ti apro la programmazione TV di stasera: io non ho la guida aggiornata, quindi non invento."
    m = re.search(r"trama (?:di|del|della|dello)\s+(.+)$", c)
    if m:
        r = _ai("Racconta in italiano la trama di un film o serie in max 90 parole, SENZA spoiler sul finale. "
                "Se non lo conosci davvero dillo, senza inventare.", m.group(1), 300)
        return r or "Adesso non riesco a recuperarla."
    gusti = memoria.profilo()
    tipo = "serie TV" if re.search(r"serie|telefilm", c) else "film"
    m = re.search(r"(?:genere|di|tipo)\s+([a-z' ]{3,25})$", c)
    gen = f" Genere richiesto: {m.group(1)}." if m else ""
    r = _ai(f"Consiglia 3 {tipo} in italiano, per ciascuno titolo (anno) e una frase sul perche' vale la pena. "
            "Solo titoli che esistono davvero, nessuno spoiler. " + gusti + gen, "Consigliami qualcosa.", 400)
    return (r or "Adesso non riesco a consigliarti qualcosa.") + "\nSe vuoi sapere dove guardarlo dimmi: «dove posso guardare» e il titolo."


# ------------------------------------------------------------------ giochi
IMPICCATO = {
    "animali": ["elefante", "giraffa", "coniglio", "delfino", "scoiattolo", "farfalla", "cavallo", "pinguino", "tartaruga", "gabbiano"],
    "cibo": ["lasagna", "tiramisu", "carbonara", "pomodoro", "gelato", "focaccia", "melanzana", "panettone", "risotto", "ciliegia"],
    "citta": ["firenze", "venezia", "palermo", "bologna", "perugia", "gubbio", "napoli", "torino", "genova", "verona"],
    "oggetti": ["ombrello", "bicicletta", "telefono", "orologio", "lampada", "computer", "chitarra", "valigia", "specchio", "forbici"],
}


def _avvia(c):
    if re.search(r"impiccato", c):
        cat = random.choice(list(IMPICCATO))
        for k in IMPICCATO:
            if k in c:
                cat = k
        parola = random.choice(IMPICCATO[cat])
        _g.update({"tipo": "impiccato", "t": time.time(), "parola": parola, "cat": cat, "usate": [], "vite": 7})
        return _stato_imp("Giochiamo all'impiccato! Categoria: " + cat + ". Dimmi una lettera.")
    if re.search(r"20 domande|venti domande", c):
        _g.update({"tipo": "venti", "t": time.time(), "storia": [], "n": 0})
        _mostra("20 DOMANDE", "Pensa a un animale, un oggetto o un personaggio famoso. Io faccio le domande: rispondi sì, no, forse. Sei pronto?",
                ["Sì", "No"], "domanda 0 di 20", tipo="venti")
        return "Giochiamo a 20 domande. Pensa a qualcosa (animale, oggetto o personaggio famoso) e non dirmelo. Quando sei pronto scrivi sì."
    if re.search(r"indovinell", c):
        return _nuovo_indovinello()
    m = re.search(r"quiz (?:su|di|sulla|sul|sullo|sui)\s+([a-z' ]{3,30})", c)
    return _nuovo_quiz(m.group(1) if m else "cultura generale")


def _nuovo_quiz(tema):
    r = _json(_ai('Crea un quiz in italiano di 5 domande a risposta multipla su: ' + tema + '. Rispondi SOLO con JSON: '
                  '{"d":[{"q":"domanda","o":["a","b","c"],"r":0}]} dove r e\' l\'indice (0-2) della risposta giusta. '
                  "Domande vere e verificabili, di difficolta' media.", "Vai.", 900))
    dom = (r or {}).get("d") if isinstance(r, dict) else None
    dom = [d for d in (dom or []) if isinstance(d, dict) and isinstance(d.get("o"), list) and len(d["o"]) == 3 and d.get("r") in (0, 1, 2)]
    if len(dom) < 3:
        return "Non riesco a preparare il quiz adesso. Riprova fra poco."
    _g.update({"tipo": "quiz", "t": time.time(), "dom": dom[:5], "i": 0, "punti": 0, "tema": tema})
    return _quiz_domanda("Quiz su " + tema + ". ")


def _quiz_domanda(prefisso=""):
    d = _g["dom"][_g["i"]]
    n, tot = _g["i"] + 1, len(_g["dom"])
    opz = [f"{'ABC'[k]}) {o}" for k, o in enumerate(d["o"])]
    _mostra("QUIZ · " + _g["tema"].upper(), d["q"], opz, f"domanda {n} di {tot} · punti {_g['punti']}", tipo="quiz")
    return f"{prefisso}Domanda {n}: {d['q']}\n" + "\n".join(opz)


def _quiz_risposta(c):
    d = _g["dom"][_g["i"]]
    giusta = d["r"]
    m = re.match(r"^\s*(?:la |risposta |opzione )?([abc123])\b", c)
    scelta = None
    if m:
        scelta = "abc123".index(m.group(1)) % 3
    else:
        migliori = [(difflib.SequenceMatcher(None, _norm(c), _norm(o)).ratio(), k) for k, o in enumerate(d["o"])]
        p, k = max(migliori)
        if p > 0.6 or any(_norm(o) in _norm(c) for o in d["o"]):
            scelta = k
    if scelta is None:
        return "Rispondi con A, B o C."
    if scelta == giusta:
        _g["punti"] += 1
        esito = "Esatto! "
    else:
        esito = f"No, era {'ABC'[giusta]}) {d['o'][giusta]}. "
    _g["i"] += 1
    _g["t"] = time.time()
    if _g["i"] >= len(_g["dom"]):
        p, tot = _g["punti"], len(_g["dom"])
        giudizio = "Perfetto!" if p == tot else "Bravo!" if p >= tot * 0.6 else "Alla prossima andrà meglio."
        _mostra("QUIZ FINITO", f"Punteggio: {p} su {tot}. {giudizio}", [], "", fine=True, tipo="quiz")
        _chiudi(False)
        return f"{esito}Quiz finito: {p} su {tot}. {giudizio} Vuoi un altro quiz?"
    return _quiz_domanda(esito + "\n")


def _nuovo_indovinello():
    r = _json(_ai('Inventa o ricorda un indovinello italiano classico con risposta di una sola parola. Rispondi SOLO con JSON: '
                  '{"q":"testo","a":"risposta","i":"un indizio"}', "Vai.", 200))
    if not r or not r.get("q") or not r.get("a"):
        return "Non mi viene nessun indovinello adesso. Riprova."
    _g.update({"tipo": "indovinello", "t": time.time(), "r": r, "tent": 0})
    _mostra("INDOVINELLO", r["q"], ["Indizio", "Mi arrendo"], "", tipo="indovinello")
    return f"Ecco l'indovinello: {r['q']}\n(Puoi dire «indizio» o «mi arrendo».)"


def _indovinello_risposta(c):
    r = _g["r"]
    if re.search(r"indizio|aiuto", c):
        return "Indizio: " + str(r.get("i", "pensa alle parole chiave del testo"))
    if re.search(r"mi arrendo|non lo so|soluzione", c):
        _chiudi()
        return f"La risposta era: {r['a']}. Ne vuoi un altro?"
    ris = _norm(r["a"])
    mio = _norm(re.sub(r"^(e |è |sono |la |il |lo |l )", "", c))
    if mio and (mio == ris or ris in mio.split() or difflib.SequenceMatcher(None, mio, ris).ratio() > 0.82):
        _chiudi()
        return f"Esatto, era «{r['a']}»! Ne vuoi un altro?"
    _g["tent"] += 1
    _g["t"] = time.time()
    return "No, riprova. Se vuoi, dì «indizio»." if _g["tent"] < 4 else "Ancora no. Puoi dire «indizio» o «mi arrendo»."


def _stato_imp(msg=""):
    p, usate = _g["parola"], _g["usate"]
    vis = " ".join(ch.upper() if ch in usate else "_" for ch in p)
    _mostra("IMPICCATO · " + _g["cat"].upper(), vis, [], f"vite {_g['vite']} · usate: {' '.join(x.upper() for x in usate) or '-'}", tipo="impiccato")
    return (msg + "\n" if msg else "") + vis + f"\nVite: {_g['vite']}"


def _imp_risposta(c):
    p = _g["parola"]
    t = _norm(c)
    t = re.sub(r"^(la lettera|lettera|provo con la|provo|la)\s+", "", t).strip()
    _g["t"] = time.time()
    if len(t) > 1:
        if t == p:
            _chiudi()
            return f"Esatto, la parola era {p.upper()}! Complimenti. Un'altra partita?"
        _g["vite"] -= 1
        esito = "Non è quella parola. "
    elif len(t) == 1 and t.isalpha():
        if t in _g["usate"]:
            return "Quella l'hai già detta."
        _g["usate"].append(t)
        if t in p:
            esito = "Presente! "
        else:
            _g["vite"] -= 1
            esito = "Non c'è. "
    else:
        return "Dimmi una lettera."
    if all(ch in _g["usate"] for ch in p):
        _chiudi()
        return f"Hai vinto! La parola era {p.upper()}. Un'altra partita?"
    if _g["vite"] <= 0:
        _chiudi()
        return f"Hai finito le vite. La parola era {p.upper()}. Rivincita?"
    return _stato_imp(esito.strip())


PROMPT_20 = ("Giochi a 20 domande: l'utente ha pensato a un animale, oggetto o personaggio famoso. Tu fai UNA domanda alla volta a cui si risponde "
             "sì/no/forse, in italiano, breve. Dopo almeno 8 risposte, se sei abbastanza sicuro, invece di una domanda scrivi esattamente "
             "'Penso sia: <cosa>?'. Non ripetere domande. Non scrivere altro.")


def _venti_risposta(c):
    _g["t"] = time.time()
    if re.search(r"hai indovinato|esatto|bravo|giusto|s[iì] [eè] (quello|questo)", c) and _g["n"] > 0 and _g["storia"] and "Penso sia" in _g["storia"][-1]["content"]:
        _chiudi()
        return "Evviva! Ne facciamo un'altra?"
    _g["storia"].append({"role": "user", "content": c if _g["n"] else "Sono pronto, comincia."})
    r = motore.chiedi([{"role": "system", "content": PROMPT_20}] + _g["storia"][-40:], 80, contesto=False)[0]
    if not r:
        return "Mi sono perso, riproviamo fra poco."
    r = r.strip().split("\n")[0]
    _g["storia"].append({"role": "assistant", "content": r})
    _g["n"] += 1
    if _g["n"] > 20:
        _chiudi()
        return "Venti domande finite: hai vinto tu! Cos'era?"
    _mostra("20 DOMANDE", r, ["Sì", "No", "Forse"] if "Penso sia" not in r else ["Sì, hai indovinato", "No"], f"domanda {_g['n']} di 20", tipo="venti")
    return r


# ------------------------------------------------------------------ ingresso
def esegui(c):
    if attivo():
        if re.search(r"basta (giocare|col gioco|gioco)|esci dal gioco|smetti di giocare|fine (del )?gioco|non voglio pi[uù] giocare", c):
            _chiudi()
            return "Va bene, smettiamo di giocare."
        if re.search(R_GIOCO, c) and not re.search(r"^(a|b|c)$", c):
            _chiudi(False)
            return _avvia(c)
        t = _g["tipo"]
        if t == "quiz":
            return _quiz_risposta(c)
        if t == "indovinello":
            return _indovinello_risposta(c)
        if t == "impiccato":
            return _imp_risposta(c)
        if t == "venti":
            return _venti_risposta(c)
    if re.search(R_GIOCO, c):
        if re.search(r"^(giochiamo|gioco|giocare)$|(giochiamo|vuoi giocare|facciamo un gioco)\s*$", c):
            return ("A cosa giochiamo? Posso fare un quiz, un indovinello, 20 domande oppure l'impiccato.")
        return _avvia(c)
    if re.search(R_FILM, c):
        return _film(c)
    return _storia(c)
