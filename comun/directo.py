"""Lo común a los juegos que se juegan con el chat de Twitch (streamer, rareza_chat y ultimo).

La página lee el chat de forma anónima (ver assets/directo.js) y cada medio segundo manda al servidor los mensajes
nuevos: es un «latido». El servidor lleva las reglas y contesta con cómo va la partida.
"""
import secrets
import time
from typing import Callable, Generic, Optional, TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, Field

from comun import pokedata as pd

CADUCIDAD = 3 * 3600
MAX_PARTIDAS = 500
MAX_PALABRAS = 4                 # un mensaje más largo es conversación, no una respuesta
PREMIOS = (3, 2, 1)              # solo puntúan los 3 primeros del chat; los demás salen en la lista, sin puntos
STREAMER = "*streamer*"          # clave de quien lleva la página (en Twitch no puede haber un usuario así)


class Mensaje(BaseModel):
    usuario: str = Field(max_length=40)
    nombre: str = Field(max_length=40)
    texto: str = Field(max_length=500)


T = TypeVar("T")


class Almacen(Generic[T]):
    """Partidas en memoria. Las que llevan CADUCIDAD segundos sin usarse se borran al crear otra."""

    def __init__(self):
        self.partidas: dict[str, T] = {}

    def nueva_id(self) -> str:
        limite = time.time() - CADUCIDAD
        for k in [k for k, x in self.partidas.items() if x.usado < limite]:
            del self.partidas[k]
        if len(self.partidas) >= MAX_PARTIDAS:
            raise HTTPException(503, "Hay demasiadas partidas a la vez, prueba en un rato")
        return secrets.token_urlsafe(12)

    def guardar(self, partida: T) -> T:
        self.partidas[partida.id] = partida
        return partida

    def obtener(self, pid: str) -> T:
        p = self.partidas.get(pid)
        if not p:
            raise HTTPException(404, "La partida ha caducado: vuelve a empezar")
        p.usado = time.time()
        return p


def premio(puesto: int) -> int:
    """Puntos de quien queda en ese puesto dentro del chat (0 es el primero)."""
    return PREMIOS[puesto] if puesto < len(PREMIOS) else 0


def sumar_premio(puntos: dict, usuario: str, nombre: str, cuanto: int) -> None:
    """Lo apunta en el ranking de la partida (login -> {nombre, puntos, aciertos}). Sin premio, no sale en él."""
    if not cuanto:
        return
    total = puntos.setdefault(usuario, {"nombre": nombre, "puntos": 0, "aciertos": 0})
    total["nombre"] = nombre
    total["puntos"] += cuanto
    total["aciertos"] += 1


def ranking(puntos: dict) -> list[dict]:
    return sorted(puntos.values(), key=lambda x: (-x["puntos"], -x["aciertos"], x["nombre"].lower()))[:10]


def pokemon_en(texto: str, valido: Optional[Callable[[dict], bool]] = None) -> dict | None:
    """El Pokémon que nombra un mensaje corto: el nombre solo (con una letra mal) o exacto dentro de la frase.
    Con `valido`, si hay dudas al corregir la letra se prefiere el que lo cumple."""
    palabras = texto.split()
    if not palabras or len(palabras) > MAX_PALABRAS:
        return None
    encontrado, _ = pd.buscar_tolerante(texto[:40], valido)
    if encontrado:
        return encontrado
    # De los trozos más largos a los más cortos: «usa mr mime ya» es Mr. Mime, no Mime Jr.
    for largo in range(len(palabras) - 1, 0, -1):
        for i in range(len(palabras) - largo + 1):
            p = pd.buscar(" ".join(palabras[i:i + largo]))
            if p:
                return p
    return None
