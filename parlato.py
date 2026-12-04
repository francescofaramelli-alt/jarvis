"""Prepara il testo per la voce: numeri, segni e abbreviazioni come li direbbe una persona.
"-1°C" -> "meno un grado", "3/12/2026" -> "tre dicembre duemilaventisei", "12 km/h" -> "dodici chilometri orari".
Solo italiano; non tocca il testo mostrato a schermo, solo quello che viene letto ad alta voce."""
import re

try:
    from num2words import num2words as _n2w
except Exception:  # senza la libreria resta il testo com'e'
    _n2w = None

MESI = ["", "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
ORD = {1: "primo", 2: "secondo", 3: "terzo", 4: "quarto", 5: "quinto", 6: "sesto", 7: "settimo", 8: "ottavo", 9: "nono", 10: "decimo"}
FEMM = r"(?:mail|email|nota|note|riunione|riunioni|persona|persone|ora|ore|volta|volte|settimana|settimane|notizia|notizie|canzone|canzoni|cosa|cose|nuova|nuove|app|finestra|foto|scadenza|scadenze|attivit[aà]|richiesta|chiamata|chiamate|conferma|routine|scorciatoia|scorciatoie|copia|copie|lettera|lettere)"
# unita' di misura: (singolare, plurale)
UNITA = [(r"km/h", "chilometro orario", "chilometri orari"), (r"m/s", "metro al secondo", "metri al secondo"), (r"kmh", "chilometro orario", "chilometri orari"),
         (r"km", "chilometro", "chilometri"), (r"mm", "millimetro", "millimetri"), (r"cm", "centimetro", "centimetri"),
         (r"kg", "chilo", "chili"), (r"gb", "giga", "giga"), (r"mb", "mega", "mega"), (r"kb", "chilobyte", "chilobyte"), (r"tb", "tera", "tera"),
         (r"ms", "millisecondo", "millisecondi"), (r"mph", "miglio orario", "miglia orarie"), (r"hz", "hertz", "hertz"),
         (r"min", "minuto", "minuti"), (r"sec", "secondo", "secondi"), (r"h", "ora", "ore"), (r"m", "metro", "metri"), (r"g", "grammo", "grammi"), (r"l", "litro", "litri")]
ABBREV = [(r"\becc\.", "eccetera"), (r"\bes\.", "per esempio"), (r"\bn\.\s*(?=\d)", "numero "), (r"\bca\.", "circa"), (r"\bpag\.", "pagina"), (r"\btel\.", "telefono"),
          (r"\bSig\.ra\b", "signora"), (r"\bSig\.", "signor"), (r"\bDott\.ssa\b", "dottoressa"), (r"\bDott\.", "dottor"), (r"\bIng\.", "ingegner"), (r"\bProf\.ssa\b", "professoressa"),
          (r"\bProf\.", "professor"), (r"\bAvv\.", "avvocato"), (r"\bmax\b", "massimo"), (r"\bvs\.?\b", "contro"), (r"\bp\.s\.", "post scriptum"), (r"\bs\.r\.l\.?", "esse erre elle"),
          (r"\bc/o\b", "presso"), (r"\bpiano terra\b", "piano terra")]
SIGLE = [(r"\bPC\b", "pi ci"), (r"\bTV\b", "ti vu"), (r"\bSMS\b", "esse emme esse"), (r"\bUSB\b", "u esse bi"), (r"\bSSD\b", "esse esse di"), (r"\bCPU\b", "ci pi u"),
         (r"\bGPU\b", "gi pi u"), (r"\bAPI\b", "a pi i"), (r"\bURL\b", "u erre elle"), (r"\bIP\b", "i pi"), (r"\bAI\b", "i a"), (r"\bIA\b", "i a"), (r"\bGPS\b", "gi pi esse"),
         (r"\bPIN\b", "pin"), (r"\bIVA\b", "iva"), (r"\bISEE\b", "isee"), (r"\bPEC\b", "pec"), (r"\bNAS\b", "nas"), (r"\bVPN\b", "vi pi enne"), (r"\bHTML\b", "acca ti emme elle"),
         (r"\bDVD\b", "di vu di"), (r"\bHD\b", "acca di"), (r"\bOK\b", "okei"), (r"\bAM\b", "del mattino"), (r"\bPM\b", "del pomeriggio"),
         (r"\bRAM\b", "ram"), (r"\bBIOS\b", "bios"), (r"\bSIM\b", "sim"), (r"\bQR\b", "chiù erre")]


def _w(n):
    if _n2w is None:
        return str(n)
    try:
        return _n2w(int(n), lang="it")
    except Exception:
        return str(n)


def _num(s):
    return _w(int(s))


def _decimale(m):
    intero, dec = m.group(1), m.group(2)
    zeri = "zero " * (len(dec) - len(dec.lstrip("0")))
    return _num(intero) + " virgola " + zeri + (_num(dec) if int(dec) else "").strip()


def _data(g, mese, anno=None):
    g, mese = int(g), int(mese)
    if not (1 <= g <= 31 and 1 <= mese <= 12):
        return None
    s = (ORD[1] if g == 1 else _w(g)) + " " + MESI[mese]
    if anno:
        a = int(anno)
        a = a + 2000 if a < 100 else a
        s += " " + _w(a)
    return s


def _unita(m):
    n, sigla = m.group(1), m.group(2)
    for rx, sing, plur in UNITA:
        if re.fullmatch(rx, sigla, re.I):
            uno = re.fullmatch(r"-?1", n.replace(",", ".").rstrip("0").rstrip(".") or "0")
            return f"{n} {sing if uno else plur}"
    return m.group(0)


def prepara(t):
    if not t:
        return t
    t = str(t)
    # --- ripulisce cio' che non si legge ---
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"https?://\S+|www\.\S+", " link ", t)
    t = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", lambda m: m.group(0).replace("@", " chiocciola ").replace(".", " punto "), t)
    t = re.sub(r"[A-Za-z]:\\[^\s]+", " un file ", t)
    t = re.sub(r"[\U0001F000-\U0001FFFF☀-➿️‍]", "", t)
    t = re.sub(r"^[\s]*[-*•▪●—–]\s*", "", t, flags=re.M)
    t = re.sub(r"[«»“”\"]", "", t)
    t = re.sub(r"[*#_`~|]", "", t)
    t = t.replace("\r", "")
    t = re.sub(r"(?<=[.!?:;,…])[ \t]*\n+[ \t]*", " ", t)  # a capo dopo la punteggiatura: la frase continua, non ricomincia
    t = re.sub(r"[ \t]*\n+[ \t]*", ". ", t)
    t = t.replace("→", ", ").replace("←", ", ").replace("·", ", ").replace("•", ", ").replace("…", ". ").replace("—", ", ").replace("–", "-").replace("−", "-")
    t = t.replace("≈", " circa ").replace("&", " e ").replace("≥", " almeno ").replace("≤", " al massimo ")
    # --- intervalli di orario e date ---
    t = re.sub(r"\b(?:dalle\s+)?(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\b", lambda m: f"dalle {m.group(1)}:{m.group(2)} alle {m.group(3)}:{m.group(4)}", t, flags=re.I)
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: _data(m.group(3), m.group(2), m.group(1)) or m.group(0), t)
    t = re.sub(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})\b", lambda m: _data(m.group(1), m.group(2), m.group(3)) or m.group(0), t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})\b(?!\s*[\d/])", lambda m: _data(m.group(1), m.group(2)) or m.group(0), t)
    # --- temperature e gradi ---
    t = re.sub(r"\b(il|lo|la|al|del|dal|nel|sul|l')\s*(\d{1,2})\s*°(?!\s*[CF]\b)", lambda m: m.group(1) + " " + ORD.get(int(m.group(2)), m.group(2)), t, flags=re.I)
    t = re.sub(r"(?:\btra\s+)?(-?\d+(?:,\d+)?)\s*°\s*/\s*(-?\d+(?:,\d+)?)\s*°\s*[CF]?", r"tra \1 e \2 gradi", t)
    t = re.sub(r"(-?\d+(?:,\d+)?)\s*°\s*F\b", r"\1 gradi Fahrenheit", t)
    t = re.sub(r"(-?\d+(?:,\d+)?)\s*°(?:\s*C\b)?", lambda m: f"{m.group(1)} " + ("grado" if m.group(1) in ("1", "-1") else "gradi"), t)
    t = t.replace("°", " gradi ")
    # --- soldi e percentuali ---
    t = re.sub(r"[€]\s*(\d[\d.,]*)", r"\1 euro", t)
    t = re.sub(r"(\d[\d.,]*)\s*€", r"\1 euro", t)
    t = re.sub(r"\$\s*(\d[\d.,]*)", r"\1 dollari", t)
    t = re.sub(r"(\d[\d.,]*)\s*\$", r"\1 dollari", t)
    t = t.replace("%", " per cento")
    # --- numeri di telefono: cifra per cifra a gruppi ---
    t = re.sub(r"\+?\b\d[\d ]{8,13}\d\b", lambda m: _tel(m.group(0)) if len(re.sub(r"\D", "", m.group(0))) >= 9 and not re.search(r"\d \d{1,2} \d", m.group(0)) else m.group(0), t)
    # --- migliaia e decimali ---
    t = re.sub(r"\b(\d{1,3})(?:\.(\d{3}))+(?!\d)", lambda m: m.group(0).replace(".", ""), t)
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))(?=.*\d)", ",", t)
    # --- segno meno davanti ai numeri ---
    t = re.sub(r"(?<![\w)])-\s?(?=\d)", "meno ", t)
    t = re.sub(r"(?<=\d)\s*\+\s*(?=\d)", " più ", t)
    t = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", " per ", t)
    t = re.sub(r"(?<=\d)\s*=\s*(?=\d)", " uguale ", t)
    t = re.sub(r"(?<=\d)\s*-\s*(?=\d)", " a ", t)
    # --- abbreviazioni e sigle ---
    for rx, r in ABBREV:
        t = re.sub(rx, r, t, flags=re.I)
    for rx, r in SIGLE:
        t = re.sub(rx, r, t)
    # --- unita' di misura attaccate o staccate ai numeri ---
    sigle = "|".join(sorted({u[0] for u in UNITA}, key=len, reverse=True))
    t = re.sub(r"(?<![\w.])(-?\d+(?:[.,]\d+)?)\s?(" + sigle + r")\b(?!\w)", _unita, t, flags=re.I)
    # --- ore e decimali ---
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", lambda m: _num(m.group(1)) + ("" if m.group(2) == "00" else " e " + _num(m.group(2))), t)
    t = re.sub(r"\b(\d+),(\d{1,3})\b", _decimale, t)
    t = re.sub(r"\b(\d+)\.(\d{1,2})\b", _decimale, t)
    # --- "1" davanti a un nome: un / una / uno ---
    t = re.sub(r"\b1\s+(?=non\s+(?:letta|lette|ancora)\b)", "una ", t, flags=re.I)
    t = re.sub(r"\b1\s+(?=(?:" + FEMM + r")\b)", "una ", t, flags=re.I)
    t = re.sub(r"\b1\s+(?=(?:s[^aeiou\W]|z|gn|ps|x|y)\w*)", "uno ", t, flags=re.I)
    t = re.sub(r"\b1\s+(?!(?:e|a|o|per|più|virgola|gradi|per cento)\b)(?=[a-zà-ù])", "un ", t)
    t = re.sub(r"\b0(\d)\b", r"\1", t)
    t = re.sub(r"\be 00\b", "in punto", t)
    t = re.sub(r"\d+", lambda m: _num(m.group(0)), t)
    # --- pulizia finale ---
    t = re.sub(r"\(\s*", ", ", t)
    t = re.sub(r"\s*\)", ", ", t)
    t = re.sub(r"\s*/\s*", " ", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r"([,.;:!?])(?:\s*[,.;:])+", r"\1", t)
    t = re.sub(r"\s{2,}", " ", t)
    return _ritmo(t.strip(" ,;"))


def _tel(s):
    cifre = re.sub(r"[^\d]", "", s)
    più = "più " if s.strip().startswith("+") else ""
    gruppi = [cifre[i:i + 3] for i in range(0, len(cifre), 3)]
    nomi = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove"]
    return più + ", ".join(" ".join(nomi[int(c)] for c in g) for g in gruppi)


_LEGAMI = re.compile(r"\s(?=(?:ma|però|quindi|perciò|oppure|mentre|anche se|visto che|dato che|perché|poiché|così|inoltre|invece|altrimenti)\s)", re.I)


def _ritmo(t):
    """Frasi lunghe senza pause: aggiungo una virgola prima delle congiunzioni, cosi' la voce respira dove farebbe una persona."""
    if len(t) < 170:
        return t
    frasi = re.split(r"(?<=[.!?])\s+", t)
    out = []
    for f in frasi:
        if len(f) > 170 and f.count(",") < len(f) // 90:
            pezzi, ultimo, ris = [], 0, ""
            for m in _LEGAMI.finditer(f):
                if m.start() - ultimo >= 70 and len(f) - m.start() >= 40 and not f[:m.start()].endswith(","):
                    ris += f[ultimo:m.start()] + ","
                    ultimo = m.start()
            f = ris + f[ultimo:]
        out.append(f)
    return " ".join(out)
