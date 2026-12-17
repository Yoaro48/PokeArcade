"""Rastreo: adivina el Pokémon del día por pistas.

Cada día toca una región (Kanto, Johto… Paldea, en rotación) y un Pokémon secreto de esa región.
Cada intento devuelve, columna a columna, si coincide (ok), se acerca (parcial) o no (no), y en las
columnas numéricas una flecha hacia el valor correcto. La solución solo la conoce el servidor.
"""
import datetime
import hashlib
import os
import random
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import pokedata as pd

router = APIRouter()

REGIONES = {1: "Kanto", 2: "Johto", 3: "Hoenn", 4: "Sinnoh", 5: "Teselia",
            6: "Kalos", 7: "Alola", 8: "Galar", 9: "Paldea"}
INICIO = datetime.date(2026, 1, 1)          # día 1 del juego
SAL = os.environ.get("POKETOWER_SAL", "poketower-rastreo")   # para que no se pueda calcular desde fuera
FASES = {1: "Básico", 2: "Fase 1", 3: "Fase 2"}


def hoy() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def region_del_dia(fecha: datetime.date) -> int:
    return (fecha - INICIO).days % 9 + 1


# Modo Maestro: el secreto puede ser de cualquier generación. Internamente es la "gen 0".
MAESTRO = 0


def gen_de(fecha: datetime.date, modo: str) -> int:
    return MAESTRO if modo == "maestro" else region_del_dia(fecha)


def candidatos(gen: int) -> list[dict]:
    return list(pd.POKEDEX) if gen == MAESTRO else [p for p in pd.POKEDEX if p["gen"] == gen]


def secreto_del_dia(fecha: datetime.date, modo: str = "region") -> dict:
    gen = gen_de(fecha, modo)
    base = f"{SAL}:{fecha.isoformat()}" if gen != MAESTRO else f"{SAL}:maestro:{fecha.isoformat()}"
    semilla = int(hashlib.sha256(base.encode()).hexdigest(), 16)
    return random.Random(semilla).choice(candidatos(gen))


def columnas(gen: int) -> list[dict]:
    cols = [{"id": "gen", "nombre": "Generación"}] if gen == MAESTRO else []
    cols += [
        {"id": "tipo1", "nombre": "Tipo 1"},
        {"id": "tipo2", "nombre": "Tipo 2"},
        {"id": "fase", "nombre": "Fase evolutiva"},
        {"id": "huevo", "nombre": "Grupo huevo"},
    ]
    # PokeAPI solo tiene hábitat para las tres primeras regiones; en el resto lo cambiamos por el color.
    if 1 <= gen <= 3:
        cols.append({"id": "habitat", "nombre": "Hábitat"})
    cols += [
        {"id": "color", "nombre": "Color"},
        {"id": "altura", "nombre": "Altura"},
        {"id": "peso", "nombre": "Peso"},
        {"id": "stats", "nombre": "Stats totales"},
    ]
    return cols


def _num(valor, secreto, texto) -> dict:
    if valor == secreto:
        return {"valor": texto, "estado": "ok"}
    cerca = abs(valor - secreto) <= max(abs(secreto) * 0.2, 0.01)
    return {"valor": texto, "estado": "parcial" if cerca else "no", "flecha": "up" if secreto > valor else "down"}


def comparar(p: dict, s: dict, gen: int) -> dict:
    t1, t2 = p["types"][0], (p["types"][1] if len(p["types"]) > 1 else None)
    s1, s2 = s["types"][0], (s["types"][1] if len(s["types"]) > 1 else None)
    celdas = {
        "tipo1": {"valor": t1, "estado": "ok" if t1 == s1 else ("parcial" if t1 == s2 else "no")},
        "tipo2": {"valor": t2 or "Ninguno",
                  "estado": "ok" if t2 == s2 else ("parcial" if t2 and t2 == s1 else "no")},
        "fase": {**_num(p["stage"], s["stage"], FASES.get(p["stage"], str(p["stage"]))),
                 **({"estado": "no"} if p["stage"] != s["stage"] else {})},
        "huevo": {"valor": " · ".join(p["egg_groups"]),
                  "estado": "ok" if p["egg_groups"] == s["egg_groups"]
                  else ("parcial" if set(p["egg_groups"]) & set(s["egg_groups"]) else "no")},
        "color": {"valor": p["color"].capitalize(), "estado": "ok" if p["color"] == s["color"] else "no"},
        "altura": _num(p["height"], s["height"], f"{p['height']:g} m"),
        "peso": _num(p["weight"], s["weight"], f"{p['weight']:g} kg"),
        "stats": _num(p["stats"]["total"], s["stats"]["total"], str(p["stats"]["total"])),
    }
    if gen == MAESTRO:
        d = s["gen"] - p["gen"]
        celdas["gen"] = {"valor": f"{p['gen']}ª · {REGIONES[p['gen']]}",
                         "estado": "ok" if d == 0 else ("parcial" if abs(d) == 1 else "no"),
                         **({"flecha": "up" if d > 0 else "down"} if d else {})}
    if 1 <= gen <= 3:
        celdas["habitat"] = {"valor": (p["habitat"] or "—").capitalize(),
                             "estado": "ok" if p["habitat"] == s["habitat"] else "no"}
    return celdas


def _modo(modo: Optional[str]) -> str:
    return "maestro" if modo == "maestro" else "region"


@router.get("/rastreo/hoy")
def rastreo_hoy(modo: Optional[str] = None):
    modo = _modo(modo)
    fecha = hoy()
    gen = gen_de(fecha, modo)
    manana = datetime.datetime.combine(fecha + datetime.timedelta(days=1), datetime.time(),
                                       tzinfo=datetime.timezone.utc)
    return {
        "modo": modo,
        "fecha": fecha.isoformat(),
        "numero": (fecha - INICIO).days + 1,
        "gen": gen,
        "region": REGIONES.get(gen, "Todas las regiones"),
        "manana": REGIONES[region_del_dia(fecha + datetime.timedelta(days=1))] if gen != MAESTRO else "otro Pokémon de cualquier región",
        "siguiente_en": int(manana.timestamp()),
        "columnas": columnas(gen),
        "opciones": [pd.resumen(p) for p in candidatos(gen)],
    }


class Intento(BaseModel):
    nombre: str
    fecha: Optional[str] = None
    modo: Optional[str] = None


def _fecha_partida(fecha: Optional[str]) -> datetime.date:
    """Quien empezó ayer antes de medianoche sigue con el Pokémon de ayer (y no le cambia la región a mitad)."""
    actual = hoy()
    if fecha and fecha != actual.isoformat():
        try:
            f = datetime.date.fromisoformat(fecha)
        except ValueError:
            raise HTTPException(400, "Fecha no válida")
        if f == actual - datetime.timedelta(days=1):
            return f
        raise HTTPException(409, "Ese reto ya ha caducado")
    return actual


@router.post("/rastreo/intento")
def rastreo_intento(body: Intento):
    modo = _modo(body.modo)
    fecha = _fecha_partida(body.fecha)
    gen = gen_de(fecha, modo)
    p, corregido = pd.buscar_tolerante(body.nombre, lambda x: gen == MAESTRO or x["gen"] == gen)
    if not p:
        raise HTTPException(404, "Ese Pokémon no existe")
    if gen != MAESTRO and p["gen"] != gen:
        raise HTTPException(422, f"{p['name']} no es de {REGIONES[gen]}")
    s = secreto_del_dia(fecha, modo)
    acierto = p["id"] == s["id"]
    return {"pokemon": pd.resumen(p), "celdas": comparar(p, s, gen), "acierto": acierto, "corregido": corregido}


@router.get("/rastreo/pista")
def rastreo_pista(nivel: int, fecha: Optional[str] = None, modo: Optional[str] = None):
    """Pistas extra para quien se atasca (el cliente las ofrece tras varios intentos)."""
    s = secreto_del_dia(_fecha_partida(fecha), _modo(modo))
    if nivel == 1:
        return {"texto": f"Empieza por «{s['name'][0]}» y tiene {len(s['name'])} letras."}
    if nivel == 2:
        return {"silueta": s["id"]}
    raise HTTPException(400, "Pista desconocida")


@router.get("/rastreo/solucion")
def rastreo_solucion(fecha: Optional[str] = None, modo: Optional[str] = None):
    s = secreto_del_dia(_fecha_partida(fecha), _modo(modo))
    return pd.resumen(s)
