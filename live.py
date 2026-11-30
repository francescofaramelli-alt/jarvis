"""Dati dal vivo per l'interfaccia: sistema, rete, posizione, meteo, impegni."""
import datetime
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request

import base
import calendari
import eventi
import motore

_ultimo = {}
_agg_impegni = threading.Event()
_agg_remoti = {"si": False}
_posizione = {}
NO_FINESTRA = 0x08000000  # evita lampi di finestre nere quando gira con pyw

METEO = {0: "Sereno", 1: "Quasi sereno", 2: "Poco nuvoloso", 3: "Coperto", 45: "Nebbia", 48: "Nebbia gelata",
         51: "Pioviggine", 53: "Pioviggine", 55: "Pioviggine fitta", 56: "Pioggia gelata", 57: "Pioggia gelata",
         61: "Pioggia debole", 63: "Pioggia", 65: "Pioggia forte", 66: "Pioggia gelata", 67: "Pioggia gelata",
         71: "Neve debole", 73: "Neve", 75: "Neve forte", 77: "Nevischio", 80: "Rovesci", 81: "Rovesci",
         82: "Rovesci violenti", 85: "Rovesci di neve", 86: "Rovesci di neve", 95: "Temporale",
         96: "Temporale con grandine", 99: "Temporale con grandine"}


def pubblica(tipo, **dati):
    _ultimo[tipo] = dati
    eventi.emetti(tipo, **dati)


def rinvia():
    """Ripete gli ultimi dati (quando la finestra viene aperta o ricaricata)."""
    for tipo, dati in list(_ultimo.items()):
        eventi.emetti(tipo, **dati)
    motore.rinvia()


def _json(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------------- sistema ----------------
def ciclo_sistema():
    try:
        import psutil
    except ImportError:
        return
    disco = os.path.splitdrive(str(base.RADICE))[0] + "\\"
    psutil.cpu_percent(None)
    while True:
        time.sleep(3)
        try:
            pubblica("sistema", cpu=round(psutil.cpu_percent(None)),
                     ram=round(psutil.virtual_memory().percent),
                     disco=round(psutil.disk_usage(disco).percent))
        except Exception:
            pass


# ---------------- rete ----------------
def _ssid():
    try:
        out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True,
                             timeout=6, creationflags=NO_FINESTRA).stdout.decode("cp850", "replace")
        m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
        return m.group(1).strip() if m else None
    except Exception:
        return None


_cambio = threading.Event()


def ciclo_rete():
    prima = None
    while True:
        ms = None
        for url in ("https://www.google.com/generate_204", "https://www.cloudflare.com/cdn-cgi/trace"):
            try:
                t = time.time()
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Jarvis/1.0"}), timeout=5):
                    ms = round((time.time() - t) * 1000)
                break
            except Exception:
                continue
        nome = _ssid() or "Cavo"
        pubblica("rete", online=ms is not None, nome=nome, ms=ms)
        adesso = (ms is not None, nome if ms is not None else None)
        if prima is not None and adesso != prima and adesso[0]:
            _cambio.set()  # rete cambiata: rileggo posizione e meteo
        prima = adesso
        time.sleep(20 if ms is not None else 8)


# ---------------- posizione e meteo ----------------
def _trova_posizione():
    citta = base.CONFIG.get("citta")
    if citta:
        r = _json("https://geocoding-api.open-meteo.com/v1/search?count=1&language=it&name="
                  + urllib.parse.quote(citta))
        p = r["results"][0]
        return {"citta": p["name"], "paese": p.get("country_code", ""), "lat": p["latitude"], "lon": p["longitude"]}
    r = _json("https://ipwho.is/")
    if not r.get("success", True):
        raise RuntimeError("posizione non disponibile")
    return {"citta": r.get("city", "?"), "paese": r.get("country_code", ""),
            "lat": r["latitude"], "lon": r["longitude"]}


def ciclo_meteo():
    ultima_pos = 0.0
    while True:
        attesa = 600
        try:
            cambiata = _cambio.is_set()
            _cambio.clear()
            if cambiata:
                time.sleep(3)  # lascia assestare la nuova connessione
            if not _posizione or cambiata or time.time() - ultima_pos > 1800:
                try:
                    nuova = _trova_posizione()
                    ultima_pos = time.time()
                    if nuova.get("citta") != _posizione.get("citta"):
                        _posizione.clear()
                        _posizione.update(nuova)
                        pubblica("posizione", citta=nuova["citta"], paese=nuova["paese"])
                except Exception as e:
                    print("(posizione:", e, ")")
                    if not _posizione:
                        raise
            q = urllib.parse.urlencode({
                "latitude": _posizione["lat"], "longitude": _posizione["lon"], "timezone": "auto",
                "current": "temperature_2m,weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": 1})
            r = _json("https://api.open-meteo.com/v1/forecast?" + q)
            c, d = r["current"], r["daily"]
            pubblica("meteo", temp=round(c["temperature_2m"]), desc=METEO.get(c["weather_code"], "Variabile"),
                     vento=round(c["wind_speed_10m"]), tmax=round(d["temperature_2m_max"][0]),
                     tmin=round(d["temperature_2m_min"][0]), pioggia=d["precipitation_probability_max"][0])
            attesa = 900
        except Exception as e:
            print("(meteo:", e, ")")
        _cambio.wait(attesa)


# ---------------- impegni ----------------
def aggiorna_impegni(anche_remoti=False):
    """Chiede di rileggere subito gli impegni (dopo una modifica a promemoria o calendari)."""
    if anche_remoti:
        _agg_remoti["si"] = True
    _agg_impegni.set()


def ciclo_impegni():
    remoti = {"Outlook": [], "Google": []}
    stato = {"outlook": "attendo", "google": "attendo"}
    ultimo_remoto = 0.0
    while True:
        if time.time() - ultimo_remoto > 300:
            ultimo_remoto = time.time()
            if base.CONFIG.get("usa_outlook"):
                try:
                    import outlook_com
                    remoti["Outlook"] = outlook_com.calendario(90, 300, 30)
                    stato["outlook"] = "ok"
                except Exception as e:
                    stato["outlook"] = "errore"
                    print("(calendario Outlook:", e, ")")
            else:
                stato["outlook"] = "non collegato"
            try:
                lista, esito = calendari.google(90, 30)
                if lista is not None:
                    remoti["Google"] = lista
                stato["google"] = esito
            except Exception as e:
                stato["google"] = "errore"
                print("(calendario Google:", e, ")")
        ora = datetime.datetime.now()
        tutti = remoti["Outlook"] + remoti["Google"] + calendari.jarvis_locale(True)
        visibili, limite14 = [], ora + datetime.timedelta(days=15)
        for ev in tutti:
            try:
                fine = datetime.datetime.fromisoformat(ev["fine"])
                inizio = datetime.datetime.fromisoformat(ev["inizio"])
            except Exception:
                continue
            ancora = fine >= ora if not ev["tutto_giorno"] else fine.date() > ora.date() or inizio.date() <= ora.date() < fine.date()
            if ancora and inizio < limite14:
                visibili.append(ev)
        visibili.sort(key=lambda e: (e["inizio"], e["titolo"]))
        completo = sorted(tutti, key=lambda e: e["inizio"])[:900]
        pubblica("impegni", elenco=visibili[:40], calendario=completo, fonti=dict(stato))
        if _agg_impegni.wait(60):
            _agg_impegni.clear()
            if _agg_remoti["si"]:
                _agg_remoti["si"] = False
                ultimo_remoto = 0.0


def ciclo_ai():
    while True:
        try:
            motore.stato_iniziale()
        except Exception:
            pass
        time.sleep(30)


def avvia():
    for f in (ciclo_sistema, ciclo_rete, ciclo_meteo, ciclo_impegni, ciclo_ai):
        threading.Thread(target=f, daemon=True).start()
