"""La Pirámide: reto diario. Ordena 10 Pokémon por una categoría con 3 vidas.

El servidor genera la torre del día (semilla = fecha), lleva el cronómetro y las vidas en la tabla
`partidas_tower` y solo revela la solución al ganar o perder. Al ganar con cuenta, suma un día a la
racha (`comun/rachas.py`) y apunta el tiempo en `tiempos` para el ranking.
"""
import random
import time
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

import pandas as pd
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from comun import rachas
from comun.cuentas import usuario_de_cabecera
from comun.db import get_db
from comun.estadisticas import jugador_de, registrar

router = APIRouter()

JUEGO = "torre"
VIDAS_TOWER = 3
df = pd.read_csv("pokemon.csv")


# --- Modelos -------------------------------------------------------------------
class Categoria(str, Enum):
    peso = "weight"
    altura = "height"
    ataque = "base_attack"
    defensa = "base_defense"


class PokemonSimplificado(BaseModel):    # lo que ve el navegador de cada Pokémon (sin el valor)
    id: int
    name: str
    image: str


class TowerChallenge(BaseModel):         # la torre del día tal y como se envía
    categoria_reto: Categoria
    pokemon_list: list[PokemonSimplificado]


class VerifyBody(BaseModel):             # lo que manda el navegador al comprobar
    game_id: str
    orden: List[str]


# --- Torre del día ---------------------------------------------------------------
def hoy_utc() -> str:
    """El reto cambia a medianoche UTC; SQLite (date('now')) también usa UTC."""
    return datetime.now(timezone.utc).date().isoformat()


def obtener_configuracion_hoy():
    semilla = int(hoy_utc().replace("-", ""))
    categorias_disp = list(Categoria)
    categoria = categorias_disp[semilla % len(categorias_disp)]
    return semilla, categoria


def torre_de_hoy() -> TowerChallenge:
    semilla, categoria = obtener_configuracion_hoy()
    sample = df.sample(10, random_state=semilla)
    lista = [
        PokemonSimplificado(id=row["id"], name=row["name"].capitalize(), image=row["image"])
        for _, row in sample.iterrows()
    ]
    random.Random(semilla).shuffle(lista)
    return TowerChallenge(categoria_reto=categoria, pokemon_list=lista)


# --- Endpoints -------------------------------------------------------------------
@router.get("/get_tower", response_model=TowerChallenge)
def get_tower():
    return torre_de_hoy()


@router.post("/start_tower")
def start_tower(request: Request, authorization: Optional[str] = Header(None)):
    """Empieza (o retoma) la partida de hoy. El tiempo y las vidas los lleva el servidor."""
    username = usuario_de_cabecera(authorization)
    registrar(JUEGO, jugador_de(request))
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


@router.post("/verify")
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

        datos_torre = df[df["name"].str.lower().isin(user_order_lower)].copy()
        datos_poke_stat = {row["name"].lower(): row[categoria.value] for _, row in datos_torre.iterrows()}
        datos_torre["name_lower"] = datos_torre["name"].str.lower()
        datos_torre = datos_torre.sort_values(by=categoria.value, ascending=False)
        orden_correcto = datos_torre["name_lower"].tolist()

        aciertos = [u == c or datos_poke_stat.get(u) == datos_poke_stat.get(c) for u, c in zip(user_order_lower, orden_correcto)]
        info_extra = {
            row["name"].capitalize(): f"{row[categoria.value]}{sufixes.get(categoria.value, '')}"
            for _, row in datos_torre.iterrows()
        }
        tiempo = round(time.time() - inicio, 1)

        if all(aciertos):
            conn.execute("UPDATE partidas_tower SET estado='ganada' WHERE id=?", (body.game_id,))
            primera_vez = username and not conn.execute(
                "SELECT 1 FROM tiempos WHERE username=? AND fecha=?", (username, fecha)
            ).fetchone()
            if primera_vez:
                conn.execute(
                    "INSERT INTO tiempos (username, tiempo, completado, fecha) VALUES (?, ?, 1, ?)",
                    (username, tiempo, fecha),
                )
            conn.commit()
            if primera_vez:
                rachas.apuntar_victoria(username, JUEGO, fecha)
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


@router.get("/leaderboard_racha")
def get_leaderboard_racha():
    return [{"username": u, "mejor_racha": r} for u, r in rachas.mejores(JUEGO)]


@router.get("/leaderboard_tiempo")
def get_leaderboard_tiempo():
    conn = get_db()
    filas = conn.execute(
        "SELECT username, MIN(tiempo) AS t FROM tiempos "
        "WHERE fecha = ? AND completado = 1 GROUP BY username ORDER BY t ASC LIMIT 5",
        (hoy_utc(),),
    ).fetchall()
    conn.close()
    return [{"username": u, "tiempo_hoy": t} for u, t in filas]
