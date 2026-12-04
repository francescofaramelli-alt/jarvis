import difflib
import os
import re
import webbrowser
from urllib.parse import quote

import base
import memoria
import motore
import spotify

NOME = "Musica"
INUTILI = (r"\b(riproduci|mettimi|metti|suona|suonami|fammi sentire|ascolta|su spotify|su youtube|spotify|youtube|"
           r"per favore|la canzone|canzone|brano|musica di|musica|la playlist|playlist|l'album|album|di|dei|il|lo|la|l')\b")
PAROLE = (r"\b(musica|canzone|brano|riproduci|metti|mettimi|ascolta|suona|suonami|spotify|youtube|"
          r"pausa|riprendi|prossim[ao]|successiv[ao]|precedente|volume|sta suonando|salta)\b"
          r"|\b(in coda|alla coda|accoda|accodami)\b|ordine casuale|riproduzione casuale|\bshuffle\b|ripeti (questo|questa|il brano|la canzone|la playlist|in loop)|non ripetere"
          r"|(musica|canzone|brano|playlist|questa|questo)\W+(\w+\W+)?(fa|fanno) schifo|che schifo di (musica|canzone|brano)|non sopporto (questa|questo|la musica|la canzone)|mi ha stufato (questa|questo|la musica|la canzone)|(preferisco|preferirei|mi piace di più|mi piace più) (il |la |lo |l')?(rock|metal|pop|jazz|classica|rap|trap|dance|elettronica|blues|reggae|country|punk|indie|lofi|lo-fi|techno|house|soul|funk|disco|cantautori|italiana|latina|hip hop)\b"
          r"|non mi piace( più)?( questa| questo| il brano| la canzone| la musica)?|cambia (canzone|brano|musica)|un'altra (canzone|musica)|altra canzone"
          r"|mi piace (questa|questo|il brano|la canzone)|salva (questa|questo|il brano|la canzone)"
          r"|aggiungi (questa|questo|il brano|la canzone)( canzone| brano)? (a|alla|nella) |quella canzone che|la canzone che (fa|dice|dicono)"
          r"|\b(info|informazioni|curiosit[aà]|significato)\b.{0,14}\b(brano|canzone)\b|(ho bisogno di|mi serve) (concentrar|rilassar|calmar|dormire|musica|energia)"
          r"|di cosa parla (questa|il brano|la canzone)|chi canta (questa|questo)")


def riconosce(c):
    return re.search(PAROLE, c) is not None


def _norm_acc(t):
    return t.lower().replace("più", "piu").replace("è", "e")


def _norm(t):
    return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()


UMORI = [
    (r"roman|amore|cena a lume", "romantic songs amore", "per un momento romantico"),
    (r"concentr|studi|lavor|focus", "focus concentrazione musica strumentale", "per concentrarti"),
    (r"rilass|calm|tranquill|stress", "relax musica rilassante", "per rilassarti"),
    (r"dorm|nanna|sonno", "musica per dormire", "per dormire"),
    (r"cucin|cena|pranzo", "cooking dinner musica italiana", "per cucinare"),
    (r"allen|palestra|corsa|correre|workout|energia|carica", "workout energia", "per allenarti"),
    (r"fest|ballar|party", "party hits", "per fare festa"),
    (r"guid|viagg|strada", "road trip", "per il viaggio"),
    (r"pulire|pulizie|ordinare", "musica allegra pulizie", "per le pulizie"),
    (r"triste|malinconi|pioggia", "sad songs malinconia", "per un momento malinconico"),
    (r"felic|allegr|buon ?umore|sorrid", "felicità allegria hits", "per l'allegria"),
    (r"leggere|lettura", "musica per leggere", "per leggere"),
]


def _umore(c):
    m = re.search(r"(musica|playlist|qualcosa|canzoni|brani)\s+(per|da)\s+(.+)$", c) or re.search(r"ho bisogno di (.+)$", c) \
        or re.search(r"mi serve (?:musica )?(?:per )?(.+)$", c)
    if not m:
        return None
    testo = m.group(m.lastindex).strip()
    for rx, query, frase in UMORI:
        if re.search(rx, testo):
            return query, frase
    # umore non in elenco: chiedo all'AI una breve ricerca di playlist
    r, _ = motore.chiedi([{"role": "system", "content": "Rispondi SOLO con 2-4 parole da cercare su Spotify per trovare una playlist adatta. Niente altro."},
                          {"role": "user", "content": "Situazione: " + testo}], 30, contesto=False)
    q = (r or "").strip().strip('".').split("\n")[0][:60]
    return (q, "per " + testo) if q else None


def _cambiato():
    """Dice alla finestra di aggiornare playlist e brani salvati."""
    try:
        import eventi
        eventi.emetti("musica_cambiata")
    except Exception:
        pass


def _casuale_ripeti(c):
    if re.search(r"non ripetere|ripetizione (off|spenta)|senza ripet", c):
        spotify.ripeti("off")
        return "Ripetizione disattivata."
    if re.search(r"ripeti (questo|questa|il brano|la canzone|in loop)|ripetizione (del )?brano", c):
        spotify.ripeti("track")
        return "Ripeto questo brano in loop."
    if re.search(r"ripeti la playlist", c):
        spotify.ripeti("context")
        return "Ripeto la playlist."
    spento = re.search(r"(disattiva|spegni|togli|senza|non).{0,15}(casual|shuffle)", c)
    spotify.casuale(not spento)
    return "Ordine casuale disattivato." if spento else "Ordine casuale attivato."


def _aggiungi_playlist(c):
    nome = re.sub(r"^.*?(?:aggiungi (?:questa|questo|il brano|la canzone)(?: canzone| brano)?) (?:a|alla|nella) (?:la )?(?:playlist )?", "", c).strip()
    if not nome or nome == c:
        return "A quale playlist la aggiungo?"
    b = spotify.brano_corrente()
    if not b:
        return "Adesso non sta suonando niente."
    mie = spotify.playlist_utente(50)
    if not mie:
        return "Non trovo playlist tue."
    miglior = max(mie, key=lambda x: difflib.SequenceMatcher(None, _norm(x["nome"]), _norm(nome)).ratio() + (0.4 if _norm(nome) in _norm(x["nome"]) else 0))
    if difflib.SequenceMatcher(None, _norm(miglior["nome"]), _norm(nome)).ratio() < 0.45 and _norm(nome) not in _norm(miglior["nome"]):
        return f"Non trovo una tua playlist chiamata {nome}."
    spotify.aggiungi_a_playlist(miglior["id"], b["uri"])
    _cambiato()
    return f"Ho aggiunto {b['nome']} alla playlist {miglior['nome']}."


def indovina(descrizione):
    """Chiede all'AI quale brano e' (titolo | artista). Restituisce (titolo, artista) o None."""
    r, _ = motore.chiedi([
        {"role": "system", "content": "Sei un esperto di musica. L'utente descrive una canzone dal testo o dalla melodia. "
         "Rispondi SOLO nel formato: Titolo | Artista. Se non lo sai davvero rispondi: NON LO SO."},
        {"role": "user", "content": descrizione}], 60)
    if not r or "NON LO SO" in r.upper() or "|" not in r:
        return None
    t, a = [x.strip(" \"'.*") for x in r.split("|", 1)]
    return (t, a) if t and a else None


def _trova_canzone(c):
    m = re.search(r"(?:quella canzone che|la canzone che|canzone che)\s+(.+)$", c)
    descr = (m.group(1) if m else c).strip()
    g = indovina(descr)
    if not g:
        return "Non riesco a capire quale sia. Prova a dirmi qualche parola in più del testo."
    r = spotify.cerca(f"{g[0]} {g[1]}", ["track"], 3)["track"]
    if not r:
        return f"Credo sia {g[0]} di {g[1]}, ma non la trovo su Spotify."
    spotify.riproduci(r[0]["uri"])
    return f"Credo sia {r[0]['name']}, di {r[0]['artists'][0]['name']}. La metto."


def info_brano(nome=None, artista=None):
    """Breve scheda del brano (artista, significato in sintesi, curiosita'): mai il testo."""
    if not nome:
        b = spotify.brano_corrente()
        if not b:
            return "Adesso non sta suonando niente."
        nome, artista = b["nome"], b["artisti"]
    r, _ = motore.chiedi([
        {"role": "system", "content": "Scrivi in italiano una scheda breve (max 110 parole) su un brano musicale: chi e' l'artista, "
         "di cosa parla in sintesi con parole tue, e 1-2 curiosita' certe. NON riportare mai parti del testo. Niente markdown, niente asterischi. "
         "Se non conosci il brano dillo onestamente, senza inventare."},
        {"role": "user", "content": f"Brano: {nome}. Artista: {artista}."}], 800)
    if not r:
        return "Adesso non riesco a recuperare informazioni."
    r = re.sub(r"[*#_`]+", "", r).strip()
    try:
        import eventi
        eventi.emetti("brano_info", testo=r, brano=nome)
    except Exception:
        pass
    return r


def _umore_play(query, frase):
    r = spotify.cerca(query, ["playlist"], 5)["playlist"]
    if not r:
        return "Non ho trovato una playlist adatta."
    spotify.riproduci(r[0]["uri"])
    return f"Metto {r[0]['name']}, {frase}."


_GENERI = r"(rock|metal|pop|jazz|classica|rap|trap|dance|elettronica|blues|reggae|country|punk|indie|lofi|lo-fi|techno|house|soul|funk|disco|cantautori|italiana|latina|hip hop)"
_NO = r"fa schifo|fanno schifo|che schifo|non sopporto|mi ha stufato|non mi piace|odio|brutta|basta con"


def _gusto(c):
    """Frasi come 'mi fa schifo questa musica, preferisco il rock': tolgo il brano, ricordo il gusto e metto qualcosa che gli piace."""
    prefer = re.search(r"(?:preferisco|preferirei|mi piace di piu|mi piace piu)\s+(?:il |la |lo |l'|del |della |un po' di )?" + _GENERI + r"\b", c)
    no = re.search(_NO, c)
    if not (no or prefer):
        return None
    if not prefer and not re.search(r"musica|canzone|brano|questa|questo|quella|quello", c):
        return None
    try:
        cur = spotify.in_riproduzione()
    except Exception:
        cur = None
    if no and cur:
        memoria.aggiungi("Non gli piace " + cur[1])
    if prefer:
        g = prefer.group(1)
        memoria.aggiungi("Gli piace la musica " + g)
        memoria.osserva("musica", g, 3)
        return _umore_play(g + " hits", "nel tuo genere")
    # nessun genere detto: uso i gusti che conosco
    d = memoria._leggi(memoria.ABIT, {}).get("musica") or {}
    top = [k for k, v in sorted(d.items(), key=lambda x: -x[1]) if v >= 2]
    if top:
        return _umore_play(top[0], "perche' so che ti piace")
    spotify.avanti()
    return "Va bene, cambio brano."


def _spotify(c):
    try:
        g = _gusto(_norm_acc(c))
        if g:
            return g
        if re.search(r"\b(in coda|alla coda|accoda|accodami)\b", c):
            return _coda(c)
        if re.search(r"ordine casuale|\bshuffle\b|casuale|non ripetere|ripeti (questo|questa|il brano|la canzone|la playlist|in loop)", c):
            return _casuale_ripeti(c)
        if re.search(r"non mi piace|cambia (canzone|brano|musica)|un'altra (canzone|musica)|altra canzone", c):
            spotify.avanti()
            return "Va bene, cambio brano."
        if re.search(r"mi piace (questa|questo|il brano|la canzone)|salva (questa|questo|il brano|la canzone)", c):
            b = spotify.mi_piace()
            _cambiato()
            return f"Ho salvato {b['nome']} tra i brani che ti piacciono."
        if re.search(r"aggiungi (questa|questo|il brano|la canzone)( canzone| brano)? (a|alla|nella) ", c):
            return _aggiungi_playlist(c)
        if re.search(r"quella canzone che|la canzone che (fa|dice|dicono)", c):
            return _trova_canzone(c)
        if re.search(r"\b(info|informazioni|curiosit[aà]|significato)\b.{0,14}\b(brano|canzone)\b|di cosa parla|chi canta", c):
            return info_brano()
        um = _umore(c) if re.search(r"(musica|playlist|qualcosa|canzoni|brani) (per|da) |ho bisogno di|mi serve", c) else None
        if um:
            return _umore_play(*um)
        if re.search(r"\bpausa\b|ferma la musica|ferma spotify|zitta la musica|spegni la musica", c):
            _comando(spotify.pausa, 0xB3)
            return "Messa in pausa."
        if re.search(r"\briprendi\b|continua (la )?(musica|canzone)|fai ripartire", c):
            _comando(spotify.riprendi, 0xB3)
            return "Riprendo."
        if re.search(r"prossim[ao]|successiv[ao]|\bsalta\b", c):
            _comando(spotify.avanti, 0xB0)
            return "Passo al prossimo brano."
        if re.search(r"precedente|torna indietro", c):
            _comando(spotify.indietro, 0xB1)
            return "Torno al brano precedente."
        if re.search(r"sta suonando|che (canzone|musica|brano)", c):
            r = spotify.in_riproduzione()
            if not r:
                return "Adesso non sta suonando niente."
            nome, artisti, attivo = r
            return f"{'Sta suonando' if attivo else 'In pausa c e'} {nome}, di {artisti}."
        if "volume" in c:
            n = re.search(r"(\d{1,3})", c)
            if n:
                v = int(n.group(1))
            elif re.search(r"massimo", c):
                v = 100
            elif re.search(r"minimo", c):
                v = 10
            else:
                s = spotify.stato()
                att = (s.get("device") or {}).get("volume_percent", 50)
                v = att + (15 if re.search(r"alza|aumenta|pi[uù]", c) else -15)
            v = max(0, min(100, v))
            spotify.volume(v)
            return f"Volume al {v} per cento."
        return _riproduci(c)
    except spotify.SpotifyErrore as e:
        return str(e) if str(e) != "nessun_dispositivo" else "Non trovo nessun dispositivo Spotify acceso."


def _coda(c):
    q = re.sub(r"\b(aggiungi|aggiungimi|metti|mettimi|accoda|accodami|in coda|alla coda|la canzone|il brano|la|il|lo|canzone|brano|di|per favore|dopo|a seguire)\b", " ", c)
    q = re.sub(r"\s+", " ", q).strip()
    if not q:
        return "Quale brano vuoi mettere in coda?"
    r = spotify.cerca(q, ["track"])["track"]
    if not r:
        return f"Non ho trovato {q} su Spotify."
    try:
        spotify.in_coda(r[0]["uri"])
    except Exception as e:
        return "Non riesco ad aggiungerlo alla coda: serve Spotify acceso."
    return f"Ho messo in coda {r[0]['name']}, di {r[0]['artists'][0]['name']}."


def _riproduci(c):
    ricerca = re.sub(INUTILI, " ", c)
    ricerca = re.sub(r"\s+", " ", ricerca).strip()
    if not ricerca:
        ricerca = "musica rilassante"
    else:
        memoria.osserva("musica", ricerca)
        c += " playlist"
    if "playlist" in c or ("musica" in c and not re.search(r"\b(canzone|brano)\b", c)):
        r = spotify.cerca(ricerca, ["playlist"])["playlist"]
        if r:
            spotify.riproduci(r[0]["uri"])
            return f"Metto la playlist {r[0]['name']}."
    if "album" in c:
        r = spotify.cerca(ricerca, ["album"])["album"]
        if r:
            spotify.riproduci(r[0]["uri"])
            return f"Metto l'album {r[0]['name']}, di {r[0]['artists'][0]['name']}."
    r = spotify.cerca(ricerca, ["track", "artist"])
    artisti, brani = r["artist"], r["track"]
    solo_brano = re.search(r"\b(canzone|brano)\b", c) is not None
    if artisti and not solo_brano and difflib.SequenceMatcher(None, _norm(artisti[0]["name"]), _norm(ricerca)).ratio() >= 0.8:
        spotify.riproduci(artisti[0]["uri"])
        memoria.osserva("musica", artisti[0]["name"])
        return f"Metto {artisti[0]['name']}."
    if brani:
        spotify.riproduci(brani[0]["uri"])
        memoria.osserva("musica", brani[0]["artists"][0]["name"])
        return f"Metto {brani[0]['name']}, di {brani[0]['artists'][0]['name']}."
    return f"Non ho trovato {ricerca} su Spotify."


def _comando(funzione, tasto):
    """Comando a Spotify; se non risponde (nessun dispositivo, rete, errore) uso il tasto multimediale di Windows: vale per qualunque player, anche YouTube nel browser."""
    try:
        funzione()
        return
    except Exception as e:
        print("(spotify:", str(e)[:80], "-> tasto multimediale)")
    try:
        import ctypes
        u = ctypes.windll.user32
        u.keybd_event(tasto, 0, 1, 0)
        u.keybd_event(tasto, 0, 3, 0)
    except Exception as e:
        raise RuntimeError("non riesco a comandare la musica") from e


def esegui(c):
    if "youtube" not in c and (spotify.collegato() and (base.CONFIG.get("musica") == "spotify" or "spotify" in c)):
        return _spotify(c)
    ricerca = re.sub(INUTILI, " ", c)
    ricerca = re.sub(r"\s+", " ", ricerca).strip()
    if not ricerca:
        ricerca = "musica rilassante"
    usa_spotify = "spotify" in c or (base.CONFIG.get("musica") == "spotify" and "youtube" not in c)
    if usa_spotify:
        try:
            os.startfile("spotify:search:" + quote(ricerca))
            return f"Cerco {ricerca} su Spotify."
        except Exception:
            return "Non riesco ad aprire Spotify. È installato?"
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote(ricerca))
    return f"Cerco {ricerca} su YouTube."
