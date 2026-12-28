"""API do Prosa (FastAPI) e o site estático."""
from __future__ import annotations

import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, placement, service, voice
from .db import DB, SemBanco
from .scenarios import SCENARIOS, public
from .tutor import get_tutor

logging.basicConfig(level=logging.INFO)
FRONT = Path(__file__).resolve().parents[2] / "frontend"
COOKIE = "prosa_sessao"

app = FastAPI(title="Prosa", docs_url=None, redoc_url=None)
_db: DB | None = None


def db() -> DB:
    global _db
    if _db is None:
        _db = DB()
    return _db


# ------------------------------------------------------------------ limites simples por IP
_hits: dict[str, deque] = defaultdict(deque)


def limit(request: Request, key: str, n: int, seconds: int):
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    q = _hits[f"{key}:{ip}"]
    now = time.time()
    while q and q[0] < now - seconds:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "Muitas tentativas. Espere alguns minutos e tente de novo.")
    q.append(now)


def current_user(request: Request) -> dict:
    user = auth.user_from_token(db(), request.cookies.get(COOKIE))
    if not user:
        raise HTTPException(401, "Entre na sua conta para continuar.")
    return user


def set_cookie(request: Request, resp: Response, token: str):
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    resp.set_cookie(COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="lax", secure=https, path="/")


@app.exception_handler(service.ServiceError)
async def service_error(_, exc: service.ServiceError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(auth.AuthError)
async def auth_error(_, exc: auth.AuthError):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(SemBanco)
async def no_database(_, exc: SemBanco):
    return JSONResponse({"detail": str(exc)}, status_code=503)


# ------------------------------------------------------------------ contas
class Register(BaseModel):
    name: str = Field(max_length=60)
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@app.post("/api/conta")
def register(body: Register, request: Request, response: Response):
    limit(request, "conta", 5, 600)
    user = auth.register(db(), body.email, body.password, body.name)
    set_cookie(request, response, auth.new_session(db(), user["id"]))
    return user


@app.post("/api/entrar")
def login(body: Login, request: Request, response: Response):
    limit(request, "entrar", 10, 600)
    user = auth.login(db(), body.email, body.password)
    set_cookie(request, response, auth.new_session(db(), user["id"]))
    return user


@app.post("/api/sair")
def logout(request: Request, response: Response):
    auth.end_session(db(), request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@app.get("/api/eu")
def me(user: dict = Depends(current_user)):
    voice.wake()
    return user


# ------------------------------------------------------------------ conteúdo
@app.get("/api/saude")
def health():
    return {"ok": True, "tutor": get_tutor().name, "banco": db().kind}


@app.get("/api/cenarios")
def scenarios():
    return [public(s) for s in SCENARIOS]


@app.get("/api/nivel")
def placement_questions():
    return placement.public_questions()


class Answers(BaseModel):
    answers: dict[str, int]


@app.post("/api/nivel")
def placement_submit(body: Answers, user: dict = Depends(current_user)):
    return service.save_placement(db(), user, body.answers)


# ------------------------------------------------------------------ conversa
class Start(BaseModel):
    scenario: str = Field(max_length=40)


class Turn(BaseModel):
    text: str = Field(max_length=600)
    spoken: bool = False


@app.post("/api/conversas")
def start(body: Start, user: dict = Depends(current_user)):
    voice.wake()
    return service.start(db(), user, body.scenario)


@app.get("/api/conversas/{cid}")
def get_conv(cid: int, user: dict = Depends(current_user)):
    return service.conversation(db(), user, cid)


@app.post("/api/conversas/{cid}/fala")
def turn(cid: int, body: Turn, request: Request, user: dict = Depends(current_user)):
    limit(request, "fala", 20, 60)
    return service.turn(db(), user, cid, body.text, body.spoken)


@app.post("/api/conversas/{cid}/fim")
def end(cid: int, user: dict = Depends(current_user)):
    return service.end(db(), user, cid)


# ------------------------------------------------------------------ voz
class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=voice.MAX_TEXT)
    voice: str = Field(default="af_heart", max_length=20)


@app.post("/api/voz")
def speech(body: Speech, request: Request, user: dict = Depends(current_user)):
    limit(request, "voz", 40, 60)
    try:
        return Response(voice.synth(body.text, body.voice), media_type="audio/wav", headers={"Cache-Control": "no-store"})
    except voice.VoiceError:
        raise HTTPException(502, "A voz da tutora não respondeu.")


AUDIO = {"audio/webm": "audio/webm", "audio/ogg": "audio/ogg", "audio/mp4": "audio/m4a"}
MAX_AUDIO = 2 * 1024 * 1024


@app.post("/api/transcrever")
async def transcribe(request: Request, user: dict = Depends(current_user)):
    limit(request, "ouvir", 15, 60)
    limit(request, "ouvir-dia", 150, 86400)
    mime = AUDIO.get(request.headers.get("content-type", "").split(";")[0].strip())
    if not mime:
        raise HTTPException(415, "Este navegador gravou num formato que o servidor não lê. Digite a frase.")
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO:
            raise HTTPException(413, "A gravação ficou longa demais. Fale uma frase por vez.")
    tutor = get_tutor()
    if not hasattr(tutor, "transcribe"):
        raise HTTPException(409, "Sem a IA ligada, neste navegador só dá para digitar. No Chrome dá para falar.")
    try:
        return {"text": await run_in_threadpool(tutor.transcribe, bytes(audio), mime)}
    except Exception as e:
        logging.getLogger("prosa").warning("transcrição falhou: %s", type(e).__name__)
        raise HTTPException(500, "Não consegui transcrever agora. Tente de novo ou digite.")


# ------------------------------------------------------------------ revisão e progresso
class ReviewAnswer(BaseModel):
    kind: str = Field(max_length=10)
    id: int
    answer: str = Field(default="", max_length=600)
    knew: bool | None = None


@app.get("/api/revisao")
def review(user: dict = Depends(current_user)):
    return service.review_due(db(), user)


@app.post("/api/revisao")
def review_answer(body: ReviewAnswer, user: dict = Depends(current_user)):
    return service.review_answer(db(), user, body.kind, body.id, body.answer, body.knew)


@app.get("/api/progresso")
def progress(user: dict = Depends(current_user)):
    return service.progress(db(), user)


# ------------------------------------------------------------------ site
if FRONT.exists():  # na Vercel, o site sai da CDN e não vem junto com a API
    app.mount("/static", StaticFiles(directory=FRONT), name="static")


@app.get("/")
def index():
    return FileResponse(FRONT / "index.html", headers={"Cache-Control": "no-cache"})


@app.on_event("startup")
def warm():
    try:
        db()
    except Exception as e:  # a API sobe mesmo assim e explica o erro em cada pedido
        logging.getLogger("prosa").warning("banco indisponível: %s", type(e).__name__)
    get_tutor()
