/* Jarvis sul telefono: collegamento al PC + modalita' senza PC.
   - col PC acceso tutto passa dal PC;
   - a PC spento restano note, liste e comandi: si salvano sul telefono e si sincronizzano appena il PC torna. */
(function () {
  "use strict";
  window.__REMOTO = true;
  var LS = window.localStorage;
  function leggi(k, d) { try { var v = LS.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function scrivi(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) {} }
  var JV = window.JV = {online: true, coda: leggi("jv_coda", []), sincro: false, sempre: {}, ganci: [], extra: null, disegna: function () { disegna(); }};
  var codice = leggi("jv_codex", null);   // copia locale di note e liste
  var elenco = leggi("jv_lista", []); if (!Array.isArray(elenco)) elenco = [];

  /* ---------- avviso in alto ---------- */
  var fascia = null;
  function disegna() {
    if (!document.body) return;
    if (!fascia) {
      fascia = document.createElement("div"); fascia.setAttribute("role", "status"); fascia.setAttribute("aria-live", "polite");
      fascia.style.cssText = "position:fixed;left:0;right:0;top:0;z-index:99998;text-align:center;font:600 12px sans-serif;letter-spacing:1.5px;padding:max(6px,env(safe-area-inset-top)) 10px 6px;color:#02070d;display:none";
      document.body.appendChild(fascia);
    }
    var n = JV.coda.length + (JV.extra ? JV.extra() : 0);
    if (JV.sincro) { fascia.style.background = "#5fe3ff"; fascia.textContent = "SINCRONIZZO CON IL PC..."; fascia.style.display = "block"; }
    else if (!JV.online) { fascia.style.background = "#ffb347"; fascia.textContent = "PC NON RAGGIUNGIBILE · MODALITA' TELEFONO" + (n ? " · " + n + (n === 1 ? " MODIFICA" : " MODIFICHE") + " DA SINCRONIZZARE" : ""); fascia.style.display = "block"; }
    else if (n) { fascia.style.background = "#ffb347"; fascia.textContent = n + " MODIFICHE IN ATTESA DI SINCRONIZZARE"; fascia.style.display = "block"; }
    else fascia.style.display = "none";
    document.documentElement.style.setProperty("--bn", fascia.style.display === "none" ? "0px" : fascia.offsetHeight + "px");
  }
  function avviso(t, s) { if (window.jarvisEvento) window.jarvisEvento({tipo: "avviso", titolo: t, testo: s || "TELEFONO"}); }
  function salvaCoda() { scrivi("jv_coda", JV.coda); disegna(); }

  /* ---------- rete ---------- */
  function conTempo(url, opz, ms) {
    var c = window.AbortController ? new AbortController() : null, t = c ? setTimeout(function () { c.abort(); }, ms) : null;
    opz = opz || {}; if (c) opz.signal = c.signal;
    return fetch(url, opz).then(function (r) { if (t) clearTimeout(t); return r; }, function (e) { if (t) clearTimeout(t); throw e; });
  }
  function sonda() {
    return conTempo("/ping", {cache: "no-store"}, 4500).then(function (r) { return r.ok; }, function () { return false; }).then(function (ok) { imposta(ok); if (ok && JV.extra && JV.extra() > 0) (JV.ganci || []).forEach(function (f) { try { f(); } catch (e) {} }); return ok; });
  }
  function imposta(ok) {
    var prima = JV.online; JV.online = ok; disegna();
    if (ok && !prima) { avviso("PC di nuovo raggiungibile", "TELEFONO"); sincronizza(); }
    if (!ok && prima) avviso("PC non raggiungibile", "uso le note e gli strumenti del telefono");
  }
  setInterval(function () { sonda(); }, 12000);
  window.addEventListener("online", function () { sonda(); });
  window.addEventListener("offline", function () { imposta(false); });
  document.addEventListener("visibilitychange", function () { if (!document.hidden) sonda(); });

  /* ---------- sincronizzazione ---------- */
  function sincronizza() {
    (JV.ganci || []).forEach(function (f) { try { f(); } catch (e) {} });
    if (JV.sincro || !JV.coda.length) { if (!JV.coda.length) aggiornaDaPc(); return; }
    JV.sincro = true; disegna();
    var invio = JV.coda.slice();
    conTempo("/sync", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({ops: invio})}, 30000)
      .then(function (r) { if (r.status === 401) { location.href = "/"; throw 0; } if (!r.ok) throw new TypeError("server"); return r.json(); })
      .then(function (j) {
        var fatte = {}; (j.fatte || []).forEach(function (q) { fatte[q] = 1; });
        JV.coda = JV.coda.filter(function (o) { return !fatte[o.q]; }); salvaCoda();
        JV.sincro = false; disegna();
        if (!JV.coda.length) { avviso("Sincronizzato col PC", invio.length + (invio.length === 1 ? " modifica" : " modifiche")); aggiornaDaPc(); }
        else avviso("Sincronizzazione incompleta", JV.coda.length + " modifiche rimaste in coda");
      })
      .catch(function () { JV.sincro = false; disegna(); });
  }
  function aggiornaDaPc() {
    conTempo("/api/codex_dati", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}, 8000).then(function (r) { return r.json(); }).then(function (j) {
      if (j && j.r) { codice = j.r; scrivi("jv_codex", codice); if (window.jarvisEvento) window.jarvisEvento(Object.assign({tipo: "codex"}, codice)); }
    }).catch(function () {});
  }

  /* ---------- note e liste in locale ---------- */
  var REP = [
    ["surgelati", /surgelat|gelat|bastoncini/], ["casa e igiene", /carta|detersiv|sapone|shampoo|dentifric|spazzolin|pulizi|bagnoschiuma|deodorant|scottex|igienic|candeggin|spugn|lampadin|batterie/],
    ["bevande", /acqua|vino|birra|succo|coca|aranciata|bibit|spumante|tisana|energy|chinotto|limonata/],
    ["ortofrutta", /\bmel[ae]\b|\bper[ae]\b|banan|aranc|limon|insalat|pomodor|zucchin|carot|patat|cipoll|aglio|spinac|verdur|frutta|funghi|melanzan|peperon|finocch|basilic|prezzemol|\buva\b|fragol|kiwi|avocado|cetriol|sedano|broccol|cavol|zucca|rucola|lattuga/],
    ["latticini e uova", /latte|yogurt|formaggi|mozzarell|parmigian|burro|\buov|panna|ricotta|grana|pecorin|mascarpone|stracchino|scamorza|gorgonzola/],
    ["carne e pesce", /pollo|manzo|maiale|salsicc|prosciutt|salame|bresaola|pesce|salmone|gamber|\bcarne\b|hamburger|bistecc|mortadella|speck|merluzz|orata|cozze|vitello|tacchino|wurstel/],
    ["panetteria", /\bpane\b|focaccia|grissini|cornett|brioche|piadin|taralli|panini|pancarr|pizza/],
    ["dispensa", /pasta|\bris[oi]\b|farina|zucchero|\bsale\b|\bolio\b|aceto|biscott|cereali|caff|legumi|fagioli|ceci|lenticch|passata|pelati|scatolett|marmellat|nutella|miele|\bsugo|spezie|cracker|patatine|cioccolat|merendin|tonno|conserve|noci|mandorle|snack|maionese|ketchup/]];
  function reparto(t) { t = (t || "").toLowerCase(); for (var i = 0; i < REP.length; i++) if (REP[i][1].test(t)) return REP[i][0]; return "altro"; }
  function nid() { return "p" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6); }
  function ora() { var d = new Date(), z = function (n) { return (n < 10 ? "0" : "") + n; }; return d.getFullYear() + "-" + z(d.getMonth() + 1) + "-" + z(d.getDate()) + "T" + z(d.getHours()) + ":" + z(d.getMinutes()); }
  function stato() { if (!codice) codice = {note: [], liste: {}, reparti: ["ortofrutta", "panetteria", "latticini e uova", "carne e pesce", "dispensa", "bevande", "surgelati", "casa e igiene", "altro"], cestino_n: 0}; return codice; }
  function fine() { scrivi("jv_codex", codice); if (window.jarvisEvento) window.jarvisEvento(Object.assign({tipo: "codex"}, codice)); }
  function ordinaNote(c) { c.note.sort(function (a, b) { return (b.fissata ? 1 : 0) - (a.fissata ? 1 : 0) || String(b.mod || b.data || "").localeCompare(String(a.mod || a.data || "")); }); }
  function accoda(n, a) { JV.coda.push({q: nid(), n: n, a: a, t: Date.now()}); salvaCoda(); }
  function ok(r) { return Promise.resolve({ok: true, r: r === undefined ? null : r}); }
  function ko(m) { return Promise.resolve({ok: false, msg: m}); }
  function lista(c, nome) { return c.liste[nome] || (c.liste[nome] = []); }
  function trova(el, id) { for (var i = 0; i < el.length; i++) if (el[i].id === id) return el[i]; return null; }

  var LOCALE = {
    codex_dati: function () { return Promise.resolve(stato()); },
    codex_tutto: function () { return ok(stato()); },
    codex_alterna: function (l, id) { var c = stato(), v = trova(lista(c, l), id); if (!v) return ok(); v.fatto = !v.fatto; accoda("codex_fatto", [l, id, v.fatto]); fine(); return ok(); },
    codex_rimuovi: function (l, id) { var c = stato(); c.liste[l] = lista(c, l).filter(function (x) { return x.id !== id; }); accoda("codex_rimuovi", [l, id]); fine(); return ok(); },
    codex_aggiungi: function (l, t) { return LOCALE.codex_aggiungi_ex(l, t, "", ""); },
    codex_aggiungi_ex: function (l, t, q, s) {
      var c = stato(); l = String(l || "spesa").trim().toLowerCase().slice(0, 40) || "spesa"; t = String(t || "").trim().slice(0, 200);
      if (!t) return ok([]); var el = lista(c, l);
      if (el.some(function (x) { return !x.fatto && x.testo.toLowerCase() === t.toLowerCase(); })) return ok([]);
      var id = nid(), v = {id: id, testo: t, fatto: false}; if (q) v.qta = String(q).slice(0, 20); if (s) v.scad = String(s).slice(0, 10); if (l === "spesa") v.rep = reparto(t);
      el.push(v); accoda("codex_aggiungi_ex", [l, t, q || "", s || "", id]); fine(); return ok([t]);
    },
    codex_nota: function (t) { return LOCALE.codex_nota_salva(null, "", String(t || "").slice(0, 500), "", false); },
    codex_nota_salva: function (id, titolo, testo, colore, fissata) {
      var c = stato(); testo = String(testo || "").trim().slice(0, 8000); titolo = String(titolo || "").trim().slice(0, 80);
      if (!titolo) { var w = testo.split(/[.\n!?]/)[0].trim().split(/\s+/); titolo = w.slice(0, 6).join(" ") + (w.length > 6 ? "..." : ""); }
      if (!testo && !titolo) return ko("La nota e' vuota.");
      if (["", "arancio", "ciano", "verde", "rosa", "viola"].indexOf(colore) < 0) colore = "";
      var n = id != null ? trova(c.note, id) : null;
      if (n) { n.titolo = titolo; n.testo = testo; n.colore = colore; n.fissata = !!fissata; n.mod = ora(); }
      else { id = nid(); c.note.push({id: id, titolo: titolo, testo: testo, colore: colore, fissata: !!fissata, data: ora(), mod: ora()}); }
      ordinaNote(c); accoda("codex_nota_salva", [id, titolo, testo, colore, !!fissata]); fine(); return ok(id);
    },
    codex_elimina_nota: function (id) { var c = stato(); c.note = c.note.filter(function (n) { return n.id !== id; }); accoda("codex_elimina_nota", [id]); fine(); return ok(); },
    codex_voce_modifica: function (l, id, t, q, s) {
      var c = stato(), v = trova(lista(c, l), id); if (!v) return ok();
      if (t != null && String(t).trim()) { v.testo = String(t).trim().slice(0, 200); if (l === "spesa") v.rep = reparto(v.testo); } if (q != null) v.qta = String(q).slice(0, 20); if (s != null) v.scad = String(s).slice(0, 10);
      accoda("codex_voce_modifica", [l, id, t, q, s]); fine(); return ok();
    },
    codex_lista_crea: function (nome) { var c = stato(); nome = String(nome || "").trim().toLowerCase().slice(0, 40); if (!nome) return ko("Scrivi il nome della lista."); lista(c, nome); accoda("codex_lista_crea", [nome]); fine(); return ok(nome); },
    codex_lista_elimina: function (nome) { var c = stato(); delete c.liste[nome]; accoda("codex_lista_elimina", [nome]); fine(); return ok(); },
    codex_togli_fatte: function (l) { var c = stato(), n = lista(c, l).filter(function (x) { return x.fatto; }).length; c.liste[l] = lista(c, l).filter(function (x) { return !x.fatto; }); accoda("codex_togli_fatte", [l]); fine(); return ok(n); },
    codex_svuota: function (l) { var c = stato(); c.liste[l] = []; accoda("codex_svuota", [l]); fine(); return ok(); },
    codex_cerca: function (t) {
      t = String(t || "").trim().toLowerCase(); var c = stato(); if (t.length < 2) return ok({note: [], voci: []});
      var voci = []; Object.keys(c.liste).forEach(function (n) { c.liste[n].forEach(function (v) { if (v.testo.toLowerCase().indexOf(t) > -1) voci.push({lista: n, voce: v}); }); });
      return ok({note: c.note.filter(function (n) { return ((n.titolo || "") + " " + (n.testo || "")).toLowerCase().indexOf(t) > -1; }).slice(0, 30), voci: voci.slice(0, 60)});
    },
    codex_frequenti: function () { return ok([]); },
    /* i comandi scritti a PC spento: partono da soli quando il PC torna */
    invia: function (t) { t = String(t || "").trim(); if (!t) return Promise.resolve(); accoda("invia", [t]); avviso("Comando in coda", "partira' appena il PC e' raggiungibile"); return Promise.resolve(); }
  };
  JV.accoda = accoda;
  JV.locale = LOCALE;        // altri moduli (strumenti del telefono) possono aggiungere funzioni
  var NON_OFFLINE = "Questa funzione richiede il PC acceso.";

  /* ---------- chiamate verso il PC ---------- */
  function chiama(n, args) {
    var loc = JV.locale[n];
    if (loc && JV.sempre && JV.sempre[n]) return loc.apply(null, args);
    if (n === "invia" && loc && JV.localePrima && JV.localePrima(args[0])) return loc.apply(null, args);
    if (!JV.online) return loc ? loc.apply(null, args) : ko(NON_OFFLINE);
    return conTempo("/api/" + n, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({args: args})}, 120000)
      .then(function (r) { if (r.status === 401) { location.href = "/"; throw 0; } if (!r.ok) throw new TypeError("server"); return r.json(); })
      .then(function (j) {
        if (j.err) throw new Error(j.err);
        if (n === "codex_dati") { codice = j.r || codice; scrivi("jv_codex", codice); }
        else if (n === "codex_tutto" && j.r && j.r.r) { codice = j.r.r; scrivi("jv_codex", codice); }
        if (n === "agenda_dati" && JV.salvaAgenda) JV.salvaAgenda(j.r);
        if (n === "nexus_fatti" || n === "nexus_pers" || n === "nexus_recenti") scrivi("jv_cl_" + n, j.r);
        else if (n === "impostazioni_leggi") { scrivi("jv_set", j.r); if (!JV.coda.length) { try { LS.removeItem("jv_set_loc"); } catch (x) {} } }
        else if (/^(iris_stato|iris_chat|iris_storia|hermes_inviate|aurora_config)$/.test(n)) scrivi("jv_cl_" + n, j.r);
        return j.r;
      }, function (e) {
        if (e && e.message && !(e instanceof TypeError) && e.name !== "AbortError") throw e;
        imposta(false); return loc ? loc.apply(null, args) : ko(NON_OFFLINE);
      });
  }
  function costruisci(nomi) {
    var api = {}, tutti = {}; nomi.concat(Object.keys(JV.locale)).forEach(function (n) { tutti[n] = 1; });
    Object.keys(tutti).forEach(function (n) { api[n] = function () { return chiama(n, Array.prototype.slice.call(arguments)); }; });
    api.apri = function (u) { window.open(u, "_blank"); return Promise.resolve(); };
    api.apri_interno = function (u) { window.open(u, "_blank"); return Promise.resolve(); };
    window.pywebview = {api: api}; window.dispatchEvent(new Event("pywebviewready"));
  }
  conTempo("/api/_lista", {}, 6000).then(function (r) { if (r.status === 401) { location.href = "/"; throw 0; } if (!r.ok) throw new TypeError("server"); return r.json(); })
    .then(function (l) { if (!Array.isArray(l)) throw new TypeError("lista"); elenco = l; scrivi("jv_lista", l); costruisci(l); disegna(); sonda().then(function (o) { if (o && JV.coda.length) sincronizza(); }); })
    .catch(function () { JV.online = false; costruisci(elenco); disegna(); });

  /* ---------- eventi dal PC ---------- */
  try {
    var es = new EventSource("/ev");
    es.onmessage = function (e) {
      try { var d = JSON.parse(e.data); if (d.tipo === "codex") { codice = {note: d.note || [], liste: d.liste || {}, reparti: d.reparti, cestino_n: d.cestino_n || 0}; scrivi("jv_codex", codice); } if (d.tipo === "impegni" && JV.suImpegni) JV.suImpegni(d); if (window.jarvisEvento) window.jarvisEvento(d); } catch (x) {}
    };
    es.onopen = function () { if (!JV.online) sonda(); };
  } catch (x) {}

  /* ---------- installazione come app ---------- */
  if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("/sw.js");
  var ip = null;
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); ip = e;
    var b = document.createElement("button"); b.textContent = "INSTALLA COME APP";
    b.style.cssText = "position:fixed;z-index:99999;left:50%;transform:translateX(-50%);bottom:84px;padding:12px 18px;background:#07344d;color:#5fe3ff;border:1px solid #5fe3ff;border-radius:22px;font:600 13px sans-serif;letter-spacing:2px;box-shadow:0 4px 20px #000a";
    b.onclick = function () { ip.prompt(); ip.userChoice.then(function () { b.remove(); }); };
    document.body.appendChild(b);
  });
  document.addEventListener("DOMContentLoaded", disegna);
  /* con il PC raggiungibile aggiorno la copia salvata dell'app (serve per aprirla a PC spento) */
  JV.ganci.push(function () {}); setTimeout(function () { if (JV.online) fetch('/', {headers: {'X-Refresh': '1'}, cache: 'no-store', credentials: 'same-origin'}).catch(function () {}); }, 3000);
  /* se la pagina salvata e' vecchia e non carica web.js, lo carico da qui */
  document.addEventListener("DOMContentLoaded", function () { if (!window.JVweb && !document.querySelector('script[src="/web.js"]')) { var x = document.createElement("script"); x.src = "/web.js"; document.head.appendChild(x); } });
  /* se qualcosa si rompe, lo scrivo in alto sullo schermo: cosi' si capisce subito cosa */
  (function () {
    var n = 0;
    function mostra(t) {
      if (n++ > 4) return; var d = document.createElement("div");
      d.style.cssText = "position:fixed;left:6px;right:6px;bottom:84px;z-index:9999;background:#3a0b12;color:#ffd7dc;border:1px solid #ff5a6e;border-radius:8px;padding:8px 10px;font:12px/1.3 sans-serif";
      d.textContent = "Errore: " + String(t).slice(0, 160) + " (tocca per chiudere)"; d.addEventListener("click", function () { d.remove(); }); document.body.appendChild(d); setTimeout(function () { d.remove(); }, 20000);
    }
    window.addEventListener("error", function (e) { if (e && e.message && !/ResizeObserver/.test(e.message)) mostra(e.message + (e.lineno ? " @" + e.lineno : "")); });
    window.addEventListener("unhandledrejection", function (e) { var r = e && e.reason; if (r) mostra((r.message || r) + ""); });
  })();
})();
