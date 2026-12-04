"""Jarvis: app con finestra e icona nell'area di notifica."""
import json
import os
from pathlib import Path
import queue
import re
import socket
import sys
import threading
import time
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Versione installata per altri utenti: i dati personali stanno in %APPDATA%\Jarvis, fuori dal programma
if os.path.exists(os.path.join(BASE_DIR, "installato.flag")) and not os.environ.get("JARVIS_CASA"):
    os.environ["JARVIS_CASA"] = os.path.join(os.environ.get("APPDATA") or BASE_DIR, "Jarvis")

# Senza finestra nera (pyw) i messaggi vanno in un file di registro
if sys.stdout is None or "pythonw" in os.path.basename(sys.executable).lower():
    _casa = os.environ.get("JARVIS_CASA") or BASE_DIR
    os.makedirs(os.path.join(_casa, "dati"), exist_ok=True)
    _percorso_log = os.path.join(_casa, "dati", "app.log")
    try:
        if os.path.getsize(_percorso_log) > 2_000_000:  # il registro non cresce all'infinito: tengo l'ultimo
            os.replace(_percorso_log, _percorso_log + ".vecchio")
    except OSError:
        pass
    _registro = open(_percorso_log, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _registro

# Una sola copia di Jarvis alla volta (altrimenti due microfoni in ascolto)
_blocco_istanza = socket.socket()
try:
    _blocco_istanza.bind(("127.0.0.1", 47653))
except OSError:
    print("Jarvis e' gia' in esecuzione.")
    try:
        import barra as _b
        _b.mostra_esistente()
    except Exception:
        pass
    sys.exit(0)

import pystray
import webview
from PIL import Image, ImageDraw

# la musica deve partire anche senza un clic sulla finestra
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required")

import eventi
import memoria as _memoria
import jarvis
import live
import spotify
import base
import impostazioni
import wa_ponte
import sfera
import rapida
import telefono as _telefono
from agenti import ricerca as _ricerca, babel as _babel, briefing as _briefing, codex as _codex, musica as _musica, video as _video, foto as _foto, atlas as _atlas
from voce import STATO

UI = os.path.join(BASE_DIR, "ui", "index.html")
NASCOSTO = "--nascosto" in sys.argv
coda = queue.Queue()
finestra = None
icona = None
_avvisato = {"fatto": False}


_contaerr = {"n": 0}

class Api:
    """Funzioni che la pagina puo' chiamare."""

    def invia(self, testo):
        testo = (testo or "").strip()
        if not testo:
            return
        if re.fullmatch(jarvis.STOP, testo.lower()):
            STATO["interrompi"] = True
        else:
            coda.put(testo)

    def apri(self, indirizzo):
        import webbrowser
        if isinstance(indirizzo, str) and indirizzo.startswith(("https://", "http://")):
            webbrowser.open(indirizzo)

    # ---- ORACLE: ricerca ----
    # ---------------- POCKET (telefono) ----------------
    def pocket_scrivi(self, istruzione, destinatario=""):
        def f():
            import motore
            r, _ = motore.chiedi([{"role": "system", "content": "Scrivi un'email in italiano, chiara e cortese, in base alla richiesta. Firmati con il mio nome se lo conosci dalla memoria. "
                                   "Rispondi SOLO con un oggetto JSON {\"oggetto\": \"...\", \"testo\": \"...\"} senza altro testo."},
                                  {"role": "user", "content": (("Destinatario: " + str(destinatario)[:120] + "\n") if destinatario else "") + str(istruzione)[:800]}], 500)
            if not r:
                raise RuntimeError("Nessuna intelligenza disponibile adesso.")
            import json as _j, re as _r
            m = _r.search(r"\{.*\}", r, _r.S)
            try:
                o = _j.loads(m.group(0)) if m else {}
            except Exception:
                o = {}
            return {"oggetto": str(o.get("oggetto", ""))[:150], "testo": str(o.get("testo") or r).strip()[:4000]}
        return self._m(f)

    # ---------------- TELEFONO ----------------
    def telefono_stato(self):
        return self._m(_telefono.stato)

    def telefono_attiva(self, si):
        return self._m(_telefono.attiva, bool(si))

    def telefono_codice(self):
        return self._m(lambda: (_telefono.nuovo_codice(), _telefono.stato())[1])

    def telefono_revoca(self, i):
        return self._m(_telefono.revoca, str(i)[:20])

    def oracle_cerca(self, domanda, notizie=False):
        return self._m(lambda: _ricerca.cerca(str(domanda), bool(notizie)))

    def oracle_segui(self, domanda):
        return self._m(lambda: _ricerca.segui(str(domanda)))

    def oracle_nuova(self):
        return self._m(_ricerca.nuova_sessione)

    def oracle_approfondisci(self, argomento):
        return self._m(lambda: _ricerca.approfondisci(str(argomento)))

    def oracle_verifica(self, testo):
        return self._m(lambda: _ricerca.verifica(str(testo)))

    def oracle_wiki_cerca(self, q):
        return self._m(lambda: _ricerca.wiki_cerca(str(q)))

    def oracle_wiki_scheda(self, titolo):
        return self._m(lambda: _ricerca.wiki_scheda(str(titolo)))

    def oracle_immagini(self, q):
        return self._m(lambda: _ricerca.immagini(str(q)[:120]))

    def oracle_video(self, q):
        return self._m(lambda: _ricerca.video(str(q)[:120]))

    def oracle_categorie(self):
        return self._m(lambda: [[k, v[1]] for k, v in _ricerca.CATEGORIE.items()])

    def oracle_luoghi(self, cosa, raggio=3000, lat=None, lon=None):
        return self._m(lambda: _ricerca.luoghi(str(cosa)[:60], raggio, lat, lon))

    def oracle_storia(self):
        return self._m(_ricerca.storia)

    def oracle_storia_togli(self, i):
        return self._m(lambda: _ricerca.storia_togli(i))

    def oracle_storia_svuota(self):
        return self._m(_ricerca.storia_svuota)

    def oracle_nota(self, i):
        return self._m(lambda: _ricerca.salva_come_nota(i))

    # ---- BABEL: lingue e calcoli ----
    def babel_lingue(self):
        return self._m(_babel.lingue)

    def babel_traduci(self, testo, a, da="auto"):
        return self._m(lambda: _babel.traduci_testo(str(testo), str(a), str(da)))

    def babel_leggi(self, testo, a):
        return self._m(lambda: _babel.pronuncia_testo(str(testo), str(a)))

    def babel_preferiti(self):
        return self._m(_babel.preferiti)

    def babel_preferito(self, da, a, testo, tradotto):
        return self._m(lambda: _babel.preferito_alterna(str(da), str(a), str(testo), str(tradotto)))

    def babel_interprete_stato(self):
        return self._m(_babel.interprete_stato)

    def babel_interprete_avvia(self, lingua):
        return self._m(lambda: _babel.interprete_avvia(str(lingua)))

    def babel_interprete_ferma(self):
        return self._m(_babel.interprete_ferma)

    def babel_calcola(self, espressione):
        return self._m(lambda: _babel.calcola(str(espressione)))

    def babel_conto(self, tipo, valori):
        return self._m(lambda: _babel.conto(str(tipo), valori if isinstance(valori, dict) else {}))

    def babel_unita(self):
        return self._m(_babel.unita)

    def babel_converti(self, grandezza, valore, da, a):
        return self._m(lambda: _babel.converti_unita(str(grandezza), valore, str(da), str(a)))

    def babel_parola(self, parola, tipo, lingua):
        return self._m(lambda: _babel.dizionario(str(parola), str(tipo), str(lingua)))

    def babel_frasi_categorie(self):
        return self._m(_babel.frasi_categorie)

    def babel_frasi(self, categoria, lingua):
        return self._m(lambda: _babel.frasi(str(categoria), str(lingua)))

    def babel_date(self, tipo, valori):
        return self._m(lambda: _babel.date_calcola(str(tipo), valori if isinstance(valori, dict) else {}))

    def babel_fusi(self, quando, da):
        return self._m(lambda: _babel.fusi(quando or None, str(da or "Roma")))

    def babel_storia(self):
        return self._m(_babel.storia)

    def babel_storia_svuota(self):
        return self._m(_babel.storia_svuota)

    # ---- AURORA: briefing ----
    def aurora_oggi(self, genere="mattino"):
        return self._m(lambda: _briefing.costruisci("sera" if genere == "sera" else "mattino"))

    def aurora_previsioni(self):
        return self._m(_briefing.previsioni)

    def aurora_config(self):
        return self._m(_briefing.config)

    def aurora_config_salva(self, cfg):
        return self._m(lambda: _briefing.config_salva(cfg if isinstance(cfg, dict) else {}))

    # ---- NEXUS: conversazione, memoria, personalita', cronologia ----
    def nexus_recenti(self):
        return self._m(lambda: _memoria.cronologia("", 40))

    def nexus_fatti(self):
        return self._m(_memoria.fatti)

    def nexus_fatto_aggiungi(self, testo):
        return self._m(lambda: _memoria.aggiungi(str(testo)[:300]))

    def nexus_fatto_modifica(self, i, testo):
        return self._m(lambda: _memoria.modifica_fatto(int(i), str(testo)[:300]))

    def nexus_fatto_togli(self, i):
        return self._m(lambda: _memoria.rimuovi_fatto(int(i)))

    def nexus_pers(self):
        return self._m(lambda: {"p": _memoria.personalita(), "toni": [[k, v[0]] for k, v in _memoria.TONI.items()],
                                "lunghezze": [[k, v[0]] for k, v in _memoria.LUNGHEZZE.items()], "riassunto": _memoria.riassunto()})

    def nexus_pers_salva(self, tono, lunghezza, chiamami, extra, impara="si"):
        return self._m(lambda: _memoria.personalita_salva(tono=tono, lunghezza=lunghezza, chiamami=chiamami, extra=extra, impara="no" if impara == "no" else "si"))

    def nexus_abitudini(self):
        return self._m(lambda: {"testo": _memoria.abitudini(1, 6)})

    def nexus_abitudini_azzera(self):
        return self._m(_memoria.abitudini_azzera)

    def nexus_storia(self, testo=""):
        return self._m(lambda: _memoria.cronologia(str(testo)[:80], 300))

    def nexus_esporta(self):
        return self._m(_memoria.esporta_cronologia)

    def nexus_cancella(self):
        return self._m(_memoria.cancella_cronologia)

    def apri_interno(self, indirizzo, titolo="Jarvis"):
        """Apre una pagina web in una finestra di Jarvis (non nel browser)."""
        if isinstance(indirizzo, str) and indirizzo.startswith(("https://", "http://")):
            webview.create_window(str(titolo)[:60] or "Jarvis", indirizzo, width=1100, height=760, min_size=(480, 320))

    def spotify_pronto(self):
        if not spotify.collegato():
            return "scollegato"
        return "ok" if spotify.scopes_ok() else "login"

    def token_spotify(self):
        try:
            return spotify.token_sdk()
        except Exception as e:
            print("(token spotify:", e, ")")
            return None

    def sp_token(self, rt):
        """Il telefono ha avuto da Spotify un nuovo token di accesso: lo tengo anch'io, cosi' i due restano allineati."""
        rt = str(rt)
        if re.fullmatch(r"[A-Za-z0-9_\-\.]{20,600}", rt) and spotify.collegato():
            d = spotify._leggi()
            d["refresh_token"] = rt
            spotify.FILE.write_text(json.dumps(d), encoding="utf-8")

    def spotify_dispositivo(self, identificativo):
        spotify.imposta_dispositivo(identificativo)

    def codex_dati(self):
        from agenti import codex
        return codex.dati()

    def codex_tutto(self):
        return self._m(_codex.dati)

    def codex_alterna(self, lista, identificativo):
        return self._m(lambda: _codex.alterna(str(lista), identificativo))

    def codex_rimuovi(self, lista, identificativo):
        return self._m(lambda: _codex.rimuovi_voce(str(lista), identificativo))

    def codex_aggiungi(self, lista, testo, cid=None):
        return self._m(lambda: _codex.aggiungi_voci(str(lista), [str(testo).strip()[:200]], cid=cid))

    def codex_fatto(self, lista, identificativo, valore):
        return self._m(lambda: _codex.imposta_fatto(str(lista), identificativo, valore))

    def codex_nota(self, testo):
        return self._m(lambda: _codex.nota_salva(None, "", str(testo).strip()[:500]))

    def codex_elimina_nota(self, identificativo):
        return self._m(lambda: _codex.elimina_nota(identificativo))

    def codex_nota_salva(self, identificativo, titolo, testo, colore, fissata):
        return self._m(lambda: _codex.nota_salva(identificativo, titolo, testo, colore, fissata))

    def codex_voce_modifica(self, lista, identificativo, testo, qta, scad):
        return self._m(lambda: _codex.modifica_voce(str(lista), identificativo, testo, qta, scad))

    def codex_aggiungi_ex(self, lista, testo, qta, scad, cid=None):
        return self._m(lambda: _codex.aggiungi_voci(str(lista), [str(testo).strip()[:200]], qta, scad, cid))

    def codex_lista_crea(self, nome):
        return self._m(lambda: _codex.crea_lista(str(nome)))

    def codex_lista_elimina(self, nome):
        return self._m(lambda: _codex.elimina_lista(str(nome)))

    def codex_togli_fatte(self, lista):
        return self._m(lambda: _codex.togli_fatte(str(lista)))

    def codex_svuota(self, lista):
        return self._m(lambda: _codex.svuota(str(lista)))

    def codex_cerca(self, testo):
        return self._m(lambda: _codex.cerca(str(testo)[:80]))

    def codex_frequenti(self):
        return self._m(_codex.frequenti)

    def codex_testo(self, tipo, nome):
        return self._m(lambda: _codex.testo_lista(str(nome)) if tipo == "lista" else _codex.testo_nota(int(nome)))

    def codex_file(self, tipo, nome):
        return self._m(lambda: _codex.salva_file(str(tipo), nome))

    def codex_promemoria(self, testo, quando):
        return self._m(lambda: _codex.promemoria(testo, quando))

    def codex_ai_riassumi(self, identificativo):
        return self._m(lambda: _codex.ai_riassumi(identificativo))

    def codex_ai_ordina(self, lista):
        return self._m(lambda: _codex.ai_ordina(str(lista)))

    def codex_cestino(self):
        return self._m(_codex.cestino)

    def codex_ripristina(self, identificativo):
        return self._m(lambda: _codex.ripristina(identificativo))

    def codex_svuota_cestino(self):
        return self._m(_codex.svuota_cestino)

    def layout_leggi(self):
        try:
            with open(os.path.join(str(base.DATI), "layout.json"), encoding="utf-8") as f:
                return f.read()
        except Exception:
            return None

    def layout_salva(self, testo):
        try:
            json.loads(testo)
            os.makedirs(str(base.DATI), exist_ok=True)
            with open(os.path.join(str(base.DATI), "layout.json"), "w", encoding="utf-8") as f:
                f.write(testo)
        except Exception as e:
            print("(layout:", e, ")")

    def layout_nomi_leggi(self):
        try:
            with open(os.path.join(str(base.DATI), "layout_nomi.json"), encoding="utf-8") as f:
                return f.read()
        except Exception:
            return None

    def layout_salva_nomi(self, testo):
        try:
            json.loads(testo)
            os.makedirs(str(base.DATI), exist_ok=True)
            with open(os.path.join(str(base.DATI), "layout_nomi.json"), "w", encoding="utf-8") as f:
                f.write(testo)
        except Exception as e:
            print("(layout nomi:", e, ")")

    def _agenda(self, risultato=None):
        from agenti import agenda
        out = dict(risultato or {"ok": True, "msg": ""})
        out["dati"] = agenda.dati()
        return out

    def agenda_dati(self):
        return self._agenda()

    def agenda_aggiungi(self, testo, outlook=False):
        from agenti import agenda
        return self._agenda(agenda.aggiungi_da_finestra(str(testo)[:300], bool(outlook)))

    def agenda_elimina(self, identificativo):
        from agenti import agenda
        agenda.elimina(identificativo)
        return self._agenda()

    def agenda_completa(self, identificativo):
        from agenti import agenda
        agenda.segna_fatto(identificativo)
        return self._agenda()

    def agenda_posticipa(self, identificativo, minuti):
        from agenti import agenda
        agenda.posticipa(identificativo, minuti)
        return self._agenda()

    def _sentinel(self, funzione, *args):
        try:
            from agenti import sistema
            return {"ok": True, "r": getattr(sistema, funzione)(*args)}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    # ---------------- ENTERTAINMENT ----------------
    def _m(self, funzione, *a):
        try:
            return {"ok": True, "r": funzione(*a)}
        except spotify.SpotifyErrore as e:
            t = str(e)
            return {"ok": False, "msg": "Non trovo nessun dispositivo Spotify acceso." if t == "nessun_dispositivo" else t}
        except Exception as e:
            return {"ok": False, "msg": str(e)[:200]}

    def musica_playlist(self):
        return self._m(spotify.playlist_utente, 40)

    def musica_tracce(self, playlist_id):
        if str(playlist_id) != "__liked" and not re.fullmatch(r"[A-Za-z0-9]{10,40}", str(playlist_id)):
            return {"ok": False, "msg": "Playlist non valida."}
        return self._m(spotify.tracce_playlist, str(playlist_id))

    def musica_riproduci_in(self, contesto, brano=None):
        if not (str(contesto).startswith("spotify:") or contesto == "__liked") or (brano and not str(brano).startswith("spotify:track:")):
            return {"ok": False, "msg": "Indirizzo non valido."}
        return self._m(spotify.riproduci_in, str(contesto), str(brano) if brano else None)

    def musica_cerca(self, testo):
        def f(t):
            r = spotify.cerca(str(t)[:80], ["track", "playlist"], 6)
            fuori = []
            for x in r["track"]:
                imgs = (x.get("album") or {}).get("images") or []
                fuori.append({"nome": x["name"], "uri": x["uri"], "sotto": ", ".join(a["name"] for a in x.get("artists", [])),
                              "img": imgs[-1]["url"] if imgs else ""})
            for x in r["playlist"]:
                imgs = x.get("images") or []
                fuori.append({"nome": x["name"], "uri": x["uri"], "sotto": "playlist", "img": imgs[-1]["url"] if imgs else ""})
            return fuori
        return self._m(f, testo)

    def musica_riproduci(self, uri):
        uri = str(uri)
        if not uri.startswith("spotify:"):
            return {"ok": False, "msg": "Indirizzo non valido."}
        return self._m(spotify.riproduci, uri)

    def musica_umore(self, testo):
        def f(t):
            um = _musica._umore("musica per " + str(t)[:60].lower())
            if not um:
                return "Non ho capito che musica ti serve."
            return _musica._umore_play(*um)
        return self._m(f, testo)

    def musica_casuale(self, attivo):
        return self._m(spotify.casuale, bool(attivo))

    def musica_ripeti(self, modo):
        return self._m(spotify.ripeti, str(modo))

    def musica_mipiace(self):
        return self._m(lambda: "Salvato: " + spotify.mi_piace()["nome"])

    def musica_aggiungi(self, playlist_id):
        def f(i):
            b = spotify.brano_corrente()
            if not b:
                return "Adesso non sta suonando niente."
            spotify.aggiungi_a_playlist(str(i), b["uri"])
            return "Aggiunto: " + b["nome"]
        return self._m(f, playlist_id)

    def musica_info(self, nome=None, artista=None):
        return self._m(_musica.info_brano, nome, artista)

    # ---------------- ATLAS ----------------
    def atlas_notizie(self, tema="principali"):
        if str(tema).strip().lower() not in ("", "principali"):
            _memoria.osserva("notizie", str(tema)[:40])
        return self._m(_atlas.notizie_tema, str(tema)[:80], 20)

    def atlas_riassumi(self, url, titolo, descrizione=""):
        if not str(url).startswith(("https://", "http://")):
            return {"ok": False, "msg": "Indirizzo non valido."}
        return self._m(_atlas.riassumi_notizia, str(url), str(titolo)[:300], str(descrizione)[:700])

    def atlas_gruppo(self, nome):
        return self._m(_atlas.gruppo_standard, str(nome))

    def atlas_valute(self):
        return {"ok": True, "r": _atlas.VALUTE_UI}

    def atlas_storico(self, simbolo, periodo):
        return self._m(_atlas.storico, str(simbolo), str(periodo))

    def atlas_cambia(self, importo, da, a):
        return self._m(_atlas.cambia, importo, da, a)

    def atlas_cerca(self, testo):
        return self._m(_atlas.cerca_simbolo, str(testo))

    def atlas_listino(self):
        def f():
            voci = _atlas.listino()
            return {"voci": voci, "quote": _atlas.quote_gruppo([(x["simbolo"], x["nome"]) for x in voci]) if voci else []}
        return self._m(f)

    def atlas_listino_aggiungi(self, simbolo, nome):
        return self._m(_atlas.listino_aggiungi, str(simbolo), str(nome))

    def atlas_listino_togli(self, simbolo):
        return self._m(_atlas.listino_togli, str(simbolo))

    def atlas_avvisi(self):
        def f():
            av = _atlas.avvisi()
            qs = {}
            if av:
                for q in _atlas.quote_gruppo([(a["simbolo"], a["nome"]) for a in av]):
                    qs[q["simbolo"]] = q
            return {"avvisi": av, "quote": qs}
        return self._m(f)

    def atlas_avviso_aggiungi(self, simbolo, nome, tipo, soglia):
        return self._m(_atlas.avviso_aggiungi, str(simbolo), str(nome), str(tipo), soglia)

    def atlas_avviso_togli(self, nid):
        return self._m(_atlas.avviso_togli, str(nid))

    def atlas_avviso_attiva(self, nid, attivo):
        return self._m(_atlas.avviso_attiva, str(nid), bool(attivo))

    # ---------------- FOTO ----------------
    def foto_elenco(self):
        return self._m(_foto.elenco, 48)

    def foto_sfoglia(self, percorso="", testo=""):
        return self._m(_foto.sfoglia, str(percorso or ""), str(testo or ""))

    def foto_scegli_cartella(self):
        def f():
            r = finestra.create_file_dialog(webview.FOLDER_DIALOG)
            if not r:
                return ""
            return _foto.consenti(r[0] if isinstance(r, (list, tuple)) else r)
        return self._m(f)

    def foto_grande(self, percorso):
        return self._m(_foto.anteprima, str(percorso), {}, 1800)

    def foto_anteprima(self, percorso, ops=None):
        return self._m(_foto.anteprima, str(percorso), ops if isinstance(ops, dict) else {})

    def foto_salva(self, percorso, ops=None, formato="jpg"):
        return self._m(_foto.salva_ritoccata, str(percorso), ops if isinstance(ops, dict) else {}, str(formato))

    def foto_converti(self, percorsi, preset="originale", formato="jpg", qualita=85, unisci=False):
        if not isinstance(percorsi, list):
            return {"ok": False, "msg": "Nessuna foto scelta."}
        return self._m(lambda: _foto.converti([str(x) for x in percorsi], str(preset), None, str(formato), qualita, bool(unisci)))

    def foto_collage(self, percorsi, colonne=0, margine=24, sfondo="#ffffff", titolo=""):
        if not isinstance(percorsi, list):
            return {"ok": False, "msg": "Nessuna foto scelta."}
        return self._m(lambda: _foto.collage([str(x) for x in percorsi], colonne, margine, str(sfondo), str(titolo)))

    def foto_ai(self, descrizione, forma="quadrata"):
        return self._m(_foto.immagine_ai, str(descrizione), str(forma))

    def foto_mostra(self, percorso):
        return self._m(_foto.mostra, str(percorso))

    def foto_apri(self, percorso):
        return self._m(_foto.apri, str(percorso))

    def video_cerca(self, testo):
        return self._m(_video.cerca, str(testo)[:100], 9)

    def video_guarda(self, identificativo, titolo="Video"):
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", str(identificativo)):
            return {"ok": False, "msg": "Video non valido."}
        return self._m(_video.apri, str(identificativo), str(titolo)[:80])

    def sentinel_dati(self):
        r = self._sentinel("dati")
        return r

    def sentinel_processi(self, ordine="memoria"):
        return self._sentinel("processi", "cpu" if ordine == "cpu" else "memoria", 14)

    def sentinel_chiudi(self, chiave):
        r = self._sentinel("chiudi_processo", str(chiave)[:100])
        if r["ok"]:
            r["r"] = "Chiuso."
        return r

    def sentinel_cartelle(self):
        return self._sentinel("cartelle_grandi", 25)

    def sentinel_programmi(self, testo=""):
        return self._sentinel("cerca_programmi", str(testo)[:60], 15)

    def sentinel_apri(self, identificativo):
        r = self._sentinel("apri_programma", str(identificativo)[:400])
        if r["ok"]:
            r["r"] = "Apro."
        return r

    def sentinel_azione(self, nome, valore=None):
        """Pulsanti rapidi: volume, muto, luminosita, blocca, screenshot, spegni, riavvia, sospendi, annulla."""
        try:
            from agenti import sistema
            if nome == "volume_su":
                sistema.volume_su(5)
            elif nome == "volume_giu":
                sistema.volume_giu(5)
            elif nome == "muto":
                sistema.volume_muto()
            elif nome == "luminosita":
                return {"ok": True, "msg": "Luminosita' al %d%%" % sistema.luminosita_imposta(int(valore))}
            elif nome == "luminosita_leggi":
                return {"ok": True, "valore": sistema.luminosita_leggi()}
            elif nome == "blocca":
                sistema.blocca()
            elif nome == "screenshot":
                return {"ok": True, "msg": "Salvata in Immagini > Screenshots: " + sistema.screenshot().name}
            elif nome in ("spegni", "riavvia", "sospendi"):
                sistema.spegni(nome)
                return {"ok": True, "msg": "Partira' tra 30 secondi: premi ANNULLA per fermarlo." if nome != "sospendi" else "Sospensione..."}
            elif nome == "annulla":
                sistema.annulla_spegnimento()
                return {"ok": True, "msg": "Spegnimento annullato."}
            else:
                return {"ok": False, "msg": "Azione sconosciuta"}
            return {"ok": True, "msg": "Fatto."}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    # ---- file trascinati su FORGE / FOTO ----
    _EXT_RIL = {".docx", ".doc", ".xlsx", ".xlsm", ".xls", ".csv", ".txt", ".md", ".pdf", ".pptx", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".heic", ".rtf", ".json", ".html"}

    def _cartella_ril(self):
        from agenti import file_agent
        d = file_agent.CARTELLA / "Rilasciati"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def rilascia(self, nome, dati_b64):
        """Riceve un file trascinato nella finestra: ne tengo una copia di lavoro (l'originale non si tocca mai)."""
        import base64
        import time as _t
        try:
            nome = re.sub(r'[\\/:*?"<>|]', "_", str(nome or "file")).strip(" .")[:120] or "file"
            p = Path(nome)
            if p.suffix.lower() not in self._EXT_RIL:
                return {"ok": False, "msg": "Questo tipo di file non lo gestisco: " + (p.suffix or "senza estensione")}
            dati = base64.b64decode(str(dati_b64 or ""), validate=False)
            if not dati or len(dati) > 60 * 1024 * 1024:
                return {"ok": False, "msg": "File vuoto o troppo grande (massimo 60 MB)."}
            d = self._cartella_ril()
            for f in d.iterdir():  # pulizia: via le copie vecchie di 30 giorni
                try:
                    if f.is_file() and _t.time() - f.stat().st_mtime > 30 * 86400:
                        f.unlink()
                except Exception:
                    pass
            dest = d / p.name
            n = 2
            while dest.exists():
                dest = d / f"{p.stem}_{n}{p.suffix}"
                n += 1
            dest.write_bytes(dati)
            if dest.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".heic"):
                try:
                    from agenti import foto
                    foto.consenti(str(dest.parent))
                except Exception:
                    pass
            return {"ok": True, "percorso": str(dest), "nome": dest.name, "kb": round(len(dati) / 1024)}
        except Exception as e:
            return {"ok": False, "msg": str(e)[:200]}

    def rilascio_esegui(self, percorsi, istruzione):
        """Passa a Jarvis i file rilasciati e quello che vuoi farne."""
        istruzione = (istruzione or "").strip()[:1500]
        base_ril = self._cartella_ril().resolve()
        ok = []
        for p in (percorsi or [])[:8]:
            try:
                q = Path(str(p)).resolve()
                if q.exists() and base_ril in q.parents:
                    ok.append(str(q))
            except Exception:
                pass
        if not ok or not istruzione:
            return {"ok": False, "msg": "Trascina almeno un file e scrivi cosa vuoi farne."}
        testo = ("[file] File rilasciati dall'utente, sono copie di lavoro che puoi modificare direttamente: "
                 + "; ".join("\u00ab" + x + "\u00bb" for x in ok) + ". Richiesta: " + istruzione
                 + ". Usa gli strumenti sul file indicato (leggilo se serve), poi dimmi cosa hai fatto e come si chiama il file risultante.")
        coda.put(testo)
        return {"ok": True}

    def rilascio_cartella(self):
        try:
            os.startfile(str(self._cartella_ril()))
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "msg": str(e)[:150]}

    def routine_elenco(self):
        from agenti import routine
        return routine.elenco()

    def routine_aggiungi(self, giorni, ora, comando):
        from agenti import routine
        return routine.aggiungi(giorni, ora, comando)

    def routine_elimina(self, rid):
        from agenti import routine
        return routine.elimina(rid)

    def routine_attiva(self, rid, si):
        from agenti import routine
        return routine.attiva(rid, si)

    def routine_esegui(self, rid):
        from agenti import routine
        return routine.esegui_ora(rid)

    def scorciatoie_elenco(self):
        from agenti import scorciatoie
        return scorciatoie.elenco()

    def scorciatoie_aggiungi(self, nome, passi):
        from agenti import scorciatoie
        return scorciatoie.aggiungi(nome, passi)

    def scorciatoie_elimina(self, sid):
        from agenti import scorciatoie
        return scorciatoie.elimina(sid)

    def scorciatoie_attiva(self, sid, si):
        from agenti import scorciatoie
        return scorciatoie.attiva(sid, si)

    def scorciatoie_esegui(self, sid):
        from agenti import scorciatoie
        return scorciatoie.esegui_id(sid)

    def conosco_grafo(self):
        from agenti import conosco
        try:
            return conosco.grafo()
        except Exception as e:
            return {"persone": [], "progetti": [], "legami": [], "errore": str(e)[:100]}

    def barra_rapida(self):
        try:
            return rapida.apri_ora()
        except Exception:
            return False

    def backup_stato(self):
        from agenti import backup
        return backup.stato()

    def backup_ora(self):
        from agenti import backup
        p = backup.fai("manuale")
        return dict(backup.stato(), ok=bool(p))

    def aggiorna_stato(self):
        import aggiorna
        return aggiorna.stato()

    def aggiorna_controlla(self):
        import aggiorna
        return aggiorna.controlla()

    def aggiorna_installa(self):
        import aggiorna
        ok, msg = aggiorna.installa()
        return {"ok": ok, "msg": msg}

    def diagnosi_controlla(self):
        import diagnosi
        return [{"nome": x["nome"], "ok": x["ok"], "dettaglio": x["dettaglio"]} for x in diagnosi.controlla()]

    def diagnosi_ripara(self):
        import diagnosi
        return diagnosi.ripara()

    def registra_errore(self, testo):
        """Errori dell'interfaccia: finiscono nel registro (massimo 40 per avvio)."""
        _contaerr["n"] += 1
        if _contaerr["n"] <= 40:
            print("[interfaccia]", str(testo)[:300])
        return True

    def apri_log(self):
        try:
            p = os.path.join(os.environ.get("JARVIS_CASA") or BASE_DIR, "dati", "app.log")
            if os.path.exists(p):
                os.startfile(p)
                return True
        except Exception as e:
            print("(apri_log:", e, ")")
        return False

    def voce_prova(self, voce_nome, velocita, tono):
        import re as _re
        import voce as _voce
        if voce_nome not in impostazioni.VOCI or not _re.fullmatch(r"[+-]\d{1,2}%", str(velocita)) or not _re.fullmatch(r"[+-]\d{1,2}Hz", str(tono)):
            return False
        threading.Thread(target=_voce.prova, args=(voce_nome, str(velocita), str(tono)), daemon=True).start()
        return True

    def riepiloghi(self):
        """Una riga per ogni agente, per le tessere in basso: cosa c'e' da sapere o da fare."""
        out = {}
        def prova(k, f):
            try:
                t = f()
                if t:
                    out[k] = t
            except Exception as e:
                print("(riepilogo", k, ":", e, ")")
        def hermes():
            from agenti import email_agent
            if not email_agent._account() and not email_agent._outlook_attivo():
                return "posta non collegata"
            n = email_agent._raccogli(1, False)[0]
            return f"{n} non lette" if n else "nessuna mail nuova"
        def forge():
            from agenti import file_agent
            r = file_agent.recenti(1)
            return ("ultimo: " + r[0]["nome"][:28]) if r else "nessun file recente"
        def oracle():
            s = _ricerca.storia()
            return ("ultima: " + s[0]["domanda"][:28]) if s else "pronto a cercare"
        def babel():
            s = _babel.storia()
            return ("ultimo: " + (s[0].get("titolo") or "")[:28]) if s else "IT \u21c4 EN \u00b7 pronto"
        def atlas():
            voci = _atlas.listino()[:2]
            q = [x for x in _atlas.quote_gruppo([(x["simbolo"], x["nome"]) for x in voci]) if not x.get("errore")] if voci else []
            if q:
                return " \u00b7 ".join(f"{x['nome'][:12]} {'+' if x['var'] >= 0 else ''}{x['var']:.1f}%".replace(".", ",") for x in q)
            return "notizie e mercati"
        for k, f in (("hermes", hermes), ("forge", forge), ("oracle", oracle), ("babel", babel), ("atlas", atlas)):
            prova(k, f)
        return out

    def hermes_dati(self, forza=False):
        try:
            from agenti import email_agent
            d = email_agent.elenco_posta(bool(forza), 60)
            return {"ok": True, "contatori": d["contatori"], "messaggi": d["messaggi"], "errori": d["errori"]}
        except Exception as e:
            return {"ok": False, "msg": str(e), "contatori": [], "messaggi": [], "errori": []}

    def hermes_inviate(self, forza=False):
        try:
            from agenti import email_agent
            d = email_agent.inviate(bool(forza), 15)
            return {"ok": True, "messaggi": d["messaggi"], "errori": d["errori"]}
        except Exception as e:
            return {"ok": False, "msg": str(e), "messaggi": [], "errori": []}

    def hermes_leggi(self, identificativo):
        try:
            from agenti import email_agent
            r = email_agent.leggi_messaggio(str(identificativo)[:600])
            return {"ok": True, "corpo": r["corpo"], "allegati": r["allegati"], "html": r.get("html")}
        except Exception as e:
            return {"ok": False, "msg": "Non riesco a leggere il messaggio: " + str(e)}

    def hermes_riassumi(self, identificativo):
        try:
            from agenti import email_agent
            return {"ok": True, "testo": email_agent.riassumi_messaggio(str(identificativo)[:600])}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def hermes_bozza(self, identificativo, istruzione=""):
        try:
            from agenti import email_agent
            return {"ok": True, "testo": email_agent.prepara_bozza(str(identificativo)[:600], str(istruzione)[:300])}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def _forge(self, funzione, *args):
        try:
            from agenti import file_agent
            r = getattr(file_agent, funzione)(*args)
            return {"ok": True, "r": r}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def forge_dati(self):
        try:
            from agenti import file_agent
            return {"ok": True, "cartelle": [{"nome": k, "percorso": str(v)} for k, v in file_agent.radici().items()],
                    "recenti": file_agent.recenti(25)}
        except Exception as e:
            return {"ok": False, "msg": str(e), "cartelle": [], "recenti": []}

    def forge_sfoglia(self, percorso):
        return self._forge("sfoglia", str(percorso))

    def forge_cerca(self, testo, tipo=None):
        try:
            from agenti import file_agent
            voci, tot = file_agent.cerca(str(testo)[:100], tipo or None)
            return {"ok": True, "voci": voci, "totale": tot}
        except Exception as e:
            return {"ok": False, "msg": str(e), "voci": [], "totale": 0}

    def forge_apri(self, percorso):
        return self._forge("apri", str(percorso))

    def forge_mostra(self, percorso):
        return self._forge("mostra", str(percorso))

    def forge_crea(self, tipo, argomento="", nome="", con_ai=True):
        try:
            from agenti import file_agent
            p = file_agent.crea(str(tipo), str(argomento)[:1500], str(nome)[:60], bool(con_ai))
            return {"ok": True, "msg": "Creato e aperto: " + p.name + " (cartella Documenti > Jarvis)"}
        except Exception as e:
            return {"ok": False, "msg": "Non sono riuscito a crearlo: " + str(e)}

    def forge_riassumi(self, percorso):
        return self._forge("riassumi", str(percorso))

    def forge_elimina(self, percorsi):
        try:
            from agenti import file_agent
            return {"ok": True, **file_agent.elimina([str(x) for x in list(percorsi)[:200]])}
        except Exception as e:
            return {"ok": False, "eliminati": 0, "errori": [str(e)]}

    def forge_riordino_piano(self, nome):
        try:
            from agenti import file_agent
            r = file_agent.radici().get("Desktop" if nome == "Desktop" else "Download")
            piano = file_agent.piano_riordino(r)
            return {"ok": True, "n": len(piano), "conta": file_agent.riepilogo_riordino(piano)}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def forge_riordina(self, nome):
        try:
            from agenti import file_agent
            r = file_agent.radici().get("Desktop" if nome == "Desktop" else "Download")
            return {"ok": True, "n": file_agent.riordina(r)}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def forge_riordino_annulla(self):
        try:
            from agenti import file_agent
            return {"ok": True, "n": file_agent.annulla_riordino()}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def hermes_elimina(self, identificativi):
        try:
            from agenti import email_agent
            ids = [str(x)[:600] for x in list(identificativi)[:200]]
            r = email_agent.elimina_messaggi(ids)
            return {"ok": not r["errori"] or r["eliminate"] > 0, "eliminate": r["eliminate"], "errori": r["errori"]}
        except Exception as e:
            return {"ok": False, "eliminate": 0, "errori": [str(e)]}

    def hermes_apri_bozza(self, identificativo, testo):
        try:
            from agenti import email_agent
            return {"ok": True, "msg": email_agent.apri_bozza(str(identificativo)[:600], str(testo)[:4000])}
        except Exception as e:
            return {"ok": False, "msg": "Non riesco ad aprire la bozza: " + str(e)}

    _chiave_att = {"trovata": False, "attivo": False}

    def chiave_attendi(self):
        """Dopo il clic sul pulsante: per 5 minuti guarda gli appunti; se compare una chiave Gemini la salva da sola."""
        import re as _re
        import subprocess as _sp
        st = Api._chiave_att
        if st["attivo"]:
            return {"ok": True}
        st["attivo"], st["trovata"] = True, False

        def lavoro():
            fine = time.time() + 300
            try:
                while time.time() < fine and not st["trovata"]:
                    try:
                        r = _sp.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True,
                                    timeout=8, creationflags=0x08000000)
                        m = _re.search(r"AIza[0-9A-Za-z_\-]{35}", r.stdout or "")
                        if m:
                            impostazioni.salva({"chiavi": {"gemini": m.group(0)}})
                            st["trovata"] = True
                            break
                    except Exception:
                        pass
                    time.sleep(1.5)
            finally:
                st["attivo"] = False
        threading.Thread(target=lavoro, daemon=True).start()
        return {"ok": True}

    def chiave_stato(self):
        return {"trovata": bool(Api._chiave_att["trovata"]), "attiva": bool(Api._chiave_att["attivo"])}

    def benvenuto_serve(self):
        """Primo avvio di un nuovo utente: niente nome, niente chiavi, benvenuto mai completato."""
        try:
            c = base.CONFIG
            return {"serve": not c.get("benvenuto_fatto") and not c.get("nome_utente") and not any((c.get("ai_chiavi") or {}).values())}
        except Exception:
            return {"serve": False}

    def benvenuto_fatto(self):
        try:
            import json as _j
            with open(base.FILE_CONFIG, encoding="utf-8-sig") as f:
                cfg = _j.load(f)
            cfg["benvenuto_fatto"] = True
            with open(base.FILE_CONFIG, "w", encoding="utf-8") as f:
                _j.dump(cfg, f, ensure_ascii=False, indent=2)
            base.CONFIG["benvenuto_fatto"] = True
        except Exception as e:
            print("(benvenuto:", e, ")")
        return {"ok": True}

    def impostazioni_leggi(self):
        return impostazioni.leggi()

    def impostazioni_salva(self, dati):
        try:
            return impostazioni.salva(dati)
        except Exception as e:
            print("(impostazioni:", e, ")")
            return impostazioni.leggi()

    def whatsapp_apri(self):
        wa_ponte.mostra()

    def ponte_codice(self):
        def f():
            return (base.RADICE / "cloudflare" / "jarvis-ponte.js").read_text(encoding="utf-8")
        return self._m(f)

    def iris_stato(self):
        def f():
            s = wa_ponte.stato()
            c = impostazioni.leggi()
            s.update(attivo=c["whatsapp"], voce=c["whatsapp_avvisi"], telefono=c["whatsapp_telefono"])
            return s
        return self._m(f)

    def iris_imposta(self, attivo, voce, telefono):
        return self._m(lambda: impostazioni.salva({"whatsapp": bool(attivo), "whatsapp_avvisi": bool(voce), "whatsapp_telefono": bool(telefono)}) and True)

    def iris_chat(self):
        return self._m(wa_ponte.chat)

    def iris_storia(self):
        return self._m(wa_ponte.storia)

    def iris_storia_svuota(self):
        return self._m(wa_ponte.storia_svuota)

    def pronto(self):
        live.rinvia()
        eventi.emetti("whatsapp", **wa_ponte.stato())

    def stop(self):
        STATO["interrompi"] = True

    def ascolto(self, attivo):
        STATO["ascolto_off"] = not attivo
        if not attivo:
            eventi.emetti("stato", stato="ascolto")
        return bool(attivo)

    def tema_salva(self, nome):
        sfera.tema(str(nome)[:12])
        return True

    def sfera_mostra(self, si):
        return sfera.mostra(bool(si))

    def sfera_stato(self):
        return base.CONFIG.get("sfera", True) is not False

    def muto(self, spento):
        STATO["silenzioso"] = bool(spento)
        return STATO["silenzioso"]


def inoltra(tipo, dati):
    """Manda alla pagina gli eventi del cuore di Jarvis."""
    if finestra is None:
        return
    try:
        pacchetto = json.dumps(dict(dati, tipo=tipo), ensure_ascii=False)
        finestra.evaluate_js(f"jarvisEvento({pacchetto})")
        if tipo in ("stato", "avviso"):
            sfera.evento(tipo, dati)
    except Exception:
        pass


def immagine_icona():
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=(4, 16, 28, 255), outline=(95, 227, 255, 255), width=3)
    d.ellipse((12, 12, 52, 52), outline=(47, 180, 221, 255), width=2)
    d.ellipse((24, 24, 40, 40), fill=(255, 179, 71, 255))
    return img


def mostra_finestra():
    try:
        finestra.show()
        finestra.restore()
    except Exception:
        pass


def alla_chiusura():
    """Chiudere la finestra non spegne Jarvis: resta nell'area di notifica."""
    try:
        finestra.hide()
        if icona is not None and not _avvisato["fatto"]:
            _avvisato["fatto"] = True
            icona.notify("Jarvis resta in ascolto. Clic sull'icona per riaprirlo.", "Jarvis")
    except Exception:
        pass
    return False


def esci(*_):
    try:
        if icona is not None:
            icona.stop()
    finally:
        os._exit(0)


def alterna_voce(*_):
    STATO["silenzioso"] = not STATO["silenzioso"]


def nucleo():
    """Il cuore di Jarvis, in un filo separato."""
    time.sleep(1.5)  # lascia caricare la pagina
    try:
        live.avvia()
        wa_ponte.avvia(jarvis.proattivo.avviso_voce(jarvis.parla))
        jarvis.avvia_thread(coda, tastiera=False)
        jarvis.ciclo(coda)
    except Exception:
        traceback.print_exc()
    esci()


def _apri_finestra_video(url, titolo):
    webview.create_window(titolo[:60] or "Video", url, width=1000, height=640, min_size=(480, 320), background_color="#000000")


def main():
    global finestra, icona
    try:
        import barra
        barra.avvia()
    except Exception as e:
        print("(barra:", e, ")")
    eventi.sottoscrivi(inoltra)
    _video.apri_hook = _apri_finestra_video
    api = Api()
    _telefono.parti(api)
    finestra = webview.create_window(
        "Jarvis", UI, js_api=api, width=1180, height=760, min_size=(900, 600),
        background_color="#02070d", hidden=NASCOSTO)
    finestra.events.closing += alla_chiusura
    try:
        sfera.crea(webview, mostra_finestra, esci)
    except Exception as e:
        print("(sfera:", e, ")")
    try:
        rapida.avvia(api.invia, mostra_finestra)
    except Exception as e:
        print("(barra rapida:", e, ")")

    menu = pystray.Menu(
        pystray.MenuItem("Apri Jarvis", lambda *_: mostra_finestra(), default=True),
        pystray.MenuItem("Voce attiva", alterna_voce, checked=lambda item: not STATO["silenzioso"]),
        pystray.MenuItem("Sfera sempre visibile", lambda *_: sfera.mostra(base.CONFIG.get("sfera", True) is False), checked=lambda item: base.CONFIG.get("sfera", True) is not False),
        pystray.MenuItem("Esci", esci))
    icona = pystray.Icon("Jarvis", immagine_icona(), "Jarvis", menu)
    icona.run_detached()

    try:
        barra.icona_finestra("Jarvis")
    except Exception:
        pass
    webview.start(nucleo)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "Jarvis non e' riuscito a partire.\n\nI dettagli sono nel file dati\\app.log dentro la cartella di Jarvis.\nProva a chiudere e riaprire Jarvis; se si ripete, mandami le ultime righe di quel file.", "Jarvis", 0x10)
        except Exception:
            pass
        raise
