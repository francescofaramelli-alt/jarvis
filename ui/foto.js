/* FOTO del telefono: scegli o scatta, ritocca, collage, PDF; copia sul PC (anche piu' tardi, quando il PC e' acceso). */
(function () {
  "use strict";
  var JV = window.JV; if (!JV) return;
  var DB = null, coda = 0;
  /* ---------- coda di invio (IndexedDB: le foto sono grandi) ---------- */
  function apriDb() {
    return new Promise(function (res, rej) {
      if (DB) return res(DB); var r = indexedDB.open("jarvis_foto", 1);
      r.onupgradeneeded = function () { r.result.createObjectStore("coda", {keyPath: "id", autoIncrement: true}); };
      r.onsuccess = function () { DB = r.result; res(DB); }; r.onerror = function () { rej(r.error); };
    });
  }
  function tx(modo, fn) { return apriDb().then(function (db) { return new Promise(function (res, rej) { var t = db.transaction("coda", modo), s = t.objectStore("coda"), q = fn(s); t.oncomplete = function () { res(q && q.result); }; t.onerror = function () { rej(t.error); }; }); }); }
  function contaCoda() { return tx("readonly", function (s) { return s.count(); }).then(function (n) { coda = n || 0; JV.disegna(); return coda; }, function () { return 0; }); }
  JV.extra = function () { return coda; };
  function manda(blob, nome) {
    return fetch("/foto?nome=" + encodeURIComponent(nome), {method: "POST", body: blob, headers: {"Content-Type": "application/octet-stream"}}).then(function (r) {
      if (r.status === 401) { location.href = "/"; throw 0; } if (!r.ok) throw new Error("server"); return r.json();
    }).then(function (j) { if (!j.ok) throw new Error(j.err || "errore"); return j; });
  }
  function svuotaCoda() {
    if (!JV.online) return Promise.resolve();
    return tx("readonly", function (s) { return s.getAll(); }).then(function (voci) {
      var p = Promise.resolve(), fatte = 0;
      (voci || []).forEach(function (v) { p = p.then(function () { return manda(v.blob, v.nome).then(function () { fatte++; return tx("readwrite", function (s) { return s.delete(v.id); }); }); }).catch(function () {}); });
      return p.then(function () { return contaCoda(); }).then(function () { if (fatte && window.jarvisEvento) window.jarvisEvento({tipo: "avviso", titolo: "Foto copiate sul PC", testo: fatte + (fatte === 1 ? " foto" : " foto")}); });
    });
  }
  JV.ganci.push(svuotaCoda);
  /* da usare dall'interfaccia: prova subito, altrimenti mette in coda */
  window.JVfoto = {
    invia: function (blob, nome) {
      if (JV.online) return manda(blob, nome).then(function () { return "subito"; }, function () { return tx("readwrite", function (s) { return s.add({blob: blob, nome: nome, t: Date.now()}); }).then(function () { return contaCoda(); }).then(function () { return "coda"; }); });
      return tx("readwrite", function (s) { return s.add({blob: blob, nome: nome, t: Date.now()}); }).then(function () { return contaCoda(); }).then(function () { return "coda"; });
    },
    inCoda: function () { return coda; }
  };
  contaCoda();

  /* ---------- PDF minimo con JPEG ---------- */
  function creaPdf(pagine) {   // pagine: [{w,h,bytes:Uint8Array(jpeg)}]
    var parti = [], pos = 0, offs = [], enc = new TextEncoder();
    function add(x) { var b = typeof x === "string" ? enc.encode(x) : x; parti.push(b); pos += b.length; }
    function obj(n, corpo) { offs[n] = pos; add(n + " 0 obj\n"); add(corpo); add("\nendobj\n"); }
    add("%PDF-1.4\n"); var N = pagine.length, kids = []; for (var i = 0; i < N; i++) kids.push((3 + i * 3) + " 0 R");
    obj(1, "<< /Type /Catalog /Pages 2 0 R >>"); obj(2, "<< /Type /Pages /Kids [" + kids.join(" ") + "] /Count " + N + " >>");
    pagine.forEach(function (p, i) {
      var pg = 3 + i * 3, im = pg + 1, ct = pg + 2, W = 595, H = 842, m = 28, k = Math.min((W - 2 * m) / p.w, (H - 2 * m) / p.h), w = p.w * k, h = p.h * k, x = (W - w) / 2, y = (H - h) / 2;
      obj(pg, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Im0 " + im + " 0 R >> >> /Contents " + ct + " 0 R >>");
      offs[im] = pos; add(im + " 0 obj\n<< /Type /XObject /Subtype /Image /Width " + p.w + " /Height " + p.h + " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " + p.bytes.length + " >>\nstream\n"); add(p.bytes); add("\nendstream\nendobj\n");
      var c = "q " + w.toFixed(2) + " 0 0 " + h.toFixed(2) + " " + x.toFixed(2) + " " + y.toFixed(2) + " cm /Im0 Do Q";
      obj(ct, "<< /Length " + c.length + " >>\nstream\n" + c + "\nendstream");
    });
    var xr = pos, tot = 3 + N * 3; add("xref\n0 " + tot + "\n0000000000 65535 f \n"); for (var n = 1; n < tot; n++) add(("0000000000" + offs[n]).slice(-10) + " 00000 n \n");
    add("trailer\n<< /Size " + tot + " /Root 1 0 R >>\nstartxref\n" + xr + "\n%%EOF"); return new Blob(parti, {type: "application/pdf"});
  }

  /* ---------- interfaccia della scheda FOTO ---------- */
  window.JVfotoTab = function (o) {
    var hh = o.hh, bt = o.bt, sez = o.sez, msg = o.msg, host = o.host, FOTI = [], SEL = {};
    sez.appendChild(hh("div", "vuoto", "Scegli le foto dalla galleria del telefono (o scatta). Le modifiche non toccano mai l'originale: salvi una copia."));
    var r1 = hh("div", "sn-bt"), fi = document.createElement("input"), fc = document.createElement("input");
    fi.type = "file"; fi.accept = "image/*"; fi.multiple = true; fi.hidden = true; fc.type = "file"; fc.accept = "image/*"; fc.setAttribute("capture", "environment"); fc.hidden = true;
    fi.addEventListener("change", function () { aggiungi(fi.files); fi.value = ""; }); fc.addEventListener("change", function () { aggiungi(fc.files); fc.value = ""; });
    r1.appendChild(bt("SCEGLI DALLA GALLERIA", function () { fi.click(); })); r1.appendChild(bt("SCATTA", function () { fc.click(); })); r1.appendChild(fi); r1.appendChild(fc); sez.appendChild(r1);
    var griglia = hh("div", "or-gr"), az = hh("div", "sn-bt"); sez.appendChild(griglia); sez.appendChild(az);
    var stCoda = hh("div", "nota-i"); sez.appendChild(stCoda);
    function aggCoda() { stCoda.textContent = JVfoto.inCoda() ? JVfoto.inCoda() + " foto in attesa di essere copiate sul PC (partono appena e' acceso)." : ""; }
    setInterval(aggCoda, 2000);
    function aggiungi(files) { for (var i = 0; i < files.length; i++) { var f = files[i]; FOTI.push({file: f, url: URL.createObjectURL(f), nome: f.name || ("foto_" + Date.now() + ".jpg")}); } disegna(); }
    function selezionate() { return FOTI.filter(function (f) { return SEL[f.url]; }); }
    function disegna() {
      griglia.textContent = ""; az.textContent = "";
      FOTI.forEach(function (f) {
        var c = hh("div", "pk-ft"), im = hh("img"); im.src = f.url; im.alt = f.nome; im.loading = "lazy"; im.addEventListener("click", function () { editor(f); });
        var k = hh("button", "pk-ck" + (SEL[f.url] ? " on" : ""), SEL[f.url] ? "☑" : "☐"); k.setAttribute("aria-label", "Seleziona " + f.nome); k.addEventListener("click", function (e) { e.stopPropagation(); SEL[f.url] = !SEL[f.url]; disegna(); });
        c.appendChild(im); c.appendChild(k); griglia.appendChild(c);
      });
      if (!FOTI.length) return;
      var n = selezionate().length; az.appendChild(hh("small", "mu", n ? n + " selezionate" : "Tocca una foto per ritoccarla, il quadratino per selezionarla"));
      az.appendChild(bt("TUTTE", function () { FOTI.forEach(function (f) { SEL[f.url] = true; }); disegna(); }));
      if (n) {
        az.appendChild(bt("MANDA AL PC", function () { var l = selezionate(), ok = 0; msg("Invio..."); l.reduce(function (p, f) { return p.then(function () { return JVfoto.invia(f.file, nomeJpg(f.nome, f.file)).then(function (e) { ok++; }); }); }, Promise.resolve()).then(function () { msg(l.length + " foto " + (JV.online ? "copiate sul PC." : "in coda: partono quando il PC torna raggiungibile.")); aggCoda(); }, function () { msg("Non riesco a inviare.", true); }); }));
        if (n > 1) az.appendChild(bt("COLLAGE", function () { collage(selezionate()); }));
        az.appendChild(bt("PDF", function () { pdf(selezionate()); }));
        az.appendChild(bt("RIMUOVI", function () { FOTI = FOTI.filter(function (f) { return !SEL[f.url]; }); SEL = {}; disegna(); }, "ko"));
      }
    }
    function nomeJpg(nome, file) { var e = (file && file.type === "image/png") ? ".png" : (file && file.type === "image/webp") ? ".webp" : ".jpg"; return String(nome).replace(/\.[^.]+$/, "") + e; }
    function carica(f) { return createImageBitmap(f.file || f, {imageOrientation: "from-image"}); }
    function aBlob(cv, q) { return new Promise(function (res) { cv.toBlob(res, "image/jpeg", q || 0.9); }); }
    function scarica(blob, nome) { var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000); }
    function condividi(blob, nome) { var f = new File([blob], nome, {type: blob.type}); if (navigator.canShare && navigator.canShare({files: [f]})) return navigator.share({files: [f]}).catch(function () {}); scarica(blob, nome); return Promise.resolve(); }
    /* ---------- anteprima di un risultato (collage, PDF) ---------- */
    function ovr(titolo, corpoFn, azioni) {
      var fw = host.closest(".fin") || host, ov = hh("div", "at-ov"); fw.appendChild(ov);
      var top = hh("div", "at-ovt"), t = hh("div"); t.appendChild(hh("b", null, titolo)); top.appendChild(t); var a2 = hh("div", "sn-bt");
      azioni.forEach(function (a) { a2.appendChild(bt(a[0], a[1])); }); a2.appendChild(bt("✕ CHIUDI", function () { ov.remove(); })); top.appendChild(a2); ov.appendChild(top); corpoFn(ov); return ov;
    }
    function risultato(titolo, blob, nome, anteprimaUrl) {
      ovr(titolo, function (ov) { if (anteprimaUrl) { var im = hh("img", "or-big"); im.src = anteprimaUrl; ov.appendChild(im); } else ov.appendChild(hh("div", "vuoto", nome + " · " + Math.round(blob.size / 1024) + " KB")); },
        [["SALVA", function () { scarica(blob, nome); msg("Salvato nei download del telefono."); }], ["CONDIVIDI", function () { condividi(blob, nome); }],
         ["MANDA AL PC", function () { JVfoto.invia(blob, nome).then(function (e) { msg(e === "subito" ? "Copiato sul PC." : "In coda: parte quando il PC e' raggiungibile."); aggCoda(); }); }]]);
    }
    function collage(l) {
      msg("Preparo il collage..."); Promise.all(l.map(carica)).then(function (bm) {
        var n = bm.length, col = Math.ceil(Math.sqrt(n)), rig = Math.ceil(n / col), W = 2000, M = 20, cw = Math.floor((W - M * (col + 1)) / col), ch = cw, H = M + rig * (ch + M), cv = document.createElement("canvas"); cv.width = W; cv.height = H;
        var c = cv.getContext("2d"); c.fillStyle = "#ffffff"; c.fillRect(0, 0, W, H);
        bm.forEach(function (b, i) { var x = M + (i % col) * (cw + M), y = M + Math.floor(i / col) * (ch + M), k = Math.max(cw / b.width, ch / b.height), sw = cw / k, sh = ch / k; c.drawImage(b, (b.width - sw) / 2, (b.height - sh) / 2, sw, sh, x, y, cw, ch); b.close && b.close(); });
        return aBlob(cv, 0.9);
      }).then(function (blob) { msg(""); risultato("Collage", blob, "collage_" + Date.now() + ".jpg", URL.createObjectURL(blob)); }, function () { msg("Non riesco a fare il collage.", true); });
    }
    function pdf(l) {
      msg("Creo il PDF..."); var pag = [];
      l.reduce(function (p, f) {
        return p.then(function () { return carica(f).then(function (b) { var k = Math.min(1, 1800 / Math.max(b.width, b.height)), cv = document.createElement("canvas"); cv.width = Math.round(b.width * k); cv.height = Math.round(b.height * k); var c = cv.getContext("2d"); c.fillStyle = "#fff"; c.fillRect(0, 0, cv.width, cv.height); c.drawImage(b, 0, 0, cv.width, cv.height); return aBlob(cv, 0.85).then(function (bl) { return bl.arrayBuffer(); }).then(function (ab) { pag.push({w: cv.width, h: cv.height, bytes: new Uint8Array(ab)}); }); }); });
      }, Promise.resolve()).then(function () { var bl = creaPdf(pag); msg(""); risultato("PDF di " + pag.length + (pag.length === 1 ? " foto" : " foto"), bl, "foto_" + Date.now() + ".pdf", null); }, function () { msg("Non riesco a creare il PDF.", true); });
    }
    /* ---------- ritocco ---------- */
    function editor(f) {
      carica(f).then(function (bm) {
        var S = {rot: 0, flip: false, lum: 0, con: 0, sat: 0, bn: false, asp: "orig", lato: "orig"}, fw = host.closest(".fin") || host, ov = hh("div", "at-ov"); fw.appendChild(ov);
        var cv = document.createElement("canvas"); cv.className = "pk-cv";
        function dim() { return (S.rot % 2) ? [bm.height, bm.width] : [bm.width, bm.height]; }
        function cropRect(w, h) { var r = {orig: 0, "1:1": 1, "4:3": 4 / 3, "3:4": 3 / 4, "16:9": 16 / 9, "9:16": 9 / 16}[S.asp]; if (!r) return [0, 0, w, h]; var cw = w, ch = w / r; if (ch > h) { ch = h; cw = h * r; } return [(w - cw) / 2, (h - ch) / 2, cw, ch]; }
        function disegnaSu(c, maxLato) {
          var d = dim(), w = d[0], h = d[1], r = cropRect(w, h), k = maxLato ? Math.min(1, maxLato / Math.max(r[2], r[3])) : 1, ow = Math.round(r[2] * k), oh = Math.round(r[3] * k);
          c.canvas.width = ow; c.canvas.height = oh; c.save(); c.filter = "brightness(" + (1 + S.lum / 100) + ") contrast(" + (1 + S.con / 100) + ") saturate(" + (S.bn ? 0 : 1 + S.sat / 100) + ")";
          c.translate(-r[0] * k, -r[1] * k); c.scale(k, k); c.translate(w / 2, h / 2); c.rotate(S.rot * Math.PI / 2); if (S.flip) c.scale(-1, 1); c.drawImage(bm, -bm.width / 2, -bm.height / 2); c.restore();
        }
        function rendi() { disegnaSu(cv.getContext("2d"), 900); }
        var top = hh("div", "at-ovt"), t = hh("div"); t.appendChild(hh("b", null, f.nome)); top.appendChild(t);
        var a1 = hh("div", "sn-bt"); a1.appendChild(bt("↶", function () { S.rot = (S.rot + 3) % 4; rendi(); })); a1.appendChild(bt("↷", function () { S.rot = (S.rot + 1) % 4; rendi(); })); a1.appendChild(bt("SPECCHIO", function () { S.flip = !S.flip; rendi(); }));
        a1.appendChild(bt("✕ CHIUDI", function () { ov.remove(); bm.close && bm.close(); })); top.appendChild(a1); ov.appendChild(top); ov.appendChild(cv);
        var pn = hh("div", "pk-ed");
        function slider(nome, k) { var r = hh("label", "pk-sl"); r.appendChild(hh("span", null, nome)); var i = document.createElement("input"); i.type = "range"; i.min = -100; i.max = 100; i.value = 0; i.setAttribute("aria-label", nome); i.addEventListener("input", function () { S[k] = parseInt(i.value, 10); rendi(); }); r.appendChild(i); pn.appendChild(r); return i; }
        var sl = [slider("LUMINOSITA'", "lum"), slider("CONTRASTO", "con"), slider("COLORE", "sat")];
        var r2 = hh("div", "sn-bt"), sa = document.createElement("select"), sd = document.createElement("select"); sa.setAttribute("aria-label", "Ritaglio"); sd.setAttribute("aria-label", "Dimensione");
        [["orig", "RITAGLIO: ORIGINALE"], ["1:1", "1:1 QUADRATO"], ["4:3", "4:3"], ["3:4", "3:4"], ["16:9", "16:9"], ["9:16", "9:16"]].forEach(function (x) { sa.appendChild(new Option(x[1], x[0])); });
        [["orig", "DIMENSIONE: ORIGINALE"], ["1600", "EMAIL (1600 px)"], ["1280", "WHATSAPP (1280 px)"], ["800", "PICCOLA (800 px)"]].forEach(function (x) { sd.appendChild(new Option(x[1], x[0])); });
        sa.addEventListener("change", function () { S.asp = sa.value; rendi(); }); sd.addEventListener("change", function () { S.lato = sd.value; });
        r2.appendChild(sa); r2.appendChild(sd); pn.appendChild(r2);
        var r3 = hh("div", "sn-bt"), bnb = bt("BIANCO E NERO", function () { S.bn = !S.bn; bnb.classList.toggle("sel", S.bn); rendi(); });
        r3.appendChild(bnb); r3.appendChild(bt("ANNULLA MODIFICHE", function () { S = {rot: 0, flip: false, lum: 0, con: 0, sat: 0, bn: false, asp: "orig", lato: "orig"}; sl.forEach(function (i) { i.value = 0; }); sa.value = "orig"; sd.value = "orig"; bnb.classList.remove("sel"); rendi(); })); pn.appendChild(r3);
        function finale() { var c = document.createElement("canvas"); disegnaSu(c.getContext("2d"), S.lato === "orig" ? 0 : parseInt(S.lato, 10)); return aBlob(c, 0.9); }
        var r4 = hh("div", "sn-bt"), nm = String(f.nome).replace(/\.[^.]+$/, "") + "_ritoccata.jpg";
        r4.appendChild(bt("SALVA", function () { finale().then(function (b) { scarica(b, nm); msg("Copia salvata nei download del telefono."); }); }));
        r4.appendChild(bt("CONDIVIDI", function () { finale().then(function (b) { condividi(b, nm); }); }));
        r4.appendChild(bt("MANDA AL PC", function () { finale().then(function (b) { return JVfoto.invia(b, nm); }).then(function (e) { msg(e === "subito" ? "Copiato sul PC." : "In coda: parte quando il PC e' raggiungibile."); aggCoda(); }); }));
        pn.appendChild(r4); ov.appendChild(pn); rendi();
      }, function () { msg("Non riesco ad aprire la foto.", true); });
    }
  };
})();
