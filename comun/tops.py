"""Los tops de los retos diarios: las mejores marcas de hoy y, en los juegos que tienen, las mejores rachas.

Para que nadie se encuentre un top vacío, empiezan con las marcas de tres rivales de la CPU
(`data/rivales.json`): Meowth, Psyduck y Magikarp. Se mezclan al enseñar el top y nunca se guardan en la base
de datos, así que no cuentan como jugadores ni hay que borrarlos: con diez marcas mejores, desaparecen. En la
página llevan la etiqueta «CPU». Sus marcas cambian cada día, y a igualdad va por delante la persona.
"""
import json

from fastapi import APIRouter, HTTPException, Request

from comun import marcas, rachas
from comun.cuentas import quien_juega
from comun.diario import hoy, rng, sal

router = APIRouter()

LIMITE = 10
SAL = sal("poketower-rivales")
with open("data/rivales.json", encoding="utf-8") as f:
    _DATOS = json.load(f)
RIVALES: list[tuple[str, int]] = list(_DATOS["rivales"].items())      # (nombre, nº de Pokémon)


def rivales_del_dia(juego: str, fecha: str) -> list[dict]:
    azar, escala = rng(SAL, juego, fecha), 10 if juego == "torre" else 1        # los tiempos llevan décimas
    return [{"nombre": n, "cpu": p, "valor": azar.randint(a * escala, b * escala) / escala}
            for (n, p), (a, b) in zip(RIVALES, _DATOS["diarios"][juego])]


def rivales_de_records(modo: str, dificultad: str) -> list[dict]:
    """Para los récords en solitario de PokeBomb y Rareza (ver juegos/pokebomb.py)."""
    return [{"nombre": n, "cpu": p, "puntos": v} for (n, p), v in zip(RIVALES, _DATOS["records"].get(modo, {}).get(dificultad, []))]


def _ordenar(filas: list[dict], menos_es_mejor: bool = False) -> list[dict]:
    """De mejor a peor y con su puesto. Mantiene el orden de llegada en los empates, con la CPU detrás."""
    filas = sorted(filas, key=lambda f: (f["valor"] if menos_es_mejor else -f["valor"], f.get("cpu") is not None))
    return [{"cpu": None, "yo": False, **f, "puesto": i} for i, f in enumerate(filas, 1)]


def _con_la_mia(filas: list[dict]) -> list[dict]:
    """Los primeros y, si no llegas, también tu fila."""
    return filas[:LIMITE] + [f for f in filas[LIMITE:] if f.get("yo")]


@router.get("/top/{juego}")
def top(juego: str, request: Request):
    """Las listas «hoy» y «rachas» (None si el juego no tiene). Quien ha jugado sin cuenta ve en qué puesto quedaría
    (`sin_guardar`)."""
    if juego not in marcas.RETOS:
        raise HTTPException(404, "Ese juego no tiene top")
    fecha, quien = hoy().isoformat(), quien_juega(request)
    del_dia = [{"nombre": n, "valor": v, "yo": n == quien} for n, v in marcas.del_dia(juego, fecha)]
    sin_guardar = False
    if quien and not marcas.es_cuenta(quien):
        mia = marcas.de(quien, juego, fecha)
        if mia:
            sin_guardar = True
            del_dia.append({"nombre": "", "valor": mia, "yo": True})
    las_rachas = None
    if racha := rachas.RACHA_DE.get(juego):
        las_rachas = [{"nombre": n, "valor": v, "yo": n == quien} for n, v in rachas.mejores(racha, LIMITE)]
        las_rachas += [{"nombre": n, "cpu": p, "valor": v} for (n, p), v in zip(RIVALES, _DATOS["rachas"])]
    return {
        "hoy": _con_la_mia(_ordenar(del_dia + rivales_del_dia(juego, fecha), marcas.RETOS[juego].menos_es_mejor)),
        "rachas": las_rachas and _ordenar(las_rachas)[:LIMITE],
        "sin_guardar": sin_guardar,
    }
