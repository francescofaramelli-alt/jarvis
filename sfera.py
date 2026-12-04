"""Sfera di Jarvis: una piccola sfera rotonda sempre in primo piano, con l'atomo in miniatura.
Clic = apre Jarvis, trascina = sposta, tasto destro = menu (Nascondi, Chiudi Jarvis...).
Fatta con Tkinter (gia' incluso in Python): finestra senza bordi e con sfondo trasparente, quindi e' davvero solo una sfera."""
import json
import math
import queue
import threading
import time

import base
import eventi
from voce import STATO

S = 84  # lato della finestra in pixel
TEMI = {  # nucleo, anello 1, anello 2
    "cielo": ("#5fe3ff", "#ffb347", "#5fe3ff"), "ambra": ("#ffb347", "#ff7a3d", "#ffd27a"), "verde": ("#6dffb0", "#d9ff6d", "#6dffb0"),
    "rosso": ("#ff5c6c", "#ffb347", "#ff8a95"), "viola": ("#b98cff", "#ff8fd0", "#b98cff"), "chiaro": ("#2aa8d6", "#c46a00", "#2aa8d6")}
_s = {"azioni": {}, "avvio": False, "coda": queue.Queue(), "attivo": False}
TRASP = "#010203"


def _cfg(chiave, valore=None, leggi=False):
    if leggi:
        return base.CONFIG.get(chiave)
    base.CONFIG[chiave] = valore
    try:
        with open(base.FILE_CONFIG, encoding="utf-8-sig") as f:
            c = json.load(f)
        c[chiave] = valore
        with open(base.FILE_CONFIG, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("(sfera config:", e, ")")


def _mix(a, b, t):
    pa = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    pb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(pa[i] + (pb[i] - pa[i]) * t) for i in range(3))


def _scala_dpi(root):
    try:
        import ctypes
        return max(1.0, ctypes.windll.user32.GetDpiForWindow(root.winfo_id()) / 96.0)
    except Exception:
        return 1.0


def _ciclo():
    """Il filo della sfera: tutta la grafica sta qui dentro (Tkinter vuole un solo filo)."""
    import tkinter as tk
    root = tk.Tk()
    root.title("Jarvis Sfera")
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    try:
        root.attributes("-transparentcolor", TRASP)
    except Exception:
        pass
    root.configure(bg=TRASP)
    cv = tk.Canvas(root, width=S, height=S, bg=TRASP, highlightthickness=0, bd=0)
    cv.pack()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    x, y = _cfg("sfera_x", leggi=True), _cfg("sfera_y", leggi=True)
    if not isinstance(x, int) or not isinstance(y, int) or not (-S < x < sw - 20) or not (-S < y < sh - 20):
        x, y = sw - S - 30, sh - S - 90
    root.geometry(f"{S}x{S}+{x}+{y}")
    st = {"stato": "ascolto", "avviso": 0.0, "t0": time.time(), "d0": None, "pos": None, "visibile": True, "tema": base.CONFIG.get("tema", "cielo")}
    mic = tk.BooleanVar(value=not STATO["ascolto_off"])
    voce = tk.BooleanVar(value=not STATO["silenzioso"])

    def azione(n):
        f = _s["azioni"].get(n)
        if f:
            threading.Thread(target=f, daemon=True).start()

    def toggla(cosa):
        if cosa == "mic":
            STATO["ascolto_off"] = not mic.get()  # la casella e' gia' cambiata
            eventi.emetti("sync", ascolto=not STATO["ascolto_off"])
            eventi.emetti("stato", stato="ascolto")
        else:
            STATO["silenzioso"] = not voce.get()
            eventi.emetti("sync", voce=not STATO["silenzioso"])

    menu = tk.Menu(root, tearoff=0)
    menu.add_command(label="Apri Jarvis", command=lambda: azione("apri"))
    menu.add_checkbutton(label="Microfono acceso", variable=mic, command=lambda: toggla("mic"))
    menu.add_checkbutton(label="Voce attiva", variable=voce, command=lambda: toggla("voce"))
    menu.add_separator()
    menu.add_command(label="Nascondi la sfera", command=lambda: mostra(False))
    menu.add_command(label="Chiudi Jarvis", command=lambda: azione("chiudi"))

    def premuto(e):
        st["d0"] = (e.x_root, e.y_root, root.winfo_x(), root.winfo_y())

    def trascinato(e):
        if st["d0"]:
            x0, y0, wx, wy = st["d0"]
            root.geometry(f"+{wx + e.x_root - x0}+{wy + e.y_root - y0}")

    def rilasciato(e):
        d = st["d0"]
        st["d0"] = None
        if not d:
            return
        if abs(e.x_root - d[0]) + abs(e.y_root - d[1]) < 5:
            azione("apri")
        else:
            _cfg("sfera_x", root.winfo_x())
            _cfg("sfera_y", root.winfo_y())

    def destro(e):
        mic.set(not STATO["ascolto_off"])
        voce.set(not STATO["silenzioso"])
        try:
            root.focus_force()
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    cv.bind("<ButtonPress-1>", premuto)
    cv.bind("<B1-Motion>", trascinato)
    cv.bind("<ButtonRelease-1>", rilasciato)
    cv.bind("<Button-3>", destro)

    def anello(cx, cy, a, b, ang, colore, w=2):
        pts = []
        for i in range(0, 41):
            f = i / 40 * 2 * math.pi
            px, py = a * math.cos(f), b * math.sin(f)
            pts += [cx + px * math.cos(ang) - py * math.sin(ang), cy + px * math.sin(ang) + py * math.cos(ang)]
        cv.create_line(*pts, fill=colore, width=w, smooth=True)

    def disegna():
        # comandi arrivati dagli altri fili
        try:
            while True:
                c = _s["coda"].get_nowait()
                if c[0] == "stato":
                    st["stato"] = c[1]
                elif c[0] == "avviso":
                    st["avviso"] = time.time() + 7
                elif c[0] == "tema":
                    st["tema"] = c[1]
                elif c[0] == "mostra":
                    st["visibile"] = c[1]
                    root.deiconify() if c[1] else root.withdraw()
                    if c[1]:
                        root.attributes("-topmost", True)
        except queue.Empty:
            pass
        if st["visibile"]:
            t = time.time() - st["t0"]
            nucleo, r1, r2 = TEMI.get(st["tema"], TEMI["cielo"])
            allerta = time.time() < st["avviso"]
            stato = "spento" if STATO["ascolto_off"] else st["stato"]
            if allerta:
                nucleo = "#ffb347"
            elif stato == "ascolto":
                nucleo = _mix(nucleo, "#6dffb0", .55)
            elif stato == "spento":
                nucleo = "#7a8a94"
            pulso = 1.0
            if allerta:
                pulso = 1 + .13 * math.sin(t * 11)
            elif stato in ("parla", "pensa"):
                pulso = 1 + .10 * math.sin(t * (9 if stato == "parla" else 5))
            cv.delete("all")
            cx = cy = S / 2
            R = 24 * pulso
            for i in range(18):  # alone e corpo della sfera, dal bordo scuro al centro luminoso
                k = i / 17
                cv.create_oval(cx - R * (1 - k * .93), cy - R * (1 - k * .93), cx + R * (1 - k * .93), cy + R * (1 - k * .93),
                               fill=_mix(_mix(nucleo, "#041420", .78), "#ffffff", k ** 2.2 * .95) if k > .12 else _mix(_mix(nucleo, "#041420", .78), nucleo, k / .12 * .5), outline="")
            c1, c2 = (r1, r2) if stato != "spento" else ("#5d6a72", "#5d6a72")
            anello(cx, cy, 36, 11, t * .9, c1)
            anello(cx, cy, 36, 11, -t * 1.25 + 1.2, c2)
        root.after(55, disegna)

    root.after(50, disegna)
    root.mainloop()


def avvia_filo():
    if _s["attivo"]:
        return
    try:
        import tkinter  # noqa: F401
    except Exception as e:
        print("(sfera: Tkinter non disponibile:", e, ")")
        return
    _s["attivo"] = True

    def corpo():
        try:
            _ciclo()
        except Exception as e:
            print("(sfera:", e, ")")
        _s["attivo"] = False
    threading.Thread(target=corpo, daemon=True).start()


def evento(tipo, dati):
    """Dal cuore di Jarvis: stato, avvisi, tema."""
    if not _s["attivo"]:
        return
    if tipo == "stato":
        _s["coda"].put(("stato", dati.get("stato", "ascolto")))
    elif tipo == "avviso":
        _s["coda"].put(("avviso",))


def invia(js):  # compatibilita': non serve piu'
    return None


def sincronizza():
    return None


def mostra(si):
    """Mostra o nasconde la sfera (e lo ricorda)."""
    _cfg("sfera", bool(si))
    if si and not _s["attivo"]:
        avvia_filo()
    elif _s["attivo"]:
        _s["coda"].put(("mostra", bool(si)))
    return bool(si)


def comando(c):
    """Comandi vocali: 'nascondi la sfera' / 'mostra la sfera'."""
    import re
    if re.search(r"\b(nascondi|togli|chiudi|spegni)\b.{0,12}\bsfera\b", c):
        mostra(False)
        return "Va bene, ho nascosto la sfera. Per riaverla dimmi 'mostra la sfera'."
    if re.search(r"\b(mostra|accendi|riattiva|fammi vedere|rimetti)\b.{0,12}\bsfera\b", c):
        mostra(True)
        return "Ecco la sfera."
    return None


def tema(n):
    _cfg("tema", n)
    _s["coda"].put(("tema", n))


def crea(webview, apri, chiudi):
    """All'avvio di Jarvis: accende la sfera (se non e' stata spenta)."""
    _s["azioni"] = {"apri": apri, "chiudi": chiudi}
    if base.CONFIG.get("sfera", True) is False:
        return False
    avvia_filo()
    return True
