"""Regras do Prosa sem depender de HTTP: conversas, correções, revisão espaçada e progresso."""
from __future__ import annotations

import json
import logging
import os
import re
import time
from collections import Counter
from datetime import datetime, timedelta, timezone

from . import placement
from .scenarios import BY_ID, public
from .tutor import DemoTutor, get_tutor, opener

log = logging.getLogger("prosa")

MAX_TURNS_DAY = int(os.getenv("MAX_TURNS_DAY", "150"))
TZ = timezone(timedelta(hours=int(os.getenv("TZ_OFFSET_HOURS", "-3"))))
BOX_DAYS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 16}   # caixas de Leitner: dias até a próxima revisão


class ServiceError(ValueError):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def _conv(db, user, conv_id: int) -> dict:
    c = db.one("SELECT * FROM conversations WHERE id = ? AND user_id = ?", (conv_id, user["id"]))
    if not c:
        raise ServiceError("Conversa não encontrada.", 404)
    return c


def _history(db, conv_id: int) -> list[dict]:
    rows = db.all("SELECT role, text FROM messages WHERE conversation_id = ? ORDER BY id", (conv_id,))
    return rows


# ------------------------------------------------------------------ conversa
def start(db, user, scenario_id: str) -> dict:
    sc = BY_ID.get(scenario_id)
    if not sc:
        raise ServiceError("Cenário desconhecido.")
    level = user.get("level") or "B1"
    now = time.time()
    cid = db.insert("INSERT INTO conversations (user_id, scenario, level, started_at, goals) VALUES (?, ?, ?, ?, '[]')",
                    (user["id"], sc["id"], level, now))
    first = opener(sc, level)
    db.insert("INSERT INTO messages (conversation_id, user_id, role, text, extra, created_at) VALUES (?, ?, 'tutor', ?, ?, ?)",
              (cid, user["id"], first, json.dumps({"reply_pt": "", "vocab": [], "suggestions": [p[0] for p in sc["phrases"][:2]]}), now))
    return {"id": cid, "scenario": public(sc), "level": level,
            "messages": [{"role": "tutor", "text": first, "suggestions": [p[0] for p in sc["phrases"][:2]]}], "goals": []}


def turns_today(db, user) -> int:
    start_day = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    row = db.one("SELECT COUNT(*) AS n FROM messages WHERE user_id = ? AND role = 'user' AND created_at >= ?", (user["id"], start_day))
    return int(row["n"])


def turn(db, user, conv_id: int, text: str, spoken: bool = False, tutor=None) -> dict:
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if not text:
        raise ServiceError("Diga ou escreva alguma coisa.")
    if len(text) > 600:
        raise ServiceError("Mensagem longa demais. Tente falar em frases mais curtas.")
    conv = _conv(db, user, conv_id)
    if conv["ended_at"]:
        raise ServiceError("Essa conversa já terminou. Comece outra.")
    if turns_today(db, user) >= MAX_TURNS_DAY:
        raise ServiceError("Você chegou ao limite de mensagens de hoje. Volte amanhã para continuar praticando!", 429)
    sc = BY_ID[conv["scenario"]]
    history = _history(db, conv_id)
    tutor = tutor or get_tutor()
    fallback = False
    try:
        out = tutor.turn(sc, conv["level"], history, text)
    except Exception as e:  # cota do Gemini, rede, JSON inválido: a conversa continua no modo de regras
        log.warning("tutor falhou (%s); usando o modo demonstração neste turno", e)
        out, fallback = DemoTutor().turn(sc, conv["level"], history, text), True
    now = time.time()
    db.insert("INSERT INTO messages (conversation_id, user_id, role, text, extra, spoken, created_at) VALUES (?, ?, 'user', ?, ?, ?, ?)",
              (conv_id, user["id"], text, json.dumps({"correction": out["correction"], "better": out["better"]}), int(bool(spoken)), now))
    db.insert("INSERT INTO messages (conversation_id, user_id, role, text, extra, created_at) VALUES (?, ?, 'tutor', ?, ?, ?)",
              (conv_id, user["id"], out["reply"], json.dumps({k: out[k] for k in ("reply_pt", "vocab", "suggestions")}), now))
    goals = sorted(set(json.loads(conv["goals"] or "[]")) | set(out["goals_done"]))
    db.run("UPDATE conversations SET goals = ? WHERE id = ?", (json.dumps(goals), conv_id))
    if out["correction"]["errors"]:
        e0 = out["correction"]["errors"]
        db.insert("INSERT INTO mistakes (user_id, kind, sentence, corrected, wrong, right_, why, box, due_at, created_at) "
                  "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                  (user["id"], e0[0]["type"], text, out["correction"]["corrected"],
                   "; ".join(e["wrong"] for e in e0), "; ".join(e["right"] for e in e0),
                   " ".join(e["why"] for e in e0), now + 3600, now))
    for v in out["vocab"]:
        db.run("INSERT INTO vocab (user_id, word, meaning, example, box, due_at, created_at) VALUES (?, ?, ?, ?, 1, ?, ?) "
               "ON CONFLICT (user_id, word) DO NOTHING", (user["id"], v["word"].lower(), v["meaning"], v["example"], now + 3600, now))
    return out | {"goals": goals, "fallback": fallback, "left_today": max(0, MAX_TURNS_DAY - turns_today(db, user))}


def end(db, user, conv_id: int) -> dict:
    conv = _conv(db, user, conv_id)
    now = time.time()
    if not conv["ended_at"]:
        db.run("UPDATE conversations SET ended_at = ? WHERE id = ?", (now, conv_id))
    return summary(db, user, conv_id)


def summary(db, user, conv_id: int) -> dict:
    conv = _conv(db, user, conv_id)
    msgs = db.all("SELECT role, text, extra, created_at FROM messages WHERE conversation_id = ? ORDER BY id", (conv_id,))
    mine = [m for m in msgs if m["role"] == "user"]
    corr = [json.loads(m["extra"] or "{}").get("correction", {}) for m in mine]
    errors = [e for c in corr for e in c.get("errors", [])]
    ok = sum(1 for c in corr if c.get("ok"))
    vocab = []
    for m in msgs:
        if m["role"] == "tutor":
            vocab += json.loads(m["extra"] or "{}").get("vocab", [])
    end_t = conv["ended_at"] or (msgs[-1]["created_at"] if msgs else conv["started_at"])
    sc = BY_ID[conv["scenario"]]
    goals = json.loads(conv["goals"] or "[]")
    return {
        "id": conv_id, "scenario": public(sc), "turns": len(mine),
        "minutes": round(max(0, end_t - conv["started_at"]) / 60, 1),
        "accuracy": round(100 * ok / len(mine)) if mine else None,
        "errors_by_type": Counter(e["type"] for e in errors).most_common(),
        "corrections": [{"said": m["text"], "corrected": c.get("corrected"), "errors": c.get("errors", [])}
                        for m, c in zip(mine, corr) if not c.get("ok")],
        "vocab": vocab, "goals": [{"text": g, "done": i in goals} for i, g in enumerate(sc["goals"])],
    }


def conversation(db, user, conv_id: int) -> dict:
    conv = _conv(db, user, conv_id)
    out = []
    for m in db.all("SELECT role, text, extra FROM messages WHERE conversation_id = ? ORDER BY id", (conv_id,)):
        extra = json.loads(m["extra"] or "{}")
        out.append({"role": m["role"], "text": m["text"], **extra})
    return {"id": conv_id, "scenario": public(BY_ID[conv["scenario"]]), "level": conv["level"],
            "goals": json.loads(conv["goals"] or "[]"), "ended": bool(conv["ended_at"]), "messages": out}


# ------------------------------------------------------------------ revisão espaçada
def _norm(s: str) -> str:
    s = (s or "").lower().replace("’", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^\w' ]", " ", s)).strip()


def review_due(db, user, limit: int = 12) -> list[dict]:
    now = time.time()
    items = []
    for r in db.all("SELECT * FROM mistakes WHERE user_id = ? AND due_at <= ? AND box <= 5 ORDER BY due_at LIMIT ?", (user["id"], now, limit)):
        items.append({"kind": "erro", "id": r["id"], "prompt": r["sentence"], "type": r["kind"], "why": r["why"], "box": r["box"]})
    for r in db.all("SELECT * FROM vocab WHERE user_id = ? AND due_at <= ? AND box <= 5 ORDER BY due_at LIMIT ?", (user["id"], now, limit)):
        items.append({"kind": "palavra", "id": r["id"], "prompt": r["word"], "meaning": r["meaning"], "example": r["example"], "box": r["box"]})
    items.sort(key=lambda i: (i["box"], i["kind"]))
    return items[:limit]


def _move(db, table: str, row: dict, correct: bool):
    box = min(6, row["box"] + 1) if correct else 1
    due = time.time() + BOX_DAYS.get(box, 30) * 86400 + (600 if not correct else 0)
    db.run(f"UPDATE {table} SET box = ?, due_at = ? WHERE id = ?", (box, due, row["id"]))
    return box


def review_answer(db, user, kind: str, item_id: int, answer: str = "", knew: bool | None = None) -> dict:
    if kind == "erro":
        row = db.one("SELECT * FROM mistakes WHERE id = ? AND user_id = ?", (item_id, user["id"]))
        if not row:
            raise ServiceError("Item não encontrado.", 404)
        correct = _norm(answer) == _norm(row["corrected"])
        box = _move(db, "mistakes", row, correct)
        return {"correct": correct, "expected": row["corrected"], "why": row["why"], "box": box}
    if kind == "palavra":
        row = db.one("SELECT * FROM vocab WHERE id = ? AND user_id = ?", (item_id, user["id"]))
        if not row:
            raise ServiceError("Item não encontrado.", 404)
        box = _move(db, "vocab", row, bool(knew))
        return {"correct": bool(knew), "box": box}
    raise ServiceError("Tipo de revisão desconhecido.")


# ------------------------------------------------------------------ nível e progresso
def save_placement(db, user, answers: dict) -> dict:
    res = placement.score(answers)
    db.insert("INSERT INTO placements (user_id, level, score, detail, created_at) VALUES (?, ?, ?, ?, ?)",
              (user["id"], res["level"], res["score"], json.dumps(res["per_level"]), time.time()))
    db.run("UPDATE users SET level = ? WHERE id = ?", (res["level"], user["id"]))
    return res


def _streak(days: set) -> int:
    today = datetime.now(TZ).date()
    d = today if today in days else today - timedelta(days=1)
    n = 0
    while d in days:
        n += 1
        d -= timedelta(days=1)
    return n


def progress(db, user) -> dict:
    uid = user["id"]
    convs = db.all("SELECT * FROM conversations WHERE user_id = ? ORDER BY started_at DESC", (uid,))
    msgs = db.all("SELECT conversation_id, extra, spoken, created_at FROM messages WHERE user_id = ? AND role = 'user'", (uid,))
    per_conv: dict[int, list] = {}
    kinds = Counter()
    for m in msgs:
        c = json.loads(m["extra"] or "{}").get("correction", {})
        per_conv.setdefault(m["conversation_id"], []).append(c.get("ok", True))
        kinds.update(e["type"] for e in c.get("errors", []))
    days = {datetime.fromtimestamp(m["created_at"], TZ).date() for m in msgs}
    history = []
    for c in convs[:12]:
        oks = per_conv.get(c["id"], [])
        if not oks:
            continue
        history.append({"id": c["id"], "scenario": BY_ID[c["scenario"]]["title"], "emoji": BY_ID[c["scenario"]]["emoji"],
                        "date": datetime.fromtimestamp(c["started_at"], TZ).strftime("%d/%m"),
                        "turns": len(oks), "accuracy": round(100 * sum(oks) / len(oks))})
    all_ok = [ok for v in per_conv.values() for ok in v]
    now = time.time()
    due = db.one("SELECT (SELECT COUNT(*) FROM mistakes WHERE user_id = ? AND due_at <= ? AND box <= 5) + "
                 "(SELECT COUNT(*) FROM vocab WHERE user_id = ? AND due_at <= ? AND box <= 5) AS n", (uid, now, uid, now))
    vocab = db.one("SELECT COUNT(*) AS n, SUM(CASE WHEN box >= 4 THEN 1 ELSE 0 END) AS learned FROM vocab WHERE user_id = ?", (uid,))
    return {
        "name": user["name"], "level": user.get("level"),
        "conversations": len([c for c in convs if per_conv.get(c["id"])]),
        "sentences": len(msgs), "spoken": sum(1 for m in msgs if m["spoken"]),
        "accuracy": round(100 * sum(all_ok) / len(all_ok)) if all_ok else None,
        "streak": _streak(days), "days_active": len(days),
        "errors_by_type": kinds.most_common(6),
        "history": list(reversed(history)),
        "vocab_total": int(vocab["n"] or 0), "vocab_learned": int(vocab["learned"] or 0),
        "due": int(due["n"] or 0),
        "turns_left_today": max(0, MAX_TURNS_DAY - turns_today(db, user)),
    }
