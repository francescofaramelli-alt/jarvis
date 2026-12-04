/* VOCE sul telefono: "Hey Jarvis" e poi si parla; Jarvis risponde a voce. Usa il riconoscimento e la voce del telefono (gratis, nessuna chiave). */
(function () {
  "use strict";
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition, LS = window.localStorage;
  function leggi(k, d) { try { var v = LS.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } }
  function scrivi(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function $(i) { return document.getElementById(i); }
  function avviso(t) { if (window.jarvisEvento) try { window.jarvisEvento({tipo: "avviso", titolo: "Voce", testo: t}); } catch (e) {} }
  function vocePiace() { var b = $("voce"); return !b || /SI/i.test(b.textContent || "SI"); }

  var rec = null, attivo = false, mani = leggi("jv_ascolto", false), una = false, conv = false, sessione = 0, parla = false, bMic, bAsc, riavvii = 0, ultimaRisposta = 0, avvio = false;
  var SESSIONE_MS = 90000, DOPO_RISPOSTA_MS = 60000;

  /* ---------- Jarvis parla ---------- */
  var voci = [];
  function caricaVoci() { voci = window.speechSynthesis ? speechSynthesis.getVoices() : []; }
  if (window.speechSynthesis) { caricaVoci(); speechSynthesis.onvoiceschanged = caricaVoci; }
  function sceltaVoce(lang) {
    var p = String(lang || "it").slice(0, 2).toLowerCase();
    var l = voci.filter(function (v) { return String(v.lang).toLowerCase().indexOf(p) === 0; });
    return l.filter(function (v) { return /natural|online|neural|google/i.test(v.name); })[0] || l[0] || null;
  }
  function pulisci(t, senzaLessico) { var s = String(t || "").replace(/https?:\/\/\S+/g, "").replace(/[*_#`>|]/g, " ").replace(/\s+/g, " ").trim(); if (!senzaLessico) LESSICO.forEach(function (x) { s = s.replace(x[0], x[1]); }); return s; }
  /* come si leggono davvero le parole inglesi piu' comuni, e i passaggi interi in inglese con voce inglese */
  var LESSICO = [[/\bhey\b/gi, "ei"], [/\bspotify\b/gi, "Spotifài"], [/\bwhats ?app\b/gi, "Uotsàp"], [/\boutlook\b/gi, "Àutluk"], [/\bgmail\b/gi, "Gimeil"], [/\be-?mail\b/gi, "imeil"],
    [/\byoutube\b/gi, "Iutùb"], [/\bgoogle\b/gi, "Gùgol"], [/\bexcel\b/gi, "Eccel"], [/\bword\b/gi, "Uord"], [/\bwi-?fi\b/gi, "Uaifai"], [/\bbluetooth\b/gi, "Blutùf"],
    [/\bdownload\b/gi, "daunlòd"], [/\bonline\b/gi, "onlàin"], [/\boffline\b/gi, "offlàin"], [/\bpdf\b/gi, "pi di èffe"], [/\bjarvis\b/gi, "Giàrvis"], [/\bplaylist\b/gi, "plèilist"],
    [/\bgithub\b/gi, "Ghitàb"], [/\bnetflix\b/gi, "Nèt-flix"], [/\bbackup\b/gi, "bècap"], [/\bsmartphone\b/gi, "smartfon"]];
  var ENG = {}; ("the you your and of to for with not this that what when where why how love baby night day time heart world life hello good bad never always just like dont don't cant can't will let know say feel down back home girl boy man light dream dreams fire rain sun moon sky blue black white red rock roll song music play take make get got want need then than does did have has had they she them him her our their his girls boys people money city town street road river sea ocean mountain angel devil god queen king lady shine shining stand stay sleep cry crying dance dancing under over again away forever tonight tomorrow yesterday summer winter lights wild free fly flying give gonna wanna gotta going up oh yeah everybody everything nothing something without together alone only every after before think wish hope hold run running walk walking long short big little small old new young dark paradise stone thunder storm hurricane killer beat sweet sugar honey crazy lonely loving living being feeling heaven hell mine is are was were am be been").split(" ").forEach(function (w) { ENG[w] = 1; });
  function segmenta(t) {
    var par = t.match(/\S+\s*/g) || [t], out = [], i = 0, cur = "";
    function ing(k) { return !!ENG[String(par[k]).toLowerCase().replace(/[^a-z']/g, "")]; }
    while (i < par.length) {
      if (ing(i)) { var j = i; while (j < par.length && (ing(j) || (j > i && /^[A-Z][a-z']+[,.!?]?\s*$/.test(par[j]) && j + 1 < par.length && ing(j + 1)))) j++;
        if (j - i >= 2) { if (cur.trim()) out.push({t: cur.trim(), l: "it-IT"}); cur = ""; out.push({t: par.slice(i, j).join("").trim(), l: "en-GB"}); i = j; continue; } }
      cur += par[i]; i++;
    }
    if (cur.trim()) out.push({t: cur.trim(), l: "it-IT"}); return out.length ? out : [{t: t, l: "it-IT"}];
  }
  function pezzi(t) {
    var frasi = t.match(/[^.!?;:\n]+[.!?;:]?/g) || [t], out = [], cur = "";
    frasi.forEach(function (f) { if ((cur + f).length > 180 && cur) { out.push(cur); cur = f; } else cur += f; });
    if (cur.trim()) out.push(cur); return out;
  }
  function pausaAscolto() { if (rec && attivo) { try { rec.abort(); } catch (e) {} } }
  function dilla(t, lang, dopo) {
    if ((!lang || /^it/i.test(lang)) && Date.now() - pcVoceKo > 60000 && window.isSecureContext && navigator.onLine !== false) { zitto(); dillaPC(t, dopo); return; }
    dillaLocale(t, lang, dopo);
  }
  function dillaLocale(t, lang, dopo) {
    if (!window.speechSynthesis) { if (dopo) dopo(); return; }
    var segs = lang && !/^it/i.test(lang) ? [{t: pulisci(t, true), l: lang}] : segmenta(pulisci(t));
    var lista = []; segs.forEach(function (s) { if (s.t) pezzi(s.t).forEach(function (p) { lista.push({t: p.trim(), l: s.l}); }); });
    if (!lista.length) { if (dopo) dopo(); return; }
    speechSynthesis.cancel(); pausaAscolto(); parla = true;
    lista.forEach(function (p, i) {
      var u = new SpeechSynthesisUtterance(p.t); u.lang = p.l; u.rate = p.l === "en-GB" || p.l === "en-US" ? 1 : 1.03; var v = sceltaVoce(p.l); if (v) u.voice = v;
      if (i === lista.length - 1) u.onend = u.onerror = function () { fineParlato(dopo); };
      speechSynthesis.speak(u);
    });
  }
  var audioPC = null, pcVoceKo = 0, genPC = 0, pcAvv = false;
  function zitto() { genPC++; if (audioPC) { try { audioPC.pause(); } catch (e) {} audioPC = null; } if (window.speechSynthesis) speechSynthesis.cancel(); parla = false; }
  function fineParlato(dopo) { parla = false; ultimaRisposta = Date.now(); if (sessione) sessione = Date.now() + DOPO_RISPOSTA_MS; if (dopo) dopo(); riprendi(); }
  /* la voce scelta sul PC (es. Diego): il PC prepara l'audio, il telefono lo riproduce; se non si puo' uso la voce del telefono */
  function dillaPC(t, dopo) {
    var testo = pulisci(t, true); if (!testo) { if (dopo) dopo(); return true; }
    var chunks = (function () { var fr = testo.match(/[^.!?\n]+[.!?]*/g) || [testo], out = [], cur = ""; fr.forEach(function (f) { if (cur && (cur + f).length > 380) { out.push(cur.trim()); cur = f; } else cur += (cur ? " " : "") + f.trim(); }); if (cur.trim()) out.push(cur.trim()); return out; })(), mio = ++genPC;
    parla = true; pausaAscolto();
    var prom = chunks.map(function (c) {
      return fetch("/tts", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({testo: c})}).then(function (r) {
        if (!r.ok || !/audio/.test(r.headers.get("Content-Type") || "")) throw new Error("no");
        return r.blob();
      });
    });
    function suona(i) {
      if (mio !== genPC) return;
      if (i >= prom.length) { fineParlato(dopo); return; }
      prom[i].then(function (b) {
        if (mio !== genPC) return;
        var a = new Audio(URL.createObjectURL(b)); audioPC = a;
        a.onended = function () { URL.revokeObjectURL(a.src); suona(i + 1); };
        a.onerror = function () { suona(i + 1); };
        var pr = a.play(); if (pr && pr.catch) pr.catch(function () { if (mio === genPC) { pcVoceKo = Date.now(); parla = false; dillaLocale(t, null, dopo); } });
      }).catch(function () { if (mio !== genPC) return; pcVoceKo = Date.now(); if (!pcAvv) { pcAvv = true; avviso("La voce del PC non e' arrivata: uso quella del telefono."); } if (i === 0) { parla = false; dillaLocale(t, null, dopo); } else suona(i + 1); });
    }
    suona(0); return true;
  }

  /* ---------- parole di attivazione ---------- */
  var WAKE = /\b(?:(?:hey|hei|ehi|ei|ok|okay|ciao)[\s,]+)?(?:jarvis|jarviss|jarves|giarvis|garvis|gervis|darvis|yarvis|jervis)\b[\s,.:;!?-]*/i;
  function manda(t) {
    t = String(t || "").trim(); if (!t) return;
    var c = $("testo"), b = $("invia"); if (c) c.value = t; if (b) b.click();
    if (sessione) sessione = Date.now() + SESSIONE_MS;
  }
  function elabora(t) {
    var JVx = window.JV || {};
    if (JVx.interprete && JVx.interprete.attivo) {
      if (/\b(fine|basta|spegni|ferma|chiudi|stop)\b.{0,12}\binterprete\b/i.test(t)) { if (JVx.locale && JVx.locale.babel_interprete_ferma) JVx.locale.babel_interprete_ferma(); dilla("Interprete spento."); return; }
      if (JVx.interpreta) { JVx.interpreta(t); return; }
    }
    if (una) { una = false; manda(t); return; }
    var m = WAKE.exec(t);
    if (m) {
      sessione = Date.now() + SESSIONE_MS;
      var resto = (t.slice(0, m.index) + " " + t.slice(m.index + m[0].length)).trim();
      if (resto.length > 1) manda(resto); else dilla("Dimmi.");
      aggiorna(); return;
    }
    if (sessione && Date.now() < sessione) { manda(t); return; }
  }

  /* ---------- ascolto offline: il telefono registra, il PC (Vosk) trascrive ---------- */
  var pcPronto = null, pcProva = null;   /* pcPronto: null = non so ancora, true/false dopo il controllo */
  function controllaPC() {
    if (pcProva) return pcProva;
    pcProva = fetch("/stt", {method: "POST", body: new Uint8Array(0), headers: {"Content-Type": "application/octet-stream"}}).then(function (r) { return r.json(); }).then(function (j) { pcPronto = !!(j && j.pronto); }).catch(function () { pcPronto = false; });
    return pcProva;
  }
  function RecPC() {
    var me = this, ctx = null, flusso = null, nodo = null, fermo = false, buf = [], voce = false, silenzio = 0, tVoce = 0, rumore = 0.012, attesa = false;
    me.lang = "it-IT"; me.interimResults = false; me.continuous = true; me.maxAlternatives = 1;
    function giu(f32, sr) {
      var rapp = sr / 16000, n = Math.floor(f32.length / rapp), o = new Int16Array(n);
      for (var i = 0; i < n; i++) { var a = Math.floor(i * rapp), b = Math.min(f32.length, Math.floor((i + 1) * rapp)), s = 0, k = a; for (; k < b; k++) s += f32[k]; var v = s / Math.max(1, b - a); o[i] = Math.max(-1, Math.min(1, v)) * 32767; }
      return o;
    }
    function invia(pezzi, sr, chiudi) {
      var tot = 0; pezzi.forEach(function (p) { tot += p.length; });
      var tutto = new Float32Array(tot), x = 0; pezzi.forEach(function (p) { tutto.set(p, x); x += p.length; });
      var pk = 0; for (var q = 0; q < tutto.length; q++) { var av = Math.abs(tutto[q]); if (av > pk) pk = av; }
      if (pk > 0.01 && pk < 0.6) { var g = Math.min(8, 0.8 / pk); for (var q2 = 0; q2 < tutto.length; q2++) tutto[q2] *= g; }   /* voce bassa: alzo il volume prima del riconoscimento */
      var pcm = giu(tutto, sr);
      if (pcm.length < 16000 * 0.3) { attesa = false; if (chiudi) me.abort(); return; }
      fetch("/stt", {method: "POST", body: pcm.buffer, headers: {"Content-Type": "application/octet-stream"}}).then(function (r) { return r.json(); }).then(function (j) {
        if (j && j.pronto && !j.t) { avviso("Non ho capito, riprova."); }
        if (j && j.t && me.onresult) me.onresult({resultIndex: 0, results: [Object.assign([{transcript: j.t}], {isFinal: true})]});
        if (!(j && j.pronto)) pcPronto = false;
        attesa = false; if (chiudi) me.abort();
      }).catch(function () { pcPronto = false; attesa = false; if (chiudi) me.abort(); });
    }
    me.start = function () {
      fermo = false; clearTimeout(RecPC.chiudi);
      var riusa = RecPC.st && RecPC.st.getTracks().some(function (t) { return t.readyState === "live"; }) ? Promise.resolve(RecPC.st) : navigator.mediaDevices.getUserMedia({audio: {echoCancellation: true, noiseSuppression: true}});
      riusa.then(function (st) {
        RecPC.st = st;
        if (fermo) return;
        flusso = st; var AC = window.AudioContext || window.webkitAudioContext; ctx = new AC();
        var src = ctx.createMediaStreamSource(st); nodo = ctx.createScriptProcessor(4096, 1, 1);
        var sr = ctx.sampleRate, inizio = Date.now(), calib = [], prima = [], ref = RecPC.rumore || 0; try { if (ctx.state === 'suspended') ctx.resume(); } catch (e) {}
        nodo.onaudioprocess = function (e) {
          if (fermo || attesa) return;
          var d = new Float32Array(e.inputBuffer.getChannelData(0)), s = 0; for (var i = 0; i < d.length; i++) s += d[i] * d[i];
          var rms = Math.sqrt(s / d.length);
          if (Date.now() - inizio < 250 && !ref) { calib.push(rms); rumore = Math.max(0.006, Math.min(0.02, (Math.min.apply(null, calib) + 0.002) * 3)); RecPC.rumore = rumore; prima.push(d); return; }
          if (ref) rumore = ref;
          if (rms > rumore || (voce && rms > rumore * 0.6)) { if (!voce) { voce = true; tVoce = Date.now(); buf = prima.slice(-2); if (window.__jvLivello) window.__jvLivello(true); } silenzio = 0; buf.push(d); }
          else if (voce) { buf.push(d); silenzio += d.length / sr; if (silenzio > 0.55 || Date.now() - tVoce > 14000) { var b = buf; buf = []; voce = false; silenzio = 0; if (!me.continuous) attesa = true; invia(b, sr, !me.continuous); } }
          else { prima.push(d); if (prima.length > 3) prima.shift(); }
        };
        src.connect(nodo); nodo.connect(ctx.destination);
        if (me.onstart) me.onstart();
      }).catch(function (e) { if (me.onerror) me.onerror({error: "not-allowed"}); if (me.onend) me.onend(); });
    };
    me.abort = me.stop = function () {
      if (fermo) return; fermo = true;
      try { if (nodo) nodo.disconnect(); } catch (e) {} try { if (ctx) ctx.close(); } catch (e) {}
      /* il microfono resta aperto qualche secondo: la ripartenza dopo una risposta e' immediata */
      clearTimeout(RecPC.chiudi); RecPC.chiudi = setTimeout(function () { try { if (RecPC.st) RecPC.st.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} RecPC.st = null; }, 25000);
      nodo = flusso = ctx = null; buf = []; voce = false; if (me.onend) me.onend();
    };
  }

  /* ---------- ascolto ---------- */
  function parti() {
    if (pcPronto === null && !avvio) { avvio = true; controllaPC().then(function () { avvio = false; parti(); }); return; }
    var usaPC = pcPronto === true && navigator.mediaDevices && window.isSecureContext;
    if (!SR && !usaPC) { avviso("Questo telefono non ha il riconoscimento vocale nel browser: usa Chrome."); return; }
    if (!window.isSecureContext) { avviso("Il microfono funziona solo con l'indirizzo sicuro (https) di Jarvis."); return; }
    if (attivo || parla || avvio) return;
    avvio = true;
    rec = usaPC ? new RecPC() : new SR(); rec.lang = "it-IT"; rec.interimResults = true; rec.continuous = !una; rec.maxAlternatives = 1;
    rec.onstart = function () { avvio = false; attivo = true; aggiorna(); };
    rec.onresult = function (e) {
      riavvii = 0; var campo = $("testo");
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var r = e.results[i], s = r[0].transcript;
        if (r.isFinal) { if (campo) campo.value = ""; elabora(s); }
        else if (campo && (una || sessione > Date.now())) campo.value = s;
      }
    };
    rec.onerror = function (e) {
      var er = e && e.error;
      if (er === "not-allowed" || er === "service-not-allowed") { mani = false; una = false; scrivi("jv_ascolto", false); avviso("Consenti il microfono a Jarvis nelle impostazioni del browser."); }
      else if (er === "network") avviso("Il riconoscimento vocale ha bisogno di internet.");
    };
    rec.onend = function () { avvio = false; attivo = false; aggiorna(); if (!parla) setTimeout(riprendi, riavvii++ > 6 ? 3000 : 250); };
    try { rec.start(); } catch (e) { attivo = false; avvio = false; }
  }
  function riprendi() { if (conv && sessione && Date.now() > sessione) { conv = false; sessione = 0; aggiorna(); } if ((mani || una || conv) && !attivo && !parla && !document.hidden) parti(); }
  function ferma() { mani = false; una = false; conv = false; scrivi("jv_ascolto", false); sessione = 0; try { if (rec) rec.abort(); } catch (e) {} zitto(); aggiorna(); }

  /* ---------- bottoni ---------- */
  function aggiorna() {
    if (conv && sessione && Date.now() > sessione) { conv = false; sessione = 0; try { if (rec) rec.abort(); } catch (e) {} }
    if (bMic) { var on = (una || conv) && (attivo || parla); bMic.textContent = on ? (parla ? "PARLO…" : "ASCOLTO…") : "MIC"; bMic.style.background = on ? "#7a1d1d" : ""; }
    if (bAsc) {
      var inSes = sessione && Date.now() < sessione;
      bAsc.textContent = mani ? (inSes ? "HEY: ATTIVO" : "HEY: SI") : "HEY: NO"; bAsc.classList.toggle("spento", !mani);
    }
  }
  function costruisci() {
    var inv = $("invia"); if (!inv || bMic) return;
    bMic = document.createElement("button"); bMic.id = "mic-tel"; bMic.type = "button"; bMic.textContent = "MIC"; bMic.setAttribute("aria-label", "Parla a Jarvis");
    bMic.className = inv.className; bMic.style.cssText = "margin-right:6px;min-width:64px";
    bMic.addEventListener("click", function () {
      if (conv || una) { conv = false; una = false; sessione = 0; try { if (rec) rec.abort(); } catch (e) {} zitto(); aggiorna(); return; }
      /* un tocco apre la conversazione: Jarvis resta in ascolto dopo ogni risposta, senza altri tocchi, finche' non taci per un minuto */
      zitto(); conv = true; sessione = Date.now() + SESSIONE_MS; riavvii = 0; try { if (rec) rec.abort(); } catch (e) {} setTimeout(parti, 150);
    });
    inv.parentNode.insertBefore(bMic, inv);
    var voce = $("voce");
    if (voce && voce.parentNode) {
      bAsc = document.createElement("button"); bAsc.id = "conv-tel"; bAsc.type = "button"; bAsc.className = voce.className;
      bAsc.addEventListener("click", function () {
        mani = !mani; scrivi("jv_ascolto", mani); riavvii = 0;
        if (mani) { sessione = 0; parti(); dilla("Va bene, dimmi Hey Jarvis quando vuoi."); } else { sessione = 0; try { if (rec) rec.abort(); } catch (e) {} }
        aggiorna();
      });
      voce.parentNode.insertBefore(bAsc, voce.nextSibling);
    }
    var st = $("stop"); if (st) st.addEventListener("click", zitto);
    aggiorna(); setInterval(aggiorna, 5000);
  }

  /* ---------- aggancio alle risposte di Jarvis ---------- */
  function aggancia() {
    var orig = window.jarvisEvento; if (typeof orig !== "function" || orig.__voce) return false;
    var nuovo = function (e) {
      var r = orig.apply(this, arguments);
      if (e && e.tipo === "jarvis" && e.testo) {
        if (window.JV && window.JV.interprete && window.JV.interprete.attivo) return r;   /* l'interprete parla da solo */
        if (vocePiace()) dilla(e.testo);
        else if (sessione) sessione = Date.now() + DOPO_RISPOSTA_MS;
      }
      return r;
    };
    nuovo.__voce = true; window.jarvisEvento = nuovo; return true;
  }
  function stile() {
    var s = document.createElement("style");
    s.textContent = "@media (max-width:900px){#barra{flex-wrap:wrap!important;justify-content:center}#barra .az{flex:1 1 100%!important;flex-wrap:wrap!important;min-width:0}" +
      "#barra .az button{flex:1 1 28%!important;min-width:0;padding:0 4px!important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#conv-tel{flex:1 1 100%!important}}";
    document.head.appendChild(s);
  }
  function inizia() {
    stile(); costruisci();
    var n = 0, t = setInterval(function () { if (aggancia() || ++n > 40) clearInterval(t); }, 250);
    document.addEventListener("visibilitychange", function () { if (document.hidden) { try { if (rec) rec.abort(); } catch (e) {} } else riprendi(); });
    if (mani) setTimeout(parti, 800);
  }
  window.JVvoce = {di: function (t) { dilla(t, "it-IT"); }, diIn: function (t, lang) { dilla(t, lang || "en-GB"); }, ascolta: function () { una = true; parti(); }, ferma: ferma,
    avviaAscolto: function () { mani = true; scrivi("jv_ascolto", true); parti(); aggiorna(); }};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", inizia); else inizia();
})();
