"""Mostra perche' OpenRouter risponde 400 (non stampa mai la chiave)."""
import json
import urllib.error
import urllib.request
from pathlib import Path

k = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8-sig")).get("ai_chiavi", {}).get("openrouter", "")
print("Chiave presente:", bool(k), "| lunghezza:", len(k))
URL = "https://openrouter.ai/api/v1"


def chiama(path, corpo=None):
    h = {"User-Agent": "Jarvis/1.0", "Content-Type": "application/json", "Authorization": "Bearer " + k}
    req = urllib.request.Request(URL + path, data=json.dumps(corpo).encode() if corpo else None, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:
        return "ERRORE", str(e)


s, b = chiama("/models")
ids = []
if s == 200:
    ids = [m["id"] for m in json.loads(b).get("data", []) if m["id"].endswith(":free")]
print("Modelli gratuiti trovati:", len(ids), "(stato", s, ")")
prova = [x for x in ("openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free") if x in ids] + [x for x in ids if "gpt-oss" not in x and "llama-3.3" not in x][:4]
msg = [{"role": "user", "content": "Rispondi solo: ok"}]
for m in prova:
    for nome, extra in (("semplice", {}), ("con reasoning_effort", {"reasoning_effort": "low"})):
        s, b = chiama("/chat/completions", dict({"model": m, "messages": msg, "max_tokens": 50}, **extra))
        try:
            j = json.loads(b)
            esito = (j.get("error", {}) or {}).get("message") or (j["choices"][0]["message"].get("content") or "")[:60]
        except Exception:
            esito = b[:200]
        print(f"{m} [{nome}] -> {s}: {esito}")
