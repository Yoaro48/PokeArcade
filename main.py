import os
import random
import re
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import List, Optional

import bcrypt
import pandas as pd
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from passlib.context import CryptContext
from pydantic import BaseModel

from database import get_db, inicializar_base_de_datos, usuario_de_token

if not hasattr(bcrypt, "__about__"):
    bcrypt.__about__ = type("About", (object,), {"__version__": bcrypt.__version__})


class UserAuth(BaseModel):
    username: str
    password: str


class Categoria(str, Enum):
    peso = "weight"
    altura = "height"
    ataque = "base_attack"
    defensa = "base_defense"


class PokemonSimplificado(BaseModel):
    id: int
    name: str
    image: str


class TowerChallenge(BaseModel):
    categoria_reto: Categoria
    pokemon_list: list[PokemonSimplificado]


class VerifyBody(BaseModel):
    game_id: str
    orden: List[str]


app = FastAPI(title="PokeArcade")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

df = pd.read_csv("pokemon.csv")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__ident="2b")

VIDAS_TOWER = 3
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")

inicializar_base_de_datos()

# Los juegos multijugador (PokeBomb) viven en su propio módulo.
from pokebomb import router as pokebomb_router  # noqa: E402

app.include_router(pokebomb_router)
from rastreo import router as rastreo_router  # noqa: E402
app.include_router(rastreo_router)
from impostor import router as impostor_router  # noqa: E402
app.include_router(impostor_router)
from subasta import router as subasta_router  # noqa: E402
app.include_router(subasta_router)
from adivina import router as adivina_router  # noqa: E402
app.include_router(adivina_router)
from mentiroso import router as mentiroso_router  # noqa: E402
app.include_router(mentiroso_router)

# ---------------------------------------------------------------------------
# Páginas: el mismo servidor sirve la web, así todo arranca con un solo comando.
# Solo se exponen las páginas y las carpetas de recursos (nunca la base de datos ni el código).
# ---------------------------------------------------------------------------
@app.middleware("http")
async def sin_cache_vieja(request, call_next):
    """Que el navegador pregunte siempre si hay versión nueva de la web (si no ha cambiado, responde 304).
    Sin esto guardaba copias viejas y, con el servidor apagado, enseñaba una página que no funcionaba."""
    respuesta = await call_next(request)
    if request.method == "GET" and (request.url.path.endswith((".html", ".js", ".css")) or request.url.path == "/"):
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


app.mount("/assets", StaticFiles(directory="assets"), name="assets")
app.mount("/templates", StaticFiles(directory="templates"), name="templates")

PAGINAS = {"": "index.html", "index.html": "index.html", "tower.html": "tower.html", "bomb.html": "bomb.html", "rastreo.html": "rastreo.html", "impostor.html": "impostor.html", "subasta.html": "subasta.html",
           # Los cuatro juegos de adivinar comparten página: cada uno con su dirección.
           "pixel.html": "adivina.html", "sonido.html": "adivina.html", "pokedex.html": "adivina.html",
           "emojis.html": "adivina.html", "mentiroso.html": "mentiroso.html"}


@app.get("/salud", include_in_schema=False)
def salud():
    return {"ok": True}


@app.get("/", include_in_schema=False)
@app.get("/{pagina}.html", include_in_schema=False)
def pagina_web(pagina: str = ""):
    archivo = PAGINAS.get(f"{pagina}.html" if pagina else "")
    if not archivo:
        raise HTTPException(404, "Página no encontrada")
    return FileResponse(archivo)


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def hoy_utc() -> str:
    """El reto cambia a medianoche UTC; SQLite (date('now')) también usa UTC."""
    return datetime.now(timezone.utc).date().isoformat()


def obtener_configuracion_hoy():
    semilla = int(hoy_utc().replace("-", ""))
    categorias_disp = list(Categoria)
    categoria = categorias_disp[semilla % len(categorias_disp)]
    return semilla, categoria


def password_segura(p: str) -> str:
    # bcrypt solo usa los primeros 72 bytes; recortamos igual al registrar y al entrar.
    return p.encode("utf-8")[:72].decode("utf-8", "ignore")


def token_de_cabecera(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def crear_sesion(username: str) -> str:
    token = secrets.token_urlsafe(32)
    conn = get_db()
    conn.execute("INSERT INTO sesiones (token, username) VALUES (?, ?)", (token, username))
    conn.commit()
    conn.close()
    return token


def torre_de_hoy() -> TowerChallenge:
    semilla, categoria = obtener_configuracion_hoy()
    sample = df.sample(10, random_state=semilla)
    lista = [
        PokemonSimplificado(id=row["id"], name=row["name"].capitalize(), image=row["image"])
        for _, row in sample.iterrows()
    ]
    random.Random(semilla).shuffle(lista)
    return TowerChallenge(categoria_reto=categoria, pokemon_list=lista)


# ---------------------------------------------------------------------------
# PokeArcade (pirámide diaria)
# ---------------------------------------------------------------------------

@app.get("/get_tower", response_model=TowerChallenge)
def get_tower():
    return torre_de_hoy()


@app.post("/start_tower")
def start_tower(authorization: Optional[str] = Header(None)):
    """Empieza (o retoma) la partida de hoy. El tiempo y las vidas los lleva el servidor."""
    username = usuario_de_token(token_de_cabecera(authorization))
    hoy = hoy_utc()
    torre = torre_de_hoy()
    conn = get_db()
    try:
        if username:
            fila = conn.execute(
                "SELECT id, inicio, vidas, estado FROM partidas_tower WHERE username=? AND fecha=? "
                "ORDER BY inicio DESC LIMIT 1",
                (username, hoy),
            ).fetchone()
            ya_en_tiempos = conn.execute(
                "SELECT 1 FROM tiempos WHERE username=? AND fecha=?", (username, hoy)
            ).fetchone()
            if ya_en_tiempos or (fila and fila[3] != "jugando"):
                return {"status": "played"}
            if fila:
                # Recargar la página no devuelve las vidas ni reinicia el cronómetro.
                return {
                    "status": "ok",
                    "game_id": fila[0],
                    "vidas": fila[2],
                    "transcurrido": round(time.time() - fila[1], 1),
                    **torre.model_dump(),
                }

        game_id = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO partidas_tower (id, username, fecha, inicio, vidas) VALUES (?, ?, ?, ?, ?)",
            (game_id, username, hoy, time.time(), VIDAS_TOWER),
        )
        conn.commit()
        return {"status": "ok", "game_id": game_id, "vidas": VIDAS_TOWER, "transcurrido": 0, **torre.model_dump()}
    finally:
        conn.close()


@app.post("/verify")
def verify_order(body: VerifyBody):
    sufixes = {"weight": "kg", "height": "m", "base_attack": "atk", "base_defense": "def"}

    conn = get_db()
    try:
        partida = conn.execute(
            "SELECT username, fecha, inicio, vidas, estado FROM partidas_tower WHERE id=?",
            (body.game_id,),
        ).fetchone()
        if not partida:
            raise HTTPException(404, "Partida no encontrada")
        username, fecha, inicio, vidas, estado = partida
        if estado != "jugando":
            raise HTTPException(409, "Esta partida ya ha terminado")
        if fecha != hoy_utc():
            raise HTTPException(410, "El reto de esa partida ya ha caducado")

        torre = torre_de_hoy()
        categoria = torre.categoria_reto
        nombres_torre = sorted(p.name.lower() for p in torre.pokemon_list)
        user_order_lower = [n.lower() for n in body.orden]
        if sorted(user_order_lower) != nombres_torre:
            raise HTTPException(400, "El orden no corresponde a la torre de hoy")

        datos_reales = df[df["name"].str.lower().isin(user_order_lower)].copy()
        datos_dicc = {row["name"].lower(): row[categoria.value] for _, row in datos_reales.iterrows()}
        datos_reales["name_lower"] = datos_reales["name"].str.lower()
        datos_reales = datos_reales.sort_values(by=categoria.value, ascending=False)
        orden_correcto = datos_reales["name_lower"].tolist()

        aciertos = [u == c or datos_dicc.get(u) == datos_dicc.get(c) for u, c in zip(user_order_lower, orden_correcto)]
        info_extra = {
            row["name"].capitalize(): f"{row[categoria.value]}{sufixes.get(categoria.value, '')}"
            for _, row in datos_reales.iterrows()
        }
        tiempo = round(time.time() - inicio, 1)

        if all(aciertos):
            conn.execute("UPDATE partidas_tower SET estado='ganada' WHERE id=?", (body.game_id,))
            if username and not conn.execute(
                "SELECT 1 FROM tiempos WHERE username=? AND fecha=?", (username, fecha)
            ).fetchone():
                # El trigger actualizar_racha suma la racha al insertar completado=1.
                conn.execute(
                    "INSERT INTO tiempos (username, tiempo, completado, fecha) VALUES (?, ?, 1, ?)",
                    (username, tiempo, fecha),
                )
            conn.commit()
            return {"status": "correct", "tiempo": tiempo, "vidas": vidas, "info": info_extra, "aciertos": aciertos}

        vidas -= 1
        if vidas <= 0:
            conn.execute("UPDATE partidas_tower SET estado='perdida', vidas=0 WHERE id=?", (body.game_id,))
            conn.commit()
            # Solo al terminar se revela la solución y los valores.
            return {
                "status": "gameover",
                "tiempo": tiempo,
                "vidas": 0,
                "aciertos": aciertos,
                "info": info_extra,
                "correct_order": orden_correcto,
            }

        conn.execute("UPDATE partidas_tower SET vidas=? WHERE id=?", (vidas, body.game_id))
        conn.commit()
        return {"status": "wrong", "vidas": vidas, "aciertos": aciertos}
    finally:
        conn.close()


@app.get("/leaderboard_racha")
def get_leaderboard_racha():
    conn = get_db()
    filas = conn.execute(
        "SELECT username, mejor_racha FROM perfiles WHERE mejor_racha > 0 ORDER BY mejor_racha DESC LIMIT 5"
    ).fetchall()
    conn.close()
    return [{"username": u, "mejor_racha": r} for u, r in filas]


@app.get("/leaderboard_tiempo")
def get_leaderboard_tiempo():
    conn = get_db()
    filas = conn.execute(
        "SELECT username, MIN(tiempo) AS t FROM tiempos "
        "WHERE fecha = ? AND completado = 1 GROUP BY username ORDER BY t ASC LIMIT 5",
        (hoy_utc(),),
    ).fetchall()
    conn.close()
    return [{"username": u, "tiempo_hoy": t} for u, t in filas]


# ---------------------------------------------------------------------------
# Cuentas
# ---------------------------------------------------------------------------

@app.post("/register")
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


@app.post("/login")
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
    return {"status": "success", "username": username, "token": crear_sesion(username), "racha": racha_efectiva(username)}


@app.post("/logout")
def logout(authorization: Optional[str] = Header(None)):
    token = token_de_cabecera(authorization)
    if token:
        conn = get_db()
        conn.execute("DELETE FROM sesiones WHERE token=?", (token,))
        conn.commit()
        conn.close()
    return {"status": "success"}


def racha_efectiva(username: str) -> int:
    """La racha guardada solo se actualiza al ganar; si no jugó ni hoy ni ayer, ya está rota."""
    conn = get_db()
    row = conn.execute(
        "SELECT racha_actual, ultima_fecha_jugada FROM perfiles WHERE username=?", (username,)
    ).fetchone()
    conn.close()
    if not row:
        return 0
    racha, ultima = row
    ayer = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    return racha if ultima and ultima >= ayer else 0


@app.get("/get_streak")
def get_streak(username: str):
    conn = get_db()
    existe = conn.execute("SELECT 1 FROM perfiles WHERE username=?", (username,)).fetchone()
    conn.close()
    if not existe:
        return {"status": "error", "message": "Usuario no encontrado"}
    return {"status": "success", "racha": racha_efectiva(username)}


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
