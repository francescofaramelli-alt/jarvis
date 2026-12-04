"""Barra rapida globale: Win+Alt+J apre una barra di comando al centro dello schermo, sopra qualsiasi programma.
Scrivi (o /comando), Invio: la barra mostra la risposta in una riga e sparisce. Funziona anche con la finestra di Jarvis chiusa.
Fatta con Tkinter (un filo suo) e con RegisterHotKey di Windows (un altro filo)."""
import queue
import re
import sys
import threading
import time

import base
import eventi

# comando -> (descrizione, agente, frase che capisce Jarvis; {x} = testo scritto dopo il comando)
COMANDI = [
    ("/mail", "Leggi le mail", "HERMES", "leggi le mail"),
    ("/importanti", "Cosa mi sono perso di importante", "IRIS", "cosa mi sono perso di importante"),
    ("/oggi", "Ricapitolo: cosa ho fatto oggi", "CHRONOS", "cosa ho fatto oggi"),
    ("/agenda", "Cosa ho oggi", "CHRONOS", "cosa ho oggi?"),
    ("/domani", "Cosa ho domani", "CHRONOS", "cosa ho domani?"),
    ("/meteo", "Meteo (anche: /meteo roma)", "AURORA", "meteo di oggi|meteo a {x}"),
    ("/briefing", "Briefing", "AURORA", "briefing"),
    ("/nota", "Nuova nota: /nota testo", "CODEX", "nuova nota: {x}"),
    ("/traduci", "Traduci in inglese: /traduci testo", "BABEL", "traduci in inglese {x}"),
    ("/file", "In quale file ho scritto: /file testo", "FORGE", "in quale file ho scritto {x}"),
    ("/musica", "Musica (anche: /musica rock)", "ENTERTAINMENT", "metti della musica|metti {x}"),
    ("/pausa", "Metti in pausa", "ENTERTAINMENT", "pausa"),
    ("/riunione", "Inizia la riunione", "NEXUS", "inizia la riunione"),
    ("/fine", "Fine riunione e verbale", "NEXUS", "fine riunione"),
    ("/stop", "Zitto / interrompi", "SISTEMA", "stop"),
    ("/apri", "Apri la finestra di Jarvis", "JARVIS", "@apri"),
]
_s = {"coda": queue.Queue(), "attivo": False, "azioni": {}, "invia": None, "tasto": ""}


def traduci(testo):
    """Dal testo scritto alla frase per Jarvis. Ritorna (frase, azione_speciale)."""
    t = (testo or "").strip()
    if not t.startswith("/"):
        return t, None
    parti = t.split(None, 1)
    nome, x = parti[0].lower(), (parti[1].strip() if len(parti) > 1 else "")
    for c, _d, _a, frase in COMANDI:
        if c == nome:
            if frase == "@apri":
                return "", "apri"
            if "|" in frase:
                senza, con = frase.split("|", 1)
                return (con.format(x=x) if x else senza), None
            if "{x}" in frase:
                return frase.format(x=x).strip(), None
            return frase, None
    try:
        from agenti import scorciatoie
        for x in scorciatoie.elenco():
            if x.get("attiva", True) and x["nome"].replace(" ", "") == nome.lstrip("/"):
                return x["nome"], None
    except Exception:
        pass
    return t.lstrip("/"), None


def suggerimenti(testo):
    t = (testo or "").lower().strip()
    if not t.startswith("/"):
        return []
    n = t.split(None, 1)[0]
    out = [(c, d, a) for c, d, a, _f in COMANDI if c.startswith(n)]
    try:
        from agenti import scorciatoie
        for x in scorciatoie.elenco():
            if x.get("attiva", True) and ("/" + x["nome"].replace(" ", "")).startswith(n):
                out.append(("/" + x["nome"].replace(" ", ""), "Scorciatoia: " + ", ".join(x["passi"])[:50], "SCORCIATOIA"))
    except Exception:
        pass
    return out[:6]


def _prima_piano(root):
    """Windows non da' il focus a chiunque: dopo un tasto globale e' permesso, ma un colpetto ad Alt aiuta."""
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        u.keybd_event(0x12, 0, 0, 0)
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(hwnd)
    except Exception:
        pass


def _ciclo():
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    win = tk.Toplevel(root)
    win.withdraw()  # parte nascosta: compare solo col tasto
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    BG, CY, OR, TX, MU = "#07182a", "#5fe3ff", "#ffb347", "#d6f1fb", "#7fa8bc"
    win.configure(bg=CY)
    corpo = tk.Frame(win, bg=BG)
    corpo.pack(padx=2, pady=2, fill="both", expand=True)
    tk.Label(corpo, text="JARVIS", bg=BG, fg=CY, font=("Consolas", 9, "bold")).pack(anchor="w", padx=14, pady=(8, 0))
    var = tk.StringVar()
    ent = tk.Entry(corpo, textvariable=var, bg=BG, fg=TX, insertbackground=CY, relief="flat", font=("Consolas", 16), width=44, bd=0, highlightthickness=0)
    ent.pack(fill="x", padx=14, pady=(2, 8))
    tk.Frame(corpo, bg="#12425d", height=1).pack(fill="x")
    lista = tk.Frame(corpo, bg=BG)
    lista.pack(fill="x")
    ris = tk.Label(corpo, text="", bg=BG, fg=OR, font=("Segoe UI", 10), justify="left", anchor="w", wraplength=640)
    st = {"sel": 0, "vis": False, "righe": [], "fine": 0.0, "attesa": False, "ult": 0.0}
    righe = []
    for _ in range(6):
        r = tk.Label(lista, text="", bg=BG, fg=TX, font=("Consolas", 11), anchor="w")
        righe.append(r)

    def disegna(*_):
        for r in righe:
            r.pack_forget()
        sug = suggerimenti(var.get())
        st["righe"] = sug
        st["sel"] = min(st["sel"], max(0, len(sug) - 1))
        for i, (c, d, a) in enumerate(sug):
            r = righe[i]
            r.config(text=f"  {c:<12}{d}", bg="#0f3550" if i == st["sel"] else BG, fg=TX if i == st["sel"] else MU)
            r.pack(fill="x", padx=2)
        if not sug and var.get().startswith("/"):
            righe[0].config(text="  (comando sconosciuto: Invio lo chiede a Jarvis)", bg=BG, fg=MU)
            righe[0].pack(fill="x", padx=2)

    def posiziona():
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry(f"{w}x{h}+{(sw - w) // 2}+{int(sh * 0.22)}")

    def apri():
        var.set("")
        ris.pack_forget()
        st.update(sel=0, vis=True, attesa=False)
        disegna()
        posiziona()
        win.deiconify()
        win.lift()
        _prima_piano(win)
        ent.focus_force()
        st["ult"] = time.time()

    def chiudi(*_):
        if st["vis"]:
            st["vis"] = False
            st["attesa"] = False
            win.withdraw()

    def invia(*_):
        testo = var.get().strip()
        if not testo:
            chiudi()
            return
        frase, speciale = traduci(testo)
        if speciale == "apri":
            chiudi()
            f = _s["azioni"].get("apri")
            if f:
                threading.Thread(target=f, daemon=True).start()
            return
        if not frase:
            chiudi()
            return
        f = _s["invia"]
        if f:
            f(frase)
        var.set("")
        for r in righe:
            r.pack_forget()
        ris.config(text="Ci penso...")
        ris.pack(fill="x", padx=14, pady=8)
        st["attesa"] = True
        st["fine"] = time.time() + 25
        posiziona()

    def giu(e):
        if st["righe"]:
            st["sel"] = (st["sel"] + 1) % len(st["righe"])
            disegna()
        return "break"

    def su(e):
        if st["righe"]:
            st["sel"] = (st["sel"] - 1) % len(st["righe"])
            disegna()
        return "break"

    def tab(e):
        if st["righe"]:
            var.set(st["righe"][st["sel"]][0] + " ")
            ent.icursor("end")
        return "break"

    def scrivi(*_):
        if st["attesa"]:
            st["attesa"] = False
            ris.pack_forget()
        disegna()
        posiziona()

    ent.bind("<Escape>", chiudi)
    ent.bind("<Return>", invia)
    ent.bind("<Down>", giu)
    ent.bind("<Up>", su)
    ent.bind("<Tab>", tab)
    var.trace_add("write", scrivi)

    def perso_fuoco(e):
        if st["vis"] and not st["attesa"] and time.time() - st["ult"] > 0.6:
            win.after(150, lambda: (not win.focus_displayof()) and chiudi())
    win.bind("<FocusOut>", perso_fuoco)

    def ciclo():
        try:
            while True:
                m = _s["coda"].get_nowait()
                if m[0] == "tasto":
                    if st["vis"]:
                        chiudi()
                    else:
                        apri()
                elif m[0] == "apri":
                    if not st["vis"]:
                        apri()
                    else:
                        ent.focus_force()
                elif m[0] == "risposta" and st["vis"] and st["attesa"]:
                    ris.config(text=m[1][:300])
                    st["fine"] = time.time() + 9 + len(m[1]) / 25
                    posiziona()
        except queue.Empty:
            pass
        if st["vis"] and st["attesa"] and time.time() > st["fine"]:
            chiudi()
        root.after(80, ciclo)
    root.after(80, ciclo)
    root.mainloop()


def _tasti():
    """Filo del tasto globale. Win+Alt+J; se Windows non lo concede, Ctrl+Alt+J."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    MOD_ALT, MOD_CTRL, MOD_WIN, NOREP = 1, 2, 8, 0x4000
    scelto = None
    for nome, mod in (("Win+Alt+J", MOD_WIN | MOD_ALT), ("Ctrl+Alt+J", MOD_CTRL | MOD_ALT)):
        if u.RegisterHotKey(None, 77, mod | NOREP, ord("J")):
            scelto = nome
            break
    if not scelto:
        print("(barra rapida: nessun tasto disponibile)")
        return
    _s["tasto"] = scelto
    print(f"(barra rapida: {scelto})")
    msg = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
        if msg.message == 0x0312:  # WM_HOTKEY
            _s["coda"].put(("tasto",))


def _eventi(tipo, dati):
    if tipo == "jarvis":
        t = dati.get("testo")
        if t:
            _s["coda"].put(("risposta", str(t)))


def avvia(invia, apri=None):
    """invia(frase): manda la frase a Jarvis come se fosse scritta. apri(): porta in primo piano la finestra."""
    if _s["attivo"] or not sys.platform.startswith("win"):
        return False
    if base.CONFIG.get("barra_rapida", True) is False:
        return False
    try:
        import tkinter  # noqa: F401
    except Exception as e:
        print("(barra rapida: Tkinter non disponibile:", e, ")")
        return False
    _s["attivo"] = True
    _s["invia"] = invia
    _s["azioni"] = {"apri": apri}
    eventi.sottoscrivi(_eventi)

    def corpo(f):
        try:
            f()
        except Exception as e:
            print("(barra rapida:", e, ")")
    threading.Thread(target=corpo, args=(_ciclo,), daemon=True).start()
    threading.Thread(target=corpo, args=(_tasti,), daemon=True).start()
    return True


def apri_ora():
    """Dal tasto nella finestra di Jarvis: apre la barra."""
    if not _s["attivo"]:
        return False
    _s["coda"].put(("apri",))
    return True
