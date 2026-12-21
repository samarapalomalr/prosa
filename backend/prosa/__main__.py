"""Roda o site no computador: python -m prosa (porta 8002, ou a variável PORT)."""
import os
from pathlib import Path

import uvicorn

env = Path(__file__).resolve().parents[1] / ".env"
if env.exists():
    for line in env.read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

uvicorn.run("prosa.api:app", host="127.0.0.1", port=int(os.getenv("PORT", "8002")), reload=False)
