"""Cuentas y sesiones: registro, inicio y cierre de sesión, tus rachas y el borrado de la cuenta.

Al entrar se crea un token aleatorio (tabla `sesiones`). El navegador lo guarda y lo manda en la
cabecera `Authorization: Bearer …` (o en el primer mensaje del WebSocket de PokeBomb: en la dirección no, que
se queda escrita en los registros del servidor). Caduca a los 180 días sin usarse (ver LIMPIEZA en comun/db.py); al cargar cada página, `/sesion` dice si sigue valiendo.
"""
import re
import secrets
from typing import Optional

import bcrypt
from fastapi import APIRouter, Header, HTTPException, Request
from passlib.context import CryptContext
from pydantic import BaseModel

from comun import marcas, rachas
from comun.db import get_db
from comun.limites import Limite, ip_de

# passlib busca bcrypt.__about__, que las versiones nuevas de bcrypt ya no tienen.
if not hasattr(bcrypt, "__about__"):
    bcrypt.__about__ = type("About", (object,), {"__version__": bcrypt.__version__})

router = APIRouter()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__ident="2b")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
FALLOS = Limite(10, 600)        # contraseñas mal escritas por IP cada 10 minutos
ALTAS = Limite(10, 3600)        # cuentas nuevas por IP cada hora
DEMASIADOS = {"status": "error", "message": "Demasiados intentos seguidos: espera unos minutos"}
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


def quien_juega(request: Request) -> Optional[str]:
    """A quién se le apunta lo que juega: su cuenta o, sin cuenta, el id anónimo del navegador (ver comun/marcas.py)."""
    return usuario_de_cabecera(request.headers.get("authorization")) or marcas.anonimo(request.headers.get("x-jugador"))


def password_segura(p: str) -> str:
    # bcrypt solo usa los primeros 72 bytes; recortamos igual al registrar y al entrar.
    return p.encode("utf-8")[:72].decode("utf-8", "ignore")


def crear_sesion(username: str) -> str:
    token = secrets.token_urlsafe(32)
    conn = get_db()
    conn.execute("INSERT INTO sesiones (token, username, usado) VALUES (?, ?, date('now'))", (token, username))
    conn.commit()
    conn.close()
    return token


def _dentro(username: str, request: Request) -> dict:
    """Lo que recibe quien acaba de entrar. Lo que hubiera jugado hoy sin cuenta pasa a ser suyo."""
    recuperado = marcas.reclamar(username, request.headers.get("x-jugador"))
    return {"status": "success", "username": username, "token": crear_sesion(username),
            "racha": rachas.racha_efectiva(username, JUEGO_RACHA), "recuperado": recuperado}


def _password_correcta(password: str, guardada: Optional[str]) -> bool:
    try:
        return bool(guardada) and pwd_context.verify(password_segura(password), guardada)
    except Exception:
        return False


# --- Endpoints -----------------------------------------------------------------
@router.post("/register")
def register(user_auth: UserAuth, request: Request):
    username = user_auth.username.strip()
    if not USERNAME_RE.match(username):
        return {"status": "error", "message": "El usuario debe tener 3-20 letras, números o _"}
    if len(user_auth.password) < 6:
        return {"status": "error", "message": "La contraseña debe tener al menos 6 caracteres"}

    if ALTAS.superado(ip_de(request)):
        return DEMASIADOS
    conn = get_db()
    try:
        # Sin distinguir mayúsculas: «Ana» y «ana» son la misma persona (y nadie se hace pasar por otra).
        # Se mira y se crea en la misma orden: dos altas a la vez no pueden quedarse con el mismo nombre.
        hashed = pwd_context.hash(password_segura(user_auth.password))
        creada = conn.execute(
            "INSERT INTO perfiles (username, password_hash) SELECT ?, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM perfiles WHERE username=? COLLATE NOCASE)", (username, hashed, username)).rowcount
        conn.commit()
        if not creada:
            return {"status": "error", "message": "Ese nombre de usuario ya existe"}
    except Exception:
        return {"status": "error", "message": "No se pudo crear la cuenta"}
    finally:
        conn.close()
    ALTAS.apuntar(ip_de(request))
    return _dentro(username, request)


@router.post("/login")
def login(user_auth: UserAuth, request: Request):
    if FALLOS.superado(ip_de(request)):
        return DEMASIADOS
    nombre = user_auth.username.strip()
    conn = get_db()
    # Da igual cómo se escriban las mayúsculas; si hubiera dos cuentas antiguas iguales, gana la exacta.
    user = conn.execute(
        "SELECT password_hash, username FROM perfiles WHERE username=? COLLATE NOCASE ORDER BY username=? DESC LIMIT 1",
        (nombre, nombre)).fetchone()
    conn.close()
    if not _password_correcta(user_auth.password, user and user[0]):
        FALLOS.apuntar(ip_de(request))
        return {"status": "error", "message": "Usuario o contraseña incorrectos"}
    return _dentro(user[1], request)


@router.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    token = token_de_cabecera(authorization)
    if token:
        conn = get_db()
        conn.execute("DELETE FROM sesiones WHERE token=?", (token,))
        conn.commit()
        conn.close()
    return {"status": "success"}


@router.get("/sesion")
def sesion(authorization: Optional[str] = Header(None)):
    """Quién eres según tu token, con tus rachas. `usuario` es None si la sesión ya no vale (y el navegador la olvida)."""
    token = token_de_cabecera(authorization)
    usuario = usuario_de_token(token)
    if not usuario:
        return {"usuario": None}
    conn = get_db()
    conn.execute("UPDATE sesiones SET usado=date('now') WHERE token=? AND COALESCE(usado, '') < date('now')", (token,))
    conn.commit()
    conn.close()
    return {"usuario": usuario, "racha": rachas.racha_efectiva(usuario, JUEGO_RACHA), "rachas": rachas.de(usuario)}


class Borrar(BaseModel):
    password: str


@router.post("/cuenta/borrar")
def borrar_cuenta(body: Borrar, request: Request, authorization: Optional[str] = Header(None)):
    """Borra la cuenta y todo lo que lleva su nombre. Pide la contraseña, por si otra persona usa tu navegador."""
    usuario = usuario_de_cabecera(authorization)
    if not usuario:
        raise HTTPException(401, "Tu sesión ha caducado: vuelve a entrar")
    if FALLOS.superado(ip_de(request)):
        raise HTTPException(429, DEMASIADOS["message"])
    conn = get_db()
    try:
        fila = conn.execute("SELECT password_hash FROM perfiles WHERE username=?", (usuario,)).fetchone()
        if not _password_correcta(body.password, fila and fila[0]):
            FALLOS.apuntar(ip_de(request))
            raise HTTPException(403, "Contraseña incorrecta")
        for tabla, columna in (("tiempos", "username"), ("partidas_tower", "username"), ("records_solo", "username"),
                               ("pasos_dia", "quien"), ("marcas_dia", "quien"), ("rachas", "cuenta"),
                               ("sesiones", "username"), ("perfiles", "username")):
            conn.execute(f"DELETE FROM {tabla} WHERE {columna}=?", (usuario,))
        conn.commit()
    finally:
        conn.close()
    return {"ok": True}
