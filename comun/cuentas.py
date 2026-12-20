"""Cuentas y sesiones: registro, inicio y cierre de sesión, y la racha de la cuenta.

Al entrar se crea un token aleatorio (tabla `sesiones`). El navegador lo guarda y lo manda en la
cabecera `Authorization: Bearer …` (o como `?token=` en el WebSocket de PokeBomb).
"""
import re
import secrets
from typing import Optional

import bcrypt
from fastapi import APIRouter, Header
from passlib.context import CryptContext
from pydantic import BaseModel

from comun import rachas
from comun.db import get_db

# passlib busca bcrypt.__about__, que las versiones nuevas de bcrypt ya no tienen.
if not hasattr(bcrypt, "__about__"):
    bcrypt.__about__ = type("About", (object,), {"__version__": bcrypt.__version__})

router = APIRouter()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__ident="2b")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
JUEGO_RACHA = "torre"   # la racha que se enseña junto al nombre es la de la Pirámide


# --- Lo que llega del navegador ------------------------------------------------
class UserAuth(BaseModel):
    username: str
    password: str


# --- Utilidades que usan los demás módulos -------------------------------------
def token_de_cabecera(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def usuario_de_token(token: Optional[str]) -> Optional[str]:
    """Usuario de una sesión iniciada, o None si el token no es válido."""
    if not token:
        return None
    conn = get_db()
    row = conn.execute("SELECT username FROM sesiones WHERE token=?", (token,)).fetchone()
    conn.close()
    return row[0] if row else None


def usuario_de_cabecera(authorization: Optional[str]) -> Optional[str]:
    return usuario_de_token(token_de_cabecera(authorization))


def password_segura(p: str) -> str:
    # bcrypt solo usa los primeros 72 bytes; recortamos igual al registrar y al entrar.
    return p.encode("utf-8")[:72].decode("utf-8", "ignore")


def crear_sesion(username: str) -> str:
    token = secrets.token_urlsafe(32)
    conn = get_db()
    conn.execute("INSERT INTO sesiones (token, username) VALUES (?, ?)", (token, username))
    conn.commit()
    conn.close()
    return token


# --- Endpoints -----------------------------------------------------------------
@router.post("/register")
def register(user_auth: UserAuth):
    username = user_auth.username.strip()
    if not USERNAME_RE.match(username):
        return {"status": "error", "message": "El usuario debe tener 3-20 letras, números o _"}
    if len(user_auth.password) < 6:
        return {"status": "error", "message": "La contraseña debe tener al menos 6 caracteres"}

    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM perfiles WHERE username=?", (username,)).fetchone():
            return {"status": "error", "message": "Ese nombre de usuario ya existe"}
        hashed = pwd_context.hash(password_segura(user_auth.password))
        conn.execute("INSERT INTO perfiles (username, password_hash) VALUES (?, ?)", (username, hashed))
        conn.commit()
    except Exception:
        return {"status": "error", "message": "No se pudo crear la cuenta"}
    finally:
        conn.close()
    return {"status": "success", "username": username, "token": crear_sesion(username), "racha": 0}


@router.post("/login")
def login(user_auth: UserAuth):
    conn = get_db()
    user = conn.execute(
        "SELECT password_hash FROM perfiles WHERE username=?", (user_auth.username.strip(),)
    ).fetchone()
    conn.close()
    try:
        ok = bool(user) and pwd_context.verify(password_segura(user_auth.password), user[0])
    except Exception:
        ok = False
    if not ok:
        return {"status": "error", "message": "Usuario o contraseña incorrectos"}
    username = user_auth.username.strip()
    return {"status": "success", "username": username, "token": crear_sesion(username),
            "racha": rachas.racha_efectiva(username, JUEGO_RACHA)}


@router.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    token = token_de_cabecera(authorization)
    if token:
        conn = get_db()
        conn.execute("DELETE FROM sesiones WHERE token=?", (token,))
        conn.commit()
        conn.close()
    return {"status": "success"}


@router.get("/get_streak")
def get_streak(username: str):
    conn = get_db()
    existe = conn.execute("SELECT 1 FROM perfiles WHERE username=?", (username,)).fetchone()
    conn.close()
    if not existe:
        return {"status": "error", "message": "Usuario no encontrado"}
    return {"status": "success", "racha": rachas.racha_efectiva(username, JUEGO_RACHA)}
