"""Impostazioni di Jarvis: lette e salvate da config.json (solo campi consentiti)."""
import json
import re

import base

F = base.FILE_CONFIG
VOCI = ("it-IT-IsabellaNeural", "it-IT-DiegoNeural", "it-IT-ElsaNeural")
AI = ("gemini", "openrouter", "cohere", "groq", "mistral")


def _nome_in_memoria():
    try:
        import memoria
        for f in memoria.fatti():
            m = re.match(r"Si chiama (.+?)\.?$", f)
            if m:
                return m.group(1)
    except Exception:
        pass
    return ""


def _anticipo():
    try:
        return max(0, min(120, int(base.CONFIG.get("agenda_anticipo", 10))))
    except Exception:
        return 10


def _vosk():
    try:
        import vosk_it
        return vosk_it.disponibile()
    except Exception:
        return False


def leggi():
    c = base.CONFIG
    k = c.get("ai_chiavi") or {}
    return {
        "nome": c.get("nome_utente") or _nome_in_memoria(),
        "citta": c.get("citta", ""),
        "voce": c.get("voce", VOCI[0]),
        "voce_velocita": c.get("voce_velocita", "+4%"),
        "voce_tono": c.get("voce_tono", "+0Hz"),
        "riconoscimento": c.get("riconoscimento", "auto"),
        "vosk_pronto": _vosk(),
        "musica": "spotify" if (c.get("musica") == "spotify" and base.EDIZIONE == "prime") else "youtube",
        "edizione": base.EDIZIONE,
        "usa_outlook": bool(c.get("usa_outlook")),
        "google_presente": bool(c.get("google_ical")),
        "briefing_automatico": bool(c.get("briefing_automatico")),
        "ricapitolo_sera": c.get("ricapitolo_sera") is not False,
        "ricapitolo_ora": int(c.get("ricapitolo_ora", 19)),
        "briefing_notizie": c.get("briefing_notizie", True) is not False,
        "agenda_anticipo": _anticipo(),
        "mail_avvisi": c.get("mail_avvisi", "tutte") if c.get("mail_avvisi") in ("tutte", "importanti", "nessuna") else "tutte",
        "mail_importanti": ", ".join(c.get("mail_importanti", [])) if isinstance(c.get("mail_importanti"), list) else str(c.get("mail_importanti") or ""),
        "sentinel_avvisi": c.get("sentinel_avvisi", True) is not False,
        "sentinel_disco": c.get("sentinel_disco", True) is not False,
        "sentinel_ram": c.get("sentinel_ram", True) is not False,
        "sentinel_cpu": c.get("sentinel_cpu", True) is not False,
        "sentinel_bat": c.get("sentinel_bat", True) is not False,
        "sentinel_rete": c.get("sentinel_rete", True) is not False,
        "sentinel_riavvio": c.get("sentinel_riavvio", True) is not False,
        "agenda_conflitti": c.get("agenda_conflitti", True) is not False,
        "agenda_pranzo": c.get("agenda_pranzo", True) is not False,
        "agenda_inizio": int(c.get("agenda_inizio", 9) or 9),
        "agenda_fine": int(c.get("agenda_fine", 18) or 18),
        "whatsapp": bool(c.get("whatsapp")),
        "ascolto_sempre": bool(c.get("ascolto_sempre")),
        "whatsapp_avvisi": c.get("whatsapp_avvisi", True) is not False,
        "whatsapp_telefono": c.get("whatsapp_telefono", True) is not False,
        "chiavi": {n: bool(k.get(n)) for n in AI},
        "proxy_url": c.get("proxy_url", ""),
        "proxy_presente": bool(c.get("proxy_chiave")),
    }


def salva(d):
    if not isinstance(d, dict):
        return leggi()
    prima = leggi()
    with open(F, encoding="utf-8-sig") as f:
        cfg = json.load(f)

    nome = str(d.get("nome", "")).strip()[:40]
    if nome and nome != prima["nome"]:
        cfg["nome_utente"] = nome
        try:
            import memoria
            memoria.dimentica("Si chiama")
            memoria.aggiungi("Si chiama " + nome)
        except Exception:
            pass
    if "citta" in d:
        citta = str(d["citta"]).strip()[:60]
        if citta:
            cfg["citta"] = citta
        else:
            cfg.pop("citta", None)
        if citta != prima["citta"]:
            try:
                import memoria
                if citta:
                    memoria.dimentica("Vive a")
                    memoria.aggiungi("Vive a " + citta)
            except Exception:
                pass
    if d.get("voce") in VOCI:
        cfg["voce"] = d["voce"]
    import re as _re
    if d.get("riconoscimento") in ("auto", "offline", "google"):
        cfg["riconoscimento"] = d["riconoscimento"]
    if isinstance(d.get("voce_velocita"), str) and _re.fullmatch(r"[+-]\d{1,2}%", d["voce_velocita"]):
        cfg["voce_velocita"] = d["voce_velocita"]
    if isinstance(d.get("voce_tono"), str) and _re.fullmatch(r"[+-]\d{1,2}Hz", d["voce_tono"]):
        cfg["voce_tono"] = d["voce_tono"]
    if d.get("musica") == "youtube" or (d.get("musica") == "spotify" and base.EDIZIONE == "prime"):
        cfg["musica"] = d["musica"]
    for k in ("ascolto_sempre", "usa_outlook", "briefing_automatico", "ricapitolo_sera", "briefing_notizie", "whatsapp", "whatsapp_avvisi", "whatsapp_telefono", "agenda_conflitti", "agenda_pranzo", "sentinel_avvisi", "sentinel_disco", "sentinel_ram", "sentinel_cpu", "sentinel_bat", "sentinel_rete", "sentinel_riavvio"):
        if k in d:
            cfg[k] = bool(d[k])
    if "agenda_anticipo" in d:
        try:
            cfg["agenda_anticipo"] = max(0, min(120, int(d["agenda_anticipo"])))
        except Exception:
            pass
    for k, lo, hi in (("agenda_inizio", 5, 12), ("agenda_fine", 14, 23), ("ricapitolo_ora", 16, 22)):
        if k in d:
            try:
                cfg[k] = max(lo, min(hi, int(d[k])))
            except Exception:
                pass
    if d.get("mail_avvisi") in ("tutte", "importanti", "nessuna"):
        cfg["mail_avvisi"] = d["mail_avvisi"]
    if "mail_importanti" in d:
        voci = [x.strip()[:40] for x in str(d["mail_importanti"]).split(",") if x.strip()]
        cfg["mail_importanti"] = voci[:30]
    url = str(d.get("google_ical", "")).strip()
    if url.startswith("https://") and " " not in url:
        cfg["google_ical"] = [url]
    elif d.get("google_rimuovi"):
        cfg["google_ical"] = []
    pu = str(d.get("proxy_url", "")).strip()
    if pu.startswith("https://") and " " not in pu and len(pu) < 200:
        cfg["proxy_url"] = pu.rstrip("/")
    elif "proxy_url" in d and not pu:
        cfg.pop("proxy_url", None)
        cfg.pop("proxy_chiave", None)
    pk = str(d.get("proxy_chiave", "")).strip()
    if pk and " " not in pk and 8 <= len(pk) < 200:
        cfg["proxy_chiave"] = pk
    chiavi = cfg.get("ai_chiavi") or {}
    for n, v in (d.get("chiavi") or {}).items():
        v = str(v).strip()
        if n in AI and v and " " not in v and len(v) < 300:
            chiavi[n] = v
    cfg["ai_chiavi"] = chiavi

    with open(F, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    base.CONFIG.clear()
    base.CONFIG.update(cfg)

    dopo = leggi()
    if dopo["citta"] != prima["citta"]:
        try:
            import live
            live._cambio.set()  # rilegge posizione e meteo
        except Exception:
            pass
    if dopo["whatsapp"] != prima["whatsapp"]:
        try:
            import wa_ponte
            wa_ponte.imposta(dopo["whatsapp"])
        except Exception as e:
            print("(whatsapp:", e, ")")
    return dopo
