/* Internet diretto dal telefono: AI, ricerche, notizie, mercati, traduttore. Funziona anche con il PC spento. */
(function () {
  "use strict";
  var JV = window.JV; if (!JV) return; var L = JV.locale;
  var LS = window.localStorage, D = {"MOTORI": [{"id": "gemini", "nome": "GEMINI", "url": "https://generativelanguage.googleapis.com/v1beta/openai", "pref": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite"]}, {"id": "openrouter", "nome": "OPENROUTER", "url": "https://openrouter.ai/api/v1", "pref": ["openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free"]}, {"id": "cohere", "nome": "COHERE", "url": "https://api.cohere.ai/compatibility/v1", "pref": ["command-a-03-2025", "command-r-plus", "command-r7b"]}, {"id": "groq", "nome": "GROQ", "url": "https://api.groq.com/openai/v1", "pref": ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]}, {"id": "mistral", "nome": "MISTRAL", "url": "https://api.mistral.ai/v1", "pref": ["mistral-large-latest", "mistral-medium-latest", "mistral-small-latest"]}], "LINGUE": {"inglese": ["inglese", "en-GB-RyanNeural"], "francese": ["francese", "fr-FR-HenriNeural"], "spagnolo": ["spagnolo", "es-ES-AlvaroNeural"], "tedesco": ["tedesco", "de-DE-ConradNeural"], "portoghese": ["portoghese", "pt-PT-DuarteNeural"], "russo": ["russo", "ru-RU-DmitryNeural"], "giapponese": ["giapponese", "ja-JP-KeitaNeural"], "cinese": ["cinese", "zh-CN-YunxiNeural"], "arabo": ["arabo", "ar-SA-HamedNeural"], "olandese": ["olandese", "nl-NL-MaartenNeural"], "polacco": ["polacco", "pl-PL-MarekNeural"], "greco": ["greco", "el-GR-NestorasNeural"], "turco": ["turco", "tr-TR-AhmetNeural"], "italiano": ["italiano", null], "svedese": ["svedese", "sv-SE-MattiasNeural"], "danese": ["danese", "da-DK-JeppeNeural"], "norvegese": ["norvegese", "nb-NO-FinnNeural"], "finlandese": ["finlandese", "fi-FI-HarriNeural"], "ceco": ["ceco", "cs-CZ-AntoninNeural"], "ungherese": ["ungherese", "hu-HU-TamasNeural"], "rumeno": ["rumeno", "ro-RO-EmilNeural"], "bulgaro": ["bulgaro", "bg-BG-BorislavNeural"], "ucraino": ["ucraino", "uk-UA-OstapNeural"], "coreano": ["coreano", "ko-KR-InJoonNeural"], "hindi": ["hindi", "hi-IN-MadhurNeural"], "vietnamita": ["vietnamita", "vi-VN-NamMinhNeural"], "tailandese": ["tailandese", "th-TH-NiwatNeural"], "indonesiano": ["indonesiano", "id-ID-ArdiNeural"], "ebraico": ["ebraico", "he-IL-AvriNeural"], "croato": ["croato", "hr-HR-SreckoNeural"], "slovacco": ["slovacco", "sk-SK-LukasNeural"], "sloveno": ["sloveno", "sl-SI-RokNeural"], "catalano": ["catalano", "ca-ES-EnricNeural"], "albanese": ["albanese", "sq-AL-IlirNeural"], "serbo": ["serbo", "sr-RS-NicholasNeural"], "latino": ["latino", null]}, "NON_LATINE": ["arabo", "bulgaro", "cinese", "coreano", "ebraico", "giapponese", "greco", "hindi", "russo", "tailandese", "ucraino"], "CITTA": [["Roma", "Europe/Rome"], ["Londra", "Europe/London"], ["Parigi", "Europe/Paris"], ["Berlino", "Europe/Berlin"], ["Madrid", "Europe/Madrid"], ["Atene", "Europe/Athens"], ["Istanbul", "Europe/Istanbul"], ["Mosca", "Europe/Moscow"], ["Il Cairo", "Africa/Cairo"], ["Johannesburg", "Africa/Johannesburg"], ["Dubai", "Asia/Dubai"], ["Nuova Delhi", "Asia/Kolkata"], ["Bangkok", "Asia/Bangkok"], ["Pechino", "Asia/Shanghai"], ["Tokyo", "Asia/Tokyo"], ["Seul", "Asia/Seoul"], ["Sydney", "Australia/Sydney"], ["Auckland", "Pacific/Auckland"], ["Honolulu", "Pacific/Honolulu"], ["Los Angeles", "America/Los_Angeles"], ["Denver", "America/Denver"], ["Chicago", "America/Chicago"], ["New York", "America/New_York"], ["Toronto", "America/Toronto"], ["Città del Messico", "America/Mexico_City"], ["San Paolo", "America/Sao_Paulo"], ["Buenos Aires", "America/Argentina/Buenos_Aires"]], "FRASI": {"Saluti e cortesia": ["Buongiorno", "Buonasera", "Grazie mille", "Prego", "Scusi, mi può aiutare?", "Non parlo bene la lingua", "Parla più lentamente, per favore", "Non ho capito"], "Ristorante": ["Un tavolo per due, per favore", "Posso avere il menu?", "Sono allergico alle noci", "Cosa mi consiglia?", "Il conto, per favore", "Un bicchiere d'acqua, per favore", "È vegetariano?", "Era tutto buonissimo"], "Albergo": ["Ho una prenotazione a nome mio", "A che ora è la colazione?", "Posso avere un'altra coperta?", "Il wifi non funziona", "A che ora devo lasciare la camera?", "Può chiamarmi un taxi?", "Posso lasciare i bagagli?", "Dov'è l'ascensore?"], "Trasporti": ["Dov'è la stazione?", "Quanto costa il biglietto?", "A che ora parte il prossimo treno?", "Mi può portare a questo indirizzo?", "Dov'è la fermata dell'autobus?", "Ho perso il treno", "Dov'è il bagno?", "Quanto dista da qui?"], "Emergenze": ["Aiuto!", "Chiami un'ambulanza, per favore", "Ho bisogno di un medico", "Chiami la polizia", "Ho perso il passaporto", "Mi hanno rubato la borsa", "Dov'è l'ospedale più vicino?", "Mi sento male"], "Shopping": ["Quanto costa?", "È troppo caro", "Posso pagare con la carta?", "Avete una taglia più grande?", "Posso provarlo?", "Posso avere lo scontrino?", "Lo prendo", "Sto solo guardando, grazie"]}, "STANDARD": {"mercati": [["FTSEMIB.MI", "FTSE MIB"], ["^GSPC", "S&P 500"], ["^IXIC", "Nasdaq"], ["^DJI", "Dow Jones"], ["^GDAXI", "DAX"], ["GC=F", "Oro"], ["SI=F", "Argento"], ["BZ=F", "Petrolio Brent"], ["TTF=F", "Gas"]], "cripto": [["BTC-EUR", "Bitcoin"], ["ETH-EUR", "Ethereum"], ["SOL-EUR", "Solana"], ["XRP-EUR", "Ripple"], ["DOGE-EUR", "Dogecoin"], ["LTC-EUR", "Litecoin"], ["ADA-EUR", "Cardano"]], "cambi": [["EURUSD=X", "Euro / Dollaro USA"], ["EURGBP=X", "Euro / Sterlina"], ["EURCHF=X", "Euro / Franco svizzero"], ["EURJPY=X", "Euro / Yen"], ["EURCNY=X", "Euro / Yuan"], ["EURCAD=X", "Euro / Dollaro canadese"], ["EURAUD=X", "Euro / Dollaro australiano"], ["EURTRY=X", "Euro / Lira turca"]]}, "TEMI": {"principali": null, "italia": "NATION", "mondo": "WORLD", "economia": "BUSINESS", "tecnologia": "TECHNOLOGY", "sport": "SPORTS", "scienza": "SCIENCE", "salute": "HEALTH", "spettacolo": "ENTERTAINMENT", "umbria": "q:Umbria"}, "PERIODI": {"1G": ["1d", "5m"], "1S": ["5d", "30m"], "1M": ["1mo", "1d"], "3M": ["3mo", "1d"], "6M": ["6mo", "1d"], "1A": ["1y", "1d"], "5A": ["5y", "1wk"], "MAX": ["max", "1mo"]}, "CATEGORIE": {"farmacia": ["amenity\"=\"pharmacy", "Farmacie"], "ristorante": ["amenity\"=\"restaurant", "Ristoranti"], "bar": ["amenity\"~\"cafe|bar|pub", "Bar e caffè"], "bancomat": ["amenity\"=\"atm", "Bancomat"], "supermercato": ["shop\"=\"supermarket", "Supermercati"], "benzina": ["amenity\"=\"fuel", "Distributori"], "ospedale": ["amenity\"~\"hospital|clinic", "Ospedali e cliniche"], "parcheggio": ["amenity\"=\"parking", "Parcheggi"], "ricarica": ["amenity\"=\"charging_station", "Colonnine di ricarica"], "hotel": ["tourism\"~\"hotel|guest_house|hostel", "Hotel e B&B"], "pizzeria": ["cuisine\"=\"pizza", "Pizzerie"], "posta": ["amenity\"=\"post_office", "Uffici postali"]}, "NOMI_NOM": {"farmacia": "pharmacy", "ristorante": "restaurant", "bar": "cafe", "bancomat": "atm", "supermercato": "supermarket", "benzina": "fuel", "ospedale": "hospital", "parcheggio": "parking", "ricarica": "charging station", "hotel": "hotel", "pizzeria": "pizzeria", "posta": "post office"}, "GECKO": {"BTC-EUR": "bitcoin", "ETH-EUR": "ethereum", "SOL-EUR": "solana", "XRP-EUR": "ripple", "DOGE-EUR": "dogecoin", "LTC-EUR": "litecoin", "ADA-EUR": "cardano"}};
  function leggi(k, d) { try { var v = LS.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function scrivi(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function ok(r) { return Promise.resolve({ok: true, r: r}); }
  function ko(m) { return Promise.resolve({ok: false, msg: m}); }
  function sicuro(f) { return function () { try { return Promise.resolve(f.apply(null, arguments)).then(function (r) { return {ok: true, r: r}; }, function (e) { return {ok: false, msg: (e && e.message) || "Errore."}; }); } catch (e) { return ko((e && e.message) || "Errore."); } }; }
  function lim(s, n) { return String(s == null ? "" : s).slice(0, n); }
  function oggi() { var d = new Date(); return ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"][d.getDay()] + " " + d.toLocaleDateString("it-IT", {day: "numeric", month: "long", year: "numeric"}); }

  /* ================= rete: diretto, poi proxy pubblici gratuiti ================= */
  function conT(url, opt, ms) {
    var c = new AbortController(), t = setTimeout(function () { c.abort(); }, ms || 9000); opt = opt || {}; opt.signal = c.signal;
    return fetch(url, opt).then(function (r) { clearTimeout(t); return r; }, function (e) { clearTimeout(t); throw (e && e.name === "AbortError") ? new Error("La rete e' lenta: riprova tra poco.") : e; });
  }
  function qualsiasi(ps) { return new Promise(function (res, rej) { var n = ps.length, e0; if (!n) return rej(new Error("nessuna fonte")); ps.forEach(function (p) { p.then(res, function (e) { e0 = e; if (--n === 0) rej(e0); }); }); }); }
  var PROXY = [function (u) { return "https://corsproxy.io/?url=" + encodeURIComponent(u); }, function (u) { return "https://api.allorigins.win/raw?url=" + encodeURIComponent(u); }, function (u) { return "https://api.codetabs.com/v1/proxy?quest=" + encodeURIComponent(u); }];
  function ponte() { var x = leggi("jv_px", null); return x && x.u && x.k ? x : null; }
  function ponteTesto(x, url, ms, ttl, opz) {
    opz = opz || {}; var h = {"X-Jarvis": x.k}; if (opz.auth) h["X-Fwd-Authorization"] = opz.auth;
    return conT(x.u + "/p?t=" + (ttl || 0) + "&u=" + encodeURIComponent(url), {headers: h}, ms).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.text(); });
  }
  function testo(url, proxy, ms, ttl, opz) {
    if (!proxy) return conT(url, {}, ms || 8000).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.text(); });
    var x = ponte(), pub = function () { return qualsiasi(PROXY.map(function (f) { return conT(f(url), {}, 12000).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.text(); }); })); };
    if (x) {
      var privato = opz && (opz.auth || opz.privato), pr = ponteTesto(x, url, ms || 12000, ttl, opz);
      if (privato) return pr.catch(function () { return Promise.reject(new Error("ponte")); });
      /* il ponte parte subito; se tarda piu' di 3 secondi parte in parallelo anche la strada pubblica: vince chi arriva prima */
      return new Promise(function (res, rej) {
        var fatto = false, errP = null, errB = null, finito = 0, avv = false;
        function ok2(v) { if (!fatto) { fatto = true; res(v); } }
        function ko2(e) { finito++; if (finito >= 2 && !fatto) rej(errB || errP || e); }
        function parti() { if (avv) return; avv = true; pub().then(ok2, function (e) { errB = e; ko2(e); }); }
        pr.then(ok2, function (e) { errP = e; parti(); ko2(e); });
        setTimeout(parti, 3000);
      });
    }
    if (opz && (opz.auth || opz.privato)) return Promise.reject(new Error("Serve il ponte personale per questa funzione."));
    return pub();
  }
  function json(url, proxy, ms, ttl) { return testo(url, proxy, ms, ttl).then(function (t) { return JSON.parse(t); }); }
  function pulisci(h) { var d = new DOMParser().parseFromString(String(h || ""), "text/html"); d.querySelectorAll("script,style,noscript,nav,header,footer,aside,form").forEach(function (x) { x.remove(); }); return (d.body ? d.body.textContent : "").replace(/\s+/g, " ").trim(); }
  function sito(u) { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (e) { return ""; } }

  /* ================= motore AI (stesso ordine del PC: Gemini, OpenRouter, Cohere) ================= */
  var ESCLUDI = /image|tts|audio|embed|live|native|robotics|computer|vision|guard|moderation/i, stato = {}, morti = {}, lenti = {};
  function chiavi() { return leggi("jv_k", {}); }
  function memoria() { return leggi("jv_mem", {p: "", s: ""}); }
  function haAI() { var k = chiavi(); return D.MOTORI.some(function (m) { return !!k[m.id]; }); }
  function http(m, k, url, corpo, ms) {
    return conT(url, {method: corpo ? "POST" : "GET", headers: {"Authorization": "Bearer " + k, "Content-Type": "application/json"}, body: corpo ? JSON.stringify(corpo) : undefined}, ms).then(function (r) {
      if (!r.ok) { var e = new Error("HTTP " + r.status); e.code = r.status; e.retry = r.headers.get("Retry-After"); throw e; } return r.json(); });
  }
  function candidati(m, k) {
    var c = leggi("jv_mod_" + m.id, null); if (c && Date.now() - c.t < 6 * 3600e3 && c.l && c.l.length) return Promise.resolve(c.l);
    return http(m, k, m.url + "/models", null, 10000).then(function (r) {
      var el = (r.data || []).map(function (x) { return x.id; }).filter(function (x) { return !ESCLUDI.test(x); }), ris = [];
      if (m.id === "openrouter") el = el.filter(function (x) { return /:free$/.test(x); });
      if (m.id === "gemini") {
        var v = function (x) { var q = /gemini-(\d+(?:\.\d+)?)-flash(-lite)?$/.exec(x); return q ? [parseFloat(q[1]), q[2] ? 0 : 1] : null; };
        var g = el.map(function (x) { return x.replace("models/", ""); }).filter(function (x) { return v(x) && !morti[x]; }).sort(function (a, b) { var A = v(a), B = v(b); return B[0] - A[0] || B[1] - A[1]; });
        if (g.length) { ris = g.slice(0, 5); }
      }
      if (!ris.length) { m.pref.forEach(function (p) { el.filter(function (x) { return x.indexOf(p) > -1; }).sort(function (a, b) { return a.length - b.length; }).forEach(function (x) { if (ris.indexOf(x) < 0) ris.push(x); }); }); if (m.id === "openrouter") el.filter(function (x) { return ris.indexOf(x) < 0; }).slice(0, 3).forEach(function (x) { ris.push(x); }); ris = ris.slice(0, 4); }
      if (!ris.length) ris = m.pref.slice(); scrivi("jv_mod_" + m.id, {t: Date.now(), l: ris}); return ris;
    }).catch(function () { return m.pref.slice(); });
  }
  function unaVolta(m, k, mod, msgs, token) {
    var corpo = {model: mod.replace("models/", ""), messages: msgs, temperature: 0.6, max_tokens: token}, ms = token <= 800 ? 25000 : 70000;
    function prova(extra) { return http(m, k, m.url + "/chat/completions", Object.assign({}, corpo, extra), ms); }
    return prova(m.id === "gemini" ? {reasoning_effort: "low"} : {}).catch(function (e) { if (e.code === 400 && m.id === "gemini") return prova({}); throw e; }).then(function (r) {
      var t = String(((r.choices || [])[0] || {}).message && r.choices[0].message.content || "").replace(/<think>[\s\S]*?<\/think>/g, "").trim(); if (!t) throw new Error("risposta vuota"); return t; });
  }
  function provaMotore(m, k, msgs, token) {
    var s = stato[m.id] = stato[m.id] || {fino: 0, errori: 0, mod: null};
    return candidati(m, k).then(function (l) {
      var prove = (s.mod ? [s.mod] : []).concat(l).filter(function (x, i, a) { return a.indexOf(x) === i && (lenti[x] || 0) < Date.now(); }); if (!prove.length) prove = l.slice(0, 1);
      var i = 0, ultimo;
      function avanti() {
        if (i >= prove.length) throw ultimo || new Error("nessun modello");
        var mod = prove[i++];
        return unaVolta(m, k, mod, msgs, token).then(function (t) { s.mod = mod; s.errori = 0; return t; }, function (e) {
          ultimo = e; if (e.code === 401 || e.code === 402 || e.code === 403) throw e;
          if (e.code === 404) { morti[mod] = 1; LS.removeItem("jv_mod_" + m.id); } else if ([429, 500, 502, 503, 504].indexOf(e.code) > -1) lenti[mod] = Date.now() + 900e3; if (s.mod === mod) s.mod = null; return avanti(); });
      }
      return avanti();
    });
  }
  function chiedi(msgs, token, ctx) {
    token = token || 400; msgs = msgs.map(function (x) { return {role: x.role, content: x.content}; });
    var me = memoria(); if (ctx !== false && me.p) { var nota = " [Memoria di Jarvis] " + me.p + " Usala solo quando e' utile e senza ripeterla all'utente."; if (msgs.length && msgs[0].role === "system") msgs[0].content += nota; else msgs.unshift({role: "system", content: nota.trim()}); }
    var k = chiavi(), i = 0;
    function prossimo() {
      if (i >= D.MOTORI.length) return Promise.resolve(null);
      var m = D.MOTORI[i++], s = stato[m.id] = stato[m.id] || {fino: 0, errori: 0, mod: null};
      if (!k[m.id] || s.fino > Date.now()) return prossimo();
      return provaMotore(m, k[m.id], msgs, token).catch(function (e) {
        s.errori++; var sec = e.code === 429 ? Math.max(parseInt(e.retry || "0", 10) || 0, 90) : e.code === 402 || e.code === 401 || e.code === 403 ? 3600 : 60; s.fino = Date.now() + Math.min(sec * s.errori, 1800) * 1000; return prossimo(); });
    }
    return prossimo();
  }
  function ai(msgs, token, ctx) { if (!haAI()) return Promise.reject(new Error("Sul telefono mancano le chiavi dell'intelligenza: in Impostazioni premi \"Copia le chiavi dal PC\".")); return chiedi(msgs, token, ctx).then(function (t) { if (!t) throw new Error("Nessuna intelligenza risponde adesso."); return t; }); }
  JV.ai = {chiedi: chiedi, ha: haAI}; JV.rete = {testo: testo, json: json, ponte: ponte, conT: conT, leggi: leggi, scrivi: scrivi, sicuro: sicuro, ok: ok, ko: ko};

  /* chiavi e memoria copiate dal PC (restano solo su questo telefono) */
  function copiaChiavi() {
    return conT("/chiavi", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}, 12000).then(function (r) { if (!r.ok) throw new Error("Il PC non risponde: accendi Jarvis e riprova."); return r.json(); }).then(function (j) {
      var n = 0; Object.keys(j.k || {}).forEach(function (x) { if (j.k[x]) n++; }); scrivi("jv_k", j.k || {}); scrivi("jv_mem", {p: j.p || "", s: j.s || ""}); if (j.x) scrivi("jv_px", j.x); if (j.sp && window.JVspotify) window.JVspotify.copia(j.sp); if (j.mx && window.JVposta) window.JVposta.imposta(j.mx); if (j.ic) { CAL.imposta(j.ic); setTimeout(function () { CAL.aggiorna(true); }, 300); } scrivi("jv_cfg_web", {t: Date.now()}); return n; });
  }
  function aggiornaMemoria() { if (!haAI() || !JV.online) return; conT("/chiavi", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({solo_memoria: 1})}, 8000).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j && (j.p != null)) scrivi("jv_mem", {p: j.p || "", s: j.s || ""}); }).catch(function () {}); }
  JV.ganci.push(aggiornaMemoria); setTimeout(aggiornaMemoria, 4000);
  window.JVweb = {copiaChiavi: copiaChiavi, haAI: haAI, aiOk: function () { var k = chiavi(); return D.MOTORI.filter(function (m) { return k[m.id]; }).map(function (m) { return m.nome; }); }, memLen: function () { var m = memoria(); return (m.p || "").length + (m.s || "").length; }, ponteOk: function () { return !!ponte(); }, svuotaChiavi: function () { LS.removeItem("jv_px"); if (window.JVspotify) window.JVspotify.svuota(); LS.removeItem("jv_k"); LS.removeItem("jv_mem"); LS.removeItem("jv_ic"); LS.removeItem("jv_mx"); LS.removeItem("jv_hm"); LS.removeItem("jv_cal"); }};

  /* ================= ricerca sul web ================= */
  function ddg(q) {
    return testo("https://html.duckduckgo.com/html/?q=" + encodeURIComponent(q) + "&kl=it-it", true, 9000).then(function (h) {
      var d = new DOMParser().parseFromString(h, "text/html"), out = [];
      d.querySelectorAll(".result").forEach(function (r) {
        var a = r.querySelector("a.result__a"); if (!a) return; var u = a.getAttribute("href") || "", m = /[?&]uddg=([^&]+)/.exec(u); if (m) u = decodeURIComponent(m[1]); if (u.indexOf("//") === 0) u = "https:" + u;
        var s = r.querySelector(".result__snippet"); if (/duckduckgo\.com\/y\.js|ad_provider/.test(u)) return;
        out.push({titolo: a.textContent.trim(), testo: s ? s.textContent.trim() : "", url: u, sito: sito(u)});
      }); if (!out.length) throw new Error("nessun risultato"); return out;
    });
  }
  function notizieWeb(q) {
    return rss("https://news.google.com/rss/search?q=" + encodeURIComponent(q) + "&hl=it&gl=IT&ceid=IT:it", 10).then(function (l) { return l.map(function (x) { return {titolo: x.titolo, testo: x.desc || x.titolo, url: x.url, sito: x.fonte}; }); });
  }
  function wikiFonti(q) {
    return json("https://it.wikipedia.org/w/api.php?action=query&list=search&srsearch=" + encodeURIComponent(q) + "&format=json&srlimit=2&origin=*").then(function (r) {
      return Promise.all(r.query.search.map(function (x) { return json("https://it.wikipedia.org/api/rest_v1/page/summary/" + encodeURIComponent(x.title.replace(/ /g, "_"))).then(function (s) { return {titolo: x.title, testo: s.extract || "", sito: "wikipedia.org", url: ((s.content_urls || {}).desktop || {}).page || ""}; }); }));
    });
  }
  function fonti(q, notizie, n) {
    var p = (notizie ? notizieWeb(q) : ddg(q)).catch(function () { return []; });
    return p.then(function (r) { if (r.length || notizie) return r; return wikiFonti(q).catch(function () { return []; }); }).then(function (r) { return r.filter(function (x) { return x.testo || x.titolo; }).slice(0, n || 6); });
  }
  function unisci(gr) { var viste = {}, out = []; gr.forEach(function (g) { (g || []).forEach(function (r) { var k = r.url || r.titolo; if (!viste[k]) { viste[k] = 1; out.push(r); } }); }); return out; }
  function materiale(r, n) { return r.map(function (x, i) { return "[" + (i + 1) + "] " + x.sito + ": " + x.titolo + ". " + lim(x.testo, n || 500); }).join("\n"); }
  function fontiUi(r) { return r.filter(function (x) { return x.url; }).map(function (x) { return {titolo: lim(x.titolo, 120), url: x.url, sito: x.sito, testo: lim(x.testo, 240)}; }); }
  var sess = {domanda: "", ris: [], storia: []};
  function registra(tipo, dom, risp, fo) {
    var s = leggi("jv_or_storia", []), id = Date.now(); s.push({id: id, t: Math.floor(id / 1000), tipo: tipo, domanda: lim(dom, 200), risposta: lim(risp, 6000), fonti: fo.slice(0, 12).map(function (f) { return {titolo: lim(f.titolo, 120), url: f.url, sito: f.sito}; })});
    scrivi("jv_or_storia", s.slice(-100)); return id;
  }
  var NOFONTI = "Non sono riuscito a cercare adesso. Controlla la connessione.";
  function oCerca(dom, notizie) {
    dom = lim(dom, 300).trim(); if (!dom) throw new Error("Scrivi cosa cercare.");
    return fonti(dom, !!notizie, 8).then(function (ris) {
      if (!ris.length) throw new Error(NOFONTI);
      return chiedi([{role: "system", content: "Sei Jarvis. Rispondi in italiano in modo chiaro, in 4-8 frasi, senza markdown. Usa SOLO le informazioni dei risultati di ricerca qui sotto: non aggiungere nulla di tuo. Dopo le affermazioni importanti cita la fonte con il numero tra parentesi quadre, per esempio [2]. Se i risultati non bastano o si contraddicono, dillo. Adesso e' " + oggi() + "."}, {role: "user", content: "Domanda: " + dom + "\n\nRisultati:\n" + materiale(ris)}], 700).catch(function () { return null; }).then(function (r) {
        if (!r) r = "Secondo " + ris[0].sito + ": " + lim(ris[0].testo, 400);
        sess = {domanda: dom, ris: ris, storia: [{d: dom, r: r}]}; var o = {domanda: dom, risposta: r.trim(), fonti: fontiUi(ris)}; o.id = registra("cerca", dom, o.risposta, o.fonti); return o; });
    });
  }
  function oSegui(dom) {
    dom = lim(dom, 300).trim(); if (!dom) throw new Error("Scrivi la domanda."); if (!sess.domanda) return oCerca(dom);
    return fonti(sess.domanda + " " + dom, false, 5).then(function (nuovi) {
      var ris = unisci([sess.ris, nuovi]).slice(0, 12), cr = sess.storia.slice(-3).map(function (x) { return "Domanda: " + x.d + "\nRisposta: " + lim(x.r, 500); }).join("\n");
      return ai([{role: "system", content: "Sei Jarvis. Rispondi alla nuova domanda in italiano, in 3-7 frasi, senza markdown, usando SOLO i risultati di ricerca e la conversazione precedente. Cita le fonti con [numero]. Se non c'e' l'informazione, dillo."}, {role: "user", content: "Conversazione finora:\n" + cr + "\n\nNuova domanda: " + dom + "\n\nRisultati:\n" + materiale(ris, 400)}], 600).then(function (r) {
        sess.ris = ris; sess.storia.push({d: dom, r: r}); var o = {domanda: dom, risposta: r.trim(), fonti: fontiUi(ris)}; o.id = registra("seguito", dom, o.risposta, o.fonti); return o; });
    });
  }
  function oVerifica(af) {
    af = lim(af, 400).trim(); if (!af) throw new Error("Scrivi cosa vuoi verificare.");
    return Promise.all([fonti(af + " fact check", false, 5), fonti(af, true, 5), fonti(af, false, 5)]).then(function (g) {
      var ris = unisci(g).slice(0, 12); if (!ris.length) throw new Error(NOFONTI);
      return ai([{role: "system", content: "Sei un verificatore di notizie prudente. Valuta l'affermazione usando SOLO le fonti. Prima riga: 'VERDETTO: ' seguito da una sola scelta tra VERO, FALSO, PARZIALMENTE VERO, NON VERIFICABILE. Poi, in italiano e senza markdown, spiega in 4-7 frasi cosa dicono le fonti (cita con [numero]), dove concordano e dove no. Se le fonti sono poche, deboli o di parte, dillo. Non dare mai VERO o FALSO senza fonti affidabili. Adesso e' " + oggi() + "."}, {role: "user", content: "Affermazione: " + af + "\n\nFonti:\n" + materiale(ris, 500)}], 900).then(function (r) {
        var m = /^\s*VERDETTO:\s*([A-ZÀ ]+)/.exec(r), v = m ? m[1].trim() : "NON VERIFICABILE", c = m ? r.slice(m[0].length).trim() : r.trim();
        var o = {domanda: af, verdetto: v, risposta: c, fonti: fontiUi(ris)}; o.id = registra("verifica", af, "Verdetto: " + v + "\n" + c, o.fonti); return o; });
    });
  }
  function oApprofondisci(arg) {
    arg = lim(arg, 200).trim(); if (!arg) throw new Error("Scrivi l'argomento.");
    return chiedi([{role: "system", content: "Per approfondire l'argomento dell'utente proponi 4 ricerche web diverse e complementari (storia/contesto, dati e fatti, pareri o punti di vista, novita' recenti). Rispondi SOLO con un array JSON di 4 stringhe."}, {role: "user", content: arg}], 200, false).catch(function () { return ""; }).then(function (r) {
      var qs = []; try { qs = JSON.parse(/\[[\s\S]*\]/.exec(r || "")[0]).filter(function (x) { return typeof x === "string"; }).slice(0, 4); } catch (e) {}
      qs = [arg].concat(qs.filter(function (q) { return q.toLowerCase() !== arg.toLowerCase(); }));
      return Promise.all(qs.slice(0, 5).map(function (q) { return fonti(q, false, 5); })).then(function (g) {
        var ris = unisci(g).slice(0, 14); if (!ris.length) throw new Error(NOFONTI);
        return ai([{role: "system", content: "Sei Jarvis. Scrivi in italiano una relazione di approfondimento, solo testo semplice senza markdown, usando SOLO le fonti qui sotto. Struttura con queste intestazioni su righe a parte: SINTESI (3-4 frasi), PUNTI CHIAVE (5-7 righe che iniziano con un trattino), CONTESTO, DATI E FATTI, PUNTI DI VISTA (se ci sono pareri diversi), COSA NON SI SA. Cita le fonti con [numero]. Se una sezione non ha materiale scrivila in una riga o omettila. Adesso e' " + oggi() + "."}, {role: "user", content: "Argomento: " + arg + "\n\nFonti:\n" + materiale(ris, 700)}], 1800).then(function (rel) {
          var o = {domanda: arg, risposta: rel.trim(), fonti: fontiUi(ris), ricerche: qs}; o.id = registra("approfondimento", arg, o.risposta, o.fonti); return o; });
      });
    });
  }
  function oWikiCerca(q) { q = lim(q, 100).trim(); if (!q) throw new Error("Scrivi cosa cercare."); return json("https://it.wikipedia.org/w/api.php?action=query&list=search&srlimit=8&format=json&origin=*&srsearch=" + encodeURIComponent(q)).then(function (r) { return r.query.search.map(function (x) { return {titolo: x.title, testo: pulisci(x.snippet)}; }); }); }
  function oWikiScheda(t) { return json("https://it.wikipedia.org/api/rest_v1/page/summary/" + encodeURIComponent(String(t).replace(/ /g, "_"))).then(function (s) { return {titolo: s.title || t, descrizione: s.description || "", testo: s.extract || "", immagine: (s.thumbnail || {}).source || "", grande: (s.originalimage || {}).source || "", url: ((s.content_urls || {}).desktop || {}).page || ""}; }); }
  function oImmagini(q) {
    q = lim(q, 120).trim(); if (!q) throw new Error("Scrivi cosa cercare.");
    return json("https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6&gsrlimit=30&gsrsearch=" + encodeURIComponent(q + " filetype:bitmap") + "&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=360&format=json&origin=*").then(function (r) {
      var p = (r.query && r.query.pages) || {}; return Object.keys(p).map(function (k) { return p[k]; }).filter(function (x) { return x.imageinfo && x.imageinfo[0]; }).map(function (x) { var i = x.imageinfo[0]; return {titolo: lim(String(x.title).replace(/^File:/, "").replace(/\.\w+$/, ""), 100), img: i.url, mini: i.thumburl || i.url, url: i.descriptionurl || i.url, sito: "Wikimedia Commons"}; });
    });
  }
  /* luoghi vicini: GPS del telefono, poi OpenStreetMap */
  function dist(a, b, c, d) { var R = 6371000, r = Math.PI / 180, p1 = a * r, p2 = c * r, h = Math.pow(Math.sin((p2 - p1) / 2), 2) + Math.cos(p1) * Math.cos(p2) * Math.pow(Math.sin((d - b) * r / 2), 2); return 2 * R * Math.asin(Math.sqrt(h)); }
  function posGPS() { return new Promise(function (res) { var f = false; function fine(p) { if (!f) { f = true; res(p); } } setTimeout(function () { fine(null); }, 9000); if (!navigator.geolocation) return fine(null); navigator.geolocation.getCurrentPosition(function (p) { fine({lat: p.coords.latitude, lon: p.coords.longitude}); }, function () { fine(null); }, {timeout: 8000, maximumAge: 120000, enableHighAccuracy: false}); }); }
  function posIP() { return json("https://ipwho.is/", false, 6000).then(function (d) { if (d.latitude == null) throw 0; return {lat: d.latitude, lon: d.longitude, citta: d.city || ""}; }); }
  function oLuoghi(cosa, raggio, lat, lon) {
    cosa = lim(cosa, 60).trim(); raggio = Math.max(500, Math.min(15000, parseInt(raggio, 10) || 3000));
    var pos = lat != null && lon != null ? Promise.resolve({lat: +lat, lon: +lon, citta: "la tua posizione"}) : posGPS().then(function (p) { return p ? Object.assign(p, {citta: "la tua posizione"}) : posIP(); });
    return pos.catch(function () { throw new Error("Non riesco a leggere la posizione: consenti l'accesso alla posizione al sito."); }).then(function (p) {
      var cat = D.CATEGORIE[cosa], filtro; if (cat) filtro = '["' + cat[0] + '"]'; else { if (cosa.length < 2) throw new Error("Scegli una categoria o scrivi cosa cerchi."); filtro = '["name"~"' + cosa.replace(/[^\w \-']/g, "") + '",i]'; }
      var q = "[out:json][timeout:12];nwr" + filtro + "(around:" + raggio + "," + p.lat + "," + p.lon + ");out center 80;";
      var ov = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter"].map(function (h) { return conT(h, {method: "POST", headers: {"Content-Type": "application/x-www-form-urlencoded"}, body: "data=" + encodeURIComponent(q)}, 14000).then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.json(); }).then(function (j) { return j.elements || []; }); });
      var dl = raggio / 111000, dn = dl / Math.max(0.2, Math.cos(p.lat * Math.PI / 180));
      var nom = conT("https://nominatim.openstreetmap.org/search?" + new URLSearchParams({q: D.NOMI_NOM[cosa] || cosa, format: "jsonv2", limit: 40, bounded: 1, addressdetails: 1, extratags: 1, viewbox: (p.lon - dn) + "," + (p.lat + dl) + "," + (p.lon + dn) + "," + (p.lat - dl), "accept-language": "it"}), {}, 14000).then(function (r) { if (!r.ok) throw new Error("http"); return r.json(); }).then(function (a) { return a.map(function (x) { var ad = x.address || {}, ex = x.extratags || {}; return {lat: +x.lat, lon: +x.lon, tags: {name: x.name || String(x.display_name || "").split(",")[0], "addr:street": ad.road || "", "addr:housenumber": ad.house_number || "", opening_hours: ex.opening_hours || "", phone: ex.phone || ""}}; }); });
      var tutti = ov.concat([nom]), n = tutti.length, vuoto = false, ult = "";
      return new Promise(function (res, rej) { tutti.forEach(function (pr) { pr.then(function (el) { if (el && el.length) res(el); else { vuoto = true; if (--n === 0) res([]); } }, function (e) { ult = (e && e.message) || ""; if (--n === 0) { if (vuoto) res([]); else rej(new Error("Il servizio delle mappe non risponde in questo momento (" + lim(ult, 80) + "). Riprova tra poco.")); } }); }); setTimeout(function () { rej(new Error("Il servizio delle mappe non risponde in questo momento. Riprova tra poco.")); }, 22000); }).then(function (el) {
        var out = el.map(function (e) { var t = e.tags || {}, c = e.lat != null ? [e.lat, e.lon] : [(e.center || {}).lat, (e.center || {}).lon]; if (c[0] == null) return null; return {nome: t.name || t.brand || t.operator || "(senza nome)", dist: Math.round(dist(p.lat, p.lon, c[0], c[1])), indirizzo: [t["addr:street"], t["addr:housenumber"]].filter(Boolean).join(" "), orari: t.opening_hours || "", tel: t.phone || t["contact:phone"] || "", lat: c[0], lon: c[1]}; }).filter(Boolean).sort(function (a, b) { return a.dist - b.dist; });
        return {citta: p.citta || "", lat: p.lat, lon: p.lon, luoghi: out.slice(0, 25), raggio: raggio};
      });
    });
  }
  L.oracle_cerca = sicuro(oCerca); L.oracle_segui = sicuro(oSegui); L.oracle_nuova = function () { sess = {domanda: "", ris: [], storia: []}; return ok(true); };
  L.oracle_approfondisci = sicuro(oApprofondisci); L.oracle_verifica = sicuro(oVerifica); L.oracle_wiki_cerca = sicuro(oWikiCerca); L.oracle_wiki_scheda = sicuro(oWikiScheda);
  L.oracle_immagini = sicuro(oImmagini); L.oracle_video = function () { return ko("I video si cercano dal PC acceso."); }; L.oracle_luoghi = sicuro(oLuoghi);
  L.oracle_categorie = function () { return ok(Object.keys(D.CATEGORIE).map(function (k) { return [k, D.CATEGORIE[k][1]]; })); };
  L.oracle_storia = function () { return ok(leggi("jv_or_storia", []).slice().reverse()); };
  L.oracle_storia_togli = function (i) { scrivi("jv_or_storia", leggi("jv_or_storia", []).filter(function (x) { return x.id !== i; })); return ok(); };
  L.oracle_storia_svuota = function () { scrivi("jv_or_storia", []); return ok(); };
  L.oracle_nota = function (i) { var x = leggi("jv_or_storia", []).filter(function (y) { return y.id === i; })[0]; if (!x) return ko("Ricerca non trovata."); return L.codex_nota_salva(null, lim(x.domanda, 70), x.risposta + (x.fonti.length ? "\n\nFonti:\n" + x.fonti.map(function (f) { return "- " + (f.sito || f.titolo) + ": " + f.url; }).join("\n") : ""), "", false); };

  /* ================= ATLAS: notizie e mercati ================= */
  function rss(url, n) {
    return testo(url, true, 9000).then(function (t) {
      var d = new DOMParser().parseFromString(t, "text/xml"), out = [], its = d.querySelectorAll("item");
      for (var i = 0; i < its.length && out.length < n; i++) {
        var it = its[i], g = function (k) { var e = it.getElementsByTagName(k)[0]; return e ? e.textContent : ""; }, ti = g("title").trim(), fo = g("source").trim(), p = ti.lastIndexOf(" - ");
        if (p > -1) { fo = fo || ti.slice(p + 3); ti = ti.slice(0, p); }
        var ts = Date.parse(g("pubDate")); if (ti) out.push({titolo: ti, fonte: fo, url: g("link"), ts: isNaN(ts) ? 0 : ts / 1000, desc: lim(pulisci(g("description")), 600)});
      }
      if (!out.length) throw new Error("nessuna notizia"); return out;
    });
  }
  function aNotizie(tema, n) {
    tema = lim(tema || "principali", 80).trim(); var k = tema.toLowerCase(), v = D.TEMI[k], u, h = "&hl=it&gl=IT&ceid=IT:it";
    if (k in D.TEMI) { if (v === null) u = "https://news.google.com/rss?hl=it&gl=IT&ceid=IT:it"; else if (v.indexOf("q:") === 0) u = "https://news.google.com/rss/search?q=" + encodeURIComponent(v.slice(2)) + h; else u = "https://news.google.com/rss/headlines/section/topic/" + v + "?hl=it&gl=IT&ceid=IT:it"; } else u = "https://news.google.com/rss/search?q=" + encodeURIComponent(tema) + h;
    return rss(u, n || 20);
  }
  function yahoo(sim, rng, inte) { return json("https://query1.finance.yahoo.com/v8/finance/chart/" + encodeURIComponent(sim) + "?range=" + rng + "&interval=" + inte, true, 9000).then(function (r) { return r.chart.result[0]; }); }
  function gecko(sim) {
    var id = D.GECKO[sim]; if (!id) return Promise.reject(new Error("no")); return json("https://api.coingecko.com/api/v3/coins/" + id + "/market_chart?vs_currency=eur&days=30&interval=daily").then(function (r) { var s = r.prices.map(function (x) { return x[1]; }), p = s[s.length - 1], pr = s[s.length - 2] || p; return {prezzo: p, var: (p / pr - 1) * 100, valuta: "EUR", serie: s.slice(-30).map(function (x) { return Math.round(x * 1e4) / 1e4; })}; });
  }
  var cacheQ = {};
  function quota(sim, nome) {
    var c = cacheQ[sim]; if (c && Date.now() - c[0] < 60000) return Promise.resolve(c[1]);
    return yahoo(sim, "1mo", "1d").then(function (res) {
      var meta = res.meta, cl = ((res.indicators.quote[0].close) || []).filter(function (x) { return x != null; }), p = meta.regularMarketPrice, pr = cl.length >= 2 ? cl[cl.length - 2] : (meta.chartPreviousClose || p);
      return {simbolo: sim, nome: nome || meta.longName || meta.shortName || sim, prezzo: p, var: pr ? (p / pr - 1) * 100 : 0, valuta: meta.currency || "", serie: cl.slice(-30).map(function (x) { return Math.round(x * 1e4) / 1e4; })};
    }).catch(function (e) { return gecko(sim).then(function (g) { return Object.assign({simbolo: sim, nome: nome || sim}, g); }); }).then(function (o) { cacheQ[sim] = [Date.now(), o]; return o; });
  }
  function gruppo(voci) { return Promise.all(voci.map(function (v) { return quota(v[0], v[1]).catch(function () { return {simbolo: v[0], nome: v[1], errore: true}; }); })); }
  L.atlas_notizie = sicuro(aNotizie);
  L.atlas_riassumi = sicuro(function (url, titolo, desc) {
    var base = Promise.resolve(""); if (/^https?:/.test(url) && url.indexOf("news.google") < 0) base = testo(url, true, 10000).then(function (h) { var d = new DOMParser().parseFromString(h, "text/html"), p = []; d.querySelectorAll("p").forEach(function (x) { var t = x.textContent.replace(/\s+/g, " ").trim(); if (t.length > 50) p.push(t); }); return p.join(" ").slice(0, 7000); }).catch(function () { return ""; });
    return base.then(function (t) { var nota = ""; if (t.length < 400) { t = titolo + ". " + (desc || ""); nota = "\n(Non sono riuscito ad aprire l'articolo intero: il riassunto si basa solo sui titoli.)"; }
      return ai([{role: "system", content: "Riassumi in italiano, in 4-5 righe chiare e neutre, la notizia seguente. Usa solo ciò che c'è nel testo, non inventare nulla. Niente markdown."}, {role: "user", content: t.slice(0, 6500)}], 500, false).then(function (r) { return r.replace(/[*#_`]+/g, "").trim() + nota; }); });
  });
  L.atlas_gruppo = sicuro(function (nome) { if (!D.STANDARD[nome]) throw new Error("Gruppo sconosciuto."); return gruppo(D.STANDARD[nome]); });
  L.atlas_cerca = sicuro(function (t) { t = lim(t, 60).trim(); if (t.length < 2) return []; return json("https://query2.finance.yahoo.com/v1/finance/search?newsCount=0&quotesCount=8&q=" + encodeURIComponent(t), true).then(function (r) { return (r.quotes || []).filter(function (x) { return ["EQUITY", "ETF", "INDEX", "FUTURE", "CRYPTOCURRENCY", "CURRENCY"].indexOf(x.quoteType) > -1 && x.symbol; }).map(function (x) { return {simbolo: x.symbol, nome: x.shortname || x.longname || x.symbol, tipo: x.quoteType, borsa: x.exchDisp || ""}; }); });
  });
  L.atlas_storico = sicuro(function (sim, per) {
    per = String(per || "1M").toUpperCase(); var P = D.PERIODI[per] || D.PERIODI["1M"];
    return yahoo(lim(sim, 30), P[0], P[1]).then(function (res) { var ts = res.timestamp || [], cl = res.indicators.quote[0].close || [], pt = []; ts.forEach(function (t, i) { if (cl[i] != null) pt.push([t, Math.round(cl[i] * 1e4) / 1e4]); }); if (!pt.length) throw new Error("nessun dato"); var m = res.meta; return {simbolo: sim, nome: m.longName || m.shortName || sim, valuta: m.currency || "", prezzo: m.regularMarketPrice || pt[pt.length - 1][1], punti: pt, periodo: per}; });
  });
  L.atlas_listino = sicuro(function () { var v = leggi("jv_listino", []); return gruppo(v.map(function (x) { return [x.simbolo, x.nome]; })).then(function (q) { return {voci: v, quote: v.length ? q : []}; }); });
  L.atlas_listino_aggiungi = function (s, n) { var v = leggi("jv_listino", []); s = lim(s, 30).trim(); if (!s) return ko("Simbolo non valido."); if (!v.some(function (x) { return x.simbolo === s; })) v.push({simbolo: s, nome: lim(n || s, 60)}); scrivi("jv_listino", v); return ok(v); };
  L.atlas_listino_togli = function (s) { var v = leggi("jv_listino", []).filter(function (x) { return x.simbolo !== s; }); scrivi("jv_listino", v); return ok(v); };
  L.atlas_avvisi = function () { return ok([]); };

  /* ================= BABEL: traduttore, parole, frasi, fusi, date ================= */
  var ISO = {inglese: "en", francese: "fr", spagnolo: "es", tedesco: "de", portoghese: "pt", russo: "ru", giapponese: "ja", cinese: "zh-CN", arabo: "ar", olandese: "nl", polacco: "pl", greco: "el", turco: "tr", italiano: "it", svedese: "sv", danese: "da", norvegese: "no", finlandese: "fi", ceco: "cs", ungherese: "hu", rumeno: "ro", bulgaro: "bg", ucraino: "uk", coreano: "ko", hindi: "hi", vietnamita: "vi", tailandese: "th", indonesiano: "id", ebraico: "iw", croato: "hr", slovacco: "sk", sloveno: "sl", catalano: "ca", albanese: "sq", serbo: "sr", latino: "la"};
  function dst(rl) { var d = leggi("jv_bb", {storia: [], pref: [], frasi: {}}); return d; }
  function bStoria(tipo, titolo, ris) { var d = dst(); d.storia.push({t: Math.floor(Date.now() / 1000), tipo: tipo, titolo: lim(titolo, 120), risultato: lim(ris, 200)}); d.storia = d.storia.slice(-60); scrivi("jv_bb", d); }
  function gtx(testoOrig, a, da) { return json("https://translate.googleapis.com/translate_a/single?client=gtx&sl=" + (da && da !== "auto" && ISO[da] ? ISO[da] : "auto") + "&tl=" + ISO[a] + "&dt=t&q=" + encodeURIComponent(testoOrig), false, 10000).then(function (r) { return {t: (r[0] || []).map(function (x) { return x[0] || ""; }).join(""), da: r[2] || ""}; }); }
  function bTraduci(t, a, da) {
    t = lim(t, 4000).trim(); if (!t) throw new Error("Scrivi qualcosa da tradurre."); if (!D.LINGUE[a]) throw new Error("Lingua non supportata.");
    var pron = D.NON_LATINE.indexOf(a) > -1, sg = (da && da !== "auto") ? " Il testo è in " + da + "." : "";
    var sis = "Sei un traduttore professionale. Traduci il testo dell'utente in " + a + "." + sg + " Mantieni tono, punteggiatura e a capo. Formato della risposta: la prima riga contiene solo il nome in italiano della lingua del testo originale tra parentesi quadre, per esempio [inglese]. Dalla seconda riga scrivi SOLO la traduzione, senza virgolette, spiegazioni o note." + (pron ? " Dopo la traduzione aggiungi una riga con --- e sotto la pronuncia in lettere latine." : "");
    var via = haAI() ? chiedi([{role: "system", content: sis}, {role: "user", content: t}], 1500, false) : Promise.resolve(null);
    return via.catch(function () { return null; }).then(function (r) {
      if (r) {
        r = r.trim(); var ril = (da && da !== "auto") ? da : "", m = /^\[([^\]\n]{2,30})\]\s*\n?/.exec(r); if (m) { ril = m[1].trim().toLowerCase(); r = r.slice(m[0].length); }
        var pr = ""; if (r.indexOf("\n---") > -1) { var s = r.split("\n---"); r = s[0]; pr = s.slice(1).join("---"); } else if (r.indexOf("---") === 0) { pr = r.slice(3); r = ""; }
        r = r.trim().replace(/^["']|["']$/g, ""); bStoria("traduzione", t.slice(0, 80) + " → " + a, r); return {tradotto: r, rilevata: ril, pron: pr.trim(), a: a, voce: D.LINGUE[a][1] || ""};
      }
      return gtx(t, a, da).then(function (g) { bStoria("traduzione", t.slice(0, 80) + " → " + a, g.t); return {tradotto: g.t, rilevata: "", pron: "", a: a, voce: D.LINGUE[a][1] || ""}; });
    });
  }
  L.babel_lingue = function () { return ok(Object.keys(D.LINGUE).sort().map(function (k) { return {nome: k, voce: D.LINGUE[k][1] || "", pron: D.NON_LATINE.indexOf(k) > -1}; })); };
  L.babel_traduci = sicuro(bTraduci);
  L.babel_leggi = function () { return ko("La lettura ad alta voce arriva con la parte vocale."); };
  L.babel_interprete_stato = function () { return ok({attivo: false, lingua: "inglese"}); };
  L.babel_interprete_avvia = function () { return ko("L'interprete a voce arriva con la parte vocale."); };
  L.babel_interprete_ferma = function () { return ok(true); };
  L.babel_storia = function () { return ok(dst().storia.slice().reverse()); };
  L.babel_storia_svuota = function () { var d = dst(); d.storia = []; scrivi("jv_bb", d); return ok(); };
  L.babel_preferiti = function () { return ok(dst().pref); };
  L.babel_preferito = function (da, a, t, tr) { var d = dst(), i = -1; d.pref.forEach(function (x, k) { if (x.testo === t && x.a === a) i = k; }); if (i > -1) d.pref.splice(i, 1); else d.pref.push({da: da, a: a, testo: lim(t, 500), tradotto: lim(tr, 500), id: Date.now()}); scrivi("jv_bb", d); return ok(i < 0); };
  L.babel_parola = sicuro(function (parola, tipo, lingua) {
    parola = lim(parola, 60).trim(); if (!parola) throw new Error("Scrivi una parola."); if (["italiano", "inglese", "francese", "spagnolo", "tedesco"].indexOf(lingua) < 0) lingua = "italiano";
    var c = {significato: "Spiega il significato della parola o espressione '" + parola + "' (" + lingua + "). Dai la definizione chiara, due esempi d'uso e, se utile, l'etimologia in una riga. Rispondi in italiano.", sinonimi: "Per la parola '" + parola + "' (" + lingua + ") scrivi due righe: 'Sinonimi:' con 8-10 sinonimi e 'Contrari:' con 5 contrari, separati da virgole.", coniuga: "Coniuga il verbo '" + parola + "' (" + lingua + "). Una riga per tempo nel formato 'Presente: io ..., tu ..., lui ..., noi ..., voi ..., loro ...'. Tempi: indicativo presente, passato prossimo (o equivalente), imperfetto, futuro, condizionale presente, congiuntivo presente, imperativo. Se non è un verbo dillo in una frase."};
    if (!c[tipo]) throw new Error("Tipo non valido.");
    return ai([{role: "system", content: c[tipo] + " Testo semplice, senza markdown, senza asterischi."}], 900, false).then(function (r) { r = r.replace(/[*#`]/g, "").trim(); bStoria("parola", tipo + ": " + parola, r); return r; });
  });
  L.babel_frasi_categorie = function () { return ok(Object.keys(D.FRASI)); };
  L.babel_frasi = sicuro(function (cat, lin) {
    if (!D.FRASI[cat] || !D.LINGUE[lin] || lin === "italiano") throw new Error("Scegli una categoria e una lingua.");
    var d = dst(), ch = cat + "|" + lin, orig = D.FRASI[cat], pr = D.NON_LATINE.indexOf(lin) > -1;
    function esci(g) { return {voce: D.LINGUE[lin][1] || "", frasi: orig.map(function (a, i) { return {it: a, tr: g[i]}; }), pron: pr}; }
    if (d.frasi[ch]) return Promise.resolve(esci(d.frasi[ch]));
    var via = haAI() ? chiedi([{role: "system", content: "Traduci in " + lin + " le frasi numerate. Rispondi con lo stesso numero di righe, nel formato '1. traduzione', senza altro testo."}, {role: "user", content: orig.map(function (x, i) { return (i + 1) + ". " + x; }).join("\n")}], 900, false).then(function (r) { var g = String(r || "").split("\n").filter(function (x) { return /^\s*\d+[.)]/.test(x); }).map(function (x) { return x.replace(/^\s*\d+[.)]\s*/, "").trim(); }); if (g.length !== orig.length) throw 0; return g; }).catch(function () { return null; }) : Promise.resolve(null);
    return via.then(function (g) { return g || Promise.all(orig.map(function (x) { return gtx(x, lin, "italiano").then(function (r) { return r.t; }); })); }).then(function (g) { var d2 = dst(); d2.frasi[ch] = g; scrivi("jv_bb", d2); return esci(g); });
  });
  var GG = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"];
  L.babel_fusi = sicuro(function (quando, da) {
    var tab = D.CITTA, zda = null; tab.forEach(function (c) { if (c[0] === da) zda = c[1]; }); if (!zda) { da = "Roma"; zda = "Europe/Rome"; }
    function parti(ms, z) { var f = new Intl.DateTimeFormat("en-GB", {timeZone: z, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit"}), o = {}; f.formatToParts(new Date(ms)).forEach(function (p) { o[p.type] = p.value; }); return o; }
    function off(ms, z) { var o = parti(ms, z); return (Date.UTC(+o.year, +o.month - 1, +o.day, +o.hour, +o.minute, +o.second) - Math.floor(ms / 1000) * 1000) / 3600000; }
    var ms = Date.now();
    if (quando) { var m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(quando)); if (!m) throw new Error("Ora non valida."); var nu = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]); ms = nu - off(nu, zda) * 3600000; }
    var rm = off(ms, "Europe/Rome"), rp = parti(ms, "Europe/Rome");
    return {da: da, citta: tab.map(function (c) { var p = parti(ms, c[1]), df = off(ms, c[1]) - rm, dd = new Date(Date.UTC(+p.year, +p.month - 1, +p.day)).getUTCDay(); return {citta: c[0], ora: p.hour + ":" + p.minute, data: GG[dd].slice(0, 3) + " " + (+p.day) + "/" + (+p.month), diff: df ? (df > 0 ? "+" : "") + String(df).replace(".", ",") + " h" : "stessa ora", giorno: p.day !== rp.day}; })};
  });
  L.babel_date = sicuro(function (tipo, v) {
    v = v || {}; function dd(s) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || "")); if (!m) throw new Error("Compila tutti i campi."); return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])); }
    function it(d) { return ("0" + d.getUTCDate()).slice(-2) + "/" + ("0" + (d.getUTCMonth() + 1)).slice(-2) + "/" + d.getUTCFullYear(); }
    var out, G = 864e5, t = new Date(); t = new Date(Date.UTC(t.getFullYear(), t.getMonth(), t.getDate()));
    if (tipo === "tra") { var a = dd(v.a), b = dd(v.b), g = Math.round((b - a) / G), s = Math.floor(Math.abs(g) / 7); out = {righe: [["Giorni", String(g)], ["Settimane", s + " e " + (Math.abs(g) % 7) + " giorni"]]}; }
    else if (tipo === "eta") { var n = dd(v.a), an = t.getUTCFullYear() - n.getUTCFullYear() - ((t.getUTCMonth() < n.getUTCMonth() || (t.getUTCMonth() === n.getUTCMonth() && t.getUTCDate() < n.getUTCDate())) ? 1 : 0), pr = new Date(Date.UTC(t.getUTCFullYear(), n.getUTCMonth(), n.getUTCDate())); if (pr < t) pr = new Date(Date.UTC(t.getUTCFullYear() + 1, n.getUTCMonth(), n.getUTCDate())); out = {righe: [["Età", an + " anni"], ["Giorni vissuti", String(Math.round((t - n) / G))], ["Prossimo compleanno", "tra " + Math.round((pr - t) / G) + " giorni"]]}; }
    else if (tipo === "somma") { var a2 = dd(v.a), k = Math.trunc(parseFloat(v.n)), un = v.unita || "giorni", r; if (isNaN(k)) throw new Error("Compila tutti i campi."); if (un === "giorni") r = new Date(a2.getTime() + k * G); else if (un === "settimane") r = new Date(a2.getTime() + k * 7 * G); else { var mesi = k * (un === "anni" ? 12 : 1), m0 = a2.getUTCMonth() + mesi, an2 = a2.getUTCFullYear() + Math.floor(m0 / 12), me = ((m0 % 12) + 12) % 12, ult = new Date(Date.UTC(an2, me + 1, 0)).getUTCDate(); r = new Date(Date.UTC(an2, me, Math.min(a2.getUTCDate(), ult))); } out = {righe: [["Data risultante", it(r)], ["Giorno", GG[r.getUTCDay()]]]}; }
    else if (tipo === "giorno") { var a3 = dd(v.a), y0 = Date.UTC(a3.getUTCFullYear(), 0, 1), dy = Math.round((a3 - y0) / G) + 1, th = new Date(a3); th.setUTCDate(th.getUTCDate() + 4 - (th.getUTCDay() || 7)); var wk = Math.ceil(((th - Date.UTC(th.getUTCFullYear(), 0, 1)) / G + 1) / 7); out = {righe: [["Giorno della settimana", GG[a3.getUTCDay()]], ["Settimana dell'anno", String(wk)], ["Giorno dell'anno", String(dy)]]}; }
    else throw new Error("Calcolo sconosciuto.");
    return out;
  });

  /* ================= comandi scritti a PC spento: risponde il telefono ================= */
  var codaPC = L.invia, cron = leggi("jv_chat", []);
  function di(t) { if (window.jarvisEvento) try { window.jarvisEvento({tipo: "jarvis", testo: t}); } catch (e) {} }
  var SOLO_PC = /\b(calendario|agenda|appuntament|evento|mail|posta|volume|spegni|riavvia|computer|apri |chiudi |screenshot|whatsapp|ricordami|sveglia)/i;
  function gradi(n) { return Math.round(n) + " gradi"; }
  var NON_C = "(?:domani|dopodomani|oggi|stasera|stanotte|adesso|ora|qui|qua|casa|settimana|weekend|fine|luned|marted|mercoled|gioved|venerd|sabato|domenica|prossim|di|a|in|per|che|come|com|e|il|la|lo|le|un|una|mi|dimmi|dammi|dai|fammi|fa|fara|sara|tempo|meteo|previsioni|jarvis|hey|ehi|ok)";
  function cittaDa(l) {
    var mb = new RegExp("\\b(?:meteo|previsioni|tempo fa|tempo)\\s+(?:di\\s+|a\\s+|per\\s+|in\\s+)?((?!" + NON_C + "\\b)[a-z\u00e0-\u00f9']{3,}(?:\\s+(?!" + NON_C + "\\b)[a-z\u00e0-\u00f9']{3,})?)").exec(l);
    if (mb) return mb[1].replace(/^(la|le|il|lo)\s+/, "").trim();
    var m = /\b(?:a|ad|in|per|di)\s+((?:(?:la|le|il|lo)\s+)?(?!domani|dopodomani|oggi|stasera|stanotte|casa|me\b|noi|questo|questa|settimana|weekend|fine\b|luned|marted|mercoled|gioved|venerd|sabato|domenica)[a-z\u00e0-\u00f9']{3,}(?:\s+(?!domani|dopodomani|oggi|stasera|stanotte|che\b|come\b|se\b)[a-z\u00e0-\u00f9']{3,})?)/.exec(l);
    return m ? m[1].replace(/^(la|le|il|lo)\s+/, "").trim() : "";
  }
  function risposta(t) {
    var l = t.toLowerCase();
    if (/\bmeteo|che tempo|piove|temperatura/.test(l)) return L.tel_meteo(cittaDa(l)).then(function (r) { if (!r.ok) return r.msg; var m = r.r, g = m.giorni[/domani/.test(l) ? 1 : 0]; return /domani/.test(l) ? "Domani a " + m.luogo + ": tra " + gradi(g.min) + " e " + gradi(g.max) + ", " + g.desc + "." : "A " + m.luogo + " ci sono " + gradi(m.ora.temp) + ", " + m.ora.desc + ". Oggi tra " + gradi(g.min) + " e " + gradi(g.max) + "."; });
    if (/\bnotizie|titoli|ultime news/.test(l)) return aNotizie(l.replace(/.*notizie (su|di|sul|sulla)\s+/, "").replace(/.*notizie.*/, "principali"), 5).then(function (n) { return "Dalle notizie: " + n.map(function (y) { return y.titolo.replace(/\.$/, "") + "."; }).join(" "); });
    if (/\b(borsa|mercati|ftse|nasdaq|s&p|bitcoin|ethereum|oro|petrolio|cripto)/.test(l)) { var g = /bitcoin|ethereum|cripto/.test(l) ? "cripto" : "mercati"; return gruppo(D.STANDARD[g]).then(function (q) { q = q.filter(function (x) { return !x.errore; }); if (!q.length) return "Non riesco a leggere i mercati adesso."; return q.slice(0, 5).map(function (x) { return x.nome + ": " + (Math.round(x.prezzo * 100) / 100).toString().replace(".", ",") + " " + (x.valuta || "") + ", " + (x.var >= 0 ? "+" : "") + x.var.toFixed(1).replace(".", ",") + "%."; }).join(" "); }); }
    var m = /^(cerca|ricerca|cercami|chi è|chi e'|cos'è|cos'e'|che cos'è)\s+(.+)/.exec(l);
    if (m || /\b(ultim[ae]|oggi|adesso|attualmente|quanto costa|chi ha vinto|risultat)/.test(l)) return oCerca(m ? m[2] : t, false).then(function (o) { return o.risposta; });
    var msgs = [{role: "system", content: (memoria().s || "Sei Jarvis, assistente personale. Rispondi sempre in italiano.") + " Adesso e' " + oggi() + ". Il PC non e' raggiungibile: rispondi con quello che sai; se serve il computer, dillo."}].concat(cron.slice(-10), [{role: "user", content: t}]);
    return ai(msgs, 700).then(function (r) { return r.replace(/[*#`]/g, "").trim(); });
  }
  JV.localePrima = function (t) { return !!(window.JVspotify && window.JVspotify.collegato() && /^\s*(pausa|metti in pausa|ferma|stop|riprendi|continua|play|avanti|prossim|salta|indietro|precedente|metti|riproduci|suona|fai partire|ascolta|voglio ascoltare|mettimi)\b/i.test(String(t || ""))); };
  L.invia = function (t) {
    t = String(t || "").trim(); if (!t) return Promise.resolve();
    var mu = window.JV.musicaCmd ? window.JV.musicaCmd(t) : null;
    if (mu) return mu.then(di, function (e) { di((e && e.message) || "Non riesco a comandare Spotify."); });
    if (SOLO_PC.test(t) || !haAI() && !/\b(meteo|notizie|borsa|mercati|bitcoin|cerca)/i.test(t)) { di(haAI() || /meteo|notizie/i.test(t) ? "Questo lo faccio quando il PC è acceso: l'ho messo in coda." : "Mi mancano le chiavi dell'intelligenza sul telefono: in Impostazioni premi \"Copia le chiavi dal PC\". Intanto ho messo il comando in coda per il PC."); return codaPC(t); }
    return Promise.resolve().then(function () { return risposta(t); }).then(function (r) { cron.push({role: "user", content: t}, {role: "assistant", content: r}); cron = cron.slice(-20); scrivi("jv_chat", cron); di(r); }, function (e) { di((e && e.message) || "Non riesco a rispondere adesso."); });
  };

  /* piu' veloce e indipendente: se il telefono ha tutto quello che serve, fa da solo anche con il PC acceso */
  (function () {
    var senzaAI = ["atlas_notizie", "atlas_gruppo", "atlas_cerca", "atlas_storico", "oracle_wiki_cerca", "oracle_wiki_scheda", "oracle_immagini", "oracle_luoghi", "babel_fusi", "babel_date", "babel_lingue"];
    var conAI = ["oracle_cerca", "oracle_segui", "oracle_verifica", "oracle_approfondisci", "atlas_riassumi", "babel_traduci", "babel_parola", "babel_frasi"];
    senzaAI.forEach(function (n) { JV.sempre[n] = 1; });
    conAI.forEach(function (n) { Object.defineProperty(JV.sempre, n, {get: function () { return haAI(); }, configurable: true, enumerable: true}); });
  })();

  /* ================= AURORA: il briefing, con il telefono ================= */
  function saluto(h) { return h < 12 ? "Buongiorno" : h < 18 ? "Buon pomeriggio" : "Buonasera"; }
  L.aurora_oggi = sicuro(function (genere) {
    var sera = genere === "sera", d = new Date(), nome = (function () { var m = /Chiama l'utente ([^.]+)\./.exec(memoria().s || ""); return m ? m[1] : ""; })();
    var s = (sera ? "Buonasera" : saluto(d.getHours())) + (nome ? " " + nome : "") + ". Oggi e' " + oggi() + ".";
    var meteo = (L.tel_meteo ? L.tel_meteo() : ko("")).then(function (r) { if (!r || !r.ok) return null; var m = r.r, g = m.giorni[sera ? 1 : 0]; return {id: "meteo", titolo: "Meteo", testo: (sera ? "Domani a " : "Adesso a ") + m.luogo + " " + (sera ? "minime " + g.min + " e massime " + g.max + " gradi, " + g.desc : m.ora.temp + " gradi, " + m.ora.desc + ". Oggi tra " + g.min + " e " + g.max + " gradi") + "."}; }).catch(function () { return null; });
    var not = aNotizie(null, 3).then(function (n) { return {id: "notizie", titolo: "Notizie", testo: "Dalle notizie: " + n.map(function (y) { return y.titolo.replace(/\.$/, "") + "."; }).join(" "), notizie: n.map(function (y) { return {titolo: y.titolo, fonte: y.fonte, url: y.url}; })}; }).catch(function () { return null; });
    var mer = sera ? gruppo([["FTSEMIB.MI", "FTSE MIB"], ["^GSPC", "S&P 500"], ["^IXIC", "Nasdaq"]]).then(function (q) { q = q.filter(function (x) { return !x.errore; }); if (!q.length) return null; return {id: "mercati", titolo: "Mercati", testo: q.map(function (x) { return x.nome + ": " + Math.round(x.prezzo) + " punti, " + (x.var >= 0 ? "+" : "") + x.var.toFixed(1).replace(".", ",") + " per cento."; }).join(" "), quote: q.map(function (x) { return {nome: x.nome, prezzo: x.prezzo, var: x.var, valuta: x.valuta || ""}; })}; }).catch(function () { return null; }) : Promise.resolve(null);
    return Promise.all([meteo, not, mer]).then(function (x) { return {genere: sera ? "sera" : "mattino", saluto: s, sezioni: x.filter(Boolean).concat([{id: "impegni", titolo: sera ? "Impegni di domani" : "Impegni di oggi", testo: "Gli impegni del calendario e la posta si leggono quando il PC è acceso."}]), ora: ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2)}; });
  });
  L.aurora_config = function () { return ok({sezioni: [{id: "meteo", m: true, s: true}, {id: "notizie", m: true, s: false}, {id: "mercati", m: false, s: true}], orari: [], notizie_n: 3}); };

  /* ================= CHRONOS: calendario Google letto dal telefono (indirizzo segreto, solo dal ponte personale) ================= */
  var CAL = (function () {
    function unfold(t) { return String(t).replace(/\r?\n[ \t]/g, "").split(/\r?\n/); }
    function dt(v, p) {
      var m = /^(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d)(\d\d)?(Z)?)?$/.exec(String(v || "").trim()); if (!m) return null;
      if (m[4] == null) return {d: new Date(+m[1], +m[2] - 1, +m[3]), tutto: true};
      if (m[7]) return {d: new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0))), tutto: false};
      return {d: new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0)), tutto: false};
    }
    function esc(s) { return String(s || "").replace(/\\n/gi, " ").replace(/\\([,;\\])/g, "$1").trim(); }
    function parse(txt) {
      var ev = null, out = [];
      unfold(txt).forEach(function (r) {
        if (r === "BEGIN:VEVENT") { ev = {ex: []}; return; }
        if (r === "END:VEVENT") { if (ev) out.push(ev); ev = null; return; }
        if (!ev) return; var i = r.indexOf(":"); if (i < 0) return;
        var k = r.slice(0, i).split(";")[0].toUpperCase(), v = r.slice(i + 1);
        if (k === "DTSTART") ev.s = dt(v); else if (k === "DTEND") ev.e = dt(v); else if (k === "SUMMARY") ev.t = esc(v);
        else if (k === "RRULE") ev.r = v; else if (k === "STATUS") ev.st = v.toUpperCase(); else if (k === "UID") ev.u = v;
        else if (k === "RECURRENCE-ID") ev.rid = dt(v); else if (k === "EXDATE") v.split(",").forEach(function (x) { var q = dt(x); if (q) ev.ex.push(q.d.getTime()); });
      });
      return out;
    }
    var GG = {SU: 0, MO: 1, TU: 2, WE: 3, TH: 4, FR: 5, SA: 6};
    function regola(s) { var o = {}; String(s || "").split(";").forEach(function (p) { var a = p.split("="); o[a[0].toUpperCase()] = a[1]; }); return o; }
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    function iso(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()) + "T" + pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds()); }
    function giorni(a, b) { return Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 86400000); }
    function occorrenze(e, da, a) {
      var s = e.s.d, durata = (e.e ? e.e.d.getTime() - s.getTime() : (e.s.tutto ? 86400000 : 0)), res = [];
      if (!e.r) { res.push(s); return res.filter(function (x) { return x.getTime() + durata >= da.getTime() && x.getTime() <= a.getTime(); }); }
      var r = regola(e.r), iv = Math.max(1, +r.INTERVAL || 1), n = 0, tot = r.COUNT ? +r.COUNT : 1e9;
      var fine = r.UNTIL ? (dt(r.UNTIL) || {}).d : null; if (fine && /^\d{8}$/.test(r.UNTIL)) fine = new Date(fine.getTime() + 86400000 - 1);
      var by = r.BYDAY ? r.BYDAY.split(",").map(function (x) { var m = /^([+-]?\d)?([A-Z]{2})$/.exec(x); return m ? {n: m[1] ? +m[1] : 0, g: GG[m[2]]} : null; }).filter(Boolean) : null;
      var md = r.BYMONTHDAY ? r.BYMONTHDAY.split(",").map(Number) : null, mese = r.BYMONTH ? r.BYMONTH.split(",").map(Number) : null;
      var g0 = new Date(s.getFullYear(), s.getMonth(), s.getDate()), sett0 = new Date(g0); sett0.setDate(g0.getDate() - g0.getDay());
      for (var i = 0, d = new Date(g0); i < 9000; i++, d = new Date(g0.getFullYear(), g0.getMonth(), g0.getDate() + i)) {
        var t = new Date(d.getFullYear(), d.getMonth(), d.getDate(), s.getHours(), s.getMinutes(), s.getSeconds());
        if (t.getTime() > a.getTime() || (fine && t > fine)) break;
        var okk = false, f = r.FREQ;
        if (mese && mese.indexOf(d.getMonth() + 1) < 0) okk = false;
        else if (f === "DAILY") okk = i % iv === 0;
        else if (f === "WEEKLY") { var sd = new Date(d); sd.setDate(d.getDate() - d.getDay()); okk = Math.round(giorni(sett0, sd) / 7) % iv === 0 && (by ? by.some(function (b) { return b.g === d.getDay(); }) : d.getDay() === s.getDay()); }
        else if (f === "MONTHLY") {
          var mm = (d.getFullYear() - s.getFullYear()) * 12 + d.getMonth() - s.getMonth();
          if (mm % iv === 0) {
            if (by) okk = by.some(function (b) { if (b.g !== d.getDay()) return false; if (!b.n) return true; if (b.n > 0) return Math.ceil(d.getDate() / 7) === b.n; var ult = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate(); return Math.ceil((ult - d.getDate() + 1) / 7) === -b.n; });
            else okk = md ? md.indexOf(d.getDate()) > -1 : d.getDate() === s.getDate();
          }
        } else if (f === "YEARLY") okk = (d.getFullYear() - s.getFullYear()) % iv === 0 && d.getMonth() === s.getMonth() && d.getDate() === s.getDate();
        if (!okk) continue; n++; if (n > tot) break;
        if (e.ex.indexOf(t.getTime()) > -1 || (e.s.tutto && e.ex.indexOf(d.getTime()) > -1)) continue;
        if (t.getTime() + durata >= da.getTime()) res.push(t);
      }
      return res;
    }
    function eventi(txt, giorniAvanti) {
      var da = new Date(); da.setHours(0, 0, 0, 0); da.setDate(da.getDate() - 1); var a = new Date(da); a.setDate(a.getDate() + (giorniAvanti || 21));
      var tutti = parse(txt), over = {}, out = [];
      tutti.forEach(function (e) { if (e.rid && e.u) over[e.u + "|" + e.rid.d.getTime()] = e; });
      tutti.forEach(function (e) {
        if (!e.s || e.st === "CANCELLED" || e.rid) { if (e.rid && e.s && e.st !== "CANCELLED") put(e, e.s.d); return; }
        occorrenze(e, da, a).forEach(function (t) { var o = e.u ? over[e.u + "|" + t.getTime()] : null; if (!o) put(e, t); else if (o.st === "CANCELLED") return; });
      });
      function put(e, t) {
        var dur = e.e ? e.e.d.getTime() - e.s.d.getTime() : (e.s.tutto ? 86400000 : 0), f = new Date(t.getTime() + dur);
        if (f.getTime() < da.getTime() || t.getTime() > a.getTime()) return;
        out.push({titolo: e.t || "Impegno", inizio: iso(t), fine: iso(f), tutto_giorno: !!e.s.tutto, fonte: "Google"});
      }
      out.sort(function (x, y) { return x.inizio < y.inizio ? -1 : 1; }); return out;
    }
    function urls() { var u = leggi("jv_ic", []); return Array.isArray(u) ? u : []; }
    function unisci(g) { var pc = (function () { var a = leggi("jv_imp", []); return Array.isArray(a) ? a : []; })().filter(function (x) { return x.fonte !== "Google"; }); return pc.concat(g).sort(function (x, y) { return x.inizio < y.inizio ? -1 : 1; }); }
    function mostra(l) { if (!window.jarvisEvento) return false; try { window.jarvisEvento({tipo: "impegni", calendario: l, elenco: l, fonti: {Google: "ok"}, locale: 1}); } catch (e) {} return true; }
    var occ = false;
    function aggiorna(forza) {
      var u = urls(); if (!u.length || occ) return Promise.resolve(false);
      var c = leggi("jv_cal", null); if (c && c.ev && !forza && Date.now() - c.t < 120000) { return Promise.resolve(mostra(unisci(c.ev))); }
      if (c && c.ev) mostra(unisci(c.ev));
      occ = true;
      return Promise.all(u.map(function (x) { return testo(x, true, 15000, 300, {privato: 1}).then(eventi); })).then(function (r) {
        var tot = [].concat.apply([], r); scrivi("jv_cal", {t: Date.now(), ev: tot}); mostra(unisci(tot)); return true;
      }).catch(function () { return false; }).then(function (x) { occ = false; return x; });
    }
    return {aggiorna: aggiorna, eventi: eventi, imposta: function (l) { if (Array.isArray(l)) scrivi("jv_ic", l.filter(function (x) { return typeof x === "string" && /^https:\/\//.test(x); })); }, presente: function () { return urls().length > 0; }};
  })();
  JV.suImpegni = function (d) { try { if (d && !d.locale && d.calendario) scrivi("jv_imp", d.calendario); } catch (e) {} };
  L.agenda_dati = function () { var d = leggi("jv_agd", null) || {promemoria: [], anticipo: 10, outlook: false, conflitti: [], carico: {}, avvisi_conflitti: true}; return Promise.resolve({ok: true, dati: d}); };
  L.agenda_aggiungi = function (testo, outlook) {
    testo = String(testo || "").trim().slice(0, 300); if (!testo) return ko("Scrivi cosa e quando.");
    JV.accoda("agenda_aggiungi", [testo, !!outlook]); var d = leggi("jv_agd", null) || {promemoria: [], anticipo: 10, outlook: false, conflitti: [], carico: {}, avvisi_conflitti: true};
    return Promise.resolve({ok: true, msg: "Segnato: lo aggiungo all'agenda appena il PC e' acceso.", dati: d});
  };
  JV.salvaAgenda = function (r) { if (r && r.dati) scrivi("jv_agd", r.dati); };
  window.JVcal = CAL;
  (function () {
    function via() { if (CAL.presente()) { var t = 0; (function prova() { if (window.jarvisEvento) CAL.aggiorna(); else if (t++ < 20) setTimeout(prova, 500); })(); } }
    setTimeout(via, 1500); setInterval(function () { if (!document.hidden) CAL.aggiorna(true); }, 600000);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) CAL.aggiorna(); });
    JV.ganci.push(function () { CAL.aggiorna(); });
  })();

  /* ================= HERMES: posta Gmail letta dal telefono (feed Atom, solo dal ponte personale) ================= */
  (function () {
    var IMP = ["urgente", "scadenza", "fattura", "pagamento", "sicurezza", "accesso non riconosciuto"];
    var SPAM_O = /\b(offert\w*|sconti?|scontat\w*|saldi|promo\w*|gratis|gratuit\w*|black friday|cyber monday|ultimi giorni|solo oggi|vinci|vincere|coupon|approfitta\w*|iscriviti|newsletter|novit\w|catalogo|risparmia\w*|regalo)\b|\d+\s?%|[€$]\s?\d/i;
    var SPAM_M = /no-?reply|newsletter|marketing|promo|offert|mailer|news@|deals|notizie@|info@/i;
    function conti() { var c = leggi("jv_mx", []); return Array.isArray(c) ? c : []; }
    function t1(n, tag) { var e = n.getElementsByTagName(tag)[0]; return e ? e.textContent : ""; }
    function feed(c) {
      var auth = "Basic " + btoa(unescape(encodeURIComponent(c.u + ":" + String(c.p).replace(/\s+/g, ""))));
      return testo("https://mail.google.com/mail/feed/atom", true, 15000, 0, {auth: auth}).then(function (x) {
        var d = new DOMParser().parseFromString(x, "application/xml"), tot = parseInt(t1(d.documentElement, "fullcount"), 10) || 0, msgs = [];
        Array.prototype.forEach.call(d.getElementsByTagName("entry"), function (e) {
          var au = e.getElementsByTagName("author")[0], da = au ? t1(au, "name") : "", ind = au ? t1(au, "email") : "", og = t1(e, "title").trim() || "(senza oggetto)";
          var id = t1(e, "id").split(":").pop(), ts = Date.parse(t1(e, "modified") || t1(e, "issued")) / 1000 || 0, lk = e.getElementsByTagName("link")[0];
          var m = {id: "g|" + c.n + "|" + id, da: da || ind, indirizzo: ind, oggetto: og, ts: ts, letta: false, allegati: 0, account: c.n, lista: false, anteprima: t1(e, "summary"), link: lk ? lk.getAttribute("href") : ""};
          var tx = (m.da + " " + m.indirizzo + " " + m.oggetto).toLowerCase(); m.importante = IMP.some(function (p) { return tx.indexOf(p) > -1; });
          m.spam = !m.importante && (SPAM_O.test(og) || SPAM_M.test(ind)); msgs.push(m);
        });
        return {n: tot, msgs: msgs};
      });
    }
    function leggiTutto() {
      var cs = conti(); if (!cs.length) return Promise.reject(new Error("Posta non collegata: premi \"Copia le chiavi dal PC\"."));
      var errori = [], cont = [], messaggi = [];
      return Promise.all(cs.map(function (c) {
        return feed(c).then(function (r) { cont.push({nome: c.n, non_lette: r.n}); messaggi = messaggi.concat(r.msgs); }, function (e) { errori.push(c.n + ": " + (/ponte|Serve/.test((e && e.message) || "") ? "serve il ponte personale" : "accesso non riuscito")); });
      })).then(function () {
        messaggi.sort(function (a, b) { return b.ts - a.ts; });
        var d = {contatori: cont, messaggi: messaggi, errori: errori}; if (cont.length) scrivi("jv_hm", {t: Date.now(), d: d});
        if (!cont.length) { var c = leggi("jv_hm", null); if (c) { c.d.errori = errori.concat(["mostro l'ultima posta salvata"]); return c.d; } }
        return d;
      });
    }
    L.hermes_dati = function (forza) {
      var c = leggi("jv_hm", null); if (!forza && c && Date.now() - c.t < 90000) return Promise.resolve({ok: true, contatori: c.d.contatori, messaggi: c.d.messaggi, errori: []});
      return leggiTutto().then(function (d) { return {ok: true, contatori: d.contatori, messaggi: d.messaggi, errori: d.errori}; }, function (e) { return {ok: false, msg: e.message, contatori: [], messaggi: [], errori: []}; });
    };
    function trova(id) { var c = leggi("jv_hm", null); return c ? c.d.messaggi.filter(function (m) { return m.id === id; })[0] : null; }
    L.hermes_leggi = function (id) { var m = trova(id); if (!m) return ko("Messaggio non trovato."); return Promise.resolve({ok: true, corpo: (m.anteprima || "(nessuna anteprima)") + "\n\n(Dal telefono vedo solo l'inizio del messaggio. Il testo completo e' sul PC o in Gmail.)", allegati: [], html: null}); };
    L.hermes_riassumi = function (id) {
      var m = trova(id); if (!m) return ko("Messaggio non trovato.");
      return ai([{role: "system", content: "Riassumi in italiano, in al massimo due frasi semplici, questa email: chi scrive e cosa vuole. Hai solo l'inizio del testo: non inventare nulla, niente elenchi e niente simboli."}, {role: "user", content: "Da: " + m.da + "\nOggetto: " + m.oggetto + "\n\n" + (m.anteprima || "")}]).then(function (t) { return {ok: true, testo: String(t).trim()}; }, function (e) { return {ok: false, msg: e.message}; });
    };
    L.hermes_bozza = function (id, istr) {
      var m = trova(id); if (!m) return ko("Messaggio non trovato.");
      return ai([{role: "system", content: "Scrivi in italiano una bozza breve di risposta a questa email. " + (memoria().s || "") + " Non inventare impegni. Solo il testo della risposta."}, {role: "user", content: "Da: " + m.da + "\nOggetto: " + m.oggetto + "\n\n" + (m.anteprima || "") + "\n\nIstruzione: " + (istr || "rispondi in modo cortese")}]).then(function (t) { return {ok: true, testo: String(t).trim()}; }, function (e) { return {ok: false, msg: e.message}; });
    };
    L.hermes_elimina = function () { return ko("Per eliminare le email serve il PC acceso."); };
    L.hermes_apri_bozza = function (id, testo) { var m = trova(id); if (!m) return ko("Messaggio non trovato."); window.open("mailto:" + encodeURIComponent(m.indirizzo || "") + "?subject=" + encodeURIComponent("Re: " + m.oggetto) + "&body=" + encodeURIComponent(testo || ""), "_blank"); return Promise.resolve({ok: true, msg: "Aperta nel programma di posta."}); };
    window.JVposta = {imposta: function (l) { if (Array.isArray(l)) scrivi("jv_mx", l.filter(function (x) { return x && x.u && x.p; })); }, presente: function () { return conti().length > 0; }};
  })();

  /* ================= velocita': copia salvata subito, aggiornata in secondo piano ================= */
  (function () {
    var TTL = {atlas_notizie: 300, atlas_gruppo: 120, atlas_listino: 120, atlas_storico: 900, oracle_wiki_cerca: 3600, oracle_wiki_scheda: 3600, tel_meteo: 600}, mem = leggi("jv_wc", {}), tm = null;
    function salva() { clearTimeout(tm); tm = setTimeout(function () { var k = Object.keys(mem); if (k.length > 40) { k.sort(function (a, b) { return mem[a].t - mem[b].t; }).slice(0, k.length - 40).forEach(function (x) { delete mem[x]; }); } scrivi("jv_wc", mem); }, 800); }
    function avvolgi(n) {
      var f = L[n]; if (!f || f.__wc) return;
      var g = function () {
        var a = arguments, k = n + "|" + JSON.stringify(Array.prototype.slice.call(a)), c = mem[k], eta = c ? (Date.now() - c.t) / 1000 : 1e12;
        if (c && eta < TTL[n]) return Promise.resolve(c.v);
        var p = f.apply(null, a).then(function (r) { if (r && r.ok) { mem[k] = {t: Date.now(), v: r}; salva(); return r; } return c ? c.v : r; }, function (e) { if (c) return c.v; throw e; });
        if (c && eta < 6 * 3600) { return Promise.race([p, new Promise(function (ok2) { setTimeout(function () { ok2(c.v); }, 2500); })]); }
        return p;
      };
      g.__wc = 1; L[n] = g;
    }
    Object.keys(TTL).forEach(avvolgi);
    ["atlas_listino_aggiungi", "atlas_listino_togli"].forEach(function (n) { var f = L[n]; if (!f) return; L[n] = function () { Object.keys(mem).forEach(function (k) { if (k.indexOf("atlas_listino|") === 0) delete mem[k]; }); salva(); return f.apply(null, arguments); }; });
    JV.vivi = function () { Object.keys(TTL).forEach(avvolgi); };
    setTimeout(function () { JV.vivi(); if (!(JV.online || ponte())) return; try { if (L.atlas_notizie) L.atlas_notizie("principali"); if (L.atlas_listino) L.atlas_listino(); if (L.tel_meteo) L.tel_meteo(); } catch (e) {} }, 4000);
  })();

  /* ================= NEXUS: memoria e personalita' anche a PC spento (le modifiche partono quando il PC torna) ================= */
  (function () {
    function cl(n, d) { var r = leggi("jv_cl_" + n, null); return r && r.ok ? r : {ok: true, r: d}; }
    function salvaCl(n, r) { scrivi("jv_cl_" + n, r); try { var m = leggi("jv_mem", {p: "", s: ""}); if (n === "nexus_fatti" && Array.isArray(r.r)) { m.p = r.r.join(" "); scrivi("jv_mem", m); } } catch (e) {} }
    function copia() { if (!JV.online) return; try { var a = window.pywebview && window.pywebview.api; if (a && !JV.sempre.nexus_fatti) { a.nexus_fatti(); a.nexus_pers(); a.nexus_recenti(); } } catch (e) {} }
    JV.ganci.push(copia); setTimeout(copia, 6000);
    L.nexus_fatti = function () { return Promise.resolve(cl("nexus_fatti", [])); };
    L.nexus_recenti = function () { return Promise.resolve(cl("nexus_recenti", [])); };
    L.nexus_storia = function (q) { var r = cl("nexus_recenti", []); q = String(q || "").toLowerCase().trim(); var l = Array.isArray(r.r) ? r.r : []; if (q) l = l.filter(function (x) { return JSON.stringify(x).toLowerCase().indexOf(q) > -1; }); return Promise.resolve({ok: true, r: l}); };
    L.nexus_esporta = function () { return ko("Per esportare la cronologia serve il PC acceso."); };
    L.nexus_cancella = function () { return ko("Per cancellare la cronologia serve il PC acceso."); };
    L.nexus_pers = function () { var r = cl("nexus_pers", null); return Promise.resolve(r.r ? r : {ok: false, msg: "Apri prima Jarvis con il PC acceso: serve una volta per copiare la personalita'."}); };
    L.nexus_fatto_aggiungi = function (t) { t = String(t || "").trim().slice(0, 300); if (!t) return ko("Scrivi un fatto."); var r = cl("nexus_fatti", []); r.r = (r.r || []).concat([t]); salvaCl("nexus_fatti", r); JV.accoda("nexus_fatto_aggiungi", [t]); return Promise.resolve({ok: true, r: t}); };
    L.nexus_fatto_modifica = function (i, t) { var r = cl("nexus_fatti", []); i = parseInt(i, 10); if (!(i >= 0 && i < r.r.length)) return ko("Voce non trovata."); r.r[i] = String(t || "").slice(0, 300); salvaCl("nexus_fatti", r); JV.accoda("nexus_fatto_modifica", [i, String(t || "").slice(0, 300)]); return Promise.resolve({ok: true, r: true}); };
    L.nexus_fatto_togli = function (i) { var r = cl("nexus_fatti", []); i = parseInt(i, 10); if (!(i >= 0 && i < r.r.length)) return ko("Voce non trovata."); r.r.splice(i, 1); salvaCl("nexus_fatti", r); JV.accoda("nexus_fatto_togli", [i]); return Promise.resolve({ok: true, r: true}); };
    L.nexus_pers_salva = function (tono, lung, chiamami, extra, impara) {
      var r = cl("nexus_pers", null); if (!r.r) return ko("Apri prima Jarvis con il PC acceso."); var p = r.r.p || (r.r.p = {});
      p.tono = tono; p.lunghezza = lung; p.chiamami = chiamami; p.extra = extra; p.impara = impara === "no" ? "no" : "si"; scrivi("jv_cl_nexus_pers", r); JV.accoda("nexus_pers_salva", [tono, lung, chiamami, extra, impara || "si"]); return Promise.resolve({ok: true, r: p});
    };
  })();

  /* ================= IMPOSTAZIONI sul telefono: si salvano qui e partono al PC appena e' acceso ================= */
  (function () {
    function mescola() {
      var b = leggi("jv_set", {}), o = leggi("jv_set_loc", {}), r = Object.assign({}, b, o), k = chiavi();
      r.chiavi = Object.assign({}, b.chiavi || {}); Object.keys(k).forEach(function (x) { if (k[x]) r.chiavi[x] = true; });
      if (!r.nome && memoria().s) { var m = /Chiama l'utente ([^.]+)\./.exec(memoria().s); if (m) r.nome = m[1]; }
      return r;
    }
    L.impostazioni_leggi = function () { return Promise.resolve(mescola()); };
    L.impostazioni_salva = function (d) {
      d = d || {}; var o = leggi("jv_set_loc", {}), k = chiavi(), cambiato = false;
      Object.keys(d).forEach(function (n) {
        if (n === "chiavi") { Object.keys(d.chiavi || {}).forEach(function (x) { var v = String(d.chiavi[x] || "").trim(); if (v && v.indexOf(" ") < 0 && v.length < 300) { k[x] = v; cambiato = true; } }); }
        else if (n === "proxy_chiave" || n === "google_ical") { if (String(d[n] || "").trim()) o[n] = d[n]; }
        else o[n] = d[n];
      });
      if (cambiato) scrivi("jv_k", k);
      scrivi("jv_set_loc", o); if (JV.accoda) JV.accoda("impostazioni_salva", [d]);
      return Promise.resolve(mescola());
    };
  })();

  /* ================= AURORA: previsioni e contenuti dal telefono ================= */
  (function () {
    function pos() { return window.JVstrumenti ? window.JVstrumenti.posizione() : Promise.resolve(null); }
    L.aurora_previsioni = function () {
      var imp = mescola2(), citta = imp.citta;
      function da(lat, lon, nome) {
        var u = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon + "&timezone=auto&forecast_days=7&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max";
        return fetch(u).then(function (r) { return r.json(); }).then(function (j) {
          var d = j.daily, nomi = ["domenica", "lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato"], g = [];
          var W = {0: "Sereno", 1: "Prevalentemente sereno", 2: "Parzialmente nuvoloso", 3: "Coperto", 45: "Nebbia", 48: "Nebbia", 51: "Pioviggine", 53: "Pioviggine", 55: "Pioviggine", 61: "Pioggia leggera", 63: "Pioggia", 65: "Pioggia forte", 71: "Neve leggera", 73: "Neve", 75: "Neve forte", 80: "Rovesci", 81: "Rovesci", 82: "Rovesci violenti", 95: "Temporale", 96: "Temporale", 99: "Temporale"};
          for (var i = 0; i < d.time.length; i++) { var dt = new Date(d.time[i] + "T12:00"); g.push({data: d.time[i], giorno: i === 0 ? "Oggi" : i === 1 ? "Domani" : nomi[dt.getDay()] + " " + dt.getDate(), desc: W[d.weather_code[i]] || "Variabile", codice: d.weather_code[i], tmax: Math.round(d.temperature_2m_max[i]), tmin: Math.round(d.temperature_2m_min[i]), pioggia: d.precipitation_probability_max[i] || 0, vento: Math.round(d.wind_speed_10m_max[i])}); }
          var r = {citta: nome || "", giorni: g}; scrivi("jv_prev", r); return r;
        });
      }
      function dalGps() { return pos().then(function (p) { if (!p) throw new Error("nessuna posizione"); return da(p.lat, p.lon, "la tua posizione"); }); }
      var primo = citta ? fetch("https://geocoding-api.open-meteo.com/v1/search?count=1&language=it&name=" + encodeURIComponent(citta)).then(function (r) { return r.json(); }).then(function (j) { var x = (j.results || [])[0]; if (!x) throw new Error("citta"); return da(x.latitude, x.longitude, x.name); }) : dalGps();
      return primo.catch(function () { return dalGps(); }).catch(function () { var c = leggi("jv_prev", null); if (c) return c; throw new Error("Il meteo richiede internet."); });
    };
    function mescola2() { return Object.assign({}, leggi("jv_set", {}), leggi("jv_set_loc", {})); }
    L.aurora_config = function () { return Promise.resolve(leggi("jv_aur_cfg", null) || {sezioni: [{id: "meteo", m: true, s: true}, {id: "notizie", m: true, s: false}, {id: "mercati", m: false, s: true}], orari: [], notizie_n: 3}); };
    L.aurora_config_salva = function (c) { scrivi("jv_aur_cfg", c); if (JV.accoda) JV.accoda("aurora_config_salva", [c]); return Promise.resolve(c); };
  })();

  /* ================= BABEL: interprete a voce (usa il microfono e la voce del telefono) ================= */
  (function () {
    var st = leggi("jv_interp", {attivo: false, lingua: "inglese"});
    JV.interprete = st;
    L.babel_interprete_stato = function () { return ok({attivo: !!st.attivo, lingua: st.lingua}); };
    L.babel_interprete_avvia = function (lingua) {
      lingua = String(lingua || "inglese").toLowerCase(); if (!D.LINGUE[lingua] || lingua === "italiano") return ko("Scegli una lingua diversa dall'italiano.");
      st.attivo = true; st.lingua = lingua; scrivi("jv_interp", st);
      if (window.JVvoce && window.JVvoce.avviaAscolto) window.JVvoce.avviaAscolto();
      return ok({attivo: true, lingua: lingua});
    };
    L.babel_interprete_ferma = function () { st.attivo = false; scrivi("jv_interp", st); return ok({attivo: false, lingua: st.lingua}); };
    /* chiamata dal microfono: traduce la frase e la dice nella lingua scelta */
    JV.interpreta = function (frase) {
      return bTraduci(frase, st.lingua, "italiano").then(function (r) {
        var x = r.tradotto || ""; di(frase + " → " + x);
        if (window.JVvoce && x) window.JVvoce.diIn(x, (r.voce || "").replace(/-[A-Za-z]+Neural$/, ""));
      }, function (e) { di((e && e.message) || "Non riesco a tradurre adesso."); });
    };
  })();

  /* ================= IRIS, HERMES: l'ultima copia salvata quando il PC e' spento ================= */
  ["iris_stato", "iris_chat", "iris_storia", "hermes_inviate"].forEach(function (n) {
    L[n] = function () { return Promise.resolve(leggi("jv_cl_" + n, {ok: false, msg: "Questi dati arrivano dal PC: li salvo sul telefono la prossima volta che Jarvis e' acceso."})); };
  });

  /* ================= AGENDA e NOTE: gesti e riassunti anche a PC spento ================= */
  (function () {
    function agd() { return leggi("jv_agd", null) || {promemoria: [], anticipo: 10, outlook: false, conflitti: [], carico: {}, avvisi_conflitti: true}; }
    function mod(id, f, nome, args) {
      var d = agd(), l = d.promemoria || [], tr = false;
      d.promemoria = f(l, function () { tr = true; }); if (!tr) return ko("Promemoria non trovato.");
      scrivi("jv_agd", d); if (JV.accoda) JV.accoda(nome, args); return Promise.resolve({ok: true, dati: d});
    }
    L.agenda_completa = function (id) { return mod(id, function (l, t) { l.forEach(function (v) { if (v.id === id) { v.fatto = true; t(); } }); return l; }, "agenda_completa", [id]); };
    L.agenda_elimina = function (id) { return mod(id, function (l, t) { return l.filter(function (v) { if (v.id === id) { t(); return false; } return true; }); }, "agenda_elimina", [id]); };
    L.agenda_posticipa = function (id, min) {
      min = parseInt(min, 10) || 10;
      return mod(id, function (l, t) { l.forEach(function (v) { if (v.id === id) { var d = new Date(Date.now() + min * 60000), p = function (n) { return (n < 10 ? "0" : "") + n; };
        v.quando = d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate()) + "T" + p(d.getHours()) + ":" + p(d.getMinutes()) + ":00"; v.avvisato = false; t(); } }); return l; }, "agenda_posticipa", [id, min]);
    };
    L.codex_ai_riassumi = function (id) {
      if (!haAI()) return ko("Sul telefono mancano le chiavi dell'intelligenza: in Impostazioni premi \"Copia le chiavi dal PC\".");
      return L.codex_dati().then(function (r) {
        var d = r && r.r ? r.r : r, n = ((d && d.note) || []).filter(function (x) { return String(x.id) === String(id); })[0];
        if (!n) return {ok: false, msg: "Nota non trovata."};
        return chiedi([{role: "system", content: "Riassumi in italiano la nota seguente in 2-4 frasi o punti brevi. Usa solo cio' che c'e' scritto."}, {role: "user", content: lim((n.titolo || "") + "\n" + (n.testo || ""), 6000)}], 400, false)
          .then(function (t) { return t ? {ok: true, r: String(t).replace(/[*#`]/g, "").trim()} : {ok: false, msg: "Nessuna intelligenza disponibile adesso."}; });
      });
    };
  })();
})();
