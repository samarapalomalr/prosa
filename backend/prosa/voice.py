"""Voz neural da tutora (Kokoro), gerada pela função de voz do PointRead na Vercel.

O modelo não cabe na memória do plano gratuito do Render, então o servidor só pede o áudio e
guarda os mais recentes. Se a função falhar, o site usa a voz do navegador.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict

log = logging.getLogger("prosa.voz")

PADRAO = "https://pointread.vercel.app/api/voz"
VOICES = {"af_heart", "af_bella", "am_michael", "bf_emma", "bm_george"}
MAX_TEXT = 600
MAX_CACHE = 16 * 1024 * 1024

_cache: OrderedDict[tuple[str, str], bytes] = OrderedDict()
_lock = threading.Lock()
_last_wake = 0.0


class VoiceError(Exception):
    pass


def url() -> str:
    """VOZ_URL vazia desliga a voz neural."""
    return os.getenv("VOZ_URL", PADRAO).strip()


def synth(text: str, voice: str) -> bytes:
    text = " ".join(text.split())
    if voice not in VOICES or not text or len(text) > MAX_TEXT or not url():
        raise VoiceError("pedido inválido")
    if text[-1].isalnum():
        text += "."  # sem ponto, palavra solta sai sem entonação
    key = (voice, text)
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    req = urllib.request.Request(url(), data=json.dumps({"voz": voice, "t": text}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "prosa"})
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            audio = r.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        log.warning("voz indisponível: %s", e)
        raise VoiceError(str(e)) from e
    if audio[:4] != b"RIFF":
        raise VoiceError("resposta sem áudio")
    log.info("voz: %d letras em %.1f s", len(text), time.time() - start)
    with _lock:
        _cache[key] = audio
        while sum(map(len, _cache.values())) > MAX_CACHE:
            _cache.popitem(last=False)
    return audio


def wake() -> None:
    """Acorda a função em segundo plano, para a primeira fala não esperar o modelo carregar."""
    global _last_wake
    if not url() or time.time() - _last_wake < 240:
        return
    _last_wake = time.time()

    def ping():
        try:
            urllib.request.urlopen(urllib.request.Request(url(), headers={"User-Agent": "prosa"}), timeout=40).close()
        except OSError as e:
            log.warning("a função de voz não acordou: %s", e)

    threading.Thread(target=ping, daemon=True).start()
