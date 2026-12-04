/* Strumenti del telefono: funzionano anche senza PC (calcolatrice, convertitore, valute, meteo). */
(function () {
  "use strict";
  var JV = window.JV; if (!JV) return; var L = JV.locale; JV.sempre = JV.sempre || {};
  var LS = window.localStorage;
  function leggi(k, d) { try { var v = LS.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function scrivi(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function ok(r) { return Promise.resolve({ok: true, r: r}); }
  function ko(m) { return Promise.resolve({ok: false, msg: m}); }
  var VALUTE = [["EUR", "Euro"], ["USD", "Dollaro USA"], ["GBP", "Sterlina britannica"], ["CHF", "Franco svizzero"], ["JPY", "Yen giapponese"], ["CNY", "Yuan cinese"], ["CAD", "Dollaro canadese"], ["AUD", "Dollaro australiano"], ["NZD", "Dollaro neozelandese"], ["TRY", "Lira turca"], ["PLN", "Zloty polacco"], ["SEK", "Corona svedese"], ["NOK", "Corona norvegese"], ["DKK", "Corona danese"], ["CZK", "Corona ceca"], ["HUF", "Fiorino ungherese"], ["RON", "Leu rumeno"], ["BGN", "Lev bulgaro"], ["ISK", "Corona islandese"], ["RUB", "Rublo russo"], ["UAH", "Grivna ucraina"], ["BRL", "Real brasiliano"], ["MXN", "Peso messicano"], ["ARS", "Peso argentino"], ["CLP", "Peso cileno"], ["COP", "Peso colombiano"], ["PEN", "Sol peruviano"], ["UYU", "Peso uruguaiano"], ["INR", "Rupia indiana"], ["IDR", "Rupia indonesiana"], ["KRW", "Won sudcoreano"], ["HKD", "Dollaro di Hong Kong"], ["SGD", "Dollaro di Singapore"], ["THB", "Baht thailandese"], ["MYR", "Ringgit malese"], ["PHP", "Peso filippino"], ["VND", "Dong vietnamita"], ["TWD", "Dollaro taiwanese"], ["PKR", "Rupia pakistana"], ["BDT", "Taka bangladese"], ["LKR", "Rupia singalese"], ["ILS", "Shekel israeliano"], ["AED", "Dirham degli Emirati"], ["SAR", "Riyal saudita"], ["QAR", "Riyal del Qatar"], ["KWD", "Dinaro kuwaitiano"], ["BHD", "Dinaro del Bahrein"], ["OMR", "Rial omanita"], ["JOD", "Dinaro giordano"], ["EGP", "Sterlina egiziana"], ["MAD", "Dirham marocchino"], ["TND", "Dinaro tunisino"], ["DZD", "Dinaro algerino"], ["NGN", "Naira nigeriana"], ["ZAR", "Rand sudafricano"], ["KES", "Scellino keniano"], ["GHS", "Cedi ghanese"], ["ETB", "Birr etiope"], ["TZS", "Scellino tanzaniano"], ["UGX", "Scellino ugandese"], ["XOF", "Franco CFA Africa occidentale"], ["XAF", "Franco CFA Africa centrale"], ["RSD", "Dinaro serbo"], ["HRK", "Kuna croata"], ["BAM", "Marco convertibile"], ["MKD", "Denar macedone"], ["ALL", "Lek albanese"], ["MDL", "Leu moldavo"], ["GEL", "Lari georgiano"], ["AMD", "Dram armeno"], ["AZN", "Manat azero"], ["KZT", "Tenge kazako"], ["UZS", "Som uzbeko"], ["BYN", "Rublo bielorusso"], ["IRR", "Rial iraniano"], ["IQD", "Dinaro iracheno"], ["AFN", "Afghani"], ["NPR", "Rupia nepalese"], ["MMK", "Kyat birmano"], ["KHR", "Riel cambogiano"], ["LAK", "Kip laotiano"], ["MNT", "Tugrik mongolo"], ["MOP", "Pataca di Macao"], ["BND", "Dollaro del Brunei"], ["FJD", "Dollaro delle Fiji"], ["PGK", "Kina papuana"], ["XPF", "Franco CFP"], ["CUP", "Peso cubano"], ["DOP", "Peso dominicano"], ["JMD", "Dollaro giamaicano"], ["TTD", "Dollaro di Trinidad"], ["BSD", "Dollaro delle Bahamas"], ["BBD", "Dollaro delle Barbados"], ["BZD", "Dollaro del Belize"], ["GTQ", "Quetzal guatemalteco"], ["HNL", "Lempira honduregna"], ["NIO", "Cordoba nicaraguense"], ["CRC", "Colon costaricano"], ["PAB", "Balboa panamense"], ["BOB", "Boliviano"], ["PYG", "Guarani paraguaiano"], ["VES", "Bolivar venezuelano"], ["GYD", "Dollaro della Guyana"], ["SRD", "Dollaro del Suriname"], ["HTG", "Gourde haitiano"], ["AWG", "Fiorino di Aruba"], ["ANG", "Fiorino delle Antille"], ["KYD", "Dollaro delle Cayman"], ["BMD", "Dollaro delle Bermuda"], ["XCD", "Dollaro dei Caraibi orientali"], ["ZMW", "Kwacha zambiano"], ["MWK", "Kwacha malawiano"], ["MZN", "Metical mozambicano"], ["AOA", "Kwanza angolano"], ["BWP", "Pula del Botswana"], ["NAD", "Dollaro namibiano"], ["LSL", "Loti del Lesotho"], ["SZL", "Lilangeni dello Swaziland"], ["MUR", "Rupia mauriziana"], ["SCR", "Rupia delle Seychelles"], ["MGA", "Ariary malgascio"], ["RWF", "Franco ruandese"], ["BIF", "Franco del Burundi"], ["CDF", "Franco congolese"], ["DJF", "Franco di Gibuti"], ["SOS", "Scellino somalo"], ["SDG", "Sterlina sudanese"], ["LYD", "Dinaro libico"], ["MRU", "Ouguiya mauritana"], ["GMD", "Dalasi gambiano"], ["GNF", "Franco guineano"], ["SLE", "Leone della Sierra Leone"], ["LRD", "Dollaro liberiano"], ["CVE", "Escudo di Capo Verde"], ["STN", "Dobra di Sao Tome"], ["ERN", "Nakfa eritreo"], ["SSP", "Sterlina sudsudanese"], ["KGS", "Som kirghiso"], ["TJS", "Somoni tagiko"], ["TMT", "Manat turkmeno"], ["BTN", "Ngultrum del Bhutan"], ["MVR", "Rufiyaa delle Maldive"], ["LBP", "Sterlina libanese"], ["SYP", "Sterlina siriana"], ["YER", "Rial yemenita"], ["KPW", "Won nordcoreano"], ["GIP", "Sterlina di Gibilterra"], ["FKP", "Sterlina delle Falkland"], ["SHP", "Sterlina di Sant'Elena"], ["JEP", "Sterlina di Jersey"], ["GGP", "Sterlina di Guernsey"], ["IMP", "Sterlina di Man"], ["TOP", "Paanga tongano"], ["WST", "Tala samoano"], ["VUV", "Vatu di Vanuatu"], ["SBD", "Dollaro delle Salomone"], ["XDR", "Diritti speciali di prelievo"], ["XAU", "Oro (oncia)"], ["XAG", "Argento (oncia)"]];
  var GRANDEZZE = {"lunghezza": [["km", "chilometri", 1000], ["m", "metri", 1], ["cm", "centimetri", 0.01], ["mm", "millimetri", 0.001], ["mi", "miglia", 1609.344], ["nmi", "miglia nautiche", 1852], ["yd", "iarde", 0.9144], ["ft", "piedi", 0.3048], ["in", "pollici", 0.0254]], "peso": [["t", "tonnellate", 1000], ["kg", "chili", 1], ["g", "grammi", 0.001], ["mg", "milligrammi", 1e-06], ["lb", "libbre", 0.45359237], ["oz", "once", 0.028349523]], "volume": [["l", "litri", 1], ["ml", "millilitri", 0.001], ["m3", "metri cubi", 1000], ["gal", "galloni USA", 3.785411784], ["qt", "quarti USA", 0.946352946], ["cup", "tazze USA", 0.2365882365], ["floz", "once liquide USA", 0.0295735296], ["tbsp", "cucchiai", 0.0147867648], ["tsp", "cucchiaini", 0.00492892159]], "area": [["km2", "chilometri quadrati", 1000000.0], ["ha", "ettari", 10000.0], ["m2", "metri quadrati", 1], ["cm2", "centimetri quadrati", 0.0001], ["ac", "acri", 4046.8564224], ["ft2", "piedi quadrati", 0.09290304], ["mi2", "miglia quadrate", 2589988.110336]], "velocità": [["km/h", "chilometri orari", 0.2777777777777778], ["m/s", "metri al secondo", 1], ["mph", "miglia orarie", 0.44704], ["kn", "nodi", 0.514444444]], "tempo": [["s", "secondi", 1], ["min", "minuti", 60], ["h", "ore", 3600], ["g", "giorni", 86400], ["sett", "settimane", 604800], ["mese", "mesi (medi)", 2629746], ["anno", "anni", 31556952]], "dati": [["bit", "bit", 0.125], ["B", "byte", 1], ["KB", "kilobyte", 1024], ["MB", "megabyte", 1048576], ["GB", "gigabyte", 1073741824], ["TB", "terabyte", 1099511627776]], "energia": [["J", "joule", 1], ["kJ", "kilojoule", 1000], ["cal", "calorie", 4.184], ["kcal", "kilocalorie", 4184], ["Wh", "wattora", 3600], ["kWh", "kilowattora", 3600000.0]], "pressione": [["Pa", "pascal", 1], ["kPa", "kilopascal", 1000], ["bar", "bar", 100000.0], ["atm", "atmosfere", 101325], ["psi", "psi", 6894.757293], ["mmHg", "mmHg", 133.322387]], "temperatura": [["C", "gradi Celsius", 0], ["F", "gradi Fahrenheit", 0], ["K", "kelvin", 0]]};

  /* ---- formato numeri all'italiana ---- */
  function fmt(x) {
    if (!isFinite(x)) throw new Error("risultato non valido");
    if (Math.abs(x - Math.round(x)) < 1e-9 && Math.abs(x) < 1e15) return String(Math.round(x)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    var t = Number(x.toPrecision(10)).toString(); if (/e/.test(t)) return t.replace(".", ",");
    var p = t.split("."), neg = p[0][0] === "-", ip = p[0].replace("-", "").replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (neg ? "-" : "") + ip + (p[1] ? "," + p[1] : "");
  }
  function num(v) { var x = parseFloat(String(v == null ? "" : v).replace(",", ".")); if (isNaN(x)) throw new Error("Controlla i numeri inseriti."); return x; }

  /* ---- calcolatrice: parser sicuro, senza eval ---- */
  var FUN = {sqrt: Math.sqrt, sin: function (x) { return Math.sin(x * Math.PI / 180); }, cos: function (x) { return Math.cos(x * Math.PI / 180); }, tan: function (x) { return Math.tan(x * Math.PI / 180); },
    log: Math.log10, ln: Math.log, abs: Math.abs, round: Math.round, fact: function (x) { x = Math.floor(x); if (x < 0 || x > 170) throw 0; var r = 1; for (var i = 2; i <= x; i++) r *= i; return r; }};
  function calcolaTesto(e) {
    e = String(e || "").toLowerCase().replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-").replace(/\^/g, "**").replace(/√/g, "sqrt");
    e = e.replace(/(\d+(?:[.,]\d+)?)\s*([+\-])\s*(\d+(?:[.,]\d+)?)\s*%/g, function (m, a, o, b) { return a + "*(1" + o + b + "/100)"; });
    e = e.replace(/(\d+(?:\.\d+)?)\s*%/g, "($1/100)").replace(/ mod /g, "%").replace(/\s/g, "").replace(/(\d),(?=\d)/g, "$1.");
    if (!e || e.length > 200 || !/^[\d+\-*\/().%a-z]+$/.test(e)) throw new Error("Espressione non valida.");
    var i = 0;
    function peek() { return e[i]; }
    function somma() { var v = prodotto(); while (peek() === "+" || peek() === "-") { var o = e[i++]; var b = prodotto(); v = o === "+" ? v + b : v - b; } return v; }
    function prodotto() { var v = potenza(); while (peek() === "*" && e[i + 1] !== "*" || peek() === "/" || peek() === "%") { var o = e[i++], b = potenza(); if (o === "*") v *= b; else if (o === "/") { if (b === 0) throw new Error("Non si può dividere per zero."); v /= b; } else v = v % b; } return v; }
    function potenza() { var b = unario(); if (e[i] === "*" && e[i + 1] === "*") { i += 2; var x = potenza(); if (Math.abs(x) > 400 || Math.abs(b) > 1e12) throw new Error("numero troppo grande"); return Math.pow(b, x); } return b; }
    function unario() { if (peek() === "-") { i++; return -unario(); } if (peek() === "+") { i++; return unario(); } return atomo(); }
    function atomo() {
      if (peek() === "(") { i++; var v = somma(); if (peek() !== ")") throw 0; i++; return v; }
      var m = /^\d+(\.\d+)?/.exec(e.slice(i)); if (m) { i += m[0].length; return parseFloat(m[0]); }
      m = /^[a-z]+/.exec(e.slice(i)); if (!m) throw 0; i += m[0].length;
      if (m[0] === "pi") return Math.PI; if (m[0] === "e") return Math.E;
      if (!FUN[m[0]] || peek() !== "(") throw 0; i++; var a = somma(); if (peek() !== ")") throw 0; i++; return FUN[m[0]](a);
    }
    var r; try { r = somma(); if (i !== e.length) throw 0; } catch (x) { if (x && x.message) throw x; throw new Error("Espressione non valida."); }
    return {risultato: r, testo: fmt(r)};
  }
  L.babel_calcola = function (e) { try { return ok(calcolaTesto(e)); } catch (x) { return ko(x.message || "Espressione non valida."); } };

  L.babel_conto = function (tipo, v) {
    try {
      v = v || {}; var f = fmt, r2 = function (x) { return Math.round(x * 100) / 100; }, out;
      if (tipo === "percentuale") { var p = num(v.p), x = num(v.x), r = x * p / 100; out = {righe: [["Il " + f(p) + "% di " + f(x), f(r)]], titolo: f(p) + "% di " + f(x) + " = " + f(r)}; }
      else if (tipo === "variazione") { var a = num(v.a), b = num(v.b); if (a === 0) throw new Error("Il valore di partenza non può essere zero."); var rr = r2((b - a) / Math.abs(a) * 100); out = {righe: [["Variazione", (rr >= 0 ? "+" : "") + f(rr) + "%"], ["Differenza", f(b - a)]], titolo: "da " + f(a) + " a " + f(b) + ": " + f(rr) + "%"}; }
      else if (tipo === "sconto") { var x1 = num(v.x), p1 = num(v.p), fin = x1 * (1 - p1 / 100); out = {righe: [["Prezzo scontato", f(r2(fin))], ["Risparmi", f(r2(x1 - fin))]], titolo: f(x1) + " con sconto " + f(p1) + "% = " + f(r2(fin))}; }
      else if (tipo === "iva_aggiungi") { var x2 = num(v.x), p2 = num(v.p), iva = x2 * p2 / 100; out = {righe: [["IVA", f(r2(iva))], ["Totale con IVA", f(r2(x2 + iva))]], titolo: f(x2) + " + IVA " + f(p2) + "% = " + f(r2(x2 + iva))}; }
      else if (tipo === "iva_scorpora") { var t = num(v.x), p3 = num(v.p), imp = t / (1 + p3 / 100); out = {righe: [["Imponibile", f(r2(imp))], ["IVA", f(r2(t - imp))]], titolo: f(t) + " con IVA " + f(p3) + "%: imponibile " + f(r2(imp))}; }
      else if (tipo === "dividi") { var t2 = num(v.x), pers = num(v.persone), m = String(v.mancia || "").trim() ? num(v.mancia) : 0; if (pers < 1) throw new Error("Le persone devono essere almeno una."); var tot = t2 * (1 + m / 100); out = {righe: [["Totale con mancia", f(r2(tot))], ["A testa", f(r2(tot / pers))]], titolo: f(t2) + " in " + Math.floor(pers) + ": " + f(r2(tot / pers)) + " a testa"}; }
      else if (tipo === "prestito") { var cap = num(v.x), tasso = num(v.tasso), anni = num(v.anni); if (cap <= 0 || anni <= 0 || tasso < 0) throw new Error("Controlla capitale, tasso e anni."); var mesi = Math.round(anni * 12), i = tasso / 100 / 12, rata = i === 0 ? cap / mesi : cap * i / (1 - Math.pow(1 + i, -mesi)); out = {righe: [["Rata mensile", f(r2(rata))], ["Totale restituito", f(r2(rata * mesi))], ["Interessi", f(r2(rata * mesi - cap))]], titolo: "prestito " + f(cap) + ": rata " + f(r2(rata))}; }
      else throw new Error("Conto sconosciuto.");
      return ok(out);
    } catch (x) { return ko(x.message || "Controlla i numeri."); }
  };

  L.babel_unita = function () { var o = {}; Object.keys(GRANDEZZE).forEach(function (k) { o[k] = GRANDEZZE[k].map(function (u) { return [u[0], u[1]]; }); }); return ok(o); };
  L.babel_converti = function (g, valore, da, a) {
    try {
      if (!GRANDEZZE[g]) throw new Error("Grandezza sconosciuta."); var v = num(valore), tab = {}; GRANDEZZE[g].forEach(function (u) { tab[u[0]] = [u[1], u[2]]; });
      if (!tab[da] || !tab[a]) throw new Error("Unità sconosciuta."); var ris = {};
      if (g === "temperatura") { var c = da === "C" ? v : da === "F" ? (v - 32) * 5 / 9 : v - 273.15; ris = {C: c, F: c * 9 / 5 + 32, K: c + 273.15}; }
      else { var b = v * tab[da][1]; Object.keys(tab).forEach(function (k) { ris[k] = b / tab[k][1]; }); }
      return ok({risultato: fmt(Number(ris[a].toPrecision(10))), tutte: Object.keys(tab).map(function (k) { return {codice: k, nome: tab[k][0], valore: fmt(Number(ris[k].toPrecision(10)))}; })});
    } catch (x) { return ko(x.message || "Scrivi un numero."); }
  };

  /* ---- valute: tassi dal web, con copia salvata (valida anche per qualche giorno) ---- */
  L.atlas_valute = function () { return ok(VALUTE); };
  function tassi() {
    var c = leggi("jv_tassi", null);
    if (c && Date.now() - c.t < 6 * 3600 * 1000) return Promise.resolve(c);
    return fetch("https://open.er-api.com/v6/latest/EUR").then(function (r) { return r.json(); }).then(function (j) {
      if (!j || !j.rates) throw 0; var n = {t: Date.now(), r: j.rates}; scrivi("jv_tassi", n); return n;
    }).catch(function () { if (c) return c; throw new Error("Per le valute serve internet (o una consultazione precedente)."); });
  }
  L.atlas_cambia = function (importo, da, a) {
    da = String(da).toUpperCase().slice(0, 3); a = String(a).toUpperCase().slice(0, 3);
    return tassi().then(function (t) {
      var x = parseFloat(importo); if (isNaN(x)) return {ok: false, msg: "Scrivi un importo."};
      if (!t.r[da] || !t.r[a]) return {ok: false, msg: "Valuta non disponibile."};
      var r = da === a ? 1 : t.r[a] / t.r[da]; return {ok: true, r: {risultato: x * r, tasso: r}};
    }, function (e) { return {ok: false, msg: e.message}; });
  };

  /* ---- meteo del posto in cui ti trovi (GPS del telefono): sempre locale ---- */
  var WMO = {0: "sereno", 1: "prevalentemente sereno", 2: "parzialmente nuvoloso", 3: "coperto", 45: "nebbia", 48: "nebbia con brina", 51: "pioviggine leggera", 53: "pioviggine", 55: "pioviggine intensa", 61: "pioggia leggera", 63: "pioggia", 65: "pioggia forte",
    66: "pioggia gelata", 67: "pioggia gelata forte", 71: "neve leggera", 73: "neve", 75: "neve forte", 77: "granelli di neve", 80: "rovesci leggeri", 81: "rovesci", 82: "rovesci violenti", 85: "rovesci di neve", 86: "forti rovesci di neve", 95: "temporale", 96: "temporale con grandine", 99: "forte temporale con grandine"};
  var GIORNI = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"];
  function posizione() {
    return new Promise(function (res) {
      var vecchia = leggi("jv_pos", null), fatto = false;
      function fine(p) { if (fatto) return; fatto = true; res(p || vecchia); }
      setTimeout(function () { fine(null); }, 9000);
      if (!navigator.geolocation) return fine(null);
      navigator.geolocation.getCurrentPosition(function (p) { var o = {lat: p.coords.latitude, lon: p.coords.longitude, t: Date.now()}; scrivi("jv_pos", o); fine(o); }, function () { fine(null); }, {timeout: 8000, maximumAge: 600000});
    });
  }
  function cercaCitta(nome) {
    return fetch("https://geocoding-api.open-meteo.com/v1/search?count=1&language=it&name=" + encodeURIComponent(nome)).then(function (r) { return r.json(); }).then(function (j) {
      var x = (j.results || [])[0]; return x ? {lat: x.latitude, lon: x.longitude, nome: x.name} : null; });
  }
  L.tel_meteo = function (citta) {
    return (citta ? cercaCitta(citta).then(function (c) { if (!c) throw new Error("citta"); return c; }) : posizione()).then(function (p) {
      if (!p) return {ok: false, msg: "Non riesco a leggere la posizione: consenti l'accesso alla posizione al sito."};
      var u = "https://api.open-meteo.com/v1/forecast?latitude=" + p.lat + "&longitude=" + p.lon + "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,precipitation&hourly=temperature_2m,weather_code,precipitation_probability&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset&timezone=auto&forecast_days=6";
      return Promise.all([fetch(u).then(function (r) { return r.json(); }),
        fetch("https://api.bigdatacloud.net/data/reverse-geocode-client?latitude=" + p.lat + "&longitude=" + p.lon + "&localityLanguage=it").then(function (r) { return r.json(); }).catch(function () { return {}; })]).then(function (x) {
        var m = x[0], g = x[1], c = m.current, d = m.daily, h = m.hourly, out = {luogo: p.nome || g.city || g.locality || "la tua posizione", aggiornato: c.time,
          ora: {temp: Math.round(c.temperature_2m), perc: Math.round(c.apparent_temperature), umid: c.relative_humidity_2m, vento: Math.round(c.wind_speed_10m), pioggia: c.precipitation, codice: c.weather_code, desc: WMO[c.weather_code] || ""}, ore: [], giorni: []};
        var adesso = c.time; for (var i = 0; i < h.time.length && out.ore.length < 12; i++) if (h.time[i] >= adesso.slice(0, 13) + ":00") out.ore.push({h: h.time[i].slice(11, 16), t: Math.round(h.temperature_2m[i]), codice: h.weather_code[i], pp: h.precipitation_probability[i]});
        for (var k = 0; k < d.time.length; k++) out.giorni.push({giorno: k === 0 ? "oggi" : k === 1 ? "domani" : GIORNI[new Date(d.time[k] + "T12:00").getDay()], min: Math.round(d.temperature_2m_min[k]), max: Math.round(d.temperature_2m_max[k]), codice: d.weather_code[k], desc: WMO[d.weather_code[k]] || "", pp: d.precipitation_probability_max[k], alba: d.sunrise[k].slice(11, 16), tramonto: d.sunset[k].slice(11, 16)});
        if (!citta) scrivi("jv_meteo", out); return {ok: true, r: out};
      });
    }).catch(function (e) { if (citta) return {ok: false, msg: e && e.message === "citta" ? "Non trovo la citta " + citta + ": me la ripeti?" : "Non riesco a leggere il meteo di " + citta + " adesso."}; var c = leggi("jv_meteo", null); return c ? {ok: true, r: Object.assign({vecchio: true}, c)} : {ok: false, msg: "Il meteo richiede internet."}; });
  };
  JV.sempre.tel_meteo = 1;
  window.JVstrumenti = {posizione: posizione};
})();
