"""BABEL: traduzioni (con voce nella lingua giusta), calcoli, percentuali e conversioni di unita'."""
import ast
import datetime
import json
import math
import operator
import re
import subprocess
import sys
import threading
import time

import base
import eventi
import motore

NOME = "Traduttore"

LINGUE = {  # parola italiana -> (nome, voce)
    "inglese": ("inglese", "en-GB-RyanNeural"), "francese": ("francese", "fr-FR-HenriNeural"),
    "spagnolo": ("spagnolo", "es-ES-AlvaroNeural"), "tedesco": ("tedesco", "de-DE-ConradNeural"),
    "portoghese": ("portoghese", "pt-PT-DuarteNeural"), "russo": ("russo", "ru-RU-DmitryNeural"),
    "giapponese": ("giapponese", "ja-JP-KeitaNeural"), "cinese": ("cinese", "zh-CN-YunxiNeural"),
    "arabo": ("arabo", "ar-SA-HamedNeural"), "olandese": ("olandese", "nl-NL-MaartenNeural"),
    "polacco": ("polacco", "pl-PL-MarekNeural"), "greco": ("greco", "el-GR-NestorasNeural"),
    "turco": ("turco", "tr-TR-AhmetNeural"), "italiano": ("italiano", None),
    "svedese": ("svedese", "sv-SE-MattiasNeural"), "danese": ("danese", "da-DK-JeppeNeural"), "norvegese": ("norvegese", "nb-NO-FinnNeural"),
    "finlandese": ("finlandese", "fi-FI-HarriNeural"), "ceco": ("ceco", "cs-CZ-AntoninNeural"), "ungherese": ("ungherese", "hu-HU-TamasNeural"),
    "rumeno": ("rumeno", "ro-RO-EmilNeural"), "bulgaro": ("bulgaro", "bg-BG-BorislavNeural"), "ucraino": ("ucraino", "uk-UA-OstapNeural"),
    "coreano": ("coreano", "ko-KR-InJoonNeural"), "hindi": ("hindi", "hi-IN-MadhurNeural"), "vietnamita": ("vietnamita", "vi-VN-NamMinhNeural"),
    "tailandese": ("tailandese", "th-TH-NiwatNeural"), "indonesiano": ("indonesiano", "id-ID-ArdiNeural"), "ebraico": ("ebraico", "he-IL-AvriNeural"),
    "croato": ("croato", "hr-HR-SreckoNeural"), "slovacco": ("slovacco", "sk-SK-LukasNeural"), "sloveno": ("sloveno", "sl-SI-RokNeural"),
    "catalano": ("catalano", "ca-ES-EnricNeural"), "albanese": ("albanese", "sq-AL-IlirNeural"), "serbo": ("serbo", "sr-RS-NicholasNeural"),
    "latino": ("latino", None),
}
NON_LATINE = {"russo", "giapponese", "cinese", "arabo", "greco", "coreano", "hindi", "ebraico", "tailandese", "ucraino", "bulgaro"}
L = "|".join(sorted(LINGUE, key=len, reverse=True))

# unita': nome -> (grandezza, fattore verso l'unita' base)
UNITA = [
    (r"chilometri orari|km/h|kmh", "vel", 1 / 3.6, "chilometri orari"), (r"miglia orarie|mph", "vel", 0.44704, "miglia orarie"),
    (r"nodi", "vel", 0.514444, "nodi"),
    (r"chilometr\w+|km", "lun", 1000, "chilometri"), (r"miglia|miglio", "lun", 1609.344, "miglia"),
    (r"centimetr\w+|cm", "lun", 0.01, "centimetri"), (r"millimetr\w+|mm", "lun", 0.001, "millimetri"),
    (r"metr\w+", "lun", 1, "metri"), (r"piedi|piede", "lun", 0.3048, "piedi"), (r"pollic\w+", "lun", 0.0254, "pollici"),
    (r"iard\w+", "lun", 0.9144, "iarde"),
    (r"chil\w+|kg|kili", "mas", 1, "chili"), (r"grammi|grammo", "mas", 0.001, "grammi"),
    (r"libbr\w+|pounds?", "mas", 0.45359237, "libbre"), (r"once|oncia", "mas", 0.0283495, "once"),
    (r"tonnellat\w+", "mas", 1000, "tonnellate"),
    (r"millilitr\w+|ml", "vol", 0.001, "millilitri"), (r"litr\w+", "vol", 1, "litri"),
    (r"gallon\w+", "vol", 3.785411784, "galloni"),
]


def _unita_in(c):
    trovate = []
    for rx, g, f, nome in UNITA:
        for m in re.finditer(r"(?<![\w/])(?:" + rx + r")(?![\w/])", c):
            if not any(a <= m.start() < b for a, b, *_ in trovate):
                trovate.append((m.start(), m.end(), g, f, nome))
    trovate.sort()
    return trovate


def _temperatura(c):
    m = re.search(r"(-?\d+(?:[.,]\d+)?)\s*(?:gradi\s*)?(celsius|centigradi|fahrenheit|kelvin)\b.*\b(celsius|centigradi|fahrenheit|kelvin)\b", c)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    da, a = m.group(2), m.group(3)
    da = "celsius" if da == "centigradi" else da
    a = "celsius" if a == "centigradi" else a
    c_ = {"celsius": v, "fahrenheit": (v - 32) * 5 / 9, "kelvin": v - 273.15}[da]
    r = {"celsius": c_, "fahrenheit": c_ * 9 / 5 + 32, "kelvin": c_ + 273.15}[a]
    return f"{_fmt(v)} gradi {da} sono {_fmt(r)} gradi {a}."


def _fmt(x):
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def _conversione(c):
    t = _temperatura(c)
    if t:
        return t
    n = re.search(r"(\d+(?:[.,]\d+)?)", c)
    u = _unita_in(c)
    if not n or len(u) < 2 or u[0][2] != u[1][2]:
        return None
    v = float(n.group(1).replace(",", "."))
    primo, secondo = u[0], u[1]
    if re.search(r"quant[ie]\s+\w+\s+sono", c):  # "quanti km sono 10 miglia"
        dst, src = primo, secondo
    else:
        src, dst = primo, secondo
    r = v * src[3] / dst[3]
    return f"{_fmt(v)} {src[4]} sono circa {_fmt(r)} {dst[4]}."


# ---------------- calcoli ----------------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _valuta(nodo):
    if isinstance(nodo, ast.Expression):
        return _valuta(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)):
        return nodo.value
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPS:
        a, b = _valuta(nodo.left), _valuta(nodo.right)
        if isinstance(nodo.op, ast.Pow) and abs(b) > 12:
            raise ValueError("esponente troppo grande")
        return OPS[type(nodo.op)](a, b)
    if isinstance(nodo, ast.UnaryOp) and type(nodo.op) in OPS:
        return OPS[type(nodo.op)](_valuta(nodo.operand))
    if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "sqrt" and len(nodo.args) == 1:
        return math.sqrt(_valuta(nodo.args[0]))
    raise ValueError("non valido")


def _num(t):
    return float(t.replace(",", "."))


def _calcolo(c):
    c = c.replace("€", " ")
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|per cento|percento)\s*(?:di|su|a)?\s*(\d+(?:[.,]\d+)?)", c)
    sconto = re.search(r"sconto (?:del )?(\d+(?:[.,]\d+)?)\s*(?:%|per cento|percento) (?:su|a|di) (\d+(?:[.,]\d+)?)", c)
    aumento = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|per cento|percento) (?:in più|in piu|di aumento|di rincaro) (?:su|a|di) (\d+(?:[.,]\d+)?)", c)
    if sconto:
        p, x = _num(sconto.group(1)), _num(sconto.group(2))
        return f"Con lo sconto del {_fmt(p)} per cento da {_fmt(x)} si arriva a {_fmt(x * (1 - p / 100))}."
    if aumento:
        p, x = _num(aumento.group(1)), _num(aumento.group(2))
        return f"{_fmt(x)} con l'aumento del {_fmt(p)} per cento diventa {_fmt(x * (1 + p / 100))}."
    if m:
        p, x = _num(m.group(1)), _num(m.group(2))
        return f"Il {_fmt(p)} per cento di {_fmt(x)} fa {_fmt(x * p / 100)}."
    e = re.sub(r"^.*?\b(quanto fa|quanto fanno|quanto fa il|quanto e'|quanto è|calcola|calcolami|risultato di|fai il calcolo di)\b", "", c)
    e = e.strip(" ?.")
    e = re.sub(r"radice quadrata di (\d+(?:[.,]\d+)?)", r"sqrt(\1)", e)
    e = re.sub(r"(\d+(?:[.,]\d+)?) al quadrato", r"(\1)**2", e)
    e = re.sub(r"(\d+(?:[.,]\d+)?) al cubo", r"(\1)**3", e)
    e = re.sub(r"(\d+(?:[.,]\d+)?)\s*(?:elevato a|alla)\s*(\d+)", r"(\1)**\2", e)
    for a, b in ((" diviso per ", "/"), (" diviso ", "/"), (" fratto ", "/"), (" meno ", "-"), (" più ", "+"), (" piu ", "+"),
                 (" per ", "*"), (" x ", "*"), (" moltiplicato ", "*"), (" modulo ", "%")):
        e = e.replace(a, b)
    e = re.sub(r"(?<=\d),(?=\d)", ".", e)
    e = e.replace(" ", "")
    if not re.fullmatch(r"[\d+\-*/().%a-z]+", e) or not re.search(r"\d", e):
        return None
    try:
        r = _valuta(ast.parse(e, mode="eval"))
    except Exception:
        return None
    return f"Il risultato e' {_fmt(r)}."


# ---------------- traduzioni ----------------
def _estrai_traduzione(c):
    pats = [
        rf"traduc\w*\s+(?:in|nella lingua)\s+({L})[:,]?\s*(?:la frase|questa frase|la parola)?\s*(.+)",
        rf"traduc\w*\s+(?:la frase|questa frase|la parola|questo)?\s*[\"'«]?(.+?)[\"'»]?\s+(?:in|nella lingua)\s+({L})\s*$",
        rf"come si dice\s+[\"'«]?(.+?)[\"'»]?\s+in\s+({L})\s*$",
        rf"come si dice\s+in\s+({L})[:,]?\s*[\"'«]?(.+?)[\"'»]?\s*$",
        rf"dimmi\s+[\"'«]?(.+?)[\"'»]?\s+in\s+({L})\s*$",
    ]
    for i, p in enumerate(pats):
        m = re.search(p, c)
        if m:
            g = m.groups()
            if i in (0, 3):
                lingua, testo = g[0], g[1]
            else:
                testo, lingua = g[0], g[1]
            return lingua, testo.strip(" \"'")
    return None


def _traduci(lingua, testo):
    nome, voce = LINGUE[lingua]
    messaggi = [
        {"role": "system", "content": "Sei un traduttore professionale. Traduci il testo dell'utente in " + nome +
         ". Rispondi SOLO con la traduzione: niente virgolette, spiegazioni, note o traslitterazioni."},
        {"role": "user", "content": testo}]
    r, _ = motore.chiedi(messaggi, contesto=False)
    if not r:
        return "Non riesco a tradurre adesso: nessuna intelligenza risponde."
    r = r.strip().strip("\"'")
    _storia_add("traduzione", f"{testo[:80]} \u2192 {nome}", r[:200])
    return [f"In {nome}:", (voce, r)] if voce else [r]


# ---------------- instradamento ----------------
def _prestito_voce(c):
    """'rata del prestito di 10000 euro in 24 mesi al 5 per cento' -> la rata, detta a voce."""
    m = re.search(r"(\d[\d.]*(?:,\d+)?)\s*(?:euro|€)?", c)
    if not m:
        return None
    cap = float(m.group(1).replace(".", "").replace(",", "."))
    d = re.search(r"(\d+(?:[.,]\d+)?)\s*(mesi|mese|anni|anno)", c)
    if not d:
        return "In quanti mesi o anni vuoi restituirlo? Per esempio: rata di un prestito di diecimila euro in 24 mesi."
    durata = float(d.group(1).replace(",", "."))
    anni = durata / 12 if d.group(2).startswith("mes") else durata
    tasso = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:%|per cento|percento)", c)
    tasso = float(tasso.group(1).replace(",", ".")) if tasso else 0.0
    try:
        o = conto("prestito", {"x": str(cap), "tasso": str(tasso), "anni": str(anni)})
    except Exception as e:
        return str(e)
    rata = o["righe"][0][1]
    senza = " senza interessi" if tasso == 0 else f" al {tasso:g} per cento"
    return f"Per {int(cap)} euro in {d.group(1)} {d.group(2)}{senza}, la rata mensile è {rata}. Il totale restituito è {o['righe'][1][1]}."


def _riconosce_base(c):
    if re.search(r"\b(rata|mutuo|prestito|finanziamento)\b", c) and re.search(r"\d", c):
        return True
    if re.search(r"\b(traduc\w*|come si dice)\b", c):
        return True
    if re.search(r"\d", c) and re.search(r"\b(quanto fa|quanto fanno|calcola\w*|radice quadrata|per cento|percento|sconto)\b|%", c):
        return True
    if re.search(r"\d", c) and re.search(r"\b(convert\w+|quant[ie])\b", c) and (len(_unita_in(c)) >= 2 or _temperatura(c)):
        return True
    if re.search(r"\d+\s*(?:gradi\s*)?(celsius|fahrenheit|kelvin)\b", c) and _temperatura(c):
        return True
    return False


def _esegui_base(c):
    eventi.emetti("agente", id="babel")
    if re.search(r"\b(rata|mutuo|prestito|finanziamento)\b", c) and re.search(r"\d", c):
        return _prestito_voce(c)
    t = _estrai_traduzione(c)
    if t:
        return _traduci(*t)
    if re.search(r"\b(traduc\w*|come si dice)\b", c):
        return "Dimmi cosa tradurre e in che lingua, per esempio: traduci buongiorno in inglese."
    r = _conversione(c) or _calcolo(c)
    return r or "Non ho capito il calcolo. Prova a dirmelo per esteso, per esempio: quanto fa quindici per sette."


# =====================================================================
#  FINESTRA DI BABEL: traduttore, interprete, calcoli, unita', parole, date
# =====================================================================
FILE = base.DATI / "babel.json"
_bl = threading.Lock()


def _dati():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        d = {}
    d.setdefault("storia", [])
    d.setdefault("preferiti", [])
    d.setdefault("frasi", {})
    return d


def _scrivi(d):
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _storia_add(tipo, titolo, risultato):
    try:
        with _bl:
            d = _dati()
            d["storia"].append({"t": int(time.time()), "tipo": tipo, "titolo": str(titolo)[:200], "risultato": str(risultato)[:400]})
            d["storia"] = d["storia"][-150:]
            _scrivi(d)
    except Exception as e:
        print("(babel storia:", e, ")")


def storia():
    return list(reversed(_dati()["storia"]))


def storia_svuota():
    with _bl:
        d = _dati()
        d["storia"] = []
        _scrivi(d)


def preferiti():
    return list(reversed(_dati()["preferiti"]))


def preferito_alterna(da, a, testo, tradotto):
    with _bl:
        d = _dati()
        for x in d["preferiti"]:
            if x["a"] == a and x["testo"] == testo:
                d["preferiti"].remove(x)
                _scrivi(d)
                return False
        d["preferiti"].append({"id": int(time.time() * 1000), "da": da, "a": a, "testo": str(testo)[:500], "tradotto": str(tradotto)[:800]})
        d["preferiti"] = d["preferiti"][-100:]
        _scrivi(d)
        return True


def lingue():
    return [{"nome": k, "voce": v[1] or "", "pron": k in NON_LATINE} for k, v in sorted(LINGUE.items())]


# ---------------- traduttore ----------------
def traduci_testo(testo, a, da="auto"):
    testo = (testo or "").strip()[:4000]
    if not testo:
        raise ValueError("Scrivi qualcosa da tradurre.")
    if a not in LINGUE:
        raise ValueError("Lingua non supportata.")
    pron = a in NON_LATINE
    sorgente = "" if da in ("auto", "", None) else f" Il testo è in {da}."
    sistema = ("Sei un traduttore professionale. Traduci il testo dell'utente in " + a + "." + sorgente + " Mantieni tono, punteggiatura e a capo. "
               "Formato della risposta: la prima riga contiene solo il nome in italiano della lingua del testo originale tra parentesi quadre, per esempio [inglese]. "
               "Dalla seconda riga scrivi SOLO la traduzione, senza virgolette, spiegazioni o note."
               + (" Dopo la traduzione aggiungi una riga con --- e sotto la pronuncia in lettere latine." if pron else ""))
    r, _ = motore.chiedi([{"role": "system", "content": sistema}, {"role": "user", "content": testo}], 1500, contesto=False)
    if not r:
        raise RuntimeError("Nessuna intelligenza risponde adesso.")
    r = r.strip()
    rilevata = da if da not in ("auto", "", None) else ""
    m = re.match(r"\[([^\]\n]{2,30})\]\s*\n?", r)
    if m:
        rilevata = m.group(1).strip().lower()
        r = r[m.end():]
    pronuncia = ""
    if "\n---" in r:
        r, pronuncia = r.split("\n---", 1)
    elif r.startswith("---"):
        r, pronuncia = "", r[3:]
    r = r.strip().strip("\"'")
    _storia_add("traduzione", f"{testo[:80]} → {a}", r[:200])
    return {"tradotto": r, "rilevata": rilevata, "pron": pronuncia.strip(), "a": a, "voce": LINGUE[a][1] or ""}


def pronuncia_testo(testo, a):
    """Legge ad alta voce un testo nella lingua scelta."""
    if a not in LINGUE:
        raise ValueError("Lingua non supportata.")
    import voce as _voce
    threading.Thread(target=_voce.parla, args=(str(testo)[:1500], LINGUE[a][1]), daemon=True).start()
    return True


# ---------------- interprete a voce ----------------
INTERPRETE = {"attivo": False, "lingua": "inglese"}
_FINE_INT = r"(basta|fine|smetti|spegni|esci|termina|chiudi).{0,25}(interprete|traduzione|tradurre)|^(basta|stop interprete|fine interprete)$"


def interprete_stato():
    return dict(INTERPRETE)


def interprete_avvia(lingua):
    if lingua not in LINGUE or lingua == "italiano":
        raise ValueError("Scegli una lingua diversa dall'italiano.")
    INTERPRETE.update(attivo=True, lingua=lingua)
    eventi.emetti("babel_interprete", attivo=True, lingua=lingua)
    return dict(INTERPRETE)


def interprete_ferma():
    INTERPRETE["attivo"] = False
    eventi.emetti("babel_interprete", attivo=False, lingua=INTERPRETE["lingua"])
    return dict(INTERPRETE)


def hook_interprete(c):
    """Chiamata da Jarvis prima di tutto: se l'interprete e' acceso, traduce ogni frase."""
    if not INTERPRETE["attivo"]:
        return None
    if re.search(_FINE_INT, c):
        interprete_ferma()
        return "Va bene, interprete spento."
    lingua = INTERPRETE["lingua"]
    try:
        r = traduci_testo(c, lingua, "italiano")
    except Exception as e:
        return "Non riesco a tradurre adesso."
    eventi.emetti("babel_interprete", attivo=True, lingua=lingua, originale=c, tradotto=r["tradotto"])
    voce = LINGUE[lingua][1]
    return [(voce, r["tradotto"])] if voce else [r["tradotto"]]


# ---------------- calcolatrice ----------------
_FUN = {"sqrt": math.sqrt, "sin": lambda x: math.sin(math.radians(x)), "cos": lambda x: math.cos(math.radians(x)), "tan": lambda x: math.tan(math.radians(x)),
        "log": math.log10, "ln": math.log, "abs": abs, "fact": lambda x: math.factorial(int(x)), "round": round}
_COST = {"pi": math.pi, "e": math.e}


def _ev(n):
    if isinstance(n, ast.Expression):
        return _ev(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.Name) and n.id in _COST:
        return _COST[n.id]
    if isinstance(n, ast.BinOp) and type(n.op) in OPS:
        a, b = _ev(n.left), _ev(n.right)
        if isinstance(n.op, ast.Pow) and (abs(b) > 400 or abs(a) > 1e12):
            raise ValueError("numero troppo grande")
        return OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
        return OPS[type(n.op)](_ev(n.operand))
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUN and len(n.args) == 1 and not n.keywords:
        return _FUN[n.func.id](_ev(n.args[0]))
    raise ValueError("espressione non valida")


def _fmt_ui(x):
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        raise ValueError("risultato non valido")
    if abs(x - round(x)) < 1e-9 and abs(x) < 1e15:
        return f"{int(round(x)):,}".replace(",", ".")
    t = f"{x:.10g}"
    if "e" in t:
        return t.replace(".", ",")
    ip, _, dp = t.partition(".")
    neg = ip.startswith("-")
    ip = f"{int(ip.lstrip('-')):,}".replace(",", ".")
    return ("-" if neg else "") + ip + ("," + dp if dp else "")


def calcola(espressione):
    e = str(espressione or "").lower().replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**").replace("√", "sqrt")
    e = re.sub(r"(\d+(?:[.,]\d+)?)\s*([+\-])\s*(\d+(?:[.,]\d+)?)\s*%", lambda m: f"{m.group(1)}*(1{m.group(2)}{m.group(3)}/100)", e)
    e = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", e).replace(" mod ", "%").replace(" ", "")
    e = re.sub(r"(?<=\d),(?=\d)", ".", e)
    if not e or len(e) > 200 or not re.fullmatch(r"[\d+\-*/().%a-z]+", e):
        raise ValueError("Espressione non valida.")
    try:
        r = _ev(ast.parse(e, mode="eval"))
    except ZeroDivisionError:
        raise ValueError("Non si può dividere per zero.")
    except (ValueError, SyntaxError, TypeError, OverflowError) as ex:
        raise ValueError("Espressione non valida.")
    out = {"risultato": r, "testo": _fmt_ui(r)}
    _storia_add("calcolo", str(espressione)[:80], out["testo"])
    return out


def conto(tipo, v):
    def n(k, pred=None):
        try:
            x = float(str(v.get(k, "")).replace(",", "."))
        except Exception:
            raise ValueError("Controlla i numeri inseriti.")
        return x
    f = _fmt_ui
    if tipo == "percentuale":
        p, x = n("p"), n("x"); r = x * p / 100
        out = {"righe": [("Il " + f(p) + "% di " + f(x), f(r))], "titolo": f"{f(p)}% di {f(x)} = {f(r)}"}
    elif tipo == "variazione":
        a, b = n("a"), n("b")
        if a == 0:
            raise ValueError("Il valore di partenza non può essere zero.")
        r = (b - a) / abs(a) * 100
        out = {"righe": [("Variazione", ("+" if r >= 0 else "") + f(round(r, 2)) + "%"), ("Differenza", f(b - a))], "titolo": f"da {f(a)} a {f(b)}: {f(round(r, 2))}%"}
    elif tipo == "sconto":
        x, p = n("x"), n("p"); fin = x * (1 - p / 100)
        out = {"righe": [("Prezzo scontato", f(round(fin, 2))), ("Risparmi", f(round(x - fin, 2)))], "titolo": f"{f(x)} con sconto {f(p)}% = {f(round(fin, 2))}"}
    elif tipo == "iva_aggiungi":
        x, p = n("x"), n("p"); iva = x * p / 100
        out = {"righe": [("IVA", f(round(iva, 2))), ("Totale con IVA", f(round(x + iva, 2)))], "titolo": f"{f(x)} + IVA {f(p)}% = {f(round(x + iva, 2))}"}
    elif tipo == "iva_scorpora":
        t, p = n("x"), n("p"); imp = t / (1 + p / 100)
        out = {"righe": [("Imponibile", f(round(imp, 2))), ("IVA", f(round(t - imp, 2)))], "titolo": f"{f(t)} con IVA {f(p)}%: imponibile {f(round(imp, 2))}"}
    elif tipo == "dividi":
        t, pers, m = n("x"), n("persone"), n("mancia") if str(v.get("mancia", "")).strip() else 0.0
        if pers < 1:
            raise ValueError("Le persone devono essere almeno una.")
        tot = t * (1 + m / 100)
        out = {"righe": [("Totale con mancia", f(round(tot, 2))), ("A testa", f(round(tot / pers, 2)))], "titolo": f"{f(t)} in {int(pers)}: {f(round(tot / pers, 2))} a testa"}
    elif tipo == "prestito":
        cap, tasso, anni = n("x"), n("tasso"), n("anni")
        if cap <= 0 or anni <= 0 or tasso < 0:
            raise ValueError("Controlla capitale, tasso e anni.")
        mesi = int(round(anni * 12)); i = tasso / 100 / 12
        rata = cap / mesi if i == 0 else cap * i / (1 - (1 + i) ** -mesi)
        out = {"righe": [("Rata mensile", f(round(rata, 2))), ("Totale restituito", f(round(rata * mesi, 2))), ("Interessi", f(round(rata * mesi - cap, 2)))], "titolo": f"prestito {f(cap)}: rata {f(round(rata, 2))}"}
    else:
        raise ValueError("Conto sconosciuto.")
    _storia_add("conto", out["titolo"], "; ".join(a + " " + b for a, b in out["righe"]))
    return out


# ---------------- unita' di misura ----------------
GRANDEZZE = {
    "lunghezza": [("km", "chilometri", 1000), ("m", "metri", 1), ("cm", "centimetri", .01), ("mm", "millimetri", .001), ("mi", "miglia", 1609.344), ("nmi", "miglia nautiche", 1852),
                  ("yd", "iarde", .9144), ("ft", "piedi", .3048), ("in", "pollici", .0254)],
    "peso": [("t", "tonnellate", 1000), ("kg", "chili", 1), ("g", "grammi", .001), ("mg", "milligrammi", 1e-6), ("lb", "libbre", .45359237), ("oz", "once", .028349523)],
    "volume": [("l", "litri", 1), ("ml", "millilitri", .001), ("m3", "metri cubi", 1000), ("gal", "galloni USA", 3.785411784), ("qt", "quarti USA", .946352946), ("cup", "tazze USA", .2365882365),
               ("floz", "once liquide USA", .0295735296), ("tbsp", "cucchiai", .0147867648), ("tsp", "cucchiaini", .00492892159)],
    "area": [("km2", "chilometri quadrati", 1e6), ("ha", "ettari", 1e4), ("m2", "metri quadrati", 1), ("cm2", "centimetri quadrati", 1e-4), ("ac", "acri", 4046.8564224), ("ft2", "piedi quadrati", .09290304), ("mi2", "miglia quadrate", 2589988.110336)],
    "velocità": [("km/h", "chilometri orari", 1 / 3.6), ("m/s", "metri al secondo", 1), ("mph", "miglia orarie", .44704), ("kn", "nodi", .514444444)],
    "tempo": [("s", "secondi", 1), ("min", "minuti", 60), ("h", "ore", 3600), ("g", "giorni", 86400), ("sett", "settimane", 604800), ("mese", "mesi (medi)", 2629746), ("anno", "anni", 31556952)],
    "dati": [("bit", "bit", .125), ("B", "byte", 1), ("KB", "kilobyte", 1024), ("MB", "megabyte", 1024 ** 2), ("GB", "gigabyte", 1024 ** 3), ("TB", "terabyte", 1024 ** 4)],
    "energia": [("J", "joule", 1), ("kJ", "kilojoule", 1000), ("cal", "calorie", 4.184), ("kcal", "kilocalorie", 4184), ("Wh", "wattora", 3600), ("kWh", "kilowattora", 3.6e6)],
    "pressione": [("Pa", "pascal", 1), ("kPa", "kilopascal", 1000), ("bar", "bar", 1e5), ("atm", "atmosfere", 101325), ("psi", "psi", 6894.757293), ("mmHg", "mmHg", 133.322387)],
    "temperatura": [("C", "gradi Celsius", 0), ("F", "gradi Fahrenheit", 0), ("K", "kelvin", 0)],
}


def unita():
    return {k: [[c, n] for c, n, _ in v] for k, v in GRANDEZZE.items()}


def converti_unita(grandezza, valore, da, a):
    if grandezza not in GRANDEZZE:
        raise ValueError("Grandezza sconosciuta.")
    try:
        v = float(str(valore).replace(",", "."))
    except Exception:
        raise ValueError("Scrivi un numero.")
    tab = {c: (n, f) for c, n, f in GRANDEZZE[grandezza]}
    if da not in tab or a not in tab:
        raise ValueError("Unità sconosciuta.")
    if grandezza == "temperatura":
        cel = {"C": v, "F": (v - 32) * 5 / 9, "K": v - 273.15}[da]
        ris = {"C": cel, "F": cel * 9 / 5 + 32, "K": cel + 273.15}
    else:
        base_ = v * tab[da][1]
        ris = {c: base_ / f for c, (n, f) in tab.items()}
    tutte = [{"codice": c, "nome": n, "valore": _fmt_ui(float(f"{ris[c]:.10g}"))} for c, (n, _) in tab.items()]
    out = {"risultato": _fmt_ui(float(f"{ris[a]:.10g}")), "tutte": tutte}
    _storia_add("conversione", f"{_fmt_ui(v)} {da} → {a}", out["risultato"] + " " + a)
    return out


# ---------------- dizionario ----------------
def dizionario(parola, tipo="significato", lingua="italiano"):
    parola = (parola or "").strip()[:60]
    if not parola:
        raise ValueError("Scrivi una parola.")
    if lingua not in ("italiano", "inglese", "francese", "spagnolo", "tedesco"):
        lingua = "italiano"
    compiti = {
        "significato": f"Spiega il significato della parola o espressione '{parola}' ({lingua}). Dai la definizione chiara, due esempi d'uso e, se utile, l'etimologia in una riga. Rispondi in italiano.",
        "sinonimi": f"Per la parola '{parola}' ({lingua}) scrivi due righe: 'Sinonimi:' con 8-10 sinonimi e 'Contrari:' con 5 contrari, separati da virgole.",
        "coniuga": f"Coniuga il verbo '{parola}' ({lingua}). Una riga per tempo nel formato 'Presente: io ..., tu ..., lui ..., noi ..., voi ..., loro ...'. "
                   "Tempi: indicativo presente, passato prossimo (o equivalente), imperfetto, futuro, condizionale presente, congiuntivo presente, imperativo. Se non è un verbo dillo in una frase.",
    }
    if tipo not in compiti:
        raise ValueError("Tipo non valido.")
    r, _ = motore.chiedi([{"role": "system", "content": compiti[tipo] + " Testo semplice, senza markdown, senza asterischi."}], 900, contesto=False)
    if not r:
        raise RuntimeError("Nessuna intelligenza risponde adesso.")
    r = re.sub(r"[*#`]", "", r).strip()
    _storia_add("parola", f"{tipo}: {parola}", r[:200])
    return r


# ---------------- frasi per viaggiare ----------------
FRASI = {
    "Saluti e cortesia": ["Buongiorno", "Buonasera", "Grazie mille", "Prego", "Scusi, mi può aiutare?", "Non parlo bene la lingua", "Parla più lentamente, per favore", "Non ho capito"],
    "Ristorante": ["Un tavolo per due, per favore", "Posso avere il menu?", "Sono allergico alle noci", "Cosa mi consiglia?", "Il conto, per favore", "Un bicchiere d'acqua, per favore", "È vegetariano?", "Era tutto buonissimo"],
    "Albergo": ["Ho una prenotazione a nome mio", "A che ora è la colazione?", "Posso avere un'altra coperta?", "Il wifi non funziona", "A che ora devo lasciare la camera?", "Può chiamarmi un taxi?", "Posso lasciare i bagagli?", "Dov'è l'ascensore?"],
    "Trasporti": ["Dov'è la stazione?", "Quanto costa il biglietto?", "A che ora parte il prossimo treno?", "Mi può portare a questo indirizzo?", "Dov'è la fermata dell'autobus?", "Ho perso il treno", "Dov'è il bagno?", "Quanto dista da qui?"],
    "Emergenze": ["Aiuto!", "Chiami un'ambulanza, per favore", "Ho bisogno di un medico", "Chiami la polizia", "Ho perso il passaporto", "Mi hanno rubato la borsa", "Dov'è l'ospedale più vicino?", "Mi sento male"],
    "Shopping": ["Quanto costa?", "È troppo caro", "Posso pagare con la carta?", "Avete una taglia più grande?", "Posso provarlo?", "Posso avere lo scontrino?", "Lo prendo", "Sto solo guardando, grazie"],
}


def frasi_categorie():
    return list(FRASI)


def frasi(categoria, lingua):
    if categoria not in FRASI or lingua not in LINGUE or lingua == "italiano":
        raise ValueError("Scegli una categoria e una lingua.")
    chiave = categoria + "|" + lingua
    with _bl:
        d = _dati()
        gia = d["frasi"].get(chiave)
    originali = FRASI[categoria]
    if not gia:
        elenco = "\n".join(f"{i + 1}. {x}" for i, x in enumerate(originali))
        r, _ = motore.chiedi([{"role": "system", "content": "Traduci in " + lingua + " le frasi numerate. Rispondi con lo stesso numero di righe, nel formato '1. traduzione', senza altro testo."},
                              {"role": "user", "content": elenco}], 900, contesto=False)
        righe = [re.sub(r"^\s*\d+[.)]\s*", "", x).strip() for x in (r or "").splitlines() if re.match(r"^\s*\d+[.)]", x)]
        if len(righe) != len(originali):
            raise RuntimeError("Non sono riuscito a tradurre le frasi adesso, riprova.")
        gia = righe
        with _bl:
            d = _dati()
            d["frasi"][chiave] = gia
            _scrivi(d)
    return {"voce": LINGUE[lingua][1] or "", "frasi": [{"it": a, "tr": b} for a, b in zip(originali, gia)], "pron": lingua in NON_LATINE}


# ---------------- date e fusi orari ----------------
def _d(t):
    return datetime.date.fromisoformat(str(t)[:10])


def date_calcola(tipo, v):
    try:
        if tipo == "tra":
            a, b = _d(v["a"]), _d(v["b"])
            g = (b - a).days
            sett, resto = divmod(abs(g), 7)
            out = {"righe": [("Giorni", str(g)), ("Settimane", f"{sett} e {resto} giorni")]}
        elif tipo == "eta":
            n, oggi = _d(v["a"]), datetime.date.today()
            anni = oggi.year - n.year - ((oggi.month, oggi.day) < (n.month, n.day))
            prossimo = n.replace(year=oggi.year) if (n.month, n.day) >= (oggi.month, oggi.day) else n.replace(year=oggi.year + 1)
            out = {"righe": [("Età", f"{anni} anni"), ("Giorni vissuti", str((oggi - n).days)), ("Prossimo compleanno", f"tra {(prossimo - oggi).days} giorni")]}
        elif tipo == "somma":
            a = _d(v["a"]); n = int(float(v["n"])); un = v.get("unita", "giorni")
            if un == "giorni":
                r = a + datetime.timedelta(days=n)
            elif un == "settimane":
                r = a + datetime.timedelta(weeks=n)
            else:
                mesi = n * (12 if un == "anni" else 1); m0 = a.month - 1 + mesi
                anno, mese = a.year + m0 // 12, m0 % 12 + 1
                ultimo = [31, 29 if anno % 4 == 0 and (anno % 100 or anno % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mese - 1]
                r = datetime.date(anno, mese, min(a.day, ultimo))
            out = {"righe": [("Data risultante", r.strftime("%d/%m/%Y")), ("Giorno", GIORNI_IT[r.weekday()])]}
        elif tipo == "giorno":
            a = _d(v["a"])
            out = {"righe": [("Giorno della settimana", GIORNI_IT[a.weekday()]), ("Settimana dell'anno", str(a.isocalendar()[1])), ("Giorno dell'anno", str(a.timetuple().tm_yday))]}
        else:
            raise ValueError("Calcolo sconosciuto.")
    except KeyError:
        raise ValueError("Compila tutti i campi.")
    except (ValueError, OverflowError) as e:
        raise ValueError(str(e) if "Calcolo" in str(e) else "Controlla le date inserite.")
    _storia_add("data", tipo, "; ".join(a + " " + b for a, b in out["righe"]))
    return out


GIORNI_IT = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
CITTA = [("Roma", "Europe/Rome"), ("Londra", "Europe/London"), ("Parigi", "Europe/Paris"), ("Berlino", "Europe/Berlin"), ("Madrid", "Europe/Madrid"), ("Atene", "Europe/Athens"),
         ("Istanbul", "Europe/Istanbul"), ("Mosca", "Europe/Moscow"), ("Il Cairo", "Africa/Cairo"), ("Johannesburg", "Africa/Johannesburg"), ("Dubai", "Asia/Dubai"),
         ("Nuova Delhi", "Asia/Kolkata"), ("Bangkok", "Asia/Bangkok"), ("Pechino", "Asia/Shanghai"), ("Tokyo", "Asia/Tokyo"), ("Seul", "Asia/Seoul"), ("Sydney", "Australia/Sydney"),
         ("Auckland", "Pacific/Auckland"), ("Honolulu", "Pacific/Honolulu"), ("Los Angeles", "America/Los_Angeles"), ("Denver", "America/Denver"), ("Chicago", "America/Chicago"),
         ("New York", "America/New_York"), ("Toronto", "America/Toronto"), ("Città del Messico", "America/Mexico_City"), ("San Paolo", "America/Sao_Paulo"), ("Buenos Aires", "America/Argentina/Buenos_Aires")]
_tz = {"ok": None}


def _zona(nome):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(nome)
    except Exception:
        if _tz["ok"] is None:
            _tz["ok"] = False
            try:
                subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "tzdata"], timeout=120, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                import importlib
                importlib.invalidate_caches()
                from zoneinfo import ZoneInfo
                _tz["ok"] = True
                return ZoneInfo(nome)
            except Exception as e:
                print("(tzdata:", e, ")")
        raise RuntimeError("Mi manca l'archivio dei fusi orari: installalo con  py -3.11 -m pip install tzdata")


def fusi(quando=None, da="Roma"):
    """L'ora in tutte le citta'. 'quando' (AAAA-MM-GGTHH:MM) e' l'ora locale della citta' 'da'; se manca, adesso."""
    tab = dict(CITTA)
    if da not in tab:
        da = "Roma"
    zda = _zona(tab[da])
    if quando:
        try:
            dt = datetime.datetime.fromisoformat(str(quando)).replace(tzinfo=zda)
        except Exception:
            raise ValueError("Ora non valida.")
    else:
        dt = datetime.datetime.now(zda)
    roma = dt.astimezone(_zona("Europe/Rome"))
    out = []
    for nome, z in CITTA:
        l = dt.astimezone(_zona(z))
        diff = (l.utcoffset() - roma.utcoffset()).total_seconds() / 3600
        out.append({"citta": nome, "ora": l.strftime("%H:%M"), "data": f"{GIORNI_IT[l.weekday()][:3]} {l.day}/{l.month}", "diff": ("%+g" % diff).replace(".", ",") + " h" if diff else "stessa ora",
                    "giorno": l.date() != roma.date()})
    return {"da": da, "citta": out}


# ---------------- voce: nuovi comandi ----------------
def _citta_in(c):
    for nome, z in CITTA:
        if re.search(r"\b" + re.escape(nome.lower()) + r"\b", c):
            return nome, z
    return None


def riconosce(c):
    if INTERPRETE["attivo"]:
        return True
    if re.search(r"\b(interprete|fai da interprete)\b", c):
        return True
    if re.search(r"\b(che ore sono|che ora è|che ora e')\b.*\b(a|in|nel|negli|ad)\b", c) and _citta_in(c):
        return True
    if re.search(r"\b(sinonimi|contrari)\s+di\b|\bconiuga\b|\bsignificato della parola\b", c):
        return True
    if re.search(r"\bquanti giorni (mancano|ci sono)\b", c):
        return True
    return _riconosce_base(c)


def esegui(c):
    eventi.emetti("agente", id="babel")
    m = re.search(r"(?:modalit[aà]|fai da|attiva\w*|metti\w*)?\s*interprete\b.{0,15}\b(?:in|per|con)?\s*(" + L + r")\b", c)
    if m and not re.search(_FINE_INT, c):
        try:
            interprete_avvia(m.group(1))
        except ValueError as e:
            return str(e)
        return f"Interprete acceso: dimmi le frasi e le dico in {m.group(1)}. Per smettere dì: basta interprete."
    if re.search(_FINE_INT, c):
        interprete_ferma()
        return "Va bene, interprete spento."
    if re.search(r"\binterprete\b", c):
        return "Dimmi in che lingua, per esempio: fai da interprete in inglese."
    m = re.search(r"\b(?:che ore sono|che ora è|che ora e')\b.*?\b(?:a|in|nel|negli|ad)\s+(.+)$", c)
    if m:
        cz = _citta_in(m.group(1))
        if cz:
            try:
                for x in fusi()["citta"]:
                    if x["citta"] == cz[0]:
                        return f"A {x['citta']} sono le {x['ora']}" + (", del giorno dopo o prima." if x["giorno"] else ".")
            except Exception as e:
                return str(e)
    m = re.search(r"\b(sinonimi|contrari)\s+di\s+(.+)$", c)
    if m:
        try:
            return dizionario(m.group(2).strip(" ?."), "sinonimi")
        except Exception as e:
            return "Non riesco a cercare adesso."
    m = re.search(r"\bconiuga\w*\s+(?:il verbo\s+)?(.+)$", c)
    if m:
        try:
            return dizionario(m.group(1).strip(" ?."), "coniuga")
        except Exception:
            return "Non riesco a coniugare adesso."
    m = re.search(r"\bsignificato della parola\s+(.+)$", c)
    if m:
        try:
            return dizionario(m.group(1).strip(" ?."), "significato")
        except Exception:
            return "Non riesco a cercare adesso."
    if re.search(r"\bquanti giorni (mancano|ci sono)\b", c):
        try:
            import quando
            r = quando.analizza(re.sub(r"quanti giorni (mancano|ci sono)\s*(a|al|alla|fino a|fino al)?", "", c))
            if r["dt"]:
                g = (r["dt"].date() - datetime.date.today()).days
                return f"Mancano {g} giorni." if g > 1 else "Manca un giorno." if g == 1 else "È oggi." if g == 0 else "Quella data è già passata."
        except Exception as e:
            print("(giorni mancano:", e, ")")
        return "Non ho capito la data: dimmela per esteso, per esempio il 25 dicembre."
    r = _esegui_base(c)
    return r
