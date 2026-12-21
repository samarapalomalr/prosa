"""Contas e sessões só com a biblioteca padrão: senha com scrypt e token aleatório guardado como hash."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time

SESSION_DAYS = 30
N, R, P = 2 ** 14, 8, 1
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(ValueError):
    pass


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, dklen=32)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${N}${R}${P}${b(salt)}${b(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def validate(email: str, password: str, name: str | None = None):
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 200:
        raise AuthError("Digite um e-mail válido.")
    if len(password or "") < 8:
        raise AuthError("A senha precisa ter pelo menos 8 caracteres.")
    if len(password) > 200:
        raise AuthError("Senha longa demais.")
    if name is not None:
        name = name.strip()
        if not 1 <= len(name) <= 60:
            raise AuthError("Digite como quer ser chamada (até 60 letras).")
    return email, name


def register(db, email: str, password: str, name: str) -> dict:
    email, name = validate(email, password, name)
    if db.one("SELECT id FROM users WHERE email = ?", (email,)):
        raise AuthError("Já existe uma conta com esse e-mail.")
    uid = db.insert("INSERT INTO users (email, name, pw_hash, created_at) VALUES (?, ?, ?, ?)",
                    (email, name, hash_password(password), time.time()))
    return db.one("SELECT id, email, name, level FROM users WHERE id = ?", (uid,))


def login(db, email: str, password: str) -> dict:
    email = (email or "").strip().lower()
    row = db.one("SELECT * FROM users WHERE email = ?", (email,))
    # mesma mensagem para e-mail inexistente e senha errada
    if not row or not verify_password(password or "", row["pw_hash"]):
        raise AuthError("E-mail ou senha incorretos.")
    return {k: row[k] for k in ("id", "email", "name", "level")}


def new_session(db, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.run("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
           (token_hash(token), user_id, time.time() + SESSION_DAYS * 86400))
    db.run("DELETE FROM sessions WHERE expires_at < ?", (time.time(),))
    return token


def user_from_token(db, token: str | None) -> dict | None:
    if not token:
        return None
    row = db.one("SELECT u.id, u.email, u.name, u.level FROM sessions s JOIN users u ON u.id = s.user_id "
                 "WHERE s.token_hash = ? AND s.expires_at > ?", (token_hash(token), time.time()))
    return row


def end_session(db, token: str | None):
    if token:
        db.run("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
