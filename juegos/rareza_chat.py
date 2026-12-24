"""Rareza con el chat: sale una pregunta y todo el chat de Twitch piensa a la vez en el Pokémon más raro.

    - Cada persona escribe un Pokémon que cumpla la pregunta. Se puede cambiar: vale el último que valga.
    - Vale de 1 a 100 puntos según lo raro que sea (ver comun/rareza.py). Si varios dicen el mismo, se los
      reparten: en un chat público, copiar sale mal.
    - Solo se llevan premio los 3 primeros del chat (3, 2 y 1). Los demás salen en la lista, sin premio.
    - Quien lleva la página también responde. Gana la ronda si el suyo es más raro que la media del chat.
    - Las respuestas se aceptan unos segundos después del cero, porque el chat ve el directo con retraso.

Lo que se responde corrige la rareza para todo el mundo, salvo en las partidas con el chat de prueba.
"""
import random
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from comun import pokedata as pd
from comun.directo import STREAMER, Almacen, Mensaje, pokemon_en, premio, ranking, sumar_premio
from comun.estadisticas import jugador_de, registrar
from comun.rareza import BASE, guardar_picks, puntuaciones

router = APIRouter(prefix="/rareza-chat")

SEGUNDOS = (20, 30, 45, 60)
RONDAS = (5, 10, 20, 0)          # 0 = sin límite
DIFICULTADES = ("facil", "dificil")
MARGEN = 4.0                     # segundos de más para lo que escribe el chat
MAX_LISTA = 60                   # respuestas que se enseñan, como mucho
TOPE_APRENDER = 5                # lo que suma como mucho un Pokémon en una ronda al aprender de las respuestas


@dataclass
class Partida:
    id: str
    dificultad: str
    segundos: int
    rondas: int
    prueba: bool = False                            # chat de mentira: no enseña nada a la rareza
    rng: random.Random = field(default_factory=random.Random)
    numero: int = 0
    categoria: Optional[pd.Categoria] = None
    validos: set = field(default_factory=set)
    claves_usadas: set = field(default_factory=set)
    fin_en: float = 0.0
    estado: str = "jugando"                         # jugando | resultado
    respuestas: dict = field(default_factory=dict)  # login -> {nombre, id}, en el orden en que se han dicho
    fallidos: set = field(default_factory=set)      # quienes solo han dicho Pokémon que no valen
    participantes: set = field(default_factory=set)
    puntos: dict = field(default_factory=dict)      # login -> {nombre, puntos, aciertos}
    marcador: dict = field(default_factory=lambda: {"chat": 0, "streamer": 0})
    resultado: Optional[dict] = None
    usado: float = field(default_factory=time.time)

    @property
    def ultima(self) -> bool:
        return bool(self.rondas) and self.numero >= self.rondas

    def vale(self, poke: dict) -> bool:
        return poke["id"] in self.validos


PARTIDAS: Almacen[Partida] = Almacen()


# --- Reglas --------------------------------------------------------------------
def _nueva_ronda(p: Partida) -> None:
    p.numero += 1
    p.categoria = pd.generar_categoria(p.rng, p.dificultad, evitar=p.claves_usadas)
    p.claves_usadas.add(p.categoria.clave)
    p.validos = {x["id"] for x in p.categoria.validos}
    p.respuestas, p.fallidos, p.resultado = {}, set(), None
    p.fin_en = time.time() + p.segundos
    p.estado = "jugando"


def _apuntar(p: Partida, usuario: str, nombre: str, poke: dict) -> None:
    """Quien cambia de respuesta pasa al final: a igualdad de puntos, gana quien lo dijo antes."""
    if p.respuestas.get(usuario, {}).get("id") == poke["id"]:
        return
    p.respuestas.pop(usuario, None)
    p.respuestas[usuario] = {"nombre": nombre, "id": poke["id"]}
    p.fallidos.discard(usuario)


def _del_chat(p: Partida, usuario: str, nombre: str, texto: str) -> None:
    poke = pokemon_en(texto, p.vale)
    if not poke:
        return
    p.participantes.add(usuario)
    if p.vale(poke):
        _apuntar(p, usuario, nombre, poke)
    elif usuario not in p.respuestas:
        p.fallidos.add(usuario)


def _cerrar(p: Partida) -> None:
    p.estado = "resultado"
    rareza = puntuaciones(p.categoria)
    veces = Counter(r["id"] for r in p.respuestas.values())

    def fila(r: dict) -> dict:
        return {"nombre": r["nombre"], "pokemon": pd.resumen(pd.POR_ID[r["id"]]), "rareza": rareza[r["id"]],
                "repetido": veces[r["id"]], "valor": max(1, rareza[r["id"]] // veces[r["id"]])}

    chat = sorted(((u, fila(r)) for u, r in p.respuestas.items() if u != STREAMER), key=lambda x: -x[1]["valor"])
    for i, (usuario, f) in enumerate(chat):
        f["puntos"] = premio(i)
        sumar_premio(p.puntos, usuario, f["nombre"], f["puntos"])

    yo = fila(p.respuestas[STREAMER]) if STREAMER in p.respuestas else None
    media = round(sum(f["rareza"] for _, f in chat) / len(chat)) if chat else None
    gana = None
    if yo and (media is None or yo["rareza"] > media):
        gana = "streamer"
    elif chat and (not yo or yo["rareza"] < media):
        gana = "chat"
    if gana:
        p.marcador[gana] += 1

    orden = sorted(p.categoria.validos, key=lambda x: rareza[x["id"]])
    p.resultado = {
        "chat": [f for _, f in chat[:MAX_LISTA]], "n_chat": len(chat), "yo": yo, "media": media, "gana": gana,
        "fallidos": len(p.fallidos), "total_validos": len(orden),
        "tipicos": [{**pd.resumen(x), "rareza": rareza[x["id"]]} for x in orden[:3]],
        "raros": [{**pd.resumen(x), "rareza": rareza[x["id"]]} for x in orden[-3:][::-1]],
    }
    if not p.prueba:
        guardar_picks(p.categoria.clave, [r["id"] for r in p.respuestas.values()], tope=TOPE_APRENDER)


def _avanzar(p: Partida) -> None:
    if p.estado == "jugando" and time.time() >= p.fin_en + MARGEN:
        _cerrar(p)


# --- Lo que ve la página ---------------------------------------------------------
def publico(p: Partida) -> dict:
    # En juego solo se dice quién ha respondido: qué ha dicho cada uno sale al cerrar.
    dentro = [r["nombre"] for u, r in reversed(p.respuestas.items()) if u != STREAMER]
    datos = {
        "id": p.id, "numero": p.numero, "rondas": p.rondas, "segundos": p.segundos, "estado": p.estado,
        "ultima": p.ultima, "categoria": p.categoria.texto,
        "queda": max(0.0, round(p.fin_en - time.time(), 2)) if p.estado == "jugando" else 0.0,
        "dentro": dentro[:MAX_LISTA], "n_dentro": len(dentro), "fallidos": len(p.fallidos),
        "yo": STREAMER in p.respuestas, "marcador": p.marcador, "ranking": ranking(p.puntos),
        "participantes": len(p.participantes), "resultado": p.resultado,
    }
    if p.prueba and p.estado == "jugando":                   # de aquí saca sus respuestas el chat de prueba
        pesos = [BASE[x["id"]] ** 0.5 for x in p.categoria.validos]
        datos["ejemplos"] = [x["name"] for x in p.rng.choices(p.categoria.validos, pesos, k=12)]
    return datos


# --- Endpoints ---------------------------------------------------------------------
class Ajustes(BaseModel):
    dificultad: str = "facil"
    segundos: int = 30
    rondas: int = 10
    prueba: bool = False


@router.post("/partida")
def crear(body: Ajustes, request: Request):
    if body.dificultad not in DIFICULTADES or body.segundos not in SEGUNDOS or body.rondas not in RONDAS:
        raise HTTPException(400, "Ajustes no válidos")
    p = PARTIDAS.guardar(Partida(id=PARTIDAS.nueva_id(), dificultad=body.dificultad, segundos=body.segundos,
                                 rondas=body.rondas, prueba=body.prueba))
    registrar("rareza", jugador_de(request), "twitch")
    _nueva_ronda(p)
    return publico(p)


class Latido(BaseModel):
    ronda: int                                               # a qué ronda van dirigidos estos mensajes
    mensajes: list[Mensaje] = Field(default=[], max_length=300)


@router.post("/{pid}/latido")
def latido(pid: str, body: Latido):
    """La página manda lo que ha escrito el chat desde el último latido y recibe cómo va la ronda."""
    p = PARTIDAS.obtener(pid)
    if body.ronda == p.numero and p.estado == "jugando":
        for m in body.mensajes:
            _del_chat(p, m.usuario.lower(), m.nombre, m.texto)
    _avanzar(p)
    return publico(p)


class Respuesta(BaseModel):
    nombre: str = Field(max_length=100)


@router.post("/{pid}/respuesta")
def respuesta(pid: str, body: Respuesta):
    """La de quien lleva la página."""
    p = PARTIDAS.obtener(pid)
    _avanzar(p)
    if p.estado != "jugando":
        raise HTTPException(409, "La ronda ya se ha cerrado")
    poke, _ = pd.buscar_tolerante(body.nombre[:40], p.vale)
    if not poke:
        raise HTTPException(404, "Ese Pokémon no existe")
    if not p.vale(poke):
        raise HTTPException(409, f"{poke['name']} no cumple la categoría")
    _apuntar(p, STREAMER, "Streamer", poke)
    return publico(p)


@router.post("/{pid}/cerrar")
def cerrar(pid: str):
    """Cierra la ronda antes de tiempo."""
    p = PARTIDAS.obtener(pid)
    if p.estado == "jugando":
        _cerrar(p)
    return publico(p)


@router.post("/{pid}/siguiente")
def siguiente(pid: str):
    p = PARTIDAS.obtener(pid)
    if p.estado == "jugando":
        raise HTTPException(409, "Termina antes esta ronda")
    if p.ultima:
        raise HTTPException(409, "La partida ya ha terminado")
    _nueva_ronda(p)
    return publico(p)
