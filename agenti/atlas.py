"""ATLAS: notizie, cambi, criptovalute, borsa e materie prime (fonti gratuite, senza chiavi)."""
import base64
import concurrent.futures
import email.utils
import html as _html
import json
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import base
import eventi
import motore

NOME = "Mercati"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Jarvis/1.0"}

VALUTE = {"euro": "EUR", "dollar": "USD", "sterlin": "GBP", "yen": "JPY", "frank": "CHF", "yuan": "CNY",
          "renminbi": "CNY", "rubl": "RUB", "coron": "SEK", "zloty": "PLN", "real": "BRL", "rupi": "INR",
          "lira turc": "TRY", "dollaro canadese": "CAD", "dollaro australiano": "AUD"}
NOMI_VALUTA = {"EUR": "euro", "USD": "dollari", "GBP": "sterline", "JPY": "yen", "CHF": "franchi svizzeri",
               "CNY": "yuan", "RUB": "rubli", "SEK": "corone svedesi", "PLN": "zloty", "BRL": "real",
               "INR": "rupie", "TRY": "lire turche", "CAD": "dollari canadesi", "AUD": "dollari australiani"}
CRIPTO = {"bitcoin": ("bitcoin", "Bitcoin"), "ethereum": ("ethereum", "Ethereum"), "solana": ("solana", "Solana"),
          "dogecoin": ("dogecoin", "Dogecoin"), "ripple": ("ripple", "Ripple"), "litecoin": ("litecoin", "Litecoin"),
          "cardano": ("cardano", "Cardano")}
SIMBOLI = {"ftse mib": ("FTSEMIB.MI", "FTSE MIB"), "piazza affari": ("FTSEMIB.MI", "FTSE MIB"),
           "s&p": ("^GSPC", "S&P 500"), "nasdaq": ("^IXIC", "Nasdaq"), "dow jones": ("^DJI", "Dow Jones"),
           "dax": ("^GDAXI", "Dax"), "oro": ("GC=F", "L'oro"), "argento": ("SI=F", "L'argento"),
           "petrolio": ("BZ=F", "Il petrolio Brent"), "brent": ("BZ=F", "Il petrolio Brent"),
           "gas": ("TTF=F", "Il gas")}
BORSA_RIEPILOGO = ["FTSE MIB", "S&P 500", "Nasdaq"]


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _json(url, timeout=10):
    return json.loads(_get(url, timeout).decode("utf-8"))


def _fmt(x, dec=2):
    s = f"{x:,.{dec}f}".replace(",", "#").replace(".", ",").replace("#", ".")
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s


def _numero(x):
    """Numero leggibile a voce (niente separatori delle migliaia)."""
    if abs(x) >= 100:
        return f"{round(x):d}"
    return _fmt(x, 2).replace(".", "")


# ---------------- notizie ----------------
def titoli(tema=None, n=5):
    if tema:
        url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(tema) + "&hl=it&gl=IT&ceid=IT:it"
    else:
        url = "https://news.google.com/rss?hl=it&gl=IT&ceid=IT:it"
    radice = ET.fromstring(_get(url))
    out = []
    for it in radice.iter("item"):
        t = (it.findtext("title") or "").strip()
        fonte = (it.findtext("source") or "").strip()
        if " - " in t:
            t, fonte2 = t.rsplit(" - ", 1)
            fonte = fonte or fonte2
        if t:
            out.append({"titolo": t, "fonte": fonte, "url": it.findtext("link") or ""})
        if len(out) >= n:
            break
    return out


def _notizie(c):
    m = re.search(r"notizie\s+(?:sulla|sullo|sull'|sul|su|della|dello|del|di|riguardo a|riguardanti)\s+(.+)", c)
    tema = m.group(1).strip(" ?.") if m else None
    try:
        t = titoli(tema, 5)
        _ultime_notizie["lista"], _ultime_notizie["t"] = t, time.time()
    except Exception as e:
        print("(notizie:", e, ")")
        return "Non riesco a leggere le notizie adesso."
    if not t:
        return "Non ho trovato notizie."
    eventi.emetti("fonti", elenco=[{"titolo": x["titolo"][:90], "url": x["url"], "sito": x["fonte"]} for x in t if x["url"]])
    intro = f"Ecco le notizie su {tema}: " if tema else "Ecco le notizie principali: "
    return intro + " ".join(f"{x['titolo']} ({x['fonte']})." if x["fonte"] else f"{x['titolo']}." for x in t[:4])


# ---------------- cambi ----------------
def _tasso(da, a):
    for url, chiave in ((f"https://api.frankfurter.dev/v1/latest?base={da}&symbols={a}", "rates"),
                        (f"https://open.er-api.com/v6/latest/{da}", "rates")):
        try:
            return float(_json(url)[chiave][a])
        except Exception as e:
            print("(cambio:", e, ")")
    raise RuntimeError("cambio non disponibile")


def _valute_in(c):
    trovate = []
    for k, cod in VALUTE.items():
        for m in re.finditer(r"\b" + k, c):
            trovate.append((m.start(), cod))
    trovate.sort()
    out = []
    for _, cod in trovate:
        if not out or out[-1] != cod:
            out.append(cod)
    return out


def _cambio(c):
    val = _valute_in(c)
    n = re.search(r"(\d+(?:[.,]\d+)?)", c)
    importo = float(n.group(1).replace(",", ".")) if n else 1.0
    if len(val) == 1:
        da, a = (val[0], "EUR") if val[0] != "EUR" else ("EUR", "USD")
    elif len(val) >= 2:
        da, a = val[0], val[1]
        if re.search(r"quant[ie]\s+\w+(?:\s+\w+)?\s+sono", c):  # "quanti euro sono 50 sterline"
            da, a = val[1], val[0]
    else:
        return "Quale cambio vuoi sapere?"
    try:
        r = _tasso(da, a)
    except Exception:
        return "Non riesco a leggere il cambio adesso."
    tot = importo * r
    def nome(cod, q):
        singolari = {"USD": "dollaro", "GBP": "sterlina", "EUR": "euro", "CHF": "franco svizzero", "JPY": "yen",
                     "CNY": "yuan", "RUB": "rublo", "SEK": "corona svedese", "PLN": "zloty", "BRL": "real",
                     "INR": "rupia", "TRY": "lira turca", "CAD": "dollaro canadese", "AUD": "dollaro australiano"}
        return singolari[cod] if abs(q - 1) < 1e-9 and cod in singolari else NOMI_VALUTA[cod]
    verbo = "vale" if abs(importo - 1) < 1e-9 else "valgono"
    return f"{_numero(importo)} {nome(da, importo)} {verbo} circa {_numero(tot)} {nome(a, tot)}."


# ---------------- cripto, borsa, materie prime ----------------
_cache_q = {}


def quota(simbolo, nome=None):
    """Prezzo, variazione dell'ultima seduta e andamento di 30 giorni (Yahoo Finance, gratis, senza chiavi)."""
    c = _cache_q.get(simbolo)
    if c and time.time() - c[0] < 60:
        return c[1]
    r = _json("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(simbolo) + "?range=1mo&interval=1d")
    res = r["chart"]["result"][0]
    meta = res["meta"]
    chiusure = [x for x in (res["indicators"]["quote"][0].get("close") or []) if x is not None]
    prezzo = meta["regularMarketPrice"]
    prec = chiusure[-2] if len(chiusure) >= 2 else (meta.get("chartPreviousClose") or prezzo)
    out = {"simbolo": simbolo, "nome": nome or meta.get("longName") or meta.get("shortName") or simbolo, "prezzo": prezzo,
           "var": (prezzo / prec - 1) * 100 if prec else 0.0, "valuta": meta.get("currency", ""), "serie": [round(x, 4) for x in chiusure[-30:]]}
    _cache_q[simbolo] = (time.time(), out)
    return out


def _yahoo(simbolo):
    q = quota(simbolo)
    return q["prezzo"], q["var"], q["valuta"], q["nome"]


def _cripto(c):
    out = []
    for k, (cid, nome) in CRIPTO.items():
        if k in c:
            out.append((cid, nome))
    if not out:
        out = [CRIPTO["bitcoin"], CRIPTO["ethereum"]]
    try:
        r = _json("https://api.coingecko.com/api/v3/simple/price?ids=" + ",".join(i for i, _ in out) +
                  "&vs_currencies=eur&include_24hr_change=true")
        frasi = []
        for cid, nome in out:
            p, v = r[cid]["eur"], r[cid].get("eur_24h_change", 0) or 0
            frasi.append(f"{nome} vale {_numero(p)} euro, {'in rialzo' if v >= 0 else 'in calo'} del {_fmt(abs(v), 1)} per cento nelle ultime ventiquattro ore.")
        return " ".join(frasi)
    except Exception as e:
        print("(cripto:", e, ")")
        return "Non riesco a leggere i prezzi delle criptovalute adesso."


def _riga(simbolo, nome):
    prezzo, var, valuta, _ = _yahoo(simbolo)
    unita = {"EUR": "euro", "USD": "dollari"}.get(valuta, valuta)
    return f"{nome}: {_numero(prezzo)} {'punti' if simbolo.startswith(('^', 'FTSE')) else unita}, {'+' if var >= 0 else '-'}{_fmt(abs(var), 1)} per cento."


def _borsa(c):
    scelti = [(s, n) for k, (s, n) in SIMBOLI.items() if k in c]
    if not scelti:
        scelti = [SIMBOLI["ftse mib"], SIMBOLI["s&p"], SIMBOLI["nasdaq"]]
    scelti = list(dict.fromkeys(scelti))
    frasi = []
    for s, n in scelti:
        try:
            frasi.append(_riga(s, n))
        except Exception as e:
            print("(borsa:", e, ")")
    if not frasi:
        return "Non riesco a leggere i dati di borsa adesso."
    return " ".join(frasi) + " Dati con possibile ritardo."


def _titolo(c):
    m = re.search(r"(?:azione|azioni|titolo|quotazione|prezzo)\s+(?:dell'|della|dello|del|di|d')\s*(.+)", c)
    nome = (m.group(1) if m else "").strip(" ?.")
    nome = re.sub(r"^(?:azione|azioni|titolo|quotazione)\s+(?:dell'|della|dello|del|di|d')\s*", "", nome).strip()
    if not nome:
        return "Di quale azione vuoi il prezzo?"
    try:
        r = _json("https://query2.finance.yahoo.com/v1/finance/search?newsCount=0&quotesCount=4&q=" + urllib.parse.quote(nome))
        q = [x for x in r.get("quotes", []) if x.get("quoteType") in ("EQUITY", "ETF", "INDEX", "FUTURE", "CRYPTOCURRENCY")]
        if not q:
            return f"Non trovo {nome} in borsa."
        s = q[0]["symbol"]
        return _riga(s, q[0].get("shortname") or q[0].get("longname") or nome)
    except Exception as e:
        print("(titolo:", e, ")")
        return "Non riesco a leggere la quotazione adesso."


# ---------------- instradamento ----------------
def riconosce(c):
    if re.search(r"\b(il mio listino|nel mio listino|dal mio listino|al listino|dal listino)\b", c):
        return True
    if re.search(r"\briassumi\b.*\b(prima|primo|seconda|secondo|terza|terzo|quarta|quarto|quinta|quinto)\b.*\bnotizia\b", c) or \
            re.search(r"\briassumi (la )?notizia\b", c):
        return True
    if re.search(r"\b(notizie|titoli (del giorno|di oggi)|rassegna stampa|prime pagine)\b", c):
        return True
    if re.search(r"\b(borsa|ftse|piazza affari|nasdaq|dow jones|dax)\b|\bs&p\b", c):
        return True
    if re.search(r"\b(bitcoin|ethereum|solana|dogecoin|ripple|litecoin|cardano|cripto\w*)\b", c):
        return True
    if re.search(r"\b(prezzo|quanto (vale|costa)|quotazione|come va)\b.*\b(oro|argento|petrolio|brent|gas)\b", c):
        return True
    if re.search(r"\b(azione|azioni|titolo|quotazione)\s+(dell'|della|dello|del|di|d')", c):
        return True
    if _valute_in(c) and re.search(r"\b(cambio|converti|convertire|quant[ie]|vale|valgono|costa)\b", c):
        return True
    return False


def _listino_voce(c):
    m = re.search(r"\b(?:aggiungi|metti|inserisci)\s+(.+?)\s+(?:al|nel)\s+(?:mio\s+)?listino", c)
    if m:
        r = _risolvi(m.group(1)) or _risolvi("azione di " + m.group(1))
        if not r:
            return "Non trovo quel valore."
        listino_aggiungi(*r)
        eventi.emetti("atlas_listino")
        return f"Ho aggiunto {r[1]} al tuo listino."
    m = re.search(r"\b(?:togli|rimuovi|elimina|cancella)\s+(.+?)\s+(?:dal|nel)\s+(?:mio\s+)?listino", c)
    if m:
        r = _risolvi(m.group(1))
        sel = [x for x in listino() if (r and x["simbolo"] == r[0]) or m.group(1).strip() in x["nome"].lower()]
        if not sel:
            return "Non lo trovo nel tuo listino."
        listino_togli(sel[0]["simbolo"])
        eventi.emetti("atlas_listino")
        return f"Ho tolto {sel[0]['nome']} dal tuo listino."
    voci = listino()
    if not voci:
        return "Il tuo listino è vuoto. Dimmi per esempio: aggiungi il bitcoin al mio listino."
    frasi = []
    for q in quote_gruppo([(x["simbolo"], x["nome"]) for x in voci]):
        if q.get("errore"):
            continue
        frasi.append(f"{q['nome']}: {_numero(q['prezzo'])}, {'+' if q['var'] >= 0 else '-'}{_fmt(abs(q['var']), 1)} per cento.")
    return " ".join(frasi) + " Dati con possibile ritardo." if frasi else "Non riesco a leggere il listino adesso."


def _riassumi_voce(c):
    lista = _ultime_notizie["lista"]
    if not lista or time.time() - _ultime_notizie["t"] > 1800:
        return "Prima chiedimi le notizie, poi dimmi quale riassumere."
    m = re.search(r"\b(prima|primo|seconda|secondo|terza|terzo|quarta|quarto|quinta|quinto)\b", c)
    i = _ORD[m.group(1)] if m else 0
    if i >= len(lista):
        return "Non ho una notizia con quel numero."
    n = lista[i]
    try:
        return riassumi_notizia(n["url"], n["titolo"], n.get("desc", ""))
    except Exception as e:
        return str(e)


def esegui(c):
    eventi.emetti("agente", id="atlas")
    if re.search(r"\blistino\b", c):
        return _listino_voce(c)
    if re.search(r"\briassumi\b", c):
        return _riassumi_voce(c)
    if re.search(r"\b(notizie|titoli|rassegna stampa|prime pagine)\b", c):
        return _notizie(c)
    if re.search(r"\b(bitcoin|ethereum|solana|dogecoin|ripple|litecoin|cardano|cripto\w*)\b", c):
        return _cripto(c)
    if re.search(r"\b(azione|azioni|titolo|quotazione)\s+(dell'|della|dello|del|di|d')", c):
        return _titolo(c)
    if re.search(r"\b(borsa|ftse|piazza affari|nasdaq|dow jones|dax|oro|argento|petrolio|brent|gas)\b|\bs&p\b", c):
        return _borsa(c)
    return _cambio(c)


# ======================================================================
#  FINESTRA DI ATLAS: notizie per argomento, mercati, listino, avvisi
# ======================================================================
TEMI = {"principali": None, "italia": "NATION", "mondo": "WORLD", "economia": "BUSINESS", "tecnologia": "TECHNOLOGY",
        "sport": "SPORTS", "scienza": "SCIENCE", "salute": "HEALTH", "spettacolo": "ENTERTAINMENT", "umbria": "q:Umbria"}
STANDARD = {
    "mercati": [("FTSEMIB.MI", "FTSE MIB"), ("^GSPC", "S&P 500"), ("^IXIC", "Nasdaq"), ("^DJI", "Dow Jones"), ("^GDAXI", "DAX"),
                ("GC=F", "Oro"), ("SI=F", "Argento"), ("BZ=F", "Petrolio Brent"), ("TTF=F", "Gas")],
    "cripto": [("BTC-EUR", "Bitcoin"), ("ETH-EUR", "Ethereum"), ("SOL-EUR", "Solana"), ("XRP-EUR", "Ripple"),
               ("DOGE-EUR", "Dogecoin"), ("LTC-EUR", "Litecoin"), ("ADA-EUR", "Cardano")],
    "cambi": [("EURUSD=X", "Euro / Dollaro USA"), ("EURGBP=X", "Euro / Sterlina"), ("EURCHF=X", "Euro / Franco svizzero"),
              ("EURJPY=X", "Euro / Yen"), ("EURCNY=X", "Euro / Yuan"), ("EURCAD=X", "Euro / Dollaro canadese"),
              ("EURAUD=X", "Euro / Dollaro australiano"), ("EURTRY=X", "Euro / Lira turca")],
}
CRIPTO_Y = {"bitcoin": ("BTC-EUR", "Bitcoin"), "ethereum": ("ETH-EUR", "Ethereum"), "solana": ("SOL-EUR", "Solana"),
            "dogecoin": ("DOGE-EUR", "Dogecoin"), "ripple": ("XRP-EUR", "Ripple"), "litecoin": ("LTC-EUR", "Litecoin"),
            "cardano": ("ADA-EUR", "Cardano")}
VALUTE_UI = [tuple(x.split(" ", 1)) for x in (
    'EUR Euro',
    'USD Dollaro USA',
    'GBP Sterlina britannica',
    'CHF Franco svizzero',
    'JPY Yen giapponese',
    'CNY Yuan cinese',
    'CAD Dollaro canadese',
    'AUD Dollaro australiano',
    'NZD Dollaro neozelandese',
    'TRY Lira turca',
    'PLN Zloty polacco',
    'SEK Corona svedese',
    'NOK Corona norvegese',
    'DKK Corona danese',
    'CZK Corona ceca',
    'HUF Fiorino ungherese',
    'RON Leu rumeno',
    'BGN Lev bulgaro',
    'ISK Corona islandese',
    'RUB Rublo russo',
    'UAH Grivna ucraina',
    'BRL Real brasiliano',
    'MXN Peso messicano',
    'ARS Peso argentino',
    'CLP Peso cileno',
    'COP Peso colombiano',
    'PEN Sol peruviano',
    'UYU Peso uruguaiano',
    'INR Rupia indiana',
    'IDR Rupia indonesiana',
    'KRW Won sudcoreano',
    'HKD Dollaro di Hong Kong',
    'SGD Dollaro di Singapore',
    'THB Baht thailandese',
    'MYR Ringgit malese',
    'PHP Peso filippino',
    'VND Dong vietnamita',
    'TWD Dollaro taiwanese',
    'PKR Rupia pakistana',
    'BDT Taka bangladese',
    'LKR Rupia singalese',
    'ILS Shekel israeliano',
    'AED Dirham degli Emirati',
    'SAR Riyal saudita',
    'QAR Riyal del Qatar',
    'KWD Dinaro kuwaitiano',
    'BHD Dinaro del Bahrein',
    'OMR Rial omanita',
    'JOD Dinaro giordano',
    'EGP Sterlina egiziana',
    'MAD Dirham marocchino',
    'TND Dinaro tunisino',
    'DZD Dinaro algerino',
    'NGN Naira nigeriana',
    'ZAR Rand sudafricano',
    'KES Scellino keniano',
    'GHS Cedi ghanese',
    'ETB Birr etiope',
    'TZS Scellino tanzaniano',
    'UGX Scellino ugandese',
    'XOF Franco CFA Africa occidentale',
    'XAF Franco CFA Africa centrale',
    'RSD Dinaro serbo',
    'HRK Kuna croata',
    'BAM Marco convertibile',
    'MKD Denar macedone',
    'ALL Lek albanese',
    'MDL Leu moldavo',
    'GEL Lari georgiano',
    'AMD Dram armeno',
    'AZN Manat azero',
    'KZT Tenge kazako',
    'UZS Som uzbeko',
    'BYN Rublo bielorusso',
    'IRR Rial iraniano',
    'IQD Dinaro iracheno',
    'AFN Afghani',
    'NPR Rupia nepalese',
    'MMK Kyat birmano',
    'KHR Riel cambogiano',
    'LAK Kip laotiano',
    'MNT Tugrik mongolo',
    'MOP Pataca di Macao',
    'BND Dollaro del Brunei',
    'FJD Dollaro delle Fiji',
    'PGK Kina papuana',
    'XPF Franco CFP',
    'CUP Peso cubano',
    'DOP Peso dominicano',
    'JMD Dollaro giamaicano',
    'TTD Dollaro di Trinidad',
    'BSD Dollaro delle Bahamas',
    'BBD Dollaro delle Barbados',
    'BZD Dollaro del Belize',
    'GTQ Quetzal guatemalteco',
    'HNL Lempira honduregna',
    'NIO Cordoba nicaraguense',
    'CRC Colon costaricano',
    'PAB Balboa panamense',
    'BOB Boliviano',
    'PYG Guarani paraguaiano',
    'VES Bolivar venezuelano',
    'GYD Dollaro della Guyana',
    'SRD Dollaro del Suriname',
    'HTG Gourde haitiano',
    'AWG Fiorino di Aruba',
    'ANG Fiorino delle Antille',
    'KYD Dollaro delle Cayman',
    'BMD Dollaro delle Bermuda',
    'XCD Dollaro dei Caraibi orientali',
    'ZMW Kwacha zambiano',
    'MWK Kwacha malawiano',
    'MZN Metical mozambicano',
    'AOA Kwanza angolano',
    'BWP Pula del Botswana',
    'NAD Dollaro namibiano',
    'LSL Loti del Lesotho',
    'SZL Lilangeni dello Swaziland',
    'MUR Rupia mauriziana',
    'SCR Rupia delle Seychelles',
    'MGA Ariary malgascio',
    'RWF Franco ruandese',
    'BIF Franco del Burundi',
    'CDF Franco congolese',
    'DJF Franco di Gibuti',
    'SOS Scellino somalo',
    'SDG Sterlina sudanese',
    'LYD Dinaro libico',
    'MRU Ouguiya mauritana',
    'GMD Dalasi gambiano',
    'GNF Franco guineano',
    'SLE Leone della Sierra Leone',
    'LRD Dollaro liberiano',
    'CVE Escudo di Capo Verde',
    'STN Dobra di Sao Tome',
    'ERN Nakfa eritreo',
    'SSP Sterlina sudsudanese',
    'KGS Som kirghiso',
    'TJS Somoni tagiko',
    'TMT Manat turkmeno',
    'BTN Ngultrum del Bhutan',
    'MVR Rufiyaa delle Maldive',
    'LBP Sterlina libanese',
    'SYP Sterlina siriana',
    'YER Rial yemenita',
    'KPW Won nordcoreano',
    'GIP Sterlina di Gibilterra',
    'FKP Sterlina delle Falkland',
    "SHP Sterlina di Sant'Elena",
    'JEP Sterlina di Jersey',
    'GGP Sterlina di Guernsey',
    'IMP Sterlina di Man',
    'TOP Paanga tongano',
    'WST Tala samoano',
    'VUV Vatu di Vanuatu',
    'SBD Dollaro delle Salomone',
    'XDR Diritti speciali di prelievo',
    'XAU Oro (oncia)',
    'XAG Argento (oncia)')]


def _pulisci_html(t):
    t = re.sub(r"<(script|style|noscript|nav|header|footer|aside|form)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", _html.unescape(t)).strip()


def notizie_tema(tema="principali", n=20):
    tema = (tema or "principali").strip()
    k = tema.lower()
    if k in TEMI:
        v = TEMI[k]
        if v is None:
            url = "https://news.google.com/rss?hl=it&gl=IT&ceid=IT:it"
        elif v.startswith("q:"):
            url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(v[2:]) + "&hl=it&gl=IT&ceid=IT:it"
        else:
            url = f"https://news.google.com/rss/headlines/section/topic/{v}?hl=it&gl=IT&ceid=IT:it"
    else:
        url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(tema[:80]) + "&hl=it&gl=IT&ceid=IT:it"
    out = []
    for it in ET.fromstring(_get(url, 15)).iter("item"):
        t = (it.findtext("title") or "").strip()
        fonte = (it.findtext("source") or "").strip()
        if " - " in t:
            t, f2 = t.rsplit(" - ", 1)
            fonte = fonte or f2
        try:
            ts = email.utils.parsedate_to_datetime(it.findtext("pubDate")).timestamp()
        except Exception:
            ts = 0
        if t:
            out.append({"titolo": t, "fonte": fonte, "url": it.findtext("link") or "", "ts": ts,
                        "desc": _pulisci_html(it.findtext("description") or "")[:600]})
        if len(out) >= n:
            break
    return out


def _url_reale(link):
    """Google Notizie nasconde l'indirizzo dell'articolo: provo a ricavarlo."""
    m = re.search(r"/articles/([^?/]+)", link or "")
    if not m:
        return link
    gid = m.group(1)
    try:
        raw = base64.urlsafe_b64decode(gid + "=" * (-len(gid) % 4))
        mm = re.search(rb"https?://[^\x00-\x20\"']+", raw)
        if mm and b"news.google" not in mm.group(0):
            return mm.group(0).decode("utf-8", "ignore")
    except Exception:
        pass
    try:
        pagina = _get("https://news.google.com/articles/" + gid, 12).decode("utf-8", "replace")
        sg = re.search(r'data-n-a-sg="([^"]+)"', pagina).group(1)
        ts = re.search(r'data-n-a-ts="([^"]+)"', pagina).group(1)
        inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],"X","X",1,[1,1,1],1,1,null,0,0,null,0],"'
                 + gid + '",' + ts + ',"' + sg + '"]')
        req = urllib.request.Request("https://news.google.com/_/DotsSplashUi/data/batchexecute",
                                     data=urllib.parse.urlencode({"f.req": json.dumps([[["Fbv4je", inner, None, "generic"]]])}).encode(),
                                     headers=dict(UA, **{"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}))
        with urllib.request.urlopen(req, timeout=15) as r:
            corpo = r.read().decode("utf-8", "replace")
        dati = json.loads(corpo.split("\n\n")[1][:-2])
        return json.loads(dati[0][2])[1]
    except Exception as e:
        print("(url notizia:", e, ")")
        return None


def _testo_articolo(url):
    pagina = _get(url, 12).decode("utf-8", "replace")
    pezzi = [_pulisci_html(x) for x in re.findall(r"<p\b[^>]*>(.*?)</p>", pagina, flags=re.S | re.I)]
    return " ".join(x for x in pezzi if len(x) > 50)[:7000]


def riassumi_notizia(url, titolo, descrizione=""):
    testo, nota = "", ""
    try:
        reale = _url_reale(url)
        if reale and "news.google" not in reale:
            testo = _testo_articolo(reale)
    except Exception as e:
        print("(articolo:", e, ")")
    if len(testo) < 400:
        testo = f"{titolo}. {descrizione}"
        nota = "\n(Non sono riuscito ad aprire l'articolo intero: il riassunto si basa solo sui titoli.)"
    r, _ = motore.chiedi([{"role": "system", "content": "Riassumi in italiano, in 4-5 righe chiare e neutre, la notizia seguente. "
                           "Usa solo ciò che c'è nel testo, non inventare nulla. Niente markdown."},
                          {"role": "user", "content": testo[:6500]}], 500, contesto=False)
    if not r:
        raise ValueError("L'AI non risponde adesso. Riprova fra poco.")
    return re.sub(r"[*#_`]+", "", r).strip() + nota


def quote_gruppo(voci):
    """voci: [(simbolo, nome)] -> elenco di quotazioni (in parallelo); chi fallisce ha errore=True."""
    def uno(v):
        try:
            return quota(v[0], v[1])
        except Exception as e:
            print("(quota", v[0], e, ")")
            return {"simbolo": v[0], "nome": v[1], "errore": True}
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        return list(ex.map(uno, voci))


def gruppo_standard(nome):
    if nome not in STANDARD:
        raise ValueError("Gruppo sconosciuto.")
    return quote_gruppo(STANDARD[nome])


def cambia(importo, da, a):
    da, a = str(da).upper()[:3], str(a).upper()[:3]
    cod = {c for c, _ in VALUTE_UI}
    if da not in cod or a not in cod:
        raise ValueError("Valuta non supportata.")
    importo = float(importo)
    r = 1.0 if da == a else _tasso(da, a)
    return {"risultato": importo * r, "tasso": r}


def cerca_simbolo(testo):
    testo = (testo or "").strip()[:60]
    if len(testo) < 2:
        return []
    r = _json("https://query2.finance.yahoo.com/v1/finance/search?newsCount=0&quotesCount=8&q=" + urllib.parse.quote(testo))
    out = []
    for x in r.get("quotes", []):
        if x.get("quoteType") in ("EQUITY", "ETF", "INDEX", "FUTURE", "CRYPTOCURRENCY", "CURRENCY") and x.get("symbol"):
            out.append({"simbolo": x["symbol"], "nome": x.get("shortname") or x.get("longname") or x["symbol"],
                        "tipo": x.get("quoteType"), "borsa": x.get("exchDisp") or ""})
    return out


PERIODI = {"1G": ("1d", "5m"), "1S": ("5d", "30m"), "1M": ("1mo", "1d"), "3M": ("3mo", "1d"), "6M": ("6mo", "1d"),
           "1A": ("1y", "1d"), "5A": ("5y", "1wk"), "MAX": ("max", "1mo")}


def storico(simbolo, periodo="1M"):
    """Andamento di un valore su un periodo: lista di [timestamp, prezzo]."""
    rng, inte = PERIODI.get(str(periodo).upper(), PERIODI["1M"])
    r = _json("https://query1.finance.yahoo.com/v8/finance/chart/" + urllib.parse.quote(str(simbolo)[:30]) + "?range=" + rng + "&interval=" + inte)
    res = r["chart"]["result"][0]
    ts = res.get("timestamp") or []
    cl = res["indicators"]["quote"][0].get("close") or []
    punti = [[t, round(c, 4)] for t, c in zip(ts, cl) if c is not None]
    if not punti:
        raise RuntimeError("nessun dato")
    meta = res["meta"]
    return {"simbolo": simbolo, "nome": meta.get("longName") or meta.get("shortName") or simbolo, "valuta": meta.get("currency", ""),
            "prezzo": meta.get("regularMarketPrice", punti[-1][1]), "punti": punti, "periodo": str(periodo).upper()}


# ---------------- listino e avvisi (salvati in dati\atlas.json) ----------------
FILE = base.DATI / "atlas.json"
_blocco = threading.Lock()


def _carica():
    try:
        with open(FILE, encoding="utf-8-sig") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("listino", [])
    d.setdefault("avvisi", [])
    return d


def _salva(d):
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def listino():
    return _carica()["listino"]


def listino_aggiungi(simbolo, nome):
    simbolo = str(simbolo).strip()[:30]
    if not re.fullmatch(r"[A-Za-z0-9.^=\-]{1,30}", simbolo):
        raise ValueError("Simbolo non valido.")
    with _blocco:
        d = _carica()
        if not any(x["simbolo"] == simbolo for x in d["listino"]):
            d["listino"].append({"simbolo": simbolo, "nome": str(nome or simbolo)[:60]})
            _salva(d)
    return d["listino"]


def listino_togli(simbolo):
    with _blocco:
        d = _carica()
        d["listino"] = [x for x in d["listino"] if x["simbolo"] != simbolo]
        _salva(d)
    return d["listino"]


def avvisi():
    out = _carica()["avvisi"]
    return out


def avviso_aggiungi(simbolo, nome, tipo, soglia):
    if tipo not in ("sopra", "sotto", "variazione"):
        raise ValueError("Tipo di avviso non valido.")
    soglia = float(soglia)
    if soglia <= 0:
        raise ValueError("La soglia deve essere maggiore di zero.")
    if not re.fullmatch(r"[A-Za-z0-9.^=\-]{1,30}", str(simbolo)):
        raise ValueError("Simbolo non valido.")
    with _blocco:
        d = _carica()
        nid = str(int(time.time() * 1000))
        d["avvisi"].append({"id": nid, "simbolo": simbolo, "nome": str(nome or simbolo)[:60], "tipo": tipo, "soglia": soglia, "attivo": True, "scattato": False})
        _salva(d)
    return d["avvisi"]


def avviso_togli(nid):
    with _blocco:
        d = _carica()
        d["avvisi"] = [x for x in d["avvisi"] if x["id"] != nid]
        _salva(d)
    return d["avvisi"]


def avviso_attiva(nid, attivo):
    with _blocco:
        d = _carica()
        for x in d["avvisi"]:
            if x["id"] == nid:
                x["attivo"] = bool(attivo)
                x["scattato"] = False
        _salva(d)
    return d["avvisi"]


def _descr_avviso(a):
    if a["tipo"] == "variazione":
        return f"{a['nome']} si muove di più del {_fmt(a['soglia'], 1)} per cento in un giorno"
    return f"{a['nome']} {'sale sopra' if a['tipo'] == 'sopra' else 'scende sotto'} {_fmt(a['soglia'], 2)}"


def controlla_avvisi(parla):
    """Ogni 5 minuti confronta i prezzi con le soglie: avvisa una volta sola finche' la condizione non rientra."""
    time.sleep(120)
    while True:
        try:
            d = _carica()
            attivi = [a for a in d["avvisi"] if a.get("attivo")]
            cambiato = False
            for a in attivi:
                try:
                    q = quota(a["simbolo"], a["nome"])
                except Exception:
                    continue
                if a["tipo"] == "sopra":
                    cond = q["prezzo"] >= a["soglia"]
                elif a["tipo"] == "sotto":
                    cond = q["prezzo"] <= a["soglia"]
                else:
                    cond = abs(q["var"]) >= a["soglia"]
                if cond and not a.get("scattato"):
                    a["scattato"] = True
                    cambiato = True
                    v = f", variazione {'+' if q['var'] >= 0 else '-'}{_fmt(abs(q['var']), 1)} per cento" if a["tipo"] == "variazione" else ""
                    eventi.emetti("avviso", titolo=f"{q['nome']}: {_numero(q['prezzo'])} {q.get('valuta', '')}".strip(), testo="ATLAS")
                    parla(f"Avviso di prezzo: {_descr_avviso(a)}. Ora è a {_numero(q['prezzo'])}{v}.")
                elif not cond and a.get("scattato"):
                    a["scattato"] = False
                    cambiato = True
            if cambiato:
                with _blocco:
                    d2 = _carica()
                    stato = {a["id"]: a["scattato"] for a in d["avvisi"]}
                    for a in d2["avvisi"]:
                        if a["id"] in stato:
                            a["scattato"] = stato[a["id"]]
                    _salva(d2)
                eventi.emetti("atlas_avvisi")
        except Exception as e:
            print("(avvisi prezzo:", e, ")")
        time.sleep(300)


# ---------------- voce: listino, avvisi, riassunti ----------------
_ultime_notizie = {"lista": [], "t": 0}
_ORD = {"prima": 0, "primo": 0, "seconda": 1, "secondo": 1, "terza": 2, "terzo": 2, "quarta": 3, "quarto": 3, "quinta": 4, "quinto": 4}


def _risolvi(c):
    """Da una frase a (simbolo, nome) per le cose note (cripto, indici, materie prime, 'azione di X')."""
    for k, v in CRIPTO_Y.items():
        if k in c:
            return v
    for k, (s, n) in SIMBOLI.items():
        if re.search(r"\b" + re.escape(k) + r"\b", c):
            return s, n.replace("L'oro", "Oro").replace("L'argento", "Argento").replace("Il petrolio Brent", "Petrolio Brent").replace("Il gas", "Gas")
    m = re.search(r"(?:azione|azioni|titolo)\s+(?:dell'|della|dello|del|di|d')\s*([\w&.\- ]{2,30})", c)
    if m:
        try:
            r = cerca_simbolo(m.group(1).strip())
            if r:
                return r[0]["simbolo"], r[0]["nome"]
        except Exception:
            pass
    return None


def _num_it(t):
    t = t.strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t):
        t = t.replace(".", "")
    return float(t.replace(",", "."))


def _riconosce_avviso(c):
    return bool(re.search(r"\bavvisami\b|\bfammi sapere\b|\bdimmi\b", c) and re.search(r"\b(quando|se)\b", c)
                and re.search(r"\b(supera|superi|sopra|sotto|scende|scenda|sale|salga|arriva a|arrivi a|muove|variaz\w*|cala|crolla)\b", c)
                and _risolvi(c) is not None) or bool(re.search(r"\b(i miei avvisi|avvisi di prezzo|togli (gli )?avvisi)\b", c))


def _esegui_avviso(c):
    if re.search(r"\bi miei avvisi|avvisi di prezzo", c) and not re.search(r"\bavvisami\b", c):
        av = avvisi()
        if not av:
            return "Non hai avvisi di prezzo. Dimmi per esempio: avvisami quando il bitcoin supera 100000."
        return "I tuoi avvisi: " + "; ".join(_descr_avviso(a) + ("" if a.get("attivo") else " (spento)") for a in av) + "."
    r = _risolvi(c)
    if re.search(r"togli (gli )?avvisi", c):
        if not r:
            return "Di quale valore tolgo gli avvisi?"
        n = len([a for a in avvisi() if a["simbolo"] == r[0]])
        for a in [a for a in avvisi() if a["simbolo"] == r[0]]:
            avviso_togli(a["id"])
        eventi.emetti("atlas_avvisi")
        return f"Ho tolto {n} avvisi su {r[1]}." if n else f"Non avevi avvisi su {r[1]}."
    if not r:
        return "Su cosa ti avviso?"
    m = re.search(r"(\d+(?:[.,]\d+)*)\s*(?:%|per ?cento)", c)
    if m and re.search(r"muove|variaz|cala|crolla|sale|scende", c) and re.search(r"%|per ?cento", c):
        tipo, soglia = "variazione", _num_it(m.group(1))
    else:
        n = re.findall(r"\d+(?:[.,]\d+)*", c)
        if not n:
            return "Dimmi anche la soglia, per esempio: avvisami quando l'oro scende sotto 2000."
        soglia = _num_it(n[-1])
        tipo = "sotto" if re.search(r"\b(sotto|scende|scenda|cala|crolla)\b", c) else "sopra"
    avviso_aggiungi(r[0], r[1], tipo, soglia)
    eventi.emetti("atlas_avvisi")
    return f"Va bene, ti avviso quando {_descr_avviso({'nome': r[1], 'tipo': tipo, 'soglia': soglia})}."


class _Avvisi:
    """Piccolo agente a parte: intercetta 'avvisami quando il bitcoin supera...' prima dell'Agenda."""
    NOME = "Mercati"
    riconosce = staticmethod(_riconosce_avviso)
    esegui = staticmethod(_esegui_avviso)


AVVISI = _Avvisi
