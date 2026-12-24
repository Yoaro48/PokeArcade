"""Impostor: entre 10 Pokémon hay 8 que comparten un rasgo secreto y 2 impostores que no lo tienen.

Para que no sea evidente, los impostores se camuflan: comparten OTRO rasgo (el "señuelo") con varios
de los auténticos. Reto diario de 5 rondas, igual para todos.
La solución nunca viaja al navegador hasta que el jugador se la juega.
"""
import datetime
import random
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from comun import marcas
from comun import pokedata as pd
from comun.cuentas import quien_juega
from comun.diario import hoy, numero_del_dia, rng, sal, siguiente_en
from comun.estadisticas import jugador_de, registrar

router = APIRouter()

RONDAS_DIA = 5
N_AUTENTICOS, N_IMPOSTORES = 8, 2
SAL = sal("poketower-impostor")

# Rasgos que se pueden adivinar mirando o pensando un poco. Fuera el nombre (se ve a simple vista)
# y el color del shiny (demasiado rebuscado).
_FAMILIAS_RASGO = {"tipo", "ntipos", "gen", "color", "especial", "fase", "peso", "altura", "total", "fan"}
_FAMILIAS_SENUELO = _FAMILIAS_RASGO | {"stat-spe", "stat-atk", "stat-def", "stat-spa", "stat-spd", "stat-hp"}


def _condiciones(familias: set) -> list:
    return [c for c in pd.CONDICIONES + pd.CONDICIONES_FAN if c.familia in familias]


def generar_ronda(rng: random.Random) -> dict:
    rasgos = _condiciones(_FAMILIAS_RASGO)
    senuelos = _condiciones(_FAMILIAS_SENUELO)
    for _ in range(2000):
        rasgo = rng.choice(rasgos)
        senuelo = rng.choice(senuelos)
        if senuelo.familia == rasgo.familia:
            continue
        si = [p for p in pd.POKEDEX if rasgo.cumple(p)]
        if not (N_AUTENTICOS <= len(si) <= 400):
            continue
        ambos = [p for p in si if senuelo.cumple(p)]
        impostores_pos = [p for p in pd.POKEDEX if senuelo.cumple(p) and not rasgo.cumple(p)]
        if len(ambos) < 3 or len(impostores_pos) < N_IMPOSTORES:
            continue
        # 3-4 auténticos que también tienen el señuelo, así los impostores no desentonan.
        n_ambos = min(len(ambos), rng.choice([3, 4]))
        autenticos = rng.sample(ambos, n_ambos)
        resto = [p for p in si if p not in autenticos]
        autenticos += rng.sample(resto, N_AUTENTICOS - n_ambos)
        if len(autenticos) < N_AUTENTICOS:
            continue
        impostores = rng.sample(impostores_pos, N_IMPOSTORES)
        todos = autenticos + impostores
        rng.shuffle(todos)
        return {
            "pokemon": [pd.resumen(p) for p in todos],
            "impostores": sorted(p["id"] for p in impostores),
            "rasgo": rasgo.texto,
            "senuelo": senuelo.texto,
        }
    raise RuntimeError("No se pudo generar una ronda de Impostor")


def _rng(semilla: str) -> random.Random:
    return rng(SAL, semilla)


def rondas_del_dia(fecha: datetime.date) -> list[dict]:
    rng = _rng(fecha.isoformat())
    return [generar_ronda(rng) for _ in range(RONDAS_DIA)]




def _publica(r: dict) -> dict:
    return {"pokemon": r["pokemon"]}


@router.get("/impostor/hoy")
def impostor_hoy():
    fecha = hoy()
    return {
        "fecha": fecha.isoformat(),
        "numero": numero_del_dia(fecha),
        "rondas": [_publica(r) for r in rondas_del_dia(fecha)],
        "siguiente_en": siguiente_en(fecha),
    }


class Acusacion(BaseModel):
    elegidos: list[int]
    fecha: Optional[str] = None
    ronda: Optional[int] = None


@router.post("/impostor/desenmascarar")
def desenmascarar(body: Acusacion, request: Request):
    registrar("impostor", jugador_de(request))
    try:
        fecha = datetime.date.fromisoformat(body.fecha or "")
    except ValueError:
        raise HTTPException(400, "Fecha no válida")
    if (hoy() - fecha).days not in (0, 1):   # se permite acabar el de ayer si empezaste antes de medianoche
        raise HTTPException(409, "Ese reto ya ha caducado")
    rondas = rondas_del_dia(fecha)
    if body.ronda is None or not 0 <= body.ronda < len(rondas):
        raise HTTPException(400, "Ronda no válida")
    r = rondas[body.ronda]
    ids = {p["id"] for p in r["pokemon"]}
    elegidos = set(body.elegidos)
    if len(elegidos) != N_IMPOSTORES or not elegidos <= ids:
        raise HTTPException(400, f"Elige exactamente {N_IMPOSTORES} Pokémon de la ronda")
    aciertos = len(elegidos & set(r["impostores"]))
    marcas.paso(quien_juega(request), "impostor", fecha.isoformat(), body.ronda, aciertos)
    return {"aciertos": aciertos, "impostores": r["impostores"], "rasgo": r["rasgo"], "senuelo": r["senuelo"]}
