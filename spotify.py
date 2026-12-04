"""Controllo di Spotify tramite la sua API ufficiale (serve Premium)."""
import base64
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import base

FILE = base.DATI / "spotify.json"
API = "https://api.spotify.com/v1"
_blocco = threading.Lock()


class SpotifyErrore(Exception):
    pass


def collegato():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        return bool(d.get("refresh_token") and d.get("client_id"))
    except Exception:
        return False


def _leggi():
    for i in range(4):  # il file puo' essere in scrittura in quel momento (rinnovo del token)
        try:
            return json.loads(FILE.read_text(encoding="utf-8"))
        except ValueError:
            if i == 3:
                raise
            time.sleep(0.2)


def _token():
    with _blocco:
        d = _leggi()
        if d.get("access_token") and d.get("scadenza", 0) > time.time() + 60:
            return d["access_token"]
        corpo = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": d["refresh_token"],
                                        "client_id": d["client_id"]}).encode()
        req = urllib.request.Request("https://accounts.spotify.com/api/token", data=corpo,
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                n = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise SpotifyErrore("Spotify non mi riconosce piu'. Rifai il collegamento con spotify_login.") from e
        d["access_token"] = n["access_token"]
        d["scadenza"] = time.time() + int(n.get("expires_in", 3600))
        if n.get("refresh_token"):
            d["refresh_token"] = n["refresh_token"]
        FILE.write_text(json.dumps(d), encoding="utf-8")
        return d["access_token"]


def _api(metodo, percorso, query=None, corpo=None):
    url = API + percorso + ("?" + urllib.parse.urlencode(query) if query else "")
    dati = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dati, method=metodo, headers={
        "Authorization": "Bearer " + _token(), "Content-Type": "application/json", "User-Agent": "Jarvis/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            t = r.read().decode()
            try:
                return json.loads(t) if t.strip() else {}
            except ValueError:
                return {}  # risposta non JSON (succede con alcuni comandi): il comando e' comunque andato a buon fine
    except urllib.error.HTTPError as e:
        testo = e.read().decode(errors="replace")
        if e.code == 404 and "NO_ACTIVE_DEVICE" in testo.upper() or e.code == 404 and percorso.startswith("/me/player"):
            raise SpotifyErrore("nessun_dispositivo") from e
        if e.code == 403 and "scope" in testo.lower():
            raise SpotifyErrore("Mancano dei permessi Spotify: chiudi Jarvis e rifai il collegamento con spotify_login (ti serve una volta sola).") from e
        if e.code == 403:
            raise SpotifyErrore("Spotify rifiuta il comando. Serve un account Premium attivo.") from e
        if e.code == 429:
            raise SpotifyErrore("Spotify mi dice di rallentare. Riprova fra poco.") from e
        raise SpotifyErrore(f"Errore Spotify {e.code}.") from e


_dev = {"id": None}


def imposta_dispositivo(identificativo):
    """Il lettore dentro la finestra di Jarvis dice qui il proprio id."""
    _dev["id"] = identificativo


def token_sdk():
    return _token()


def scopes_ok():
    try:
        return "streaming" in _leggi().get("scope", "")
    except Exception:
        return False


def ha_scope(nome):
    try:
        return nome in _leggi().get("scope", "").split()
    except Exception:
        return False


def _id_jarvis(attesa=12):
    """Id del lettore 'Jarvis' (quello nella nostra finestra). Aspetta che si colleghi."""
    fine = time.time() + attesa
    while True:
        if _dev["id"]:
            return _dev["id"]
        try:
            for x in _api("GET", "/me/player/devices").get("devices", []):
                if x.get("name") == "Jarvis":
                    _dev["id"] = x["id"]
                    return x["id"]
        except SpotifyErrore:
            pass
        if time.time() > fine:
            raise SpotifyErrore("Il lettore di Jarvis non e' ancora pronto. Riprova fra qualche secondo.")
        time.sleep(1.5)


def _con_dispositivo(metodo, percorso, query=None, corpo=None):
    q = dict(query or {})
    q["device_id"] = _id_jarvis()
    try:
        return _api(metodo, percorso, q, corpo)
    except SpotifyErrore as e:
        if str(e) != "nessun_dispositivo":
            raise
        _dev["id"] = None  # l'id era vecchio: lo cerco di nuovo
        q["device_id"] = _id_jarvis()
        return _api(metodo, percorso, q, corpo)


def cerca(testo, tipi, limite=5):
    r = _api("GET", "/search", {"q": testo, "type": ",".join(tipi), "limit": limite, "market": "IT"})
    out = {}
    for t in tipi:
        out[t] = [x for x in (r.get(t + "s", {}).get("items") or []) if x]
    return out


def riproduci(uri):
    corpo = {"uris": [uri]} if uri.startswith("spotify:track:") else {"context_uri": uri}
    _con_dispositivo("PUT", "/me/player/play", corpo=corpo)


def in_coda(uri):
    _con_dispositivo("POST", "/me/player/queue", {"uri": uri})


def pausa():
    _con_dispositivo("PUT", "/me/player/pause")


def riprendi():
    _con_dispositivo("PUT", "/me/player/play")


def avanti():
    _con_dispositivo("POST", "/me/player/next")


def indietro():
    _con_dispositivo("POST", "/me/player/previous")


def volume(percento):
    _con_dispositivo("PUT", "/me/player/volume", {"volume_percent": max(0, min(100, int(percento)))})


def stato():
    try:
        return _api("GET", "/me/player") or {}
    except SpotifyErrore:
        return {}


def in_riproduzione():
    s = stato()
    it = s.get("item")
    if not it:
        return None
    artisti = ", ".join(a["name"] for a in it.get("artists", []))
    return it.get("name", "?"), artisti, bool(s.get("is_playing"))


# ---------------- funzioni aggiuntive (ENTERTAINMENT) ----------------
def playlist_utente(limite=200):
    """Le playlist dell'utente, con in cima i 'Brani che ti piacciono' (che per Spotify non sono una playlist)."""
    if not ha_scope("playlist-read-private"):
        raise SpotifyErrore("Per vedere le tue playlist chiudi Jarvis e rifai il collegamento con spotify_login (una volta sola).")
    out, offset = [], 0
    while offset < limite:
        r = _api("GET", "/me/playlists", {"limit": 50, "offset": offset})
        for x in r.get("items", []):
            if not x:
                continue
            imgs = x.get("images") or []
            out.append({"nome": x.get("name", "?"), "uri": x.get("uri"), "id": x.get("id"), "img": imgs[-1]["url"] if imgs else "",
                        "n": (x.get("items") if isinstance(x.get("items"), dict) else x.get("tracks") or {}).get("total")})
        if not r.get("next"):
            break
        offset += 50
    if ha_scope("user-library-read"):
        try:
            tot = _api("GET", "/me/tracks", {"limit": 1}).get("total")
        except SpotifyErrore:
            tot = None
        out.insert(0, {"nome": "Brani che ti piacciono", "uri": "__liked", "id": "__liked", "img": "", "n": tot})
    return out


def casuale(attivo):
    _con_dispositivo("PUT", "/me/player/shuffle", {"state": "true" if attivo else "false"})


def ripeti(modo):
    """modo: off, track, context"""
    _con_dispositivo("PUT", "/me/player/repeat", {"state": modo if modo in ("off", "track", "context") else "off"})


def brano_corrente():
    s = stato()
    it = s.get("item")
    if not it:
        return None
    return {"id": it.get("id"), "uri": it.get("uri"), "nome": it.get("name", "?"), "artisti": ", ".join(a["name"] for a in it.get("artists", []))}


def mi_piace():
    b = brano_corrente()
    if not b:
        raise SpotifyErrore("Adesso non sta suonando niente.")
    if not ha_scope("user-library-modify"):
        raise SpotifyErrore("Per salvare i brani chiudi Jarvis e rifai il collegamento con spotify_login (una volta sola).")
    _api("PUT", "/me/tracks", corpo={"ids": [b["id"]]})
    return b


def aggiungi_a_playlist(playlist_id, uri):
    if not ha_scope("playlist-modify-private"):
        raise SpotifyErrore("Per modificare le playlist chiudi Jarvis e rifai il collegamento con spotify_login (una volta sola).")
    try:
        _api("POST", f"/playlists/{playlist_id}/items", corpo={"uris": [uri]})
    except SpotifyErrore:
        _api("POST", f"/playlists/{playlist_id}/tracks", corpo={"uris": [uri]})


def tracce_playlist(playlist_id, massimo=1000):
    """Brani di una playlist: [{nome, uri, sotto, img, durata}]. Spotify permette solo le playlist tue o condivise con te."""
    if playlist_id == "__liked":
        return _tracce_liked(massimo)
    if not ha_scope("playlist-read-private"):
        raise SpotifyErrore("Per vedere i brani chiudi Jarvis e rifai il collegamento con spotify_login (una volta sola).")
    out, offset = [], 0
    while offset < massimo:
        r = None
        for percorso in (f"/playlists/{playlist_id}/items", f"/playlists/{playlist_id}/tracks"):
            try:
                r = _api("GET", percorso, {"limit": 50, "offset": offset, "market": "IT"})
                break
            except SpotifyErrore as e:
                ultimo = e
        if r is None:
            if offset:
                break
            raise SpotifyErrore("Spotify non mi lascia leggere i brani di questa playlist (di solito succede con quelle di altri utenti). Puoi comunque avviarla.") from ultimo
        for e in r.get("items", []):
            t = (e or {}).get("item") or (e or {}).get("track")
            if not t or t.get("type", "track") != "track" or not t.get("uri"):
                continue
            out.append(_riga(t))
        if not r.get("next"):
            break
        offset += 50
    return out


def _riga(t):
    imgs = (t.get("album") or {}).get("images") or []
    return {"nome": t.get("name", "?"), "uri": t["uri"], "sotto": ", ".join(a["name"] for a in t.get("artists", [])),
            "img": imgs[-1]["url"] if imgs else "", "durata": int(t.get("duration_ms", 0) / 1000)}


def _tracce_liked(massimo=1000):
    if not ha_scope("user-library-read"):
        raise SpotifyErrore("Per vedere i brani che ti piacciono chiudi Jarvis e rifai il collegamento con spotify_login (una volta sola).")
    out, offset = [], 0
    while offset < massimo:
        r = _api("GET", "/me/tracks", {"limit": 50, "offset": offset, "market": "IT"})
        for e in r.get("items", []):
            t = (e or {}).get("track")
            if t and t.get("uri"):
                out.append(_riga(t))
        if not r.get("next"):
            break
        offset += 50
    return out


def riproduci_in(contesto, brano=None):
    """Avvia la playlist (o i brani che ti piacciono) a partire da un brano preciso."""
    if contesto == "__liked":
        try:
            me = _api("GET", "/me").get("id")
            corpo = {"context_uri": f"spotify:user:{me}:collection"}
            if brano:
                corpo["offset"] = {"uri": brano}
            _con_dispositivo("PUT", "/me/player/play", corpo=corpo)
            return
        except SpotifyErrore:
            lista = [x["uri"] for x in _tracce_liked(300)]
            if brano and brano in lista:
                lista = lista[lista.index(brano):]
            _con_dispositivo("PUT", "/me/player/play", corpo={"uris": lista[:100]})
            return
    corpo = {"context_uri": contesto}
    if brano:
        corpo["offset"] = {"uri": brano}
    _con_dispositivo("PUT", "/me/player/play", corpo=corpo)
