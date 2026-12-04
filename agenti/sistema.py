"""SENTINEL: programmi, stato del PC, avvisi di salute, controlli (volume, luminosità, blocco, schermata, spegnimento)."""
import ctypes
import datetime
import json
import os
import re
import socket
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

import base
import eventi

try:
    import psutil
except ImportError:
    psutil = None

NOME = "Sistema"
NO_FINESTRA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CASA = Path.home()

# Programmi con nome noto (veloci). Gli altri vengono trovati da soli nell'elenco dei programmi installati.
APP = {
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook",
    "blocco note": "notepad", "calcolatrice": "calc", "paint": "mspaint",
    "chrome": "chrome", "edge": "msedge", "firefox": "firefox",
    "esplora file": "explorer", "spotify": "spotify:", "impostazioni": "ms-settings:",
    "prompt dei comandi": "cmd",
}
# nome parlato -> nome del processo, per "chiudi ..."
PROCESSI = {"word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe", "outlook": "outlook.exe", "blocco note": "notepad.exe",
            "calcolatrice": "calculatorapp.exe", "paint": "mspaint.exe", "chrome": "chrome.exe", "edge": "msedge.exe", "firefox": "firefox.exe",
            "spotify": "spotify.exe", "teams": "ms-teams.exe", "whatsapp": "whatsapp.exe"}
SITI = {
    "youtube": "https://www.youtube.com", "gmail": "https://mail.google.com",
    "google": "https://www.google.com", "calendario": "https://calendar.google.com",
    "whatsapp": "https://web.whatsapp.com",
}
PROTETTI = {"system", "system idle process", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe", "lsass.exe",
            "svchost.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe", "ctfmon.exe", "searchhost.exe", "startmenuexperiencehost.exe",
            "shellexperiencehost.exe", "python.exe", "pythonw.exe", "py.exe", "msedgewebview2.exe", "memcompression", "securityhealthservice.exe",
            "msmpeng.exe", "taskhostw.exe", "runtimebroker.exe", "sihost.exe", "conhost.exe", "audiodg.exe", "textinputhost.exe", "lockapp.exe"}
STOP = {"il", "lo", "la", "le", "i", "gli", "un", "una", "di", "del", "della", "programma", "applicazione", "app", "per", "favore", "mi", "puoi", "che", "e"}


# ======================================================================
# programmi installati
# ======================================================================
_cat = {"app": None, "t": 0.0}
FILE_APP = base.DATI / "app_elenco.json"


def _elenco_powershell():
    cmd = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=40, creationflags=NO_FINESTRA).stdout.decode("utf-8", "replace")
    dati = json.loads(out)
    if isinstance(dati, dict):
        dati = [dati]
    return [{"nome": d["Name"], "id": d["AppID"]} for d in dati if d.get("Name") and d.get("AppID")]


def _elenco_collegamenti():
    cartelle = [Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
                Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"]
    out = []
    for c in cartelle:
        if c.is_dir():
            for f in c.rglob("*.lnk"):
                out.append({"nome": f.stem, "id": str(f)})
    return out


def programmi(forza=False):
    if _cat["app"] is not None and not forza and time.time() - _cat["t"] < 3600:
        return _cat["app"]
    elenco = None
    try:
        if not forza and FILE_APP.exists() and time.time() - FILE_APP.stat().st_mtime < 86400:
            elenco = json.loads(FILE_APP.read_text(encoding="utf-8-sig"))
    except Exception:
        elenco = None
    if not elenco:
        try:
            elenco = _elenco_powershell()
        except Exception:
            elenco = _elenco_collegamenti()
        try:
            FILE_APP.write_text(json.dumps(elenco), encoding="utf-8")
        except Exception:
            pass
    brutti = re.compile(r"uninstall|disinstall|readme|documentazione|manuale|guida|license|licenza|release notes", re.I)
    visti, pulito = set(), []
    for a in elenco or []:
        k = a["nome"].lower()
        if brutti.search(a["nome"]) or k in visti:
            continue
        visti.add(k)
        pulito.append(a)
    pulito.sort(key=lambda a: a["nome"].lower())
    _cat["app"], _cat["t"] = pulito, time.time()
    return pulito


def _parole(t):
    return [w for w in re.findall(r"[\wàèéìòù]+", t.lower()) if w not in STOP and len(w) > 1]


def cerca_programmi(testo, limite=12):
    toks = _parole(testo)
    if not toks:
        return programmi()[:limite]
    ris = []
    for a in programmi():
        n = a["nome"].lower()
        if all(t in n for t in toks):
            ris.append((0 if n.startswith(toks[0]) else 1, len(n), a))
    ris.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in ris[:limite]]


def apri_programma(app_id):
    if os.path.exists(app_id):
        os.startfile(app_id)
    else:
        subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app_id], creationflags=NO_FINESTRA)


# ======================================================================
# processi
# ======================================================================
_pc = {}
_io = {"utente": None}


def _utente():
    if _io["utente"] is None:
        try:
            _io["utente"] = psutil.Process().username()
        except Exception:
            _io["utente"] = ""
    return _io["utente"]


def _intoccabili():
    pid = os.getpid()
    ids = {pid}
    try:
        ids |= {p.pid for p in psutil.Process(pid).parents()}
    except Exception:
        pass
    return ids


def processi(ordine="memoria", limite=12):
    """Programmi in esecuzione raggruppati per nome, con memoria e CPU."""
    if psutil is None:
        raise RuntimeError("manca psutil")
    gruppi = {}
    vivi = set()
    n_cpu = psutil.cpu_count() or 1
    mio = _utente()
    for p in psutil.process_iter(["pid", "name", "memory_info", "username"]):
        try:
            pid, nome = p.info["pid"], (p.info["name"] or "").lower()
            if not nome or nome in ("system idle process", "memcompression", "registry"):
                continue
            vivi.add(pid)
            pr = _pc.setdefault(pid, p)
            cpu = pr.cpu_percent(None) / n_cpu
            mem = (p.info["memory_info"].rss if p.info["memory_info"] else 0) / 1048576
            g = gruppi.setdefault(nome, {"chiave": nome, "nome": re.sub(r"\.exe$", "", nome).capitalize(), "n": 0, "mem": 0.0, "cpu": 0.0, "proprio": True})
            g["n"] += 1
            g["mem"] += mem
            g["cpu"] += cpu
            if p.info.get("username") and mio and p.info["username"] != mio:
                g["proprio"] = False
        except Exception:
            continue
    for pid in list(_pc):
        if pid not in vivi:
            _pc.pop(pid, None)
    elenco = []
    for g in gruppi.values():
        g["chiudibile"] = g["proprio"] and g["chiave"] not in PROTETTI
        g["mem"], g["cpu"] = round(g["mem"]), round(g["cpu"], 1)
        elenco.append(g)
    elenco.sort(key=lambda x: x["cpu" if ordine == "cpu" else "mem"], reverse=True)
    return elenco[:limite]


def chiudi_processo(chiave):
    chiave = (chiave or "").lower()
    if chiave in PROTETTI:
        raise ValueError("è un programma di sistema: non lo chiudo")
    proteggi = _intoccabili()
    mio = _utente()
    da_chiudere = []
    for p in psutil.process_iter(["pid", "name", "username"]):
        try:
            if (p.info["name"] or "").lower() == chiave and p.info["pid"] not in proteggi and (not mio or p.info["username"] == mio):
                da_chiudere.append(p)
        except Exception:
            continue
    if not da_chiudere:
        raise ValueError("non lo trovo in esecuzione")
    for p in da_chiudere:
        try:
            p.terminate()
        except Exception:
            pass
    _, vivi = psutil.wait_procs(da_chiudere, timeout=3)
    for p in vivi:
        try:
            p.kill()
        except Exception:
            pass
    return len(da_chiudere)


# ======================================================================
# stato del PC
# ======================================================================
def _gb(n):
    return round(n / 1073741824, 1)


def dischi():
    out = []
    for p in psutil.disk_partitions(all=False):
        if "cdrom" in p.opts.lower() or not p.fstype:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
            if u.total < 5e8:
                continue
            out.append({"nome": p.device.rstrip("\\"), "totale": _gb(u.total), "usato": _gb(u.used), "libero": _gb(u.free), "perc": round(u.percent)})
        except Exception:
            continue
    return out


def batteria():
    try:
        b = psutil.sensors_battery()
        if b is None:
            return None
        return {"perc": round(b.percent), "carica": bool(b.power_plugged), "minuti": None if b.secsleft in (-1, -2) else round(b.secsleft / 60)}
    except Exception:
        return None


def _inizio_sessione():
    """Da quando il PC e' davvero acceso: con l'avvio rapido di Windows boot_time non si azzera mai,
    quindi guardo da quando e' partita la sessione (il piu' vecchio explorer.exe)."""
    try:
        t = [p.create_time() for p in psutil.process_iter(["name"]) if (p.info.get("name") or "").lower() == "explorer.exe"]
        if t:
            return max(min(t), psutil.boot_time())
    except Exception:
        pass
    return psutil.boot_time()


def acceso_da():
    s = int(time.time() - _inizio_sessione())
    g, r = divmod(s, 86400)
    o, r = divmod(r, 3600)
    return {"giorni": g, "ore": o, "minuti": r // 60}


def dati():
    vm = psutil.virtual_memory()
    return {"cpu": round(psutil.cpu_percent(None)), "ram": round(vm.percent), "ram_usata": _gb(vm.used), "ram_totale": _gb(vm.total),
            "dischi": dischi(), "batteria": batteria(), "acceso": acceso_da(), "processi": len(psutil.pids())}


def cartelle_grandi(tempo=25):
    """Dimensione delle cartelle principali della cartella utente (si ferma dopo 'tempo' secondi)."""
    scadenza = time.time() + tempo
    risultato = []
    parziale = False
    for c in sorted(CASA.iterdir()):
        if not c.is_dir() or c.name.startswith("."):
            continue
        tot = 0
        stack = [str(c)]
        while stack and time.time() < scadenza:
            d = stack.pop()
            try:
                with os.scandir(d) as it:
                    for e in it:
                        try:
                            if e.is_symlink():
                                continue
                            if e.is_dir(follow_symlinks=False):
                                stack.append(e.path)
                            else:
                                tot += e.stat(follow_symlinks=False).st_size
                        except Exception:
                            continue
            except Exception:
                continue
        if stack:
            parziale = True
        risultato.append({"nome": c.name, "percorso": str(c), "gb": round(tot / 1073741824, 2)})
        if time.time() >= scadenza:
            parziale = True
            break
    risultato.sort(key=lambda x: x["gb"], reverse=True)
    return {"cartelle": risultato[:15], "parziale": parziale}


# ======================================================================
# controlli del PC
# ======================================================================
def _tasto(vk, volte=1):
    for _ in range(volte):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def volume_su(passi=5):
    _tasto(0xAF, passi)


def volume_giu(passi=5):
    _tasto(0xAE, passi)


def volume_muto():
    _tasto(0xAD)


def volume_a(perc):
    perc = max(0, min(100, int(perc)))
    _tasto(0xAE, 50)
    _tasto(0xAF, round(perc / 2))


def _ps(cmd, timeout=15):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, timeout=timeout, creationflags=NO_FINESTRA)
    return r.stdout.decode("utf-8", "replace").strip(), r.returncode


def luminosita_leggi():
    out, rc = _ps("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness")
    return int(out.split()[0]) if out and out.split()[0].isdigit() else None


def luminosita_imposta(perc):
    perc = max(5, min(100, int(perc)))
    out, rc = _ps(f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods) | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1;Brightness={perc}}} | Out-Null")
    if rc != 0:
        raise RuntimeError("la luminosità non si può cambiare da qui su questo schermo")
    return perc


def blocca():
    ctypes.windll.user32.LockWorkStation()


def screenshot():
    from PIL import ImageGrab
    cart = CASA / "Pictures" / "Screenshots"
    cart.mkdir(parents=True, exist_ok=True)
    p = cart / datetime.datetime.now().strftime("Jarvis_%Y%m%d_%H%M%S.png")
    ImageGrab.grab(all_screens=True).save(p)
    return p


def spegni(azione):
    """azione: spegni, riavvia, sospendi. Spegni e riavvia partono dopo 30 secondi e si possono annullare."""
    if azione == "spegni":
        subprocess.Popen(["shutdown", "/s", "/t", "30"], creationflags=NO_FINESTRA)
    elif azione == "riavvia":
        subprocess.Popen(["shutdown", "/r", "/t", "30"], creationflags=NO_FINESTRA)
    elif azione == "sospendi":
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], creationflags=NO_FINESTRA)
    else:
        raise ValueError("azione sconosciuta")


def annulla_spegnimento():
    subprocess.run(["shutdown", "/a"], creationflags=NO_FINESTRA, capture_output=True)


# ======================================================================
# avvisi di salute (in background)
# ======================================================================
def _internet():
    try:
        socket.create_connection(("1.1.1.1", 53), 2).close()
        return True
    except Exception:
        return False


def controlla_salute(parla):
    if psutil is None:
        return
    time.sleep(60)
    ultimi, conta = {}, {"ram": 0, "cpu": 0, "rete": 0}
    rete_giu = False
    psutil.cpu_percent(None)

    def avvisa(chiave, titolo, testo, pausa):
        if time.time() - ultimi.get(chiave, 0) < pausa:
            return
        ultimi[chiave] = time.time()
        eventi.emetti("avviso", titolo=titolo, testo="SENTINEL")
        parla(testo)

    while True:
        try:
            if base.CONFIG.get("sentinel_avvisi", True) is not False:
                def _on(k):
                    return base.CONFIG.get("sentinel_" + k, True) is not False
                for d in (dischi() if _on("disco") else []):
                    if d["perc"] >= 90 or d["libero"] < 10:
                        avvisa("disco" + d["nome"], f"Disco {d['nome']} quasi pieno", f"Attenzione, il disco {d['nome'].replace(':', '')} è quasi pieno: restano {str(d['libero']).replace('.', ',')} gigabyte liberi.", 43200)
                conta["ram"] = conta["ram"] + 1 if _on("ram") and psutil.virtual_memory().percent >= 90 else 0
                if conta["ram"] >= 4:
                    top = processi("memoria", 1)
                    nome = top[0]["nome"] if top else "un programma"
                    avvisa("ram", "Memoria quasi esaurita", f"La memoria del computer è quasi esaurita. Il programma che ne usa di più è {nome}. Posso chiuderlo se vuoi.", 1800)
                conta["cpu"] = conta["cpu"] + 1 if _on("cpu") and psutil.cpu_percent(None) >= 90 else 0
                if conta["cpu"] >= 6:
                    top = processi("cpu", 1)
                    nome = top[0]["nome"] if top else "un programma"
                    avvisa("cpu", "Computer sotto sforzo", f"Il processore è al massimo da qualche minuto. Il programma più pesante è {nome}.", 1800)
                b = batteria() if _on("bat") else None
                if b and not b["carica"]:
                    if b["perc"] <= 10:
                        avvisa("bat10", "Batteria quasi scarica", f"Batteria al {b['perc']} percento. Collega subito il caricabatterie.", 600)
                    elif b["perc"] <= 20:
                        avvisa("bat20", "Batteria bassa", f"La batteria è al {b['perc']} percento. Ricordati di collegare il caricabatterie.", 1200)
                if _on("riavvio"):
                    giorni = (time.time() - _inizio_sessione()) / 86400
                    if giorni >= 7:
                        avvisa("riavvio", "Riavvio consigliato", f"Il computer è acceso da {int(giorni)} giorni. Un riavvio lo renderebbe più veloce, quando ti fa comodo.", 3 * 86400)
                if not _on("rete"):
                    rete_giu, conta["rete"] = False, 0
                elif _internet():
                    if rete_giu:
                        eventi.emetti("avviso", titolo="Connessione tornata", testo="SENTINEL")
                        parla("La connessione a internet è tornata.")
                    rete_giu, conta["rete"] = False, 0
                else:
                    conta["rete"] += 1
                    if conta["rete"] >= 2 and not rete_giu:
                        rete_giu = True
                        eventi.emetti("avviso", titolo="Internet non raggiungibile", testo="SENTINEL")
                        parla("La connessione a internet sembra caduta.")
        except Exception as e:
            print(f"(sentinel: {e})")
        time.sleep(30)


# ======================================================================
# comandi a voce
# ======================================================================
_att = {}
SI_NO = r"(sì|si|certo|ok|va bene|conferma|confermo|no|annulla|lascia stare|lascia perdere)"
PCWORD = r"\b(pc|computer|sistema|windows|audio del|notebook|portatile)\b"


def _attesa():
    return _att and time.time() - _att.get("t", 0) < 120


def riconosce(c):
    if re.search(r"che (ore|ora) (sono|è|e')\b.*\b(a|in|ad|nel|negli)\s+\w+", c):
        return False  # l'ora in un'altra citta' la dice BABEL
    if _attesa() and re.fullmatch(SI_NO, c.strip(" .!")):
        return True
    return re.search(
        r"\b(apri|avvia|lancia|chiudi|termina)\b|che (ore|ora)\b|che giorno|data di oggi|"
        r"\b(come sta|stato|prestazioni)\b.*" + PCWORD + r"|quanta (ram|memoria)|quanto spazio|spazio (libero|sul disco)|\bbatteria\b|da quanto.*acces[oa]|(file|cartelle|cosa) .*(pesan\w+|occup\w+ (pi[uù] )?spazio)|"
        r"cosa (mi )?rallenta|programmi che (consumano|rallentano)|"
        r"\b(alza|abbassa|aumenta|diminuisci|metti|imposta)\b.*\bvolume\b.*" + PCWORD + r"|volume (del|dal) (pc|computer)|"
        r"\b(muta|silenzia|togli l'audio|riattiva l'audio)\b.*" + PCWORD + r"|luminosit|\bblocca\b.*(" + PCWORD + r"|schermo)|"
        r"screenshot|schermata|cattura (lo )?schermo|"
        r"\b(spegni|riavvia|sospendi)\b.*" + PCWORD + r"|\b(stand-?by|ibernazione|sospensione)\b.*" + PCWORD + r"|" + PCWORD + r".*\b(stand-?by|ibernazione|sospensione)\b|annulla (lo )?spegnimento", c) is not None


def esegui(c):
    if _attesa() and re.fullmatch(SI_NO, c.strip(" .!")):
        return _conferma(c)
    if re.search(r"che (ore|ora)\b", c):
        return "Sono le " + datetime.datetime.now().strftime("%H e %M")
    if "che giorno" in c or "data di oggi" in c:
        return "Oggi è " + base.data_testo().split(", ore")[0]
    if re.search(r"annulla (lo )?spegnimento", c):
        annulla_spegnimento()
        return "Ho annullato lo spegnimento."
    if re.search(r"\b(spegni|riavvia|sospendi|stand-?by|ibernazione|sospensione)\b", c) and re.search(PCWORD, c):
        return _cmd_alimentazione(c)
    if re.search(r"screenshot|schermata|cattura (lo )?schermo", c):
        try:
            p = screenshot()
            return f"Ho salvato la schermata nella cartella Immagini, in Screenshots, con il nome {p.name}."
        except Exception as e:
            return f"Non sono riuscito a fare la schermata: {e}"
    if re.search(r"\bblocca\b", c):
        blocca()
        return "Blocco lo schermo."
    if re.search(r"luminosit", c):
        return _cmd_luminosita(c)
    if re.search(r"\bvolume\b|muta|silenzia|audio", c) and (re.search(PCWORD, c) or re.search(r"muta|silenzia|togli l'audio|riattiva l'audio", c)):
        return _cmd_volume(c)
    if re.search(r"cosa (mi )?rallenta|programmi che (consumano|rallentano)", c):
        return _cmd_pesanti()
    if re.search(r"quanta (ram|memoria)|quanto spazio|spazio (libero|sul disco)|\bbatteria\b|da quanto.*acces[oa]|\b(come sta|stato|prestazioni)\b|(file|cartelle|cosa) .*(pesan\w+|occup\w+ (pi[uù] )?spazio)", c):
        return _cmd_stato(c)
    if re.search(r"\b(chiudi|termina)\b", c):
        return _cmd_chiudi(c)
    return _cmd_apri(c)


def _cmd_apri(c):
    for nome, cmd in sorted(APP.items(), key=lambda x: -len(x[0])):
        if nome in c:
            subprocess.Popen(f'start "" "{cmd}"', shell=True)
            return f"Apro {nome}."
    for nome, url in SITI.items():
        if nome in c:
            webbrowser.open(url)
            return f"Apro {nome}."
    resto = re.sub(r"\b(apri|avvia|lancia|aprimi|il|lo|la|programma|applicazione|app)\b", " ", c)
    try:
        trovati = cerca_programmi(resto, 5)
    except Exception:
        trovati = []
    if trovati:
        apri_programma(trovati[0]["id"])
        return f"Apro {trovati[0]['nome']}."
    return "Non trovo quel programma tra quelli installati."


def _cmd_chiudi(c):
    if not psutil:
        return "Manca il componente per controllare i programmi."
    resto = re.sub(r"\b(chiudi|termina|il|lo|la|programma|applicazione|app|per favore)\b", " ", c).strip()
    chiave = next((p for n, p in sorted(PROCESSI.items(), key=lambda x: -len(x[0])) if n in resto), None)
    if not chiave:
        toks = _parole(resto)
        for g in processi("memoria", 60):
            if toks and all(t in g["chiave"] for t in toks) and g["chiudibile"]:
                chiave = g["chiave"]
                break
    if not chiave:
        return "Quale programma devo chiudere? Dimmi il nome, per esempio chiudi Chrome."
    n = sum(1 for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == chiave)
    if not n:
        return f"{re.sub(r'.exe$', '', chiave).capitalize()} non è aperto."
    if chiave in PROTETTI:
        return "Quello è un programma di sistema: non lo chiudo."
    _att.clear()
    _att.update({"tipo": "chiudi", "chiave": chiave, "t": time.time()})
    return f"Chiudo {re.sub(r'.exe$', '', chiave).capitalize()}? Se hai lavoro non salvato lo perdi. Dì sì o no."


def _cmd_alimentazione(c):
    azione = "spegni" if "spegni" in c else "riavvia" if "riavvia" in c else "sospendi"
    _att.clear()
    _att.update({"tipo": azione, "t": time.time()})
    nome = {"spegni": "spengo il computer", "riavvia": "riavvio il computer", "sospendi": "metto il computer in sospensione"}[azione]
    return f"Confermi? {nome.capitalize()}. Dì sì o no."


def _conferma(c):
    a = dict(_att)
    _att.clear()
    if re.match(r"(no|annulla|lascia)", c.strip()):
        return "Va bene, non faccio niente."
    if a["tipo"] == "chiudi":
        try:
            n = chiudi_processo(a["chiave"])
            return f"Fatto, ho chiuso {re.sub(r'.exe$', '', a['chiave']).capitalize()}."
        except Exception as e:
            return f"Non riesco a chiuderlo: {e}"
    spegni(a["tipo"])
    if a["tipo"] == "sospendi":
        return "Metto il computer in sospensione."
    return "Va bene. Tra trenta secondi " + ("spengo" if a["tipo"] == "spegni" else "riavvio") + " il computer. Dì annulla lo spegnimento per fermarmi."


def _cmd_volume(c):
    try:
        if re.search(r"muta|silenzia|togli l'audio|riattiva l'audio", c):
            volume_muto()
            return "Fatto."
        m = re.search(r"(\d{1,3})\s*(?:%|per ?cento)?", c)
        if m and re.search(r"\b(al|a|imposta|metti)\b", c):
            volume_a(int(m.group(1)))
            return f"Volume al {min(100, int(m.group(1)))} percento."
        if re.search(r"alza|aumenta|più forte|su\b", c):
            volume_su(5)
            return "Ho alzato il volume."
        if re.search(r"abbassa|diminuisci|più piano|giù", c):
            volume_giu(5)
            return "Ho abbassato il volume."
    except Exception as e:
        return f"Non riesco a regolare il volume: {e}"
    return "Dimmi se alzare, abbassare o a quanto impostare il volume."


def _cmd_luminosita(c):
    try:
        m = re.search(r"(\d{1,3})\s*(?:%|per ?cento)?", c)
        if m:
            v = luminosita_imposta(int(m.group(1)))
            return f"Luminosità al {v} percento."
        att = luminosita_leggi()
        if att is None:
            return "Non riesco a leggere la luminosità di questo schermo."
        if re.search(r"alza|aumenta|più", c):
            return f"Luminosità al {luminosita_imposta(att + 20)} percento."
        if re.search(r"abbassa|diminuisci|meno", c):
            return f"Luminosità al {luminosita_imposta(att - 20)} percento."
        return f"La luminosità è al {att} percento."
    except Exception as e:
        return f"Non riesco a cambiare la luminosità: {e}"


def _cmd_pesanti():
    try:
        mem = processi("memoria", 3)
        cpu = processi("cpu", 1)
    except Exception as e:
        return f"Non riesco a leggere i programmi: {e}"
    t = "Quelli che usano più memoria sono " + ", ".join(f"{g['nome']} con {g['mem'] / 1024:.1f} gigabyte".replace(".", ",") for g in mem) + "."
    if cpu and cpu[0]["cpu"] >= 5:
        t += f" Il più pesante per il processore è {cpu[0]['nome']}."
    return t + " Se vuoi, dì chiudi seguito dal nome."


def _cmd_stato(c):
    try:
        d = dati()
    except Exception as e:
        return f"Non riesco a leggere lo stato: {e}"
    if re.search(r"batteria", c):
        b = d["batteria"]
        if not b:
            return "Questo computer non ha una batteria."
        t = f"La batteria è al {b['perc']} percento" + (", in carica." if b["carica"] else ".")
        if not b["carica"] and b["minuti"]:
            t += f" Dovrebbe durare circa {b['minuti'] // 60} ore e {b['minuti'] % 60} minuti."
        return t
    if re.search(r"da quanto", c):
        a = d["acceso"]
        return f"Il computer è acceso da {a['giorni']} giorni, {a['ore']} ore e {a['minuti']} minuti." if a["giorni"] else f"Il computer è acceso da {a['ore']} ore e {a['minuti']} minuti."
    if re.search(r"ram|memoria", c):
        return f"La memoria è usata al {d['ram']} percento: {str(d['ram_usata']).replace('.', ',')} gigabyte su {str(d['ram_totale']).replace('.', ',')}."
    if re.search(r"spazio|disco", c):
        return " ".join(f"Il disco {x['nome'].replace(':', '')} ha {str(x['libero']).replace('.', ',')} gigabyte liberi su {str(x['totale']).replace('.', ',')}." for x in d["dischi"][:3])
    t = f"Il processore è al {d['cpu']} percento, la memoria al {d['ram']}."
    if d["dischi"]:
        x = d["dischi"][0]
        t += f" Il disco {x['nome'].replace(':', '')} ha {str(x['libero']).replace('.', ',')} gigabyte liberi."
    if d["batteria"]:
        t += f" Batteria al {d['batteria']['perc']} percento" + (", in carica." if d["batteria"]["carica"] else ".")
    return t
