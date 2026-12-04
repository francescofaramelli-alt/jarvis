"""Finestre e tastiera: Jarvis muove, riduce, ingrandisce e chiude le finestre aperte, porta in primo piano un programma,
batte testo nella finestra attiva. Solo Windows, solo ctypes (niente da installare)."""
import ctypes
import re
import time
from ctypes import wintypes

NOME = "Finestre"
u = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
if u is not None:
    H = wintypes.HWND
    u.GetWindowTextLengthW.argtypes = [H]
    u.GetWindowTextW.argtypes = [H, wintypes.LPWSTR, ctypes.c_int]
    u.IsWindowVisible.argtypes = [H]
    u.IsIconic.argtypes = [H]
    u.ShowWindow.argtypes = [H, ctypes.c_int]
    u.SetForegroundWindow.argtypes = [H]
    u.GetWindow.argtypes = [H, wintypes.UINT]
    u.GetWindow.restype = H
    u.GetWindowLongW.argtypes = [H, ctypes.c_int]
    u.PostMessageW.argtypes = [H, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_MIE = ("jarvis",)
_ESCLUSE = ("program manager", "windows input experience", "microsoft text input", "settings", "")


def _titolo(h):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, b, n + 1)
    return b.value


def _finestre():
    """Finestre visibili con titolo, dalla piu' in alto: [(hwnd, titolo)]."""
    out = []
    cloaked = ctypes.c_int(0)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        if not u.IsWindowVisible(h):
            return True
        t = _titolo(h)
        if not t or t.lower() in _ESCLUSE:
            return True
        if u.GetWindow(h, 4):  # finestre "possedute" (dialoghi, popup)
            return True
        try:
            ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), 4)
            if cloaked.value:
                return True
        except Exception:
            pass
        ex = u.GetWindowLongW(h, -20)
        if ex & 0x80:  # toolwindow
            return True
        out.append((h, t))
        return True
    u.EnumWindows(cb, 0)
    return out


def _bersaglio():
    """L'ultima finestra su cui lavoravi, che non sia Jarvis."""
    for h, t in _finestre():
        if not any(m in t.lower() for m in _MIE):
            return h, t
    return None, None


def _primo_piano(h):
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    u.keybd_event(0x12, 0, 0, 0)  # trucco Alt per poter passare in primo piano
    u.SetForegroundWindow(h)
    u.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.15)


def _tasti(*vk):
    for k in vk:
        u.keybd_event(k, 0, 0, 0)
    for k in reversed(vk):
        u.keybd_event(k, 0, 2, 0)


def _digita(testo):
    """Scrive il testo nella finestra attiva, lettera per lettera (unicode)."""
    class KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MI(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class IU(ctypes.Union):
        _fields_ = [("ki", KI), ("mi", MI)]

    class IN(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", IU)]
    for ch in testo:
        for fl in (4, 6):  # KEYEVENTF_UNICODE, + KEYUP
            i = IN(1, IU(ki=KI(0, ord(ch), fl, 0, 0)))
            u.SendInput(1, ctypes.byref(i), ctypes.sizeof(IN))
        time.sleep(0.008)


_AZ = [
    ("desktop", r"\b(mostra|vai al|fammi vedere il) (il )?desktop\b|\briduci (a icona )?tutto\b|\bminimizza (tutte|tutto)\b|\bnascondi tutte le finestre\b"),
    ("ripristina", r"\b(ripristina|riapri|riporta) (tutte )?le finestre\b|\btorna alle finestre\b"),
    ("minimizza", r"\b(minimizza|riduci( a icona)?|abbassa)\b.{0,20}\b(finestra|programma|questo|questa|la finestra)\b|\b(minimizza|riduci a icona)\b\s*$"),
    ("massimizza", r"\b(massimizza|ingrandisci|schermo intero)\b.{0,20}\b(finestra|programma|questo|questa)\b|^(massimizza|ingrandisci)\s*$"),
    ("chiudi", r"\bchiudi\b.{0,12}\b(questa|la|quella)\b.{0,10}\b(finestra|scheda)\b|\bchiudi (la )?finestra( attiva| corrente)?\b"),
    ("sinistra", r"\b(affianca|metti|sposta|porta)\b.{0,25}\b(a )?sinistra\b"),
    ("destra", r"\b(affianca|metti|sposta|porta)\b.{0,25}\b(a )?destra\b"),
    ("cambia", r"\b(cambia|passa alla|vai alla) (finestra|prossima finestra)\b|\bfinestra successiva\b|\balt tab\b"),
    ("elenco", r"\b(quali|che) (finestre|programmi) (ho |sono )?(aperte|aperti)\b|\belenco (delle )?finestre\b|\bcosa ho aperto\b"),
    ("porta", r"\b(porta in primo piano|metti in primo piano|passa a|vai su|portami su|torna a|mostrami la finestra di|mostrami)\s+(?:la |il |lo |l')?(?:finestra (?:di |del )?)?([\w .\-]{2,30})$"),
    ("digita", r"^(?:digita|battimi|batti|scrivi qui|detta|dettami)\s+(.+)$"),
    ("invio", r"^(?:premi|schiaccia|dai) (invio|enter)$"),
    ("tasto", r"^premi (esc|escape|tab|spazio|backspace|cancella|f11|f5)$"),
    ("media", r"\b(metti in pausa|riprendi|fai ripartire|ferma)\b.{0,10}\b(video|film|youtube|netflix|riproduzione)\b|\bpausa (al )?(video|film)\b"),
]


def _cerca(c):
    c = c.strip().rstrip(".!? ")
    for k, rx in _AZ:
        m = re.search(rx, c, re.I)
        if m:
            return k, m
    return None, None


def riconosce(c):
    if u is None:
        return False
    k, m = _cerca(c)
    if k == "porta":
        # evita di rubare "mostrami le mail", "apri..." ecc.: serve il nome di una finestra davvero aperta
        nome = m.group(2).strip().lower()
        return any(nome in t.lower() for _, t in _finestre())
    return k is not None


def esegui(c):
    k, m = _cerca(c)
    if k == "desktop":
        _tasti(0x5B, 0x44)
        return "Ecco il desktop."
    if k == "ripristina":
        _tasti(0x5B, 0x44)
        return "Fatto, ho ripristinato le finestre."
    if k == "elenco":
        t = [x[1] for x in _finestre() if not any(mm in x[1].lower() for mm in _MIE)][:8]
        return "Hai aperto: " + "; ".join(s[:40] for s in t) + "." if t else "Non vedo finestre aperte."
    if k == "digita":
        h, t = _bersaglio()
        if h:
            _primo_piano(h)
        _digita(m.group(1))
        return "Scritto" + (f" in {t[:30]}." if t else ".")
    if k == "invio":
        h, _ = _bersaglio()
        if h:
            _primo_piano(h)
        _tasti(0x0D)
        return "Fatto."
    if k == "tasto":
        vk = {"esc": 0x1B, "escape": 0x1B, "tab": 9, "spazio": 0x20, "backspace": 8, "cancella": 8, "f11": 0x7A, "f5": 0x74}[m.group(1).lower()]
        h, _ = _bersaglio()
        if h:
            _primo_piano(h)
        _tasti(vk)
        return "Fatto."
    if k == "media":
        _tasti(0xB3)
        return "Fatto."
    if k == "cambia":
        _tasti(0x12, 0x09)
        return "Cambiata."
    if k == "porta":
        nome = m.group(2).strip().lower()
        for h, t in _finestre():
            if nome in t.lower():
                _primo_piano(h)
                return f"Ecco {t[:40]}."
        return "Non trovo quella finestra."
    h, t = _bersaglio()
    if not h:
        return "Non vedo nessuna finestra su cui agire."
    nome = t[:35]
    if k == "minimizza":
        u.ShowWindow(h, 6)
        return f"Ho ridotto {nome}."
    if k == "massimizza":
        u.ShowWindow(h, 3)
        _primo_piano(h)
        return f"Ho ingrandito {nome}."
    if k == "chiudi":
        u.PostMessageW(h, 0x10, 0, 0)  # WM_CLOSE: se c'e' da salvare, il programma lo chiede
        return f"Chiudo {nome}."
    if k in ("sinistra", "destra"):
        _primo_piano(h)
        _tasti(0x5B, 0x25 if k == "sinistra" else 0x27)
        return f"Ho messo {nome} a {k}."
    return "Non ho capito."
