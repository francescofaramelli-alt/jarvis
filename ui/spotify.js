/* Spotify dal telefono: comanda direttamente la tua app Spotify, anche con il PC spento. */
(function () {
  "use strict";
  var JV = window.JV; if (!JV || !JV.locale) return; var L = JV.locale, LS = window.localStorage; JV.sempre = JV.sempre || {};
  var API = "https://api.spotify.com/v1";
  function leggi(k, d) { try { var v = LS.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function scrivi(k, v) { try { LS.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function ok(r) { return Promise.resolve({ok: true, r: r === undefined ? null : r}); }
  function ko(m) { return Promise.resolve({ok: false, msg: m}); }
  function S() { return leggi("jv_sp", null); }
  function collegato() { var s = S(); return !!(s && s.rt && s.cid); }
  function haScope(n) { var s = S(); return !!(s && (s.scope || "").split(" ").indexOf(n) > -1); }
  function conT(url, opt, ms) { var c = new AbortController(), t = setTimeout(function () { c.abort(); }, ms || 12000); opt = opt || {}; opt.signal = c.signal; return fetch(url, opt).then(function (r) { clearTimeout(t); return r; }, function (e) { clearTimeout(t); throw e; }); }
  function Err(m) { var e = new Error(m); return e; }

  /* ---- token ---- */
  var inVolo = null;
  function token() {
    var s = S(); if (!s) return Promise.reject(Err("Spotify non è collegato sul telefono: in Impostazioni premi \"Copia le chiavi dal PC\"."));
    if (s.at && s.exp > Date.now() + 60000) return Promise.resolve(s.at);
    if (inVolo) return inVolo;
    inVolo = conT("https://accounts.spotify.com/api/token", {method: "POST", headers: {"Content-Type": "application/x-www-form-urlencoded"}, body: "grant_type=refresh_token&client_id=" + encodeURIComponent(s.cid) + "&refresh_token=" + encodeURIComponent(s.rt)}, 12000)
      .then(function (r) { if (!r.ok) throw Err("Spotify non mi riconosce più: sul PC rifai il collegamento con spotify_login, poi ricopia le chiavi."); return r.json(); })
      .then(function (n) { var x = S() || s; x.at = n.access_token; x.exp = Date.now() + (n.expires_in || 3600) * 1000; if (n.refresh_token && n.refresh_token !== x.rt) { x.rt = n.refresh_token; if (JV.accoda) JV.accoda("sp_token", [x.rt]); } scrivi("jv_sp", x); inVolo = null; return x.at; }, function (e) { inVolo = null; throw e; });
    return inVolo;
  }
  function api(metodo, perc, query, corpo) {
    var url = API + perc + (query ? "?" + new URLSearchParams(query).toString() : "");
    return token().then(function (t) { return conT(url, {method: metodo, headers: {"Authorization": "Bearer " + t, "Content-Type": "application/json"}, body: corpo != null ? JSON.stringify(corpo) : undefined}, 12000); }).then(function (r) {
      if (r.status === 204 || r.status === 202) return {};
      return r.text().then(function (tx) {
        var j = {}; try { j = tx ? JSON.parse(tx) : {}; } catch (e) {}
        if (r.ok) return j;
        var m = ((j.error || {}).message || "") + " " + ((j.error || {}).reason || "");
        if (r.status === 404) throw Err("nessun_dispositivo");
        if (r.status === 403 && /scope/i.test(m)) throw Err("Mancano dei permessi Spotify: sul PC rifai il collegamento con spotify_login, poi ricopia le chiavi.");
        if (r.status === 403) throw Err(/VOLUME/i.test(m) ? "volume" : "Spotify rifiuta il comando. Serve un account Premium attivo.");
        if (r.status === 429) throw Err("Spotify mi dice di rallentare. Riprova fra poco.");
        throw Err("Errore Spotify " + r.status + ".");
      });
    });
  }

  /* ---- dispositivo: l'app Spotify del telefono (o quello gia' attivo) ---- */
  function apriApp() { try { location.href = "intent://#Intent;package=com.spotify.music;action=android.intent.action.MAIN;category=android.intent.category.LAUNCHER;S.browser_fallback_url=" + encodeURIComponent("https://open.spotify.com") + ";end"; } catch (e) {} }
  function dispositivo(forza) {
    return api("GET", "/me/player/devices").then(function (r) {
      var d = r.devices || []; if (!d.length) return null;
      var att = d.filter(function (x) { return x.is_active; })[0]; if (att && !forza) return null;   // gia' attivo: non serve indicarlo
      return (d.filter(function (x) { return /smartphone|tablet/i.test(x.type); })[0] || d[0]).id;
    });
  }
  function comanda(metodo, perc, query, corpo) {
    function prova(giro) {
      return dispositivo(false).then(function (id) {
        var pre = id ? api("PUT", "/me/player", null, {device_ids: [id], play: false}).catch(function () {}) : Promise.resolve();
        return pre.then(function () { var q = Object.assign({}, query || {}); if (id) q.device_id = id; return api(metodo, perc, q, corpo); });
      }).catch(function (e) {
        if (e.message !== "nessun_dispositivo") throw e;
        if (giro === 0) { apriApp(); return new Promise(function (r) { setTimeout(r, 3500); }).then(function () { return prova(1); }); }
        if (giro < 4) return new Promise(function (r) { setTimeout(r, 2000); }).then(function () { return prova(giro + 1); });
        throw Err("Non trovo la tua app Spotify accesa: aprila e fai partire un brano, poi riprova.");
      });
    }
    return prova(0);
  }
  function lim(s, n) { return String(s == null ? "" : s).slice(0, n); }

  /* ---- funzioni usate dalla finestra ENTERTAINMENT ---- */
  var COM = {};
  COM.spotify_pronto = function () { return ok(collegato() ? (haScope("streaming") || true ? "ok" : "login") : "scollegato"); };
  COM.token_spotify = function () { return token().then(function (t) { return {ok: true, r: t}; }, function () { return {ok: true, r: null}; }); };
  COM.spotify_dispositivo = function () { return ok(); };
  function riga(t) { var im = (t.album || {}).images || []; return {nome: t.name || "?", uri: t.uri, sotto: (t.artists || []).map(function (a) { return a.name; }).join(", "), img: im.length ? im[im.length - 1].url : "", durata: Math.round((t.duration_ms || 0) / 1000)}; }
  COM.musica_playlist = function () {
    if (!haScope("playlist-read-private")) return ko("Per vedere le tue playlist sul PC rifai il collegamento con spotify_login, poi ricopia le chiavi.");
    function pagina(off, acc) { return api("GET", "/me/playlists", {limit: 50, offset: off}).then(function (r) { (r.items || []).forEach(function (x) { if (!x) return; var im = x.images || []; acc.push({nome: x.name || "?", uri: x.uri, id: x.id, img: im.length ? im[im.length - 1].url : "", n: (x.tracks || {}).total}); }); return r.next && off < 150 ? pagina(off + 50, acc) : acc; }); }
    return pagina(0, []).then(function (out) { if (!haScope("user-library-read")) return out; return api("GET", "/me/tracks", {limit: 1}).then(function (r) { out.unshift({nome: "Brani che ti piacciono", uri: "__liked", id: "__liked", img: "", n: r.total}); return out; }, function () { return out; }); }).then(ok, function (e) { return ko(e.message); });
  };
  function tracce(id) {
    if (id === "__liked") { var acc = []; var pg = function (off) { return api("GET", "/me/tracks", {limit: 50, offset: off, market: "IT"}).then(function (r) { (r.items || []).forEach(function (e) { if (e && e.track && e.track.uri) acc.push(riga(e.track)); }); return r.next && off < 450 ? pg(off + 50) : acc; }); }; return pg(0); }
    var acc2 = [], pg2 = function (off) { return api("GET", "/playlists/" + id + "/tracks", {limit: 50, offset: off, market: "IT"}).then(function (r) { (r.items || []).forEach(function (e) { var t = e && (e.track || e.item); if (t && t.uri && (t.type || "track") === "track") acc2.push(riga(t)); }); return r.next && off < 450 ? pg2(off + 50) : acc2; }); };
    return pg2(0).catch(function (e) { if (acc2.length) return acc2; throw Err("Spotify non mi lascia leggere i brani di questa playlist (di solito succede con quelle di altri utenti). Puoi comunque avviarla."); });
  }
  COM.musica_tracce = function (id) { return tracce(String(id)).then(ok, function (e) { return ko(e.message); }); };
  function suona(corpo) { return comanda("PUT", "/me/player/play", null, corpo); }
  COM.musica_riproduci_in = function (ctx, brano) {
    var p;
    if (ctx === "__liked") p = tracce("__liked").then(function (l) { var u = l.map(function (x) { return x.uri; }), i = brano ? u.indexOf(brano) : 0; if (i < 0) i = 0; return suona({uris: u.slice(i, i + 100)}); });
    else p = suona(brano ? {context_uri: ctx, offset: {uri: brano}} : {context_uri: ctx});
    return p.then(function () { return {ok: true, r: null}; }, function (e) { return ko(e.message); });
  };
  COM.musica_cerca = function (t) {
    return api("GET", "/search", {q: lim(t, 80), type: "track,playlist", limit: 6, market: "IT"}).then(function (r) {
      var f = []; ((r.tracks || {}).items || []).forEach(function (x) { if (!x) return; var im = (x.album || {}).images || []; f.push({nome: x.name, uri: x.uri, sotto: (x.artists || []).map(function (a) { return a.name; }).join(", "), img: im.length ? im[im.length - 1].url : ""}); });
      ((r.playlists || {}).items || []).forEach(function (x) { if (!x) return; var im = x.images || []; f.push({nome: x.name, uri: x.uri, sotto: "playlist", img: im.length ? im[im.length - 1].url : ""}); });
      return f;
    }).then(ok, function (e) { return ko(e.message); });
  };
  COM.musica_riproduci = function (uri) { uri = String(uri); if (uri.indexOf("spotify:") !== 0) return ko("Indirizzo non valido."); return suona(uri.indexOf("spotify:track:") === 0 ? {uris: [uri]} : {context_uri: uri}).then(function () { return {ok: true, r: null}; }, function (e) { return ko(e.message); }); };
  COM.musica_casuale = function (on) { return comanda("PUT", "/me/player/shuffle", {state: on ? "true" : "false"}).then(function () { return {ok: true, r: null}; }, function (e) { return ko(e.message); }); };
  COM.musica_ripeti = function (m) { return comanda("PUT", "/me/player/repeat", {state: ["off", "track", "context"].indexOf(m) > -1 ? m : "off"}).then(function () { return {ok: true, r: null}; }, function (e) { return ko(e.message); }); };
  function corrente() { return api("GET", "/me/player").then(function (r) { var it = r && r.item; return it ? {id: it.id, uri: it.uri, nome: it.name, artisti: (it.artists || []).map(function (a) { return a.name; }).join(", ")} : null; }); }
  COM.musica_mipiace = function () {
    if (!haScope("user-library-modify")) return ko("Per salvare i brani sul PC rifai il collegamento con spotify_login, poi ricopia le chiavi.");
    return corrente().then(function (b) { if (!b) throw Err("Adesso non sta suonando niente."); return api("PUT", "/me/tracks", null, {ids: [b.id]}).then(function () { return "Salvato: " + b.nome; }); }).then(ok, function (e) { return ko(e.message); });
  };
  COM.musica_aggiungi = function (pl) {
    if (!haScope("playlist-modify-private")) return ko("Per modificare le playlist sul PC rifai il collegamento con spotify_login, poi ricopia le chiavi.");
    return corrente().then(function (b) { if (!b) return "Adesso non sta suonando niente."; return api("POST", "/playlists/" + encodeURIComponent(pl) + "/tracks", null, {uris: [b.uri]}).then(function () { return "Aggiunto: " + b.nome; }); }).then(ok, function (e) { return ko(e.message); });
  };
  COM.musica_umore = function (testo) {
    testo = lim(testo, 60).trim(); var q = Promise.resolve(testo);
    if (JV.ai && JV.ai.ha()) q = JV.ai.chiedi([{role: "system", content: "Dai UNA sola ricerca di 2-4 parole per trovare su Spotify una playlist adatta a questa richiesta di musica. Rispondi solo con le parole, senza virgolette."}, {role: "user", content: testo}], 30, false).then(function (r) { return (r || testo).replace(/["\n]/g, "").slice(0, 50) || testo; }, function () { return testo; });
    return q.then(function (qq) { return api("GET", "/search", {q: qq, type: "playlist", limit: 5, market: "IT"}).then(function (r) { var p = ((r.playlists || {}).items || []).filter(Boolean)[0]; if (!p) throw Err("Non trovo una playlist adatta."); return suona({context_uri: p.uri}).then(function () { return "Metto " + p.name; }); }); }).then(ok, function (e) { return ko(e.message); });
  };
  COM.musica_info = function () {
    return corrente().then(function (b) { if (!b) return "Adesso non sta suonando niente."; if (!(JV.ai && JV.ai.ha())) return b.nome + " di " + b.artisti + "."; return JV.ai.chiedi([{role: "system", content: "Racconta in italiano, in 4-5 frasi semplici e senza markdown, qualcosa di interessante su questo brano (storia, album, anno, curiosità). Se non sei sicuro, dillo."}, {role: "user", content: b.nome + " - " + b.artisti}], 400, false).then(function (r) { return r || (b.nome + " di " + b.artisti + "."); }); }).then(ok, function (e) { return ko(e.message); });
  };
  Object.keys(COM).forEach(function (n) { L[n] = COM[n]; });
  function aggSempre() { var on = collegato(); Object.keys(COM).forEach(function (n) { if (on) JV.sempre[n] = 1; else delete JV.sempre[n]; }); }
  aggSempre();

  /* ---- lettore: imita il lettore interno cosi' la finestra funziona uguale ---- */
  function lettore(cambio, nota) {
    var timer = null, ultimo = null, vol = 0.6;
    function aggiorna() {
      api("GET", "/me/player").then(function (r) {
        var it = r && r.item; if (!it) { cambio(null); nota && nota("PRONTO"); return; }
        ultimo = {paused: !r.is_playing, position: r.progress_ms || 0, duration: it.duration_ms || 1, track_window: {current_track: {name: it.name, artists: it.artists || [], album: it.album || {}}}};
        if (r.device && r.device.volume_percent != null) vol = r.device.volume_percent / 100;
        cambio(ultimo); nota && nota("SPOTIFY");
      }, function (e) { if (e.message === "nessun_dispositivo") { cambio(null); nota && nota("APRI SPOTIFY"); } });
    }
    timer = setInterval(function () { if (!document.hidden) aggiorna(); }, 4000); aggiorna();
    function dopo(p) { return p.then(function () { setTimeout(aggiorna, 400); }, function () {}); }
    return {
      togglePlay: function () { return dopo(comanda("PUT", ultimo && !ultimo.paused ? "/me/player/pause" : "/me/player/play")); },
      nextTrack: function () { return dopo(comanda("POST", "/me/player/next")); },
      previousTrack: function () { return dopo(comanda("POST", "/me/player/previous")); },
      setVolume: function (v) { return comanda("PUT", "/me/player/volume", {volume_percent: Math.round(v * 100)}).catch(function () {}); },
      disconnect: function () { clearInterval(timer); }, aggiorna: aggiorna
    };
  }
  /* ---- comandi scritti: "metti ...", "pausa", "avanti" ---- */
  JV.musicaCmd = function (t) {
    if (!collegato()) return null; var l = t.toLowerCase().trim();
    function fatto(msg) { return function () { return msg; }; }
    if (/^(pausa|metti in pausa|ferma( la musica)?|stop( musica)?)$/.test(l)) return comanda("PUT", "/me/player/pause").then(fatto("In pausa."));
    if (/^(riprendi|continua|riavvia la musica|play)$/.test(l)) return comanda("PUT", "/me/player/play").then(fatto("Riprendo."));
    if (/^(avanti|prossim[oa]|salta|prossima canzone|canzone successiva)$/.test(l)) return comanda("POST", "/me/player/next").then(fatto("Passo al prossimo."));
    if (/^(indietro|precedente|canzone precedente)$/.test(l)) return comanda("POST", "/me/player/previous").then(fatto("Torno indietro."));
    var m = /^(?:metti|riproduci|suona|fai partire|ascolta|voglio ascoltare|mettimi)\s+(?:la musica di |la canzone |il brano |la playlist |un po' di |un po di |musica )?(.+)$/.exec(l);
    if (!m) return null;
    var cosa = m[1].trim();
    if (/^(musica|qualcosa)$/.test(cosa)) return comanda("PUT", "/me/player/play").then(fatto("Riprendo."));
    return api("GET", "/search", {q: cosa, type: "track,playlist,artist", limit: 3, market: "IT"}).then(function (r) {
      var tr = ((r.tracks || {}).items || []).filter(Boolean)[0], ar = ((r.artists || {}).items || []).filter(Boolean)[0], pl = ((r.playlists || {}).items || []).filter(Boolean)[0];
      if (ar && (!tr || tr.name.toLowerCase().indexOf(cosa) < 0) && ar.name.toLowerCase().indexOf(cosa.slice(0, 5)) > -1) return suona({context_uri: ar.uri}).then(function () { return "Metto " + ar.name + "."; });
      if (tr) return suona({uris: [tr.uri]}).then(function () { return "Metto " + tr.name + " di " + (tr.artists || []).map(function (a) { return a.name; }).join(", ") + "."; });
      if (pl) return suona({context_uri: pl.uri}).then(function () { return "Metto la playlist " + pl.name + "."; });
      return "Non trovo " + cosa + " su Spotify.";
    });
  };
  window.JVspotify = {collegato: collegato, lettore: lettore, aggSempre: aggSempre, copia: function (x) { if (x && x.cid && x.rt) { var v = S() || {}; scrivi("jv_sp", {cid: x.cid, rt: x.rt, scope: x.scope || "", at: "", exp: 0}); aggSempre(); return true; } return false; }, svuota: function () { try { LS.removeItem("jv_sp"); } catch (e) {} aggSempre(); }};
})();
