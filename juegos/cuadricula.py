"""Cuadrícula: un 3×3 con una condición en cada fila y en cada columna.

En cada casilla va un Pokémon que cumpla las dos. Hay 9 intentos y no se puede repetir Pokémon. Cada
acierto da de 1 a 100 puntos: cuanto más raro, más.

Reto diario, igual para todos. El servidor no guarda la partida: el navegador lleva los intentos y aquí
se comprueba cada respuesta.
"""
import datetime
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from comun import pokedata as pd
from comun.diario import hoy, numero_del_dia, rng, sal, siguiente_en
from comun.estadisticas import jugador_de, registrar
from comun.rareza import guardar_picks, puntuaciones

router = APIRouter()

INTENTOS = 9
SAL = sal("poketower-cuadricula")
MIN_VALIDOS = 4           # respuestas posibles de cada casilla, como poco…
MIN_CONOCIDOS = 2         # …y de ellas, cuántas son de Pokémon que le suenan a casi todo el mundo
MAX_PARTE = 0.8           # si casi todos los de una condición cumplen la otra, la casilla no tiene gracia


@dataclass(frozen=True)
class Criterio:
    grupo: str            # para variar: de cada grupo salen pocos en la misma cuadrícula
    texto: str            # rótulo corto, que cabe en el móvil
    condicion: pd.Condicion

    def publico(self) -> dict:
        return {"texto": self.texto, "tipo": self.condicion.familia == "tipo"}


def _criterios() -> list[Criterio]:
    """Condiciones de pokedata.py que se entienden con un rótulo de dos o tres palabras."""
    rotulos = {
        "mono": ("tipos", "Un solo tipo"),
        "legendario": ("especial", "Legendario o singular"), "inicial": ("especial", "Línea de inicial"),
        "basico": ("fase", "Primera fase de 2 o 3"), "final3": ("fase", "Última fase de 3"),
        "peso>100": ("tamano", "Más de 100 kg"), "peso<5": ("tamano", "Menos de 5 kg"),
        "alt>2": ("tamano", "Más de 2 m"), "alt<0.4": ("tamano", "Menos de 40 cm"),
        "spe>=110": ("stats", "Velocidad 110 o más"), "atk>=110": ("stats", "Ataque 110 o más"),
        "def>=110": ("stats", "Defensa 110 o más"),
        "fan:ash": ("fan", "Lo ha tenido Ash"), "fan:mundial": ("fan", "Ha ganado un Mundial"),
        "largo<=5": ("nombre", "5 letras o menos"), "largo>=10": ("nombre", "10 letras o más"),
    }
    salida = []
    for c in pd.CONDICIONES + pd.CONDICIONES_FAN:
        valor = c.clave.split(":")[-1]
        if c.familia == "tipo":
            salida.append(Criterio("tipo", valor, c))
        elif c.familia == "gen":
            salida.append(Criterio("gen", f"{valor}ª generación", c))
        elif c.familia == "color":
            salida.append(Criterio("color", f"Color {valor}", c))
        elif c.clave.startswith("empieza:"):
            salida.append(Criterio("nombre", f"Empieza por {valor.upper()}", c))
        elif c.clave in rotulos:
            salida.append(Criterio(*rotulos[c.clave], c))
    return salida


CRITERIOS = _criterios()
_CUMPLEN = {c: frozenset(p["id"] for p in pd.POKEDEX if c.condicion.cumple(p)) for c in CRITERIOS}
_CONOCIDOS = frozenset(pd.ADIVINAR_IDS)
# De cada cuadrícula, 2 o 3 condiciones son tipos (lo que más juego da) y el resto sale de estos temas, sin
# repetirlos. Los números dicen cuánto sale cada uno.
_TEMAS = {"gen": 6, "color": 4, "tamano": 4, "fase": 3, "stats": 3, "especial": 3, "fan": 2, "nombre": 2, "tipos": 1}


def _casilla_vale(a: Criterio, b: Criterio) -> bool:
    ids = _CUMPLEN[a] & _CUMPLEN[b]
    return (len(ids) >= MIN_VALIDOS and len(ids & _CONOCIDOS) >= MIN_CONOCIDOS
            and len(ids) <= MAX_PARTE * min(len(_CUMPLEN[a]), len(_CUMPLEN[b])))


def se_puede_completar(casillas: list[frozenset]) -> bool:
    """¿Hay un Pokémon distinto para cada casilla? (emparejamiento con caminos de aumento)"""
    puesto: dict[int, int] = {}      # Pokémon -> casilla

    def colocar(i: int, vistos: set) -> bool:
        for pid in casillas[i]:
            if pid not in vistos:
                vistos.add(pid)
                if pid not in puesto or colocar(puesto[pid], vistos):
                    puesto[pid] = i
                    return True
        return False
    return all(colocar(i, set()) for i in range(len(casillas)))


def generar(azar: random.Random) -> tuple[list[Criterio], list[Criterio]]:
    """Tres filas y tres columnas en las que todas las casillas tienen respuestas de sobra."""
    grupos: dict[str, list[Criterio]] = {}
    for c in CRITERIOS:
        grupos.setdefault(c.grupo, []).append(c)
    for _ in range(500):
        # Primero se decide la mezcla y luego se busca con ella: si se probara todo al azar, saldrían casi
        # siempre las condiciones más fáciles de cruzar («Un solo tipo»).
        mezcla = ["tipo"] * azar.choice([2, 3, 3])
        temas = dict(_TEMAS)
        while len(mezcla) < 6:
            tema = azar.choices(list(temas), list(temas.values()))[0]
            del temas[tema]
            mezcla.append(tema)
        for _ in range(400):
            azar.shuffle(mezcla)
            elegidos = [azar.choice(grupos[g]) for g in mezcla]
            filas, columnas = elegidos[:3], elegidos[3:]
            if (len(set(elegidos)) == 6 and all(_casilla_vale(f, c) for f in filas for c in columnas)
                    and se_puede_completar([_CUMPLEN[f] & _CUMPLEN[c] for f in filas for c in columnas])):
                return filas, columnas
    raise RuntimeError("No se pudo generar la Cuadrícula")


@lru_cache(maxsize=4)
def del_dia(fecha: datetime.date) -> tuple[list[Criterio], list[Criterio]]:
    return generar(rng(SAL, fecha.isoformat()))


def categoria(fecha: datetime.date, casilla: int) -> tuple[list[Criterio], pd.Categoria]:
    """La fila y la columna de una casilla (0-8, por filas) y los Pokémon que valen en ella."""
    filas, columnas = del_dia(fecha)
    par = [filas[casilla // 3], columnas[casilla % 3]]
    ids = _CUMPLEN[par[0]] & _CUMPLEN[par[1]]
    # La clave es la misma que usa Rareza para esa pregunta, así que comparten lo que responde la gente.
    clave = "|".join(sorted(c.condicion.clave for c in par))
    return par, pd.Categoria(clave, " y ".join(c.texto for c in par), [p for p in pd.POKEDEX if p["id"] in ids])


def _fecha(texto: Optional[str]) -> datetime.date:
    try:
        fecha = datetime.date.fromisoformat(texto or "")
    except ValueError:
        raise HTTPException(400, "Fecha no válida")
    if (hoy() - fecha).days not in (0, 1):   # se permite acabar el de ayer si empezaste antes de medianoche
        raise HTTPException(409, "Ese reto ya ha caducado")
    return fecha


@router.get("/cuadricula/hoy")
def cuadricula_hoy():
    fecha = hoy()
    filas, columnas = del_dia(fecha)
    return {"fecha": fecha.isoformat(), "numero": numero_del_dia(fecha), "intentos": INTENTOS,
            "filas": [c.publico() for c in filas], "columnas": [c.publico() for c in columnas],
            "siguiente_en": siguiente_en(fecha)}


class Intento(BaseModel):
    fecha: str
    casilla: int = Field(ge=0, le=8)
    texto: str = Field(max_length=40)
    usados: list[int] = Field(default=[], max_length=9)     # los que ya están puestos en la cuadrícula


# Quién ha respondido ya cada casilla hoy: para la popularidad cuenta una respuesta por persona.
_contados: set[tuple] = set()


@router.post("/cuadricula/probar")
def probar(body: Intento, request: Request):
    """`gasta` dice si cuesta un intento: un nombre que no existe o un Pokémon repetido no cuestan nada."""
    fecha = _fecha(body.fecha)
    par, cat = categoria(fecha, body.casilla)
    validos = {p["id"] for p in cat.validos} - set(body.usados)
    poke, corregido = pd.buscar_tolerante(body.texto, lambda p: p["id"] in validos)
    if not poke:
        return {"ok": False, "gasta": False, "motivo": "Ese Pokémon no existe"}
    if poke["id"] in body.usados:
        return {"ok": False, "gasta": False, "motivo": "Ya lo has puesto en otra casilla"}
    jugador = jugador_de(request)
    registrar("cuadricula", jugador)
    datos = {"gasta": True, "pokemon": pd.resumen(poke), "corregido": corregido}
    fallan = [c.texto for c in par if not c.condicion.cumple(poke)]
    if fallan:
        return {**datos, "ok": False, "fallan": fallan}
    puntos = puntuaciones(cat)[poke["id"]]          # antes de apuntar la respuesta, para no contarse a sí mismo
    if any(c[0] != fecha for c in _contados) and fecha == hoy():
        _contados.clear()
    apunte = (fecha, jugador, body.casilla)
    if apunte not in _contados:
        _contados.add(apunte)
        guardar_picks(cat.clave, [poke["id"]])
    return {**datos, "ok": True, "puntos": puntos}


@router.get("/cuadricula/soluciones")
def soluciones(fecha: str):
    """Al terminar: de cada casilla, cuántos valían, la respuesta más típica y la más rara."""
    dia = _fecha(fecha)
    salida = []
    for i in range(9):
        _, cat = categoria(dia, i)
        r = puntuaciones(cat)
        orden = sorted(cat.validos, key=lambda p: r[p["id"]])
        salida.append({"total": len(orden), "tipico": pd.resumen(orden[0]), "raro": pd.resumen(orden[-1])})
    return salida
