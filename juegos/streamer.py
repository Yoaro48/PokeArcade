"""Adivina con el chat: el chat de Twitch adivina Pokémon a la vez que el streamer.

La página lee el chat (de forma anónima, ver streamer.html) y cada medio segundo manda aquí los mensajes
nuevos. El servidor decide quién acierta, así que el nombre del Pokémon no llega al navegador del streamer
hasta que acaba la ronda: aunque lo tenga en pantalla, no puede verlo ni enseñarlo sin querer.

Reglas de una ronda:
    - Sale la pista de uno de los juegos de adivinar (ver adivina.py) y va mejorando con el tiempo.
    - Chat: puntúan los 3 primeros que aciertan (3, 2 y 1). La ronda sigue abierta VENTANA segundos y quienes
      aciertan después salen en la lista, sin puntos.
    - Streamer: si acierta antes que el chat, se lleva el punto y el chat aún tiene GRACIA segundos para
      empatar, porque los espectadores ven el directo con retraso.
"""
import secrets
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from comun import pokedata as pd
from comun.directo import MAX_PALABRAS, Almacen, Mensaje, premio, ranking, sumar_premio
from comun.estadisticas import jugador_de, registrar
from juegos import adivina

router = APIRouter()

SEGUNDOS = (20, 30, 45, 60)
RONDAS = (5, 10, 20, 0)          # 0 = sin límite
GRACIA = 10.0                    # lo que le queda al chat cuando acierta el streamer
VENTANA = 8.0                    # lo que sigue abierta la ronda tras el primer acierto del chat
MAX_LISTA = 60                   # nombres que se enseñan, como mucho


@dataclass
class Directo:
    id: str
    juegos: list
    segundos: int
    rondas: int
    idioma: str = "es"
    numero: int = 0                                 # ronda actual (1, 2, 3…)
    partida: Optional[adivina.Partida] = None       # el Pokémon y sus pistas
    inicio: float = 0.0
    fin_en: float = 0.0
    acertantes: list = field(default_factory=list)  # espectadores que han acertado esta ronda, en orden
    streamer_acerto: bool = False
    streamer_fallos: list = field(default_factory=list)
    puntos: dict = field(default_factory=dict)      # login -> {nombre, puntos, aciertos}
    marcador: dict = field(default_factory=lambda: {"chat": 0, "streamer": 0})
    vistos: set = field(default_factory=set)
    participantes: set = field(default_factory=set)
    usado: float = field(default_factory=time.time)

    @property
    def activa(self) -> bool:
        return bool(self.partida) and not self.partida.terminada

    @property
    def ultima(self) -> bool:
        return bool(self.rondas) and self.numero >= self.rondas


DIRECTOS: Almacen[Directo] = Almacen()


# --- Reglas --------------------------------------------------------------------
def acierta(texto: str, poke: dict) -> bool:
    """¿El mensaje dice ese Pokémon? Vale el nombre solo («Mr. Mime», «charizrd») o dentro de una frase corta."""
    palabras = texto.split()
    if not palabras or len(palabras) > MAX_PALABRAS:
        return False
    if pd.normalizar(texto) == "nidoran":                    # nadie escribe el símbolo: vale macho o hembra
        return poke["name"].startswith("Nidoran")
    encontrado, _ = pd.buscar_tolerante(texto[:40])
    if encontrado:
        return encontrado["id"] == poke["id"]
    trozos = (" ".join(palabras[i:j]) for i in range(len(palabras)) for j in range(i + 1, len(palabras) + 1))
    return any(pd.normalizar(t) == poke["norm"] for t in trozos)


def _nueva_ronda(d: Directo) -> None:
    if d.partida:
        adivina.PARTIDAS.pop(d.partida.id, None)
    d.partida = adivina.ronda_suelta(secrets.choice(d.juegos), d.vistos, d.idioma)
    d.vistos.add(d.partida.actual)
    d.numero += 1
    d.inicio = time.time()
    d.fin_en = d.inicio + d.segundos
    d.acertantes, d.streamer_acerto, d.streamer_fallos = [], False, []


def _cerrar(d: Directo) -> None:
    d.partida.terminada = True
    d.partida.acertada = bool(d.acertantes) or d.streamer_acerto


def _avanzar(d: Directo) -> None:
    """Pistas que tocan por el tiempo que ha pasado y fin de la ronda si se ha acabado."""
    if not d.activa:
        return
    ahora = time.time()
    if ahora >= d.fin_en:
        _cerrar(d)
        return
    d.partida.nivel = max(d.partida.nivel, min(adivina.NIVELES - 1, int(adivina.NIVELES * (ahora - d.inicio) / d.segundos)))


def _del_chat(d: Directo, usuario: str, nombre: str, texto: str) -> None:
    if any(a["usuario"] == usuario for a in d.acertantes):
        return
    if not acierta(texto, d.partida.pokemon()):
        return
    puntos = premio(len(d.acertantes))
    d.acertantes.append({"usuario": usuario, "nombre": nombre, "puntos": puntos, "tiempo": round(time.time() - d.inicio, 1)})
    sumar_premio(d.puntos, usuario, nombre, puntos)
    if len(d.acertantes) == 1:
        d.marcador["chat"] += 1
        d.fin_en = min(d.fin_en, time.time() + VENTANA)


# --- Lo que ve la página ---------------------------------------------------------
def publico(d: Directo) -> dict:
    datos = {
        "id": d.id, "numero": d.numero, "rondas": d.rondas, "segundos": d.segundos,
        "activa": d.activa, "ultima": d.ultima, "marcador": d.marcador, "ranking": ranking(d.puntos),
        "participantes": len(d.participantes),
        "acertantes": [{k: a[k] for k in ("nombre", "puntos", "tiempo")} for a in d.acertantes[:MAX_LISTA]],
        "n_acertantes": len(d.acertantes),
        "streamer_acerto": d.streamer_acerto, "streamer_fallos": d.streamer_fallos,
        "queda": max(0.0, round(d.fin_en - time.time(), 2)) if d.activa else 0.0,
    }
    if d.partida:
        ronda = adivina.estado(d.partida)
        datos["ronda"] = {k: ronda[k] for k in ("juego", "nivel", "medio", "pistas", "terminada", "solucion") if k in ronda}
    return datos


# --- Endpoints ---------------------------------------------------------------------
class Ajustes(BaseModel):
    juegos: list[str]
    segundos: int = 30
    rondas: int = 10


@router.post("/streamer/partida")
def crear(body: Ajustes, request: Request):
    juegos = [j for j in dict.fromkeys(body.juegos) if j in adivina.JUEGOS]
    if not juegos:
        raise HTTPException(400, "Elige al menos un juego")
    if body.segundos not in SEGUNDOS or body.rondas not in RONDAS:
        raise HTTPException(400, "Ajustes no válidos")
    d = Directo(id=DIRECTOS.nueva_id(), juegos=juegos, segundos=body.segundos, rondas=body.rondas,
                idioma=adivina.idioma_de(request))
    DIRECTOS.guardar(d)
    registrar("streamer", jugador_de(request), "twitch")
    _nueva_ronda(d)
    return publico(d)


class Latido(BaseModel):
    ronda: int                                               # a qué ronda van dirigidos estos mensajes
    mensajes: list[Mensaje] = Field(default=[], max_length=300)


@router.post("/streamer/{did}/latido")
def latido(did: str, body: Latido):
    """La página manda lo que ha escrito el chat desde el último latido y recibe cómo va la ronda."""
    d = DIRECTOS.obtener(did)
    _avanzar(d)
    if body.ronda == d.numero:                               # lo que llegue tarde no cuenta para la siguiente
        for m in body.mensajes:
            if not d.activa:
                break
            d.participantes.add(m.usuario.lower())
            _del_chat(d, m.usuario.lower(), m.nombre, m.texto)
    return publico(d)


class Respuesta(BaseModel):
    nombre: str


@router.post("/streamer/{did}/respuesta")
def respuesta(did: str, body: Respuesta):
    """El streamer también juega."""
    d = DIRECTOS.obtener(did)
    _avanzar(d)
    if not d.activa or d.streamer_acerto or d.acertantes:
        return publico(d)
    poke, _ = pd.buscar_tolerante(body.nombre[:40])
    if not poke:
        raise HTTPException(404, "Ese Pokémon no existe")
    if acierta(body.nombre, d.partida.pokemon()):
        d.streamer_acerto = True
        d.marcador["streamer"] += 1
        d.fin_en = min(d.fin_en, time.time() + GRACIA)
    elif poke["name"] not in d.streamer_fallos:
        d.streamer_fallos.append(poke["name"])
    return publico(d)


@router.post("/streamer/{did}/saltar")
def saltar(did: str):
    d = DIRECTOS.obtener(did)
    if d.activa:
        _cerrar(d)
    return publico(d)


@router.post("/streamer/{did}/siguiente")
def siguiente(did: str):
    d = DIRECTOS.obtener(did)
    if d.activa:
        raise HTTPException(409, "Termina antes esta ronda")
    if d.ultima:
        raise HTTPException(409, "La partida ya ha terminado")
    _nueva_ronda(d)
    return publico(d)
