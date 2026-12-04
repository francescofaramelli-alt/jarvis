import concurrent.futures
import html as _html
import json
import math
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

import base
import eventi
import motore

NOME = "Ricerca"
INIZIO = (r"^\s*(?:per favore\s+)?(?:cerca|cercami|ricerca|trova|googla|cercare)(?:\s+(?:su internet|in rete|sul web|online|su google))?\b[\s:,]*"
          r"(?:sulla|sull'|sullo|sul|su|della|dello|del|di|per|riguardo a)?\s*")


def _riconosce_base(c):
    if re.search(r"\b(musica|canzone|brano|spotify|youtube|file|documento|email|mail)\b", c):
        return False
    return re.match(INIZIO, c) is not None


_dd = {"provato": False}


def _ddgs():
    """Il motore di ricerca (pacchetto gratuito ddgs). Se manca, Jarvis prova a installarlo da solo una volta."""
    for nome in ("ddgs", "duckduckgo_search"):
        try:
            return __import__(nome, fromlist=["DDGS"]).DDGS
        except ImportError:
            continue
    if not _dd["provato"]:
        _dd["provato"] = True
        try:
            subprocess.run([base.python_cli(), "-m", "pip", "install", "--quiet", "ddgs"], timeout=180, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            import importlib
            importlib.invalidate_caches()
            from ddgs import DDGS
            return DDGS
        except Exception as e:
            print("(installazione ddgs:", e, ")")
    return None


_agg = {"fatto": False}


def _web(domanda, notizie, n=6):
    """Prova piu' motori di ricerca uno dopo l'altro (uno solo puo' dare 'No results'); se tutti falliscono aggiorna ddgs una volta."""
    for giro in (1, 2):
        DDGS = _ddgs()
        if DDGS is None:
            return None
        for backend in ("auto", "duckduckgo", "bing", "brave", "yahoo", "google"):
            for regione in ("it-it", "wt-wt"):
                try:
                    with DDGS() as d:
                        if notizie:
                            r = list(d.news(domanda, region=regione, max_results=n, backend=backend))
                            ris = [{"titolo": x.get("title", ""), "testo": x.get("body", ""), "url": x.get("url", ""), "sito": x.get("source", "")} for x in r]
                        else:
                            r = list(d.text(domanda, region=regione, max_results=n, backend=backend))
                            ris = [{"titolo": x.get("title", ""), "testo": x.get("body", ""), "url": x.get("href", ""),
                                    "sito": urllib.parse.urlparse(x.get("href", "")).netloc.replace("www.", "")} for x in r]
                    if ris:
                        return ris
                except Exception as e:
                    print(f"(ricerca {backend}/{regione}: {str(e)[:70]})")
                    if "backend" in str(e).lower() and "unsupported" in str(e).lower():
                        break
        if giro == 1 and not _agg["fatto"]:
            _agg["fatto"] = True
            try:
                print("(ricerca: aggiorno ddgs...)")
                subprocess.run([base.python_cli(), "-m", "pip", "install", "--quiet", "-U", "ddgs"], timeout=150, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                import importlib
                importlib.invalidate_caches()
                for m in [k for k in sys.modules if k.split(".")[0] in ("ddgs", "duckduckgo_search")]:
                    sys.modules.pop(m, None)
                continue
            except Exception as e:
                print("(aggiornamento ddgs:", e, ")")
        break
    return []


def _json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def _wikipedia(domanda):
    q = urllib.parse.quote(domanda)
    ris = _json(f"https://it.wikipedia.org/w/api.php?action=query&list=search&srsearch={q}&format=json&srlimit=2")
    out = []
    for x in ris["query"]["search"]:
        t = x["title"]
        s = _json("https://it.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(t.replace(" ", "_")))
        out.append({"titolo": t, "testo": s.get("extract", ""), "sito": "wikipedia.org",
                    "url": s.get("content_urls", {}).get("desktop", {}).get("page", "")})
    return out


def _esegui_base(c):
    domanda = re.sub(INIZIO, "", c, count=1).strip(" ?.,")
    notizie = False
    if not domanda:
        return "Cosa vuoi che cerchi?"
    risultati = []
    try:
        risultati = _web(domanda, notizie) or []
    except Exception as e:
        print("(ricerca web:", e, ")")
    if not risultati and not notizie:
        try:
            risultati = _wikipedia(domanda)
        except Exception as e:
            print("(wikipedia:", e, ")")
    risultati = [r for r in risultati if r.get("testo") or r.get("titolo")]
    if not risultati:
        # nessuna fonte online: rispondo con quello che so, dicendolo chiaramente (e senza dare la colpa alla tua connessione)
        r, _ = motore.chiedi([{"role": "system", "content": "Sei Jarvis. Rispondi in italiano in massimo tre frasi, senza elenchi o markdown. Comincia dicendo che online non hai trovato fonti in questo momento, poi rispondi con quello che sai solo se ne sei sicuro, altrimenti dillo. Adesso e' " + base.data_testo() + "."},
                              {"role": "user", "content": domanda}])
        return r or "Online non ho trovato nulla su questo e non ho una risposta sicura."
    eventi.emetti("fonti", elenco=[{"titolo": r["titolo"][:90], "url": r["url"], "sito": r["sito"]}
                                    for r in risultati if r["url"]][:5])
    materiale = "\n".join(f"[{i + 1}] {r['sito']}: {r['titolo']}. {r['testo'][:400]}" for i, r in enumerate(risultati[:6]))
    messaggi = [
        {"role": "system", "content":
         "Sei Jarvis. Rispondi in italiano, in modo breve (massimo quattro frasi), senza elenchi, markdown o emoji, "
         "perche' leggi ad alta voce. Usa SOLO le informazioni dei risultati di ricerca qui sotto: non aggiungere "
         "nulla di tuo. Nomina a voce il sito da cui viene l'informazione (senza indirizzi web). "
         "Se i risultati non bastano o si contraddicono, dillo. Adesso e' " + base.data_testo() + "."},
        {"role": "user", "content": f"Domanda: {domanda}\n\nRisultati:\n{materiale}"}]
    risposta, _ = motore.chiedi(messaggi)
    if not risposta:
        r0 = risultati[0]
        return f"Secondo {r0['sito']}: {r0['testo'][:300]}"
    return risposta


# =====================================================================
#  FINESTRA DI ORACLE: cerca, approfondisci, enciclopedia, media, luoghi
# =====================================================================
FILE = base.DATI / "oracle.json"
_bl = threading.Lock()
_sess = {"domanda": "", "risultati": [], "storia": []}


def _dati():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        d = {}
    d.setdefault("storia", [])
    return d


def _salva_dati(d):
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _registra(tipo, domanda, risposta, fonti):
    i = int(time.time() * 1000)
    try:
        with _bl:
            d = _dati()
            d["storia"].append({"id": i, "t": int(time.time()), "tipo": tipo, "domanda": domanda[:200], "risposta": risposta[:6000],
                                "fonti": [{"titolo": f.get("titolo", "")[:120], "url": f.get("url", ""), "sito": f.get("sito", "")} for f in fonti][:12]})
            d["storia"] = d["storia"][-100:]
            _salva_dati(d)
    except Exception as e:
        print("(oracle storia:", e, ")")
    return i


def storia():
    return list(reversed(_dati()["storia"]))


def storia_togli(i):
    with _bl:
        d = _dati()
        d["storia"] = [x for x in d["storia"] if x["id"] != i]
        _salva_dati(d)


def storia_svuota():
    with _bl:
        d = _dati()
        d["storia"] = []
        _salva_dati(d)


def salva_come_nota(i):
    from agenti import codex
    for x in _dati()["storia"]:
        if x["id"] == i:
            testo = x["risposta"] + ("\n\nFonti:\n" + "\n".join(f"- {f['sito'] or f['titolo']}: {f['url']}" for f in x["fonti"]) if x["fonti"] else "")
            return codex.nota_salva(None, x["domanda"][:70], testo)
    raise ValueError("Ricerca non trovata.")


def _unisci(*liste):
    visti, out = set(), []
    for l in liste:
        for r in l or []:
            u = r.get("url") or r.get("titolo")
            if u and u not in visti and (r.get("testo") or r.get("titolo")):
                visti.add(u)
                out.append(r)
    return out


def _cerca_fonti(domanda, notizie=False, n=6):
    ris = []
    try:
        ris = _web(domanda, notizie, n) or []
    except Exception as e:
        print("(ricerca web:", e, ")")
    if not ris and not notizie:
        try:
            ris = _wikipedia(domanda)
        except Exception as e:
            print("(wikipedia:", e, ")")
    return [r for r in ris if r.get("testo") or r.get("titolo")]


def _materiale(risultati, lung=500):
    return "\n".join(f"[{i + 1}] {r['sito']}: {r['titolo']}. {r['testo'][:lung]}" for i, r in enumerate(risultati))


def _fonti_ui(risultati):
    return [{"titolo": r["titolo"][:120], "url": r["url"], "sito": r["sito"], "testo": r["testo"][:240]} for r in risultati if r.get("url")]


def cerca(domanda, notizie=False):
    domanda = (domanda or "").strip()[:300]
    if not domanda:
        raise ValueError("Scrivi cosa cercare.")
    ris = _cerca_fonti(domanda, notizie, 8)
    if not ris:
        raise RuntimeError("Non sono riuscito a cercare adesso. Controlla la connessione.")
    r, _ = motore.chiedi([{"role": "system", "content":
        "Sei Jarvis. Rispondi in italiano in modo chiaro, in 4-8 frasi, senza markdown. Usa SOLO le informazioni dei risultati di ricerca qui sotto: non aggiungere nulla di tuo. "
        "Dopo le affermazioni importanti cita la fonte con il numero tra parentesi quadre, per esempio [2]. Se i risultati non bastano o si contraddicono, dillo. Adesso e' " + base.data_testo() + "."},
        {"role": "user", "content": f"Domanda: {domanda}\n\nRisultati:\n{_materiale(ris)}"}], 700)
    if not r:
        r = f"Secondo {ris[0]['sito']}: {ris[0]['testo'][:400]}"
    _sess.update(domanda=domanda, risultati=ris, storia=[{"d": domanda, "r": r}])
    out = {"domanda": domanda, "risposta": r.strip(), "fonti": _fonti_ui(ris)}
    out["id"] = _registra("cerca", domanda, out["risposta"], out["fonti"])
    return out


def segui(domanda):
    domanda = (domanda or "").strip()[:300]
    if not domanda:
        raise ValueError("Scrivi la domanda.")
    if not _sess["domanda"]:
        return cerca(domanda)
    nuovi = _cerca_fonti(_sess["domanda"] + " " + domanda, False, 5)
    ris = _unisci(_sess["risultati"], nuovi)[:12]
    cronologia = "\n".join(f"Domanda: {x['d']}\nRisposta: {x['r'][:500]}" for x in _sess["storia"][-3:])
    r, _ = motore.chiedi([{"role": "system", "content":
        "Sei Jarvis. Rispondi alla nuova domanda in italiano, in 3-7 frasi, senza markdown, usando SOLO i risultati di ricerca e la conversazione precedente. Cita le fonti con [numero]. Se non c'e' l'informazione, dillo."},
        {"role": "user", "content": f"Conversazione finora:\n{cronologia}\n\nNuova domanda: {domanda}\n\nRisultati:\n{_materiale(ris, 400)}"}], 600)
    if not r:
        raise RuntimeError("Nessuna intelligenza risponde adesso.")
    _sess["risultati"] = ris
    _sess["storia"].append({"d": domanda, "r": r})
    out = {"domanda": domanda, "risposta": r.strip(), "fonti": _fonti_ui(ris)}
    out["id"] = _registra("seguito", domanda, out["risposta"], out["fonti"])
    return out


def nuova_sessione():
    _sess.update(domanda="", risultati=[], storia=[])
    return True


def _pagina(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Jarvis"})
        with urllib.request.urlopen(req, timeout=6) as r:
            if "html" not in (r.headers.get("Content-Type") or ""):
                return ""
            t = r.read(400000).decode(r.headers.get_content_charset() or "utf-8", errors="ignore")
        t = re.sub(r"<(script|style|noscript|nav|header|footer|aside|form)\b.*?</\1>", " ", t, flags=re.S | re.I)
        t = re.sub(r"<[^>]+>", " ", t)
        return re.sub(r"\s+", " ", _html.unescape(t)).strip()[:2500]
    except Exception:
        return ""


def approfondisci(argomento, progresso=None):
    argomento = (argomento or "").strip()[:200]
    if not argomento:
        raise ValueError("Scrivi l'argomento.")
    r, _ = motore.chiedi([{"role": "system", "content": "Per approfondire l'argomento dell'utente proponi 4 ricerche web diverse e complementari (storia/contesto, dati e fatti, pareri o punti di vista, novita' recenti). "
                           "Rispondi SOLO con un array JSON di 4 stringhe."}, {"role": "user", "content": argomento}], 200, contesto=False)
    try:
        qs = [x for x in json.loads(re.search(r"\[.*\]", r or "", re.S).group(0)) if isinstance(x, str)][:4]
    except Exception:
        qs = []
    qs = [argomento] + [q for q in qs if q.lower() != argomento.lower()]
    with concurrent.futures.ThreadPoolExecutor(5) as ex:
        gruppi = list(ex.map(lambda q: _cerca_fonti(q, False, 5), qs[:5]))
    ris = _unisci(*gruppi)[:14]
    if not ris:
        raise RuntimeError("Non sono riuscito a cercare adesso. Controlla la connessione.")
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        testi = list(ex.map(lambda r_: _pagina(r_["url"]) if r_.get("url") else "", ris[:4]))
    for r_, t in zip(ris[:4], testi):
        if len(t) > len(r_["testo"]):
            r_["testo"] = t
    rel, _ = motore.chiedi([{"role": "system", "content":
        "Sei Jarvis. Scrivi in italiano una relazione di approfondimento, solo testo semplice senza markdown, usando SOLO le fonti qui sotto. Struttura con queste intestazioni su righe a parte: "
        "SINTESI (3-4 frasi), PUNTI CHIAVE (5-7 righe che iniziano con un trattino), CONTESTO, DATI E FATTI, PUNTI DI VISTA (se ci sono pareri diversi), COSA NON SI SA. "
        "Cita le fonti con [numero]. Se una sezione non ha materiale scrivila in una riga o omettila. Adesso e' " + base.data_testo() + "."},
        {"role": "user", "content": f"Argomento: {argomento}\n\nFonti:\n{_materiale(ris, 900)}"}], 1800)
    if not rel:
        raise RuntimeError("Nessuna intelligenza risponde adesso.")
    out = {"domanda": argomento, "risposta": rel.strip(), "fonti": _fonti_ui(ris), "ricerche": qs}
    out["id"] = _registra("approfondimento", argomento, out["risposta"], out["fonti"])
    return out


def verifica(affermazione):
    af = (affermazione or "").strip()[:400]
    if not af:
        raise ValueError("Scrivi cosa vuoi verificare.")
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        g = list(ex.map(lambda q: _cerca_fonti(q[0], q[1], 5), [(af + " fact check", False), (af, True), (af, False)]))
    ris = _unisci(*g)[:12]
    if not ris:
        raise RuntimeError("Non sono riuscito a cercare adesso. Controlla la connessione.")
    r, _ = motore.chiedi([{"role": "system", "content":
        "Sei un verificatore di notizie prudente. Valuta l'affermazione usando SOLO le fonti. Prima riga: 'VERDETTO: ' seguito da una sola scelta tra VERO, FALSO, PARZIALMENTE VERO, NON VERIFICABILE. "
        "Poi, in italiano e senza markdown, spiega in 4-7 frasi cosa dicono le fonti (cita con [numero]), dove concordano e dove no. Se le fonti sono poche, deboli o di parte, dillo. Non dare mai VERO o FALSO senza fonti affidabili. "
        "Adesso e' " + base.data_testo() + "."}, {"role": "user", "content": f"Affermazione: {af}\n\nFonti:\n{_materiale(ris, 500)}"}], 900)
    if not r:
        raise RuntimeError("Nessuna intelligenza risponde adesso.")
    m = re.match(r"\s*VERDETTO:\s*([A-ZÀ ]+)", r)
    verdetto = m.group(1).strip() if m else "NON VERIFICABILE"
    corpo = r[m.end():].strip() if m else r.strip()
    out = {"domanda": af, "verdetto": verdetto, "risposta": corpo, "fonti": _fonti_ui(ris)}
    out["id"] = _registra("verifica", af, "Verdetto: " + verdetto + "\n" + corpo, out["fonti"])
    return out


# ---------------- enciclopedia ----------------
def wiki_cerca(q):
    q = (q or "").strip()[:100]
    if not q:
        raise ValueError("Scrivi cosa cercare.")
    ris = _json("https://it.wikipedia.org/w/api.php?action=query&list=search&srlimit=8&format=json&srsearch=" + urllib.parse.quote(q))
    return [{"titolo": x["title"], "testo": re.sub(r"<[^>]+>", "", _html.unescape(x.get("snippet", "")))} for x in ris["query"]["search"]]


def wiki_scheda(titolo):
    s = _json("https://it.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(str(titolo).replace(" ", "_"), safe=""))
    return {"titolo": s.get("title", titolo), "descrizione": s.get("description", ""), "testo": s.get("extract", ""),
            "immagine": (s.get("thumbnail") or {}).get("source", ""), "grande": (s.get("originalimage") or {}).get("source", ""),
            "url": (s.get("content_urls") or {}).get("desktop", {}).get("page", "")}


# ---------------- immagini e video ----------------
def immagini(q):
    DDGS = _ddgs()
    if DDGS is None:
        raise RuntimeError("Mi manca il motore di ricerca: installalo con  py -3.11 -m pip install ddgs")
    with DDGS() as d:
        r = list(d.images(q, region="it-it", max_results=30))
    return [{"titolo": x.get("title", "")[:100], "img": x.get("image", ""), "mini": x.get("thumbnail") or x.get("image", ""), "url": x.get("url", ""), "sito": x.get("source", "")} for x in r if x.get("image")]


def video(q):
    DDGS = _ddgs()
    if DDGS is None:
        raise RuntimeError("Mi manca il motore di ricerca: installalo con  py -3.11 -m pip install ddgs")
    with DDGS() as d:
        r = list(d.videos(q, region="it-it", max_results=20))
    out = []
    for x in r:
        im = x.get("images") or {}
        out.append({"titolo": x.get("title", "")[:100], "url": x.get("content") or x.get("embed_url", ""), "mini": im.get("medium") or im.get("small") or im.get("large") or "",
                    "durata": x.get("duration", ""), "sito": x.get("publisher") or x.get("uploader", "")})
    return [x for x in out if x["url"]]


# ---------------- luoghi vicini (OpenStreetMap) ----------------
CATEGORIE = {"farmacia": ('amenity"="pharmacy', "Farmacie"), "ristorante": ('amenity"="restaurant', "Ristoranti"), "bar": ('amenity"~"cafe|bar|pub', "Bar e caffè"),
             "bancomat": ('amenity"="atm', "Bancomat"), "supermercato": ('shop"="supermarket', "Supermercati"), "benzina": ('amenity"="fuel', "Distributori"),
             "ospedale": ('amenity"~"hospital|clinic', "Ospedali e cliniche"), "parcheggio": ('amenity"="parking', "Parcheggi"), "ricarica": ('amenity"="charging_station', "Colonnine di ricarica"),
             "hotel": ('tourism"~"hotel|guest_house|hostel', "Hotel e B&B"), "pizzeria": ('cuisine"="pizza', "Pizzerie"), "posta": ('amenity"="post_office', "Uffici postali")}


def _dist(a, b, c, d):
    R = 6371000
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


NOMI_NOM = {"farmacia": "pharmacy", "ristorante": "restaurant", "bar": "cafe", "bancomat": "atm", "supermercato": "supermarket", "benzina": "fuel",
            "ospedale": "hospital", "parcheggio": "parking", "ricarica": "charging station", "hotel": "hotel", "pizzeria": "pizzeria", "posta": "post office"}


def _nominatim(cosa, lat, lon, raggio):
    """Piano B se i server Overpass non rispondono: ricerca Nominatim dentro il quadrato attorno a te."""
    try:
        dl = raggio / 111000.0
        dn = dl / max(0.2, math.cos(math.radians(lat)))
        qq = NOMI_NOM.get(cosa, cosa)
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": qq, "format": "jsonv2", "limit": 40, "bounded": 1, "addressdetails": 1, "extratags": 1,
              "viewbox": f"{lon - dn},{lat + dl},{lon + dn},{lat - dl}", "accept-language": "it"})
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0 (personal assistant)"})
        with urllib.request.urlopen(req, timeout=25) as r:
            dati = json.loads(r.read().decode("utf-8"))
        out = []
        for x in dati:
            ad, ex = x.get("address", {}), x.get("extratags") or {}
            out.append({"lat": float(x["lat"]), "lon": float(x["lon"]), "tags": {"name": x.get("name") or (x.get("display_name", "").split(",")[0]), "addr:street": ad.get("road", ""),
                        "addr:housenumber": ad.get("house_number", ""), "opening_hours": ex.get("opening_hours", ""), "phone": ex.get("phone", "")}})
        return out
    except Exception:
        return None


def _pos_attuale():
    """Posizione reale di adesso dall'indirizzo IP (non la citta' scelta per il meteo)."""
    for url, kl, ko in (("https://ipwho.is/", "latitude", "longitude"), ("https://ipapi.co/json/", "latitude", "longitude"), ("https://ipinfo.io/json", None, None)):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                d = json.loads(r.read().decode("utf-8"))
            if kl and d.get(kl) is not None:
                return float(d[kl]), float(d[ko]), d.get("city", "")
            if d.get("loc"):
                a, b = d["loc"].split(",")
                return float(a), float(b), d.get("city", "")
        except Exception:
            continue
    return None


def luoghi(cosa, raggio=3000, lat=None, lon=None):
    import live
    pos = {}
    if lat is not None and lon is not None:
        lat, lon = float(lat), float(lon)
        pos = {"citta": "la tua posizione"}
    else:
        a = _pos_attuale()
        if a:
            lat, lon = a[0], a[1]
            pos = {"citta": a[2]}
        else:
            pos = live._posizione
            if not pos:
                raise RuntimeError("Posizione non ancora disponibile.")
            lat, lon = pos["lat"], pos["lon"]
    raggio = max(500, min(15000, int(raggio)))
    cosa = (cosa or "").strip()
    if cosa in CATEGORIE:
        filtro = '["' + CATEGORIE[cosa][0] + '"]'
    else:
        if len(cosa) < 2:
            raise ValueError("Scegli una categoria o scrivi cosa cerchi.")
        filtro = '["name"~"' + re.sub(r'[^\w \-\']', "", cosa) + '",i]'
    q = f"[out:json][timeout:12];nwr{filtro}(around:{raggio},{lat},{lon});out center 80;"
    ultimo = []

    def _ov(host):
        req = urllib.request.Request(host, data=urllib.parse.urlencode({"data": q}).encode(),
                                     headers={"User-Agent": "Mozilla/5.0 (Jarvis personal assistant)", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=14) as r:
            return json.loads(r.read().decode("utf-8")).get("elements", [])

    def _prova(f):
        try:
            return f()
        except Exception as ex:
            ultimo.append(str(ex))
            return None

    lavori = [lambda h=h: _ov(h) for h in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
                                          "https://overpass.private.coffee/api/interpreter")]
    lavori.append(lambda: _nominatim(cosa, lat, lon, raggio))
    el, vuoto = None, False
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=len(lavori))
    try:
        futs = [ex.submit(_prova, f) for f in lavori]
        for f in concurrent.futures.as_completed(futs, timeout=20):
            r = f.result()
            if r:
                el = r
                break
            if r == [] and len(ultimo) < len(lavori):
                vuoto = True
    except Exception:
        pass
    finally:
        ex.shutdown(wait=False)
    if el is None and vuoto:
        el = []
    if el is None:
        raise RuntimeError("Il servizio delle mappe non risponde in questo momento (" + (ultimo[0][:80] if ultimo else "tempo scaduto") + "). Riprova tra poco.")
    out = []
    for e in el:
        t = e.get("tags", {})
        la, lo = (e.get("lat"), e.get("lon")) if "lat" in e else ((e.get("center") or {}).get("lat"), (e.get("center") or {}).get("lon"))
        if la is None:
            continue
        ind = " ".join(x for x in [t.get("addr:street", ""), t.get("addr:housenumber", "")] if x).strip()
        out.append({"nome": t.get("name") or t.get("brand") or t.get("operator") or "(senza nome)", "dist": round(_dist(lat, lon, la, lo)), "indirizzo": ind,
                    "orari": t.get("opening_hours", ""), "tel": t.get("phone") or t.get("contact:phone", ""), "lat": la, "lon": lo})
    out.sort(key=lambda x: x["dist"])
    return {"citta": pos.get("citta", ""), "lat": lat, "lon": lon, "luoghi": out[:25], "raggio": raggio}


# ---------------- voce: comandi nuovi ----------------
SAPERE_RX = r"^\s*(?:per favore\s+|dimmi\s+|sai\s+)?(?:chi (?:è|e'|era|fu)\s+(?!lui|lei|stato|stata|quello|quella|che|il mio|la mia)|(?:che )?cos'?(?:è|e')\s+|(?:che )?cosa (?:è|e'|significa)\s+|enciclopedia\s+|parlami di\s+|dimmi (?:tutto )?(?:su|di|sul|sulla)\s+|cosa sai (?:su|di|sul|sulla)\s+(?!me\b|di me))"


def riconosce(c):
    if re.search(SAPERE_RX, c) and not re.search(r"\b(mio|mia|miei|mie|me stesso|jarvis|musica|canzone|file|nota|lista)\b", c):
        return True
    if re.search(r"^\s*(?:per favore\s+)?(?:approfondisci|fammi un approfondimento|verifica|controlla se (?:è|e') vero|(?:è|e') vero che)\b", c):
        return True
    if re.search(r"\b(farmaci\w+|bancomat|distributore|benzinaio|ristorante|pizzeria|supermercato|ospedale|parcheggio)\b.{0,25}\b(vicin\w+|qui|intorno|dove)\b|\b(dov'?è|dov'e|trovami|cerca)\b.{0,20}\b(farmaci\w+|bancomat|distributore|benzinaio)\b", c):
        return True
    return _riconosce_base(c)


def _parla_fonti(o):
    nomi = []
    for f in o["fonti"]:
        if f["sito"] and f["sito"] not in nomi:
            nomi.append(f["sito"])
    return nomi[:3]


def esegui(c):
    eventi.emetti("agente", id="oracle")
    m = re.match(r"\s*(?:per favore\s+)?(?:approfondisci|fammi un approfondimento (?:su|sul|sulla|sullo)?)\s+(.+)", c)
    if m:
        try:
            o = approfondisci(m.group(1).strip(" ?."))
        except Exception as e:
            return "Non riesco ad approfondire adesso."
        eventi.emetti("oracle_risultato", genere="approfondimento", id=o["id"], domanda=o["domanda"], risposta=o["risposta"], fonti=o["fonti"])
        sint = re.search(r"SINTESI\s*\n?(.+?)(?:\n\s*PUNTI CHIAVE|\Z)", o["risposta"], re.S)
        return (sint.group(1).strip() if sint else o["risposta"][:500]) + " Ho preparato la relazione completa nella finestra di Oracle."
    m = re.match(r"\s*(?:per favore\s+)?(?:verifica(?: che| se)?|controlla se (?:è|e') vero(?: che)?|(?:è|e') vero che)\s+(.+)", c)
    if m:
        try:
            o = verifica(m.group(1).strip(" ?."))
        except Exception:
            return "Non riesco a verificare adesso."
        eventi.emetti("oracle_risultato", genere="verifica", id=o["id"], domanda=o["domanda"], risposta=o["risposta"], fonti=o["fonti"], verdetto=o["verdetto"])
        return f"Verdetto: {o['verdetto'].lower()}. " + " ".join(re.split(r"(?<=[.!?])\s+", o["risposta"])[:3])
    mapping = [(r"farmaci", "farmacia"), (r"bancomat", "bancomat"), (r"distributore|benzinaio", "benzina"), (r"ristorante", "ristorante"), (r"pizzeria", "pizzeria"),
               (r"supermercato", "supermercato"), (r"ospedale", "ospedale"), (r"parcheggio", "parcheggio")]
    for rx, cat in mapping:
        if re.search(rx, c) and re.search(r"\b(vicin\w+|qui|intorno|dove|dov'?è|dov'e|trovami|cerca)\b", c):
            try:
                o = luoghi(cat)
            except Exception as e:
                return "Non riesco a cercare i luoghi adesso."
            eventi.emetti("oracle_luoghi", categoria=cat, luoghi=o["luoghi"], citta=o["citta"])
            if not o["luoghi"]:
                return "Non ho trovato niente nei dintorni."
            tre = o["luoghi"][:3]
            return f"{CATEGORIE[cat][1]} vicino a te: " + "; ".join(f"{x['nome']} a {x['dist']} metri" for x in tre) + ". Trovi tutto nella finestra di Oracle."
    # ricerca normale, ora salvata e mostrata anche nella finestra
    domanda = re.sub(INIZIO, "", c, count=1).strip(" ?.,")
    if not domanda:
        return "Cosa vuoi che cerchi?"
    try:
        ris = _cerca_fonti(domanda, False, 6)
    except Exception:
        ris = []
    if not ris:
        return "Non sono riuscito a cercare adesso. Controlla la connessione."
    eventi.emetti("fonti", elenco=[{"titolo": r["titolo"][:90], "url": r["url"], "sito": r["sito"]} for r in ris if r["url"]][:5])
    risposta, _ = motore.chiedi([
        {"role": "system", "content":
         "Sei Jarvis. Rispondi in italiano, in modo breve (massimo quattro frasi), senza elenchi, markdown o emoji, perche' leggi ad alta voce. Usa SOLO le informazioni dei risultati di ricerca qui sotto: non aggiungere "
         "nulla di tuo. Nomina a voce il sito da cui viene l'informazione (senza indirizzi web). Se i risultati non bastano o si contraddicono, dillo. Adesso e' " + base.data_testo() + "."},
        {"role": "user", "content": f"Domanda: {domanda}\n\nRisultati:\n{_materiale(ris[:6], 400)}"}])
    if not risposta:
        r0 = ris[0]
        risposta = f"Secondo {r0['sito']}: {r0['testo'][:300]}"
    _sess.update(domanda=domanda, risultati=ris, storia=[{"d": domanda, "r": risposta}])
    nid = _registra("cerca", domanda, risposta, _fonti_ui(ris))
    eventi.emetti("oracle_risultato", genere="cerca", id=nid, domanda=domanda, risposta=risposta, fonti=_fonti_ui(ris))
    return risposta
