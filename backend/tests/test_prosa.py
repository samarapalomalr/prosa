import json
import time

import pytest

from prosa import auth, placement, service
from prosa.db import DB
from prosa.scenarios import SCENARIOS
from prosa.tutor import DemoTutor, demo_correct, normalize, parse_json


@pytest.fixture
def db():
    return DB(":memory:")


@pytest.fixture
def user(db):
    return auth.register(db, "Samara@Example.com", "senha-forte-1", "Samara")


# ------------------------------------------------------------------ contas
def test_senha_com_scrypt_e_login(db, user):
    row = db.one("SELECT pw_hash FROM users WHERE id = ?", (user["id"],))
    assert row["pw_hash"].startswith("scrypt$") and "senha-forte-1" not in row["pw_hash"]
    assert auth.login(db, "samara@example.com", "senha-forte-1")["name"] == "Samara"
    with pytest.raises(auth.AuthError):
        auth.login(db, "samara@example.com", "errada123")
    with pytest.raises(auth.AuthError):
        auth.login(db, "ninguem@example.com", "senha-forte-1")


def test_validacoes_e_email_repetido(db, user):
    for email, pw, name in [("sem-arroba", "12345678", "A"), ("a@b.com", "curta", "A"), ("a@b.com", "12345678", "")]:
        with pytest.raises(auth.AuthError):
            auth.register(db, email, pw, name)
    with pytest.raises(auth.AuthError):
        auth.register(db, "SAMARA@example.com", "outra-senha", "Outra")


def test_sessao_guarda_so_o_hash_e_expira(db, user):
    token = auth.new_session(db, user["id"])
    assert auth.user_from_token(db, token)["id"] == user["id"]
    assert not db.one("SELECT * FROM sessions WHERE token_hash = ?", (token,))
    db.run("UPDATE sessions SET expires_at = ?", (time.time() - 1,))
    assert auth.user_from_token(db, token) is None
    t2 = auth.new_session(db, user["id"])
    auth.end_session(db, t2)
    assert auth.user_from_token(db, t2) is None


# ------------------------------------------------------------------ correções do modo demonstração
@pytest.mark.parametrize("frase, esperado, tipo", [
    ("I have 22 years", "I am 22 years old", "falso cognato"),
    ("She go to the university every day", "She goes to the university every day", "concordância"),
    ("It depends of the weather", "It depends on the weather", "preposição"),
    ("I didn't went to the party", "I didn't go to the party", "tempo verbal"),
    ("I live here since 3 years", "I live here for 3 years", "preposição"),
    ("i am student of computer science", "I am a student of computer science", "artigo"),
    ("This one is more cheap", "This one is cheaper", "estrutura"),
])
def test_regras_de_correcao(frase, esperado, tipo):
    c = demo_correct(frase)
    assert not c["ok"]
    assert c["corrected"] == esperado
    assert c["errors"][0]["type"] == tipo and c["errors"][0]["why"]


def test_frase_certa_nao_e_corrigida():
    c = demo_correct("I'm in my last year of Computer Science.")
    assert c["ok"] and c["errors"] == []


# ------------------------------------------------------------------ formato da resposta do modelo
def test_normaliza_resposta_baguncada():
    raw = parse_json('Claro! ```json\n{"reply": "Nice!", "correction": {"ok": false, "corrected": "He goes", '
                     '"errors": [{"type": "Agreement", "wrong": "go", "right": "goes", "why": "3ª pessoa"}, {"type": "x"}]},'
                     '"vocab": [{"word": "nice"}, {"word": "a"}, {"word": "b"}], "suggestions": ["a", "", "b", "c"], "goals_done": [0, "2", 7, "x"]}\n```')
    out = normalize(raw, "He go")
    assert out["correction"]["errors"] == [{"type": "concordância", "wrong": "go", "right": "goes", "why": "3ª pessoa"}]
    assert len(out["vocab"]) == 2 and out["suggestions"] == ["a", "b"]
    assert out["goals_done"] == [0, 2]


def test_sem_erros_corrected_e_a_propria_frase():
    out = normalize({"reply": "Ok", "correction": {"ok": True, "corrected": "outra coisa", "errors": []}, "better": "I agree."}, "I agree")
    assert out["correction"] == {"ok": True, "corrected": "I agree", "errors": []}
    assert out["better"] == ""


# ------------------------------------------------------------------ conversa completa
def test_conversa_com_correcoes_metas_e_resumo(db, user):
    c = service.start(db, user, "entrevista")
    assert c["messages"][0]["role"] == "tutor"
    tutor = DemoTutor()
    r1 = service.turn(db, user, c["id"], "My name is Samara and I am student of computer science", spoken=True, tutor=tutor)
    assert not r1["correction"]["ok"] and 0 in r1["goals"]
    r2 = service.turn(db, user, c["id"], "I built an app that recognizes historic buildings", tutor=tutor)
    assert r2["correction"]["ok"] and 1 in r2["goals"]
    r3 = service.turn(db, user, c["id"], "What does a typical day look like?", tutor=tutor)
    assert r3["goals"] == [0, 1, 2]
    s = service.end(db, user, c["id"])
    assert s["turns"] == 3 and s["accuracy"] == 67
    assert s["errors_by_type"] == [("artigo", 1)]
    assert all(g["done"] for g in s["goals"])
    with pytest.raises(service.ServiceError):
        service.turn(db, user, c["id"], "Hello again", tutor=tutor)


def test_tutor_com_falha_cai_no_modo_de_regras(db, user):
    class Quebrada:
        def turn(self, *a):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
    c = service.start(db, user, "restaurante")
    r = service.turn(db, user, c["id"], "I would like a water", tutor=Quebrada())
    assert r["fallback"] and r["reply"]


def test_outra_pessoa_nao_ve_a_conversa(db, user):
    outra = auth.register(db, "outra@example.com", "12345678", "Outra")
    c = service.start(db, user, "hotel")
    with pytest.raises(service.ServiceError) as e:
        service.turn(db, outra, c["id"], "hi", tutor=DemoTutor())
    assert e.value.status == 404


def test_limite_diario(db, user, monkeypatch):
    monkeypatch.setattr(service, "MAX_TURNS_DAY", 2)
    c = service.start(db, user, "loja")
    service.turn(db, user, c["id"], "Hello", tutor=DemoTutor())
    service.turn(db, user, c["id"], "Hi", tutor=DemoTutor())
    with pytest.raises(service.ServiceError) as e:
        service.turn(db, user, c["id"], "Hey", tutor=DemoTutor())
    assert e.value.status == 429


# ------------------------------------------------------------------ revisão e progresso
def test_revisao_espacada(db, user):
    c = service.start(db, user, "aeroporto")
    service.turn(db, user, c["id"], "I have 22 years and I am flying to London", tutor=DemoTutor())
    service.turn(db, user, c["id"], "Yes, one bag. I'd like a window seat", tutor=DemoTutor())
    assert service.review_due(db, user) == []  # a primeira revisão fica para depois de 1 hora
    db.run("UPDATE mistakes SET due_at = 0"); db.run("UPDATE vocab SET due_at = 0")
    items = service.review_due(db, user)
    erro = next(i for i in items if i["kind"] == "erro")
    r = service.review_answer(db, user, "erro", erro["id"], "i am 22 years old and i am flying to london!")
    assert r["correct"] and r["box"] == 2
    r = service.review_answer(db, user, "erro", erro["id"], "errado")
    assert not r["correct"] and r["box"] == 1
    palavras = [i for i in items if i["kind"] == "palavra"]
    assert palavras and service.review_answer(db, user, "palavra", palavras[0]["id"], knew=True)["box"] == 2


def test_progresso(db, user):
    c = service.start(db, user, "reuniao")
    service.turn(db, user, c["id"], "Yesterday I fixed a bug", spoken=True, tutor=DemoTutor())
    service.turn(db, user, c["id"], "Today he go to the office", tutor=DemoTutor())
    p = service.progress(db, user)
    assert p["conversations"] == 1 and p["sentences"] == 2 and p["spoken"] == 1
    assert p["accuracy"] == 50 and p["streak"] == 1
    assert p["errors_by_type"] == [("concordância", 1)]


# ------------------------------------------------------------------ teste de nível
def test_nivel():
    qs = placement.QUESTIONS
    assert len(qs) == 20 and all(0 <= q["answer"] < len(q["options"]) for q in qs)
    tudo = {str(i): q["answer"] for i, q in enumerate(qs)}
    assert placement.score(tudo)["level"] == "C1"
    ate_b1 = {str(i): q["answer"] for i, q in enumerate(qs) if q["level"] in ("A1", "A2", "B1")}
    assert placement.score(ate_b1)["level"] == "B1"
    # acertar o C1 sem saber o A2 não pula níveis
    pulando = {str(i): q["answer"] for i, q in enumerate(qs) if q["level"] in ("A1", "C1")}
    assert placement.score(pulando)["level"] == "A1"


def test_nivel_salvo_no_usuario(db, user):
    res = service.save_placement(db, user, {str(i): q["answer"] for i, q in enumerate(placement.QUESTIONS)})
    assert res["level"] == "C1"
    assert db.one("SELECT level FROM users WHERE id = ?", (user["id"],))["level"] == "C1"


def test_cenarios_bem_formados():
    for s in SCENARIOS:
        assert len(s["goals"]) == 3 == len(s["goal_hints"])
        assert set(s["opener"]) == {"A", "B", "C"} and len(s["script"]) >= 3 and len(s["phrases"]) == 3


# ------------------------------------------------------------------ voz e transcrição
class _Resp:
    def __init__(self, data): self.data = data
    def read(self): return self.data
    def __enter__(self): return self
    def __exit__(self, *a): return False


def test_voz_usa_cache_e_manda_o_formato_da_funcao(monkeypatch):
    from prosa import voice
    voice._cache.clear()
    pedidos = []
    monkeypatch.setattr(voice.urllib.request, "urlopen", lambda r, timeout: pedidos.append(json.loads(r.data)) or _Resp(b"RIFFabc"))
    assert voice.synth("Hello  there.", "af_heart") == voice.synth("Hello there.", "af_heart") == b"RIFFabc"
    assert pedidos == [{"voz": "af_heart", "t": "Hello there."}]


def test_voz_recusa_pedido_invalido_e_avisa_falha(monkeypatch):
    from prosa import voice
    voice._cache.clear()
    def cai(*a, **k): raise voice.urllib.error.URLError("fora do ar")
    monkeypatch.setattr(voice.urllib.request, "urlopen", cai)
    for text, v in [("Hi.", "outra"), ("", "af_heart"), ("a" * 601, "af_heart"), ("Hi.", "af_heart")]:
        with pytest.raises(voice.VoiceError):
            voice.synth(text, v)


def test_voz_limita_o_cache(monkeypatch):
    from prosa import voice
    voice._cache.clear()
    monkeypatch.setattr(voice, "MAX_CACHE", 25)
    monkeypatch.setattr(voice.urllib.request, "urlopen", lambda r, timeout: _Resp(b"RIFF123456"))
    for i in range(5):
        voice.synth(f"Line {i}.", "af_heart")
    assert [k[1] for k in voice._cache] == ["Line 3.", "Line 4."]


def test_transcricao_aceita_json_e_audio_sem_fala():
    from types import SimpleNamespace as NS
    from prosa.tutor import GeminiTutor
    t = GeminiTutor.__new__(GeminiTutor)
    t.model = "m"
    t.types = NS(GenerateContentConfig=lambda **k: k, ThinkingConfig=lambda **k: k, Part=NS(from_bytes=lambda **k: k))
    saidas = iter(['{"text": "I have 22 years"}', '{"text": ""}'])
    t.client = NS(models=NS(generate_content=lambda **k: NS(text=next(saidas))))
    assert t.transcribe(b"x", "audio/ogg") == "I have 22 years"
    assert t.transcribe(b"x", "audio/ogg") == ""
