"""Collegamento col telefono: piccolo server nella rete di casa (o via Tailscale).

Il telefono apre l'indirizzo di Jarvis nel browser, si abbina con un codice a 6 cifre
(o inquadrando il QR) e poi usa gli stessi agenti del computer. Le chiavi e i dati
restano sul PC: al telefono arrivano solo le risposte.
"""
import hashlib
import io
import json
import os
import queue
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path

import base
import eventi

AQUI = Path(__file__).parent
FILE = base.DATI / "telefono.json"
PORTA = 8765
BLOCCATI = ("telefono_", "esci", "pronto_pc", "diagnosi_", "aggiorna_")

_api = None
_server = None
_lock = threading.Lock()
_clienti = []           # code degli eventi (uno per telefono collegato)
_codice = {"v": "", "scade": 0.0}
_tentativi = {}         # ip -> (errori, blocco_fino)


# ---------------- dati ----------------
def _leggi():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("attivo", False)
    d.setdefault("dispositivi", [])
    return d


def _scrivi(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _hash(t):
    return hashlib.sha256(t.encode()).hexdigest()


def _ip_lan():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _ip_tutti():
    out = []
    try:
        for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            a = i[4][0]
            if a not in out and not a.startswith(("127.", "169.254.")):
                out.append(a)
    except Exception:
        pass
    return out


def _ip_tailscale():
    try:
        for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            if i[4][0].startswith("100."):
                return i[4][0]
    except Exception:
        pass
    return ""


def nuovo_codice():
    _codice["v"] = "%06d" % secrets.randbelow(1000000)
    _codice["scade"] = time.time() + 600
    return _codice["v"]


def _qr_svg(testo):
    try:
        import segno
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "segno"], timeout=120, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            import segno
        except Exception:
            return ""
    b = io.BytesIO()
    segno.make(testo, error="m").save(b, kind="svg", scale=6, border=2, dark="#04121c", light="#ffffff", xmldecl=False, svgns=True)
    return b.getvalue().decode("utf-8")


# ---------------- stato per le Impostazioni ----------------
def stato():
    d = _leggi()
    if d["attivo"] and (not _codice["v"] or time.time() > _codice["scade"]):
        nuovo_codice()
    ip = _ip_lan()
    ts = _ip_tailscale()
    url = f"http://{ip}:{PORTA}"
    out = {"attivo": d["attivo"], "url": url, "tailscale": f"http://{ts}:{PORTA}" if ts else "", "porta": PORTA, "tutti": _ip_tutti(),
           "dispositivi": [{"id": x["id"], "nome": x["nome"], "data": x["data"], "ultimo": x.get("ultimo", 0)} for x in d["dispositivi"]]}
    if d["attivo"]:
        out["codice"] = _codice["v"]
        out["scade"] = int(_codice["scade"] - time.time())
        out["qr"] = _qr_svg(f"{url}/?c={_codice['v']}")
    return out


def attiva(si):
    d = _leggi()
    d["attivo"] = bool(si)
    _scrivi(d)
    if si:
        avvia(_api)
        nuovo_codice()
    else:
        ferma()
    return stato()


def revoca(i):
    d = _leggi()
    d["dispositivi"] = [x for x in d["dispositivi"] if x["id"] != i]
    _scrivi(d)
    return stato()


def _valido(token):
    if not token:
        return None
    h = _hash(token)
    d = _leggi()
    for x in d["dispositivi"]:
        if secrets.compare_digest(x["hash"], h):
            if time.time() - x.get("ultimo", 0) > 300:
                x["ultimo"] = int(time.time())
                _scrivi(d)
            return x
    return None


# ---------------- pagine ----------------
PAGINA_ACCESSO = """<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#02070d"><title>Jarvis</title><style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#02070d;color:#d8eefb;font-family:Segoe UI,Roboto,sans-serif}
.b{width:min(340px,90vw);text-align:center}h1{letter-spacing:8px;color:#5fe3ff;font-weight:500;margin:0}small{color:#ffb347;letter-spacing:4px;font-size:11px}
p{color:#7fa6bb;font-size:14px;line-height:1.5}input{width:100%;box-sizing:border-box;font-size:30px;letter-spacing:10px;text-align:center;padding:12px;background:#05182a;color:#d8eefb;border:1px solid #14587a;border-radius:10px;margin:10px 0}
button{width:100%;padding:14px;font-size:15px;letter-spacing:3px;background:#07344d;color:#5fe3ff;border:1px solid #5fe3ff;border-radius:10px}#m{color:#ff6b6b;min-height:22px;font-size:14px}</style></head>
<body><div class="b"><h1>JARVIS</h1><small>COLLEGAMENTO TELEFONO</small>
<p>Sul computer apri Jarvis, poi Impostazioni, Telefono, e scrivi qui il codice a 6 cifre.</p>
<input id="c" inputmode="numeric" maxlength="6" autocomplete="one-time-code" placeholder="------" aria-label="Codice di abbinamento"><button id="v">COLLEGA</button><div id="m" role="status"></div></div>
<script>
function vai(){var c=document.getElementById('c').value.trim();if(c.length<6){m.textContent='Scrivi le 6 cifre.';return}
fetch('/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({codice:c,nome:navigator.userAgent})}).then(function(r){return r.json()}).then(function(j){if(j.ok)location.href='/';else m.textContent=j.msg||'Codice non valido.'}).catch(function(){m.textContent='Non riesco a raggiungere il computer.'})}
v.onclick=vai;c.onkeydown=function(e){if(e.key==='Enter')vai()};
var q=new URLSearchParams(location.search).get('c');if(q){c.value=q;vai()}
</script></body></html>"""

SHIM = '<script src="/offline.js"></script><script src="/strumenti.js"></script><script src="/foto.js"></script><script src="/web.js"></script><script src="/spotify.js"></script><script src="/voce_tel.js"></script>'

MANIFEST = {"id": "/", "name": "Jarvis", "short_name": "Jarvis", "description": "Il tuo assistente personale", "lang": "it", "start_url": "/", "scope": "/",
            "display": "standalone", "orientation": "portrait", "background_color": "#02070d", "theme_color": "#02070d",
            "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
                      {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
                      {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}


SW_JS = r"""
const V = 'jv13';
const STATICI = ['/offline.js', '/strumenti.js', '/foto.js', '/web.js', '/spotify.js', '/voce_tel.js', '/manifest.json', '/icon-192.png', '/icon-512.png'];
self.addEventListener('install', function (e) { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(caches.keys().then(function (k) { var vecchie = k.filter(function (x) { return x !== V; });
  /* porto con me la pagina salvata, cosi' l'app si apre anche subito dopo un aggiornamento */
  return Promise.all(vecchie.map(function (x) { return caches.open(x).then(function (c) { return c.match('/__app'); }); })).then(function (r) { var hit = r.filter(Boolean)[0]; return hit ? caches.open(V).then(function (n) { return n.match('/__app').then(function (g) { if (!g) return n.put('/__app', hit); }); }) : null; })
    .then(function () { return Promise.all(vecchie.map(function (x) { return caches.delete(x); })); }); }).then(function () { return self.clients.claim(); })); });
self.addEventListener('push', function (e) {
  var d = {}; try { d = e.data.json(); } catch (x) {}
  e.waitUntil(self.clients.matchAll({type: 'window'}).then(function (c) {
    c.forEach(function (w) { w.postMessage({push: d}); });
    if (!d.forza && c.some(function (w) { return w.visibilityState === 'visible'; })) return;
    return self.registration.showNotification(d.titolo || 'Jarvis', {body: d.testo || '', icon: '/icon-192.png', badge: '/icon-192.png', tag: 'jarvis', renotify: true, vibrate: [200, 100, 200]});
  }));
});
self.addEventListener('notificationclick', function (e) {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: 'window'}).then(function (c) { if (c.length) return c[0].focus(); return self.clients.openWindow('/'); }));
});
self.addEventListener('fetch', function (e) {
  var r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  if (r.mode === 'navigate' || (u.pathname === '/' && r.headers.get('X-Refresh'))) {
    e.respondWith(fetch(r).then(function (resp) {
      if (resp.ok && resp.headers.get('X-Jarvis-App')) { var c = resp.clone(); caches.open(V).then(function (k) { k.put('/__app', c); }); return resp; }
      if (resp.ok) return resp;
      /* risposta d'errore (es. Tailscale che dice 502 perche' Jarvis sul PC e' spento): uso la copia salvata */
      return caches.match('/__app').then(function (c) { return c || resp; });
    }).catch(function () { return caches.match('/__app').then(function (c) { return c || new Response('<meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><body style="background:#02070d;color:#5fe3ff;font-family:sans-serif;text-align:center;padding-top:30vh">Jarvis non e raggiungibile.<br>Controlla che il PC sia acceso e Tailscale attivo.', {headers: {'Content-Type': 'text/html'}}); }); }));
    return;
  }
  if (STATICI.indexOf(u.pathname) > -1) {
    e.respondWith(caches.open(V).then(function (k) { return k.match(r).then(function (hit) {
      return fetch(r).then(function (resp) { if (resp.ok) { k.put(r, resp.clone()); return resp; } return hit || resp; }).catch(function () { return hit || Response.error(); });
    }); }));
  }
});
"""


def _icona(n):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (n, n), (2, 7, 13, 255))
    d = ImageDraw.Draw(img)
    c, r = n / 2, n * 0.34
    d.ellipse((c - r, c - r, c + r, c + r), outline=(95, 227, 255, 255), width=max(3, n // 40))
    r2 = n * 0.2
    d.ellipse((c - r2, c - r2, c + r2, c + r2), outline=(47, 180, 221, 255), width=max(2, n // 64))
    r3 = n * 0.07
    d.ellipse((c - r3, c - r3, c + r3, c + r3), fill=(255, 179, 71, 255))
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


# ---------------- server ----------------
class Gestore(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _token(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c["jt"].value if "jt" in c else ""

    def _invia(self, codice, corpo, tipo="application/json; charset=utf-8", extra=None):
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        self.send_response(codice)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    def _json(self, codice, obj, extra=None):
        self._invia(codice, json.dumps(obj, ensure_ascii=False, default=str), extra=extra)

    def do_HEAD(self):
        self._invia(200, b"", "text/html; charset=utf-8")

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/manifest.json":
            return self._invia(200, json.dumps(MANIFEST), "application/manifest+json")
        if p in ("/icon-192.png", "/icon-512.png"):
            return self._invia(200, _icona(192 if "192" in p else 512), "image/png", {"Cache-Control": "max-age=86400"})
        if p == "/sw.js":
            return self._invia(200, SW_JS, "application/javascript")
        if p == "/ping":
            return self._json(200, {"ok": True})
        if p in ("/offline.js", "/strumenti.js", "/foto.js", "/web.js", "/spotify.js", "/voce_tel.js"):
            f = AQUI / "ui" / p[1:]
            return self._invia(200, f.read_bytes() if f.exists() else b"", "application/javascript; charset=utf-8")
        ok = _valido(self._token())
        if p in ("/", "/index.html"):
            if not ok:
                return self._invia(200, PAGINA_ACCESSO, "text/html; charset=utf-8")
            html = (AQUI / "ui" / "index.html").read_text(encoding="utf-8")
            html = html.replace("<head>", '<head><link rel="manifest" href="/manifest.json"><link rel="icon" href="/icon-192.png">' + SHIM, 1)
            return self._invia(200, html, "text/html; charset=utf-8", {"X-Jarvis-App": "1"})
        if not ok:
            return self._json(401, {"err": "non abbinato"})
        if p == "/api/_lista":
            nomi = [n for n in dir(_api) if not n.startswith("_") and callable(getattr(_api, n)) and not n.startswith(BLOCCATI)]
            return self._json(200, nomi)
        if p == "/ev":
            return self._flusso()
        if p == "/push/chiave":
            try:
                if _pywebpush() is None:
                    raise RuntimeError("manca pywebpush")
                return self._json(200, {"chiave": _chiave_pubblica()})
            except Exception as e:
                return self._json(200, {"err": str(e)[:150]})
        self._json(404, {"err": "non trovato"})

    def _flusso(self):
        q = queue.Queue(maxsize=200)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        with _lock:
            _clienti.append(q)
        try:
            self.wfile.write(b": ok\n\n")
            self.wfile.flush()
            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(("data: " + msg + "\n\n").encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": .\n\n")
                self.wfile.flush()
        except Exception:
            pass
        finally:
            with _lock:
                if q in _clienti:
                    _clienti.remove(q)

    def _foto(self):
        if not _valido(self._token()):
            return self._json(401, {"err": "non abbinato"})
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 60_000_000:
            self.rfile.read(min(n, 1_000_000))
            return self._json(200, {"err": "file troppo grande"})
        dati = self.rfile.read(n)
        import urllib.parse as _up
        nome = _up.parse_qs(self.path.partition("?")[2]).get("nome", ["foto.jpg"])[0]
        try:
            from agenti import foto
            return self._json(200, {"ok": True, "percorso": foto.salva_da_telefono(nome, dati)})
        except Exception as e:
            return self._json(200, {"err": str(e)[:150]})

    def _stt(self):
        """Voce dal telefono: audio grezzo 16 kHz mono 16 bit -> testo, con Vosk sul PC (offline)."""
        if not _valido(self._token()):
            return self._json(401, {"err": "non abbinato"})
        n = int(self.headers.get("Content-Length") or 0)
        dati = self.rfile.read(n) if 0 < n <= 2_000_000 else b""
        try:
            import base as _b
            import vosk_it
            # di norma sul telefono ascolta Chrome (piu' affidabile); il PC trascrive solo se hai scelto "Solo offline"
            if str(_b.CONFIG.get("riconoscimento", "auto")) != "offline" or not vosk_it.disponibile():
                return self._json(200, {"pronto": False})
            if not dati:
                return self._json(200, {"pronto": True})
            import array
            a = array.array("h")
            a.frombytes(dati[: len(dati) // 2 * 2])
            picco = max((abs(x) for x in a), default=0)
            modo = str(_b.CONFIG.get("riconoscimento", "auto"))
            t, motore = "", ""
            if modo != "offline":
                try:
                    import speech_recognition as _sr
                    t = _sr.Recognizer().recognize_google(_sr.AudioData(dati, 16000, 2), language="it-IT").lower()
                    motore = "google"
                except Exception:
                    t = ""
            if not t:
                t = vosk_it.trascrivi_pcm(dati) or ""
                motore = "vosk"
            try:
                import wave
                with wave.open(str(_b.DATI / "ultimo_tel.wav"), "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(16000)
                    w.writeframes(dati)
            except Exception:
                pass
            try:
                with open(_b.DATI / "mic.log", "a", encoding="utf-8") as fh:
                    fh.write(time.strftime("%H:%M:%S ") + "telefono: %.1fs, picco %d, %s, testo: %s\n" % (len(a) / 16000, picco, motore, t[:60]))
            except Exception:
                pass
            return self._json(200, {"pronto": True, "t": t})
        except Exception as e:
            return self._json(200, {"pronto": False, "err": str(e)[:120]})

    def do_POST(self):
        if self.path.split("?")[0] == "/foto":
            return self._foto()
        if self.path.split("?")[0] == "/stt":
            return self._stt()
        n = int(self.headers.get("Content-Length") or 0)
        try:
            dati = json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n < 2_000_000 else {}
        except Exception:
            dati = {}
        p = self.path.split("?")[0]
        if p == "/pair":
            return self._abbina(dati)
        if not _valido(self._token()):
            return self._json(401, {"err": "non abbinato"})
        if p == "/sync":
            return self._sincronizza(dati)
        if p == "/tts":
            testo = str(dati.get("testo", ""))[:700]
            mp3, errore = b"", ""
            try:
                import voce as _v
                mp3 = _v.mp3_per_telefono(testo) if testo.strip() else b""
            except Exception as e:
                errore = str(e)[:100]
                print("(tts telefono:", e, ")")
            try:
                with open(base.DATI / "mic.log", "a", encoding="utf-8") as fh:
                    fh.write(time.strftime("%H:%M:%S ") + "voce telefono: %s, %d byte %s [%s]\n" % (base.CONFIG.get("voce"), len(mp3), errore, testo[:40]))
            except Exception:
                pass
            if not mp3:
                return self._json(200, {"err": "voce non disponibile"})
            return self._invia(200, mp3, "audio/mpeg")
        if p == "/chiavi":
            # le chiavi AI vanno solo al telefono gia' abbinato e restano solo li'
            try:
                import memoria as _mem
                r = {"p": _mem.profilo(), "s": _mem.stile()}
                if not dati.get("solo_memoria"):
                    import motore as _mot
                    r["k"] = {k: v for k, v in (_mot._chiavi() or {}).items() if isinstance(v, str) and v}
                    try:
                        import spotify as _sp
                        if _sp.collegato():
                            _d = _sp._leggi()
                            r["sp"] = {"cid": _d["client_id"], "rt": _d["refresh_token"], "scope": _d.get("scope", "")}
                    except Exception:
                        pass
                    import base as _b
                    _mx = [{"n": a.get("nome", a["utente"]), "u": a["utente"], "p": a["password"]}
                           for a in (_b.CONFIG.get("account_email") or [])
                           if a.get("utente") and a.get("password") and "gmail" in str(a.get("server", "imap.gmail.com")).lower()]
                    if _mx:
                        r["mx"] = _mx
                    _ic = _b.CONFIG.get("google_ical") or []
                    if isinstance(_ic, str):
                        _ic = [_ic]
                    if _ic:
                        r["ic"] = [u for u in _ic if isinstance(u, str) and u.startswith("https://")]
                    if _b.CONFIG.get("proxy_url") and _b.CONFIG.get("proxy_chiave"):
                        r["x"] = {"u": _b.CONFIG["proxy_url"], "k": _b.CONFIG["proxy_chiave"]}
                return self._json(200, r)
            except Exception as e:
                return self._json(200, {"err": str(e)[:120]})
        if p == "/push/iscrivi":
            sub = dati.get("sub") or {}
            if not str(sub.get("endpoint", "")).startswith("https://"):
                return self._json(200, {"err": "iscrizione non valida"})
            d = _leggi()
            h = _hash(self._token())
            for x in d["dispositivi"]:
                if secrets.compare_digest(x["hash"], h):
                    x["push"] = sub
            _scrivi(d)
            return self._json(200, {"ok": True})
        if p == "/push/prova":
            n, err = _manda_push("Jarvis", "Le notifiche funzionano.", True)
            return self._json(200, {"ok": True, "inviate": n, "errori": err})
        if p.startswith("/api/"):
            nome = p[5:]
            if not re.fullmatch(r"[a-z][a-z0-9_]*", nome) or nome.startswith(BLOCCATI) or not callable(getattr(_api, nome, None)):
                return self._json(404, {"err": "funzione non disponibile"})
            try:
                r = getattr(_api, nome)(*(dati.get("args") or []))
                return self._json(200, {"r": r})
            except Exception as e:
                return self._json(200, {"err": str(e)[:200]})
        self._json(404, {"err": "non trovato"})

    def _sincronizza(self, dati):
        """Applica sul PC, nell'ordine, le modifiche fatte dal telefono a PC spento. Ogni modifica ha un numero: se arriva due volte non si ripete."""
        d = _leggi()
        gia = set(d.get("applicate", []))
        fatte = []
        for op in (dati.get("ops") or [])[:500]:
            q, n = str(op.get("q", ""))[:40], str(op.get("n", ""))
            if q in gia:
                fatte.append(q)
                continue
            if not re.fullmatch(r"(codex_[a-z_]+|invia|sp_token|agenda_aggiungi|nexus_fatto_aggiungi|nexus_fatto_modifica|nexus_fatto_togli|nexus_pers_salva|impostazioni_salva|aurora_config_salva|agenda_completa|agenda_elimina|agenda_posticipa)", n) or n in ("codex_file",) or not callable(getattr(_api, n, None)):
                fatte.append(q)       # funzione non ammessa: la scarto
                continue
            try:
                getattr(_api, n)(*(op.get("a") or []))
            except Exception:
                continue              # resta in coda e riprova alla prossima sincronizzazione
            fatte.append(q)
            gia.add(q)
        d = _leggi()
        d["applicate"] = list(gia)[-1000:]
        _scrivi(d)
        self._json(200, {"fatte": fatte})

    def _abbina(self, dati):
        ip = self.client_address[0]
        err, blocco = _tentativi.get(ip, (0, 0))
        if time.time() < blocco:
            return self._json(200, {"ok": False, "msg": "Troppi tentativi: riprova tra un minuto."})
        c = str(dati.get("codice", "")).strip()
        if not _leggi()["attivo"] or not _codice["v"] or time.time() > _codice["scade"] or not secrets.compare_digest(c, _codice["v"]):
            err += 1
            _tentativi[ip] = (err, time.time() + 60 if err >= 5 else 0)
            return self._json(200, {"ok": False, "msg": "Codice non valido o scaduto."})
        _tentativi.pop(ip, None)
        token = secrets.token_urlsafe(32)
        ua = str(dati.get("nome", ""))
        nome = "Telefono Android" if "Android" in ua else "iPhone" if "iPhone" in ua else "Dispositivo"
        d = _leggi()
        d["dispositivi"].append({"id": secrets.token_hex(4), "nome": nome, "hash": _hash(token), "data": time.strftime("%d/%m/%Y"), "ultimo": int(time.time())})
        _scrivi(d)
        _codice["v"] = ""       # il codice vale una volta sola
        cook = f"jt={token}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax"
        self._json(200, {"ok": True}, {"Set-Cookie": cook})


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # il telefono che chiude la connessione e' normale: niente messaggi d'errore nel registro
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, TimeoutError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)
    allow_reuse_address = True



# ---------------- notifiche push (anche con l'app chiusa) ----------------
VAPID = base.DATI / "vapid.pem"


def _pywebpush():
    try:
        import pywebpush
        return pywebpush
    except ImportError:
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pywebpush"], timeout=180, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            import pywebpush
            return pywebpush
        except Exception:
            return None


def _chiave_pubblica():
    import base64
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    if VAPID.exists():
        v = Vapid.from_file(str(VAPID))
    else:
        v = Vapid()
        v.generate_keys()
        VAPID.parent.mkdir(exist_ok=True)
        v.save_key(str(VAPID))
    pub = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(pub).rstrip(b"=").decode()


def _manda_push(titolo, testo, forza=False):
    """Ritorna (inviate, errori) per poter spiegare cosa non va."""
    d = _leggi()
    iscritti = [x for x in d["dispositivi"] if x.get("push")]
    if not iscritti:
        return 0, ["Nessun telefono ha attivato le notifiche."]
    pw = _pywebpush()
    if pw is None:
        return 0, ["Sul PC non riesco a installare il componente delle notifiche (pywebpush)."]
    morti, ok, errori = [], 0, []
    for x in iscritti:
        try:
            pw.webpush(subscription_info=x["push"], data=json.dumps({"titolo": titolo, "testo": testo, "forza": forza}, ensure_ascii=False),
                       vapid_private_key=str(VAPID), vapid_claims={"sub": "mailto:jarvis@localhost.invalid"}, ttl=3600)
            ok += 1
        except Exception as e:
            r = getattr(e, "response", None)
            if r is not None and getattr(r, "status_code", 0) in (404, 410):
                morti.append(x["id"])
                errori.append("Iscrizione scaduta: riattiva le notifiche dal telefono.")
            else:
                errori.append(str(e)[:160])
    if morti:
        d = _leggi()
        for x in d["dispositivi"]:
            if x["id"] in morti:
                x.pop("push", None)
        _scrivi(d)
    return ok, errori


def _notifica(tipo, dati):
    if tipo == "avviso":
        threading.Thread(target=_manda_push, args=(str(dati.get("titolo", "Jarvis")), str(dati.get("testo", ""))), daemon=True).start()


def _inoltra(tipo, dati):
    if not _clienti:
        return
    try:
        msg = json.dumps(dict(dati, tipo=tipo), ensure_ascii=False, default=str)
    except Exception:
        return
    with _lock:
        for q in list(_clienti):
            try:
                q.put_nowait(msg)
            except queue.Full:
                pass


def avvia(api):
    global _api, _server
    _api = api
    if _server is not None:
        return True
    try:
        _server = _Server(("0.0.0.0", PORTA), Gestore)
    except OSError:
        _server = None
        return False
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    return True


def ferma():
    global _server
    s, _server = _server, None
    if s:
        threading.Thread(target=lambda: (s.shutdown(), s.server_close()), daemon=True).start()
    with _lock:
        _clienti.clear()


def parti(api):
    """Chiamata all'avvio di Jarvis: accende il server solo se l'hai attivato tu."""
    global _api
    _api = api
    eventi.sottoscrivi(_inoltra)
    eventi.sottoscrivi(_notifica)
    if _leggi()["attivo"]:
        avvia(api)
        nuovo_codice()
