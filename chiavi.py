"""Salva le chiavi gratuite delle AI in config.json (restano solo sul tuo PC)."""
import json
from pathlib import Path

import base
F = base.FILE_CONFIG
GUIDA = {
    "gemini": ("GEMINI", "https://aistudio.google.com/apikey  (con il tuo account Google)"),
    "openrouter": ("OPENROUTER", "https://openrouter.ai/keys  (account gratuito)"),
    "cohere": ("COHERE", "https://dashboard.cohere.com/api-keys  (chiave 'Trial', gratuita)"),
}
cfg = json.loads(F.read_text(encoding="utf-8-sig"))
chiavi = cfg.get("ai_chiavi", {}) or {}
print("Incolla la chiave e premi Invio. Se non la hai o vuoi lasciare quella attuale, premi solo Invio.\n")
for k, (nome, dove) in GUIDA.items():
    stato = "gia' presente" if chiavi.get(k) else "mancante"
    print(f"{nome} ({stato}) - la crei qui: {dove}")
    v = input("  chiave: ").strip()
    if v:
        chiavi[k] = v
    print()
cfg["ai_chiavi"] = chiavi
F.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
print("Fatto. Chiavi salvate:", ", ".join(k for k in GUIDA if chiavi.get(k)) or "nessuna")
