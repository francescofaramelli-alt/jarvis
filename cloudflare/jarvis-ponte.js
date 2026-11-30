// Ponte personale di Jarvis (Cloudflare Worker, piano gratuito).
// Inoltra al telefono, in modo privato e veloce, le richieste che il browser da solo non puo' fare.
// Serve la variabile segreta CHIAVE (la scegli tu, la stessa che scrivi in Jarvis).
const VIETATI = /^(localhost|.*\.local|.*\.internal|127\.|10\.|192\.168\.|169\.254\.|172\.(1[6-9]|2\d|3[01])\.|0\.|\[)/i;
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "X-Jarvis, X-Fwd-Authorization, X-Fwd-Content-Type, Content-Type",
  "Access-Control-Max-Age": "86400",
};
export default {
  async fetch(req, env) {
    if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
    const u = new URL(req.url);
    if (!env.CHIAVE || req.headers.get("X-Jarvis") !== env.CHIAVE) {
      return new Response("non autorizzato", { status: 401, headers: CORS });
    }
    if (u.pathname === "/ping") return new Response("ok", { headers: CORS });
    if (u.pathname !== "/p") return new Response("non trovato", { status: 404, headers: CORS });
    let t;
    try { t = new URL(u.searchParams.get("u")); } catch (e) { return new Response("indirizzo non valido", { status: 400, headers: CORS }); }
    if (t.protocol !== "https:" || VIETATI.test(t.hostname)) return new Response("indirizzo non consentito", { status: 400, headers: CORS });
    const h = new Headers({ "User-Agent": "Mozilla/5.0 (Linux; Android 14) JarvisPonte" });
    const a = req.headers.get("X-Fwd-Authorization"); if (a) h.set("Authorization", a);
    const c = req.headers.get("X-Fwd-Content-Type"); if (c) h.set("Content-Type", c);
    const secondi = Math.max(0, Math.min(3600, parseInt(u.searchParams.get("t") || "0", 10) || 0));
    const init = { method: req.method, headers: h, redirect: "follow" };
    if (req.method !== "GET" && req.method !== "HEAD") init.body = await req.arrayBuffer();
    if (req.method === "GET" && secondi) init.cf = { cacheTtl: secondi, cacheEverything: true };
    let r;
    try { r = await fetch(t.toString(), init); } catch (e) { return new Response("il sito non risponde", { status: 502, headers: CORS }); }
    const o = new Headers(CORS);
    const tipo = r.headers.get("Content-Type"); if (tipo) o.set("Content-Type", tipo);
    return new Response(r.body, { status: r.status, headers: o });
  },
};
