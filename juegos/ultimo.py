"""Último en pie: el chat de Twitch vota entre dos Pokémon y quien falla pierde una vida.

    - Cada ronda salen dos Pokémon y una pregunta («¿Cuál pesa más?»). Se vota con 1 o 2; vale el último voto.
    - Quien falla o no vota pierde una vida. Quien se queda sin vidas está fuera. Gana el último en pie.
    - Se puede entrar durante las dos primeras rondas. Quien lleva la página juega como uno más.
    - Si fallan todos los que quedan, nadie pierde vidas: siempre hay ganador.
    - Los votos se aceptan unos segundos después del cero, porque el chat ve el directo con retraso.

En solitario es una racha: cuántas aciertas antes de quedarte sin vidas.
"""
import random
import time
from dataclasses import dataclass, field

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from comun import pokedata as pd
from comun.directo import STREAMER, Almacen, Mensaje
from comun.estadisticas import jugador_de, registrar

router = APIRouter()

SEGUNDOS = (15, 20, 30, 45)
VIDAS = (1, 2, 3)
RONDAS_ENTRADA = 2
MARGEN = 4.0                     # segundos de más para los votos del chat
RONDA_DIFICIL = 14               # a partir de aquí las parejas son lo más parecidas posible


def _num(x: float) -> str:
    return f"{x:g}".replace(".", ",")


# clave -> (pregunta, valor que se compara, cómo se enseña)
PREGUNTAS = {
    "peso": ("¿Cuál pesa más?", lambda p: p["weight"], lambda p: f"{_num(p['weight'])} kg"),
    "altura": ("¿Cuál es más alto?", lambda p: p["height"], lambda p: f"{_num(p['height'])} m"),
    "velocidad": ("¿Cuál es más rápido?", lambda p: p["stats"]["spe"], lambda p: f"{p['stats']['spe']} de velocidad"),
    "ataque": ("¿Cuál tiene más ataque?", lambda p: p["stats"]["atk"], lambda p: f"{p['stats']['atk']} de ataque"),
    "defensa": ("¿Cuál tiene más defensa?", lambda p: p["stats"]["def"], lambda p: f"{p['stats']['def']} de defensa"),
    "ps": ("¿Cuál tiene más PS?", lambda p: p["stats"]["hp"], lambda p: f"{p['stats']['hp']} PS"),
    "total": ("¿Cuál tiene mejores estadísticas en total?", lambda p: p["stats"]["total"], lambda p: f"{p['stats']['total']} en total"),
    "captura": ("¿Cuál es más difícil de capturar?", lambda p: 256 - p["capture_rate"], lambda p: f"ratio de captura {p['capture_rate']}"),
    "antes": ("¿Cuál salió antes?", lambda p: 10 - p["gen"], lambda p: f"{p['gen']}ª generación"),
}
_BUENOS = [p for p in pd.POKEDEX if p["weight"] and p["height"] and p["capture_rate"]]
_CONOCIDOS = [p for p in _BUENOS if p["gen"] <= 4 or p["starter"] or p["legendary"]]


@dataclass
class Partida:
    id: str
    segundos: int
    vidas: int
    chat: bool
    rng: random.Random = field(default_factory=random.Random)
    numero: int = 0
    pregunta: str = ""
    a: dict = field(default_factory=dict)
    b: dict = field(default_factory=dict)
    fin_en: float = 0
    estado: str = "votando"                         # votando | resultado | final
    votos: dict = field(default_factory=dict)       # clave -> "a" | "b"
    nombres: dict = field(default_factory=dict)     # clave -> nombre con el que ha votado
    gente: dict = field(default_factory=dict)       # clave -> {nombre, vidas, aciertos, ronda}
    resultado: dict = field(default_factory=dict)
    vistos: set = field(default_factory=set)
    usado: float = field(default_factory=time.time)

    @property
    def entrada_abierta(self) -> bool:
        """Se puede entrar en las primeras rondas, o mientras no haya nadie jugando."""
        return self.chat and (self.numero <= RONDAS_ENTRADA or not self.vivos())

    def vivos(self) -> list[str]:
        return [c for c, x in self.gente.items() if x["vidas"] > 0]


PARTIDAS: Almacen[Partida] = Almacen()


# --- Reglas --------------------------------------------------------------------
def _pareja(p: Partida) -> tuple[str, dict, dict]:
    """Una pregunta y dos Pokémon. Al principio la diferencia es grande y se va estrechando."""
    nivel = min(1.0, (p.numero - 1) / (RONDA_DIFICIL - 1))
    minimo, maximo = 0.45 - 0.37 * nivel, 0.95 - 0.6 * nivel       # diferencia relativa entre los dos valores
    lista = _CONOCIDOS if nivel < 0.5 else _BUENOS
    pregunta = p.rng.choice([k for k in PREGUNTAS if k != p.pregunta])
    valor = PREGUNTAS[pregunta][1]
    mejor = None
    for _ in range(400):
        a, b = p.rng.sample(lista, 2)
        if a["id"] in p.vistos or b["id"] in p.vistos or valor(a) == valor(b):
            continue
        dif = abs(valor(a) - valor(b)) / max(valor(a), valor(b))
        if minimo <= dif <= maximo:
            return pregunta, a, b
        lejos = max(minimo - dif, dif - maximo)
        if mejor is None or lejos < mejor[0]:
            mejor = (lejos, a, b)
    return pregunta, mejor[1], mejor[2]


def _nueva_ronda(p: Partida) -> None:
    p.numero += 1
    if len(p.vistos) > len(_CONOCIDOS) // 2:
        p.vistos.clear()
    p.pregunta, p.a, p.b = _pareja(p)
    p.vistos |= {p.a["id"], p.b["id"]}
    p.votos, p.resultado = {}, {}
    p.fin_en = time.time() + p.segundos
    p.estado = "votando"


def _correcta(p: Partida) -> str:
    valor = PREGUNTAS[p.pregunta][1]
    return "a" if valor(p.a) > valor(p.b) else "b"


def leer_voto(texto: str, a: dict, b: dict) -> str:
    """«1», «222», «a» o el nombre de uno de los dos. Devuelve "a", "b" o "" si no es un voto."""
    t = pd.normalizar(texto)
    if not t:
        return ""
    if set(t) == {"1"} or t == "a" or t == a["norm"]:
        return "a"
    if set(t) == {"2"} or t == "b" or t == b["norm"]:
        return "b"
    return ""


def _votar(p: Partida, clave: str, nombre: str, voto: str) -> bool:
    """Apunta el voto si esa persona está jugando o todavía puede entrar."""
    jugando = clave in p.gente and p.gente[clave]["vidas"] > 0
    if not jugando and (clave in p.gente or not p.entrada_abierta):
        return False
    p.votos[clave] = voto
    p.nombres[clave] = nombre
    return True


def _cerrar(p: Partida) -> None:
    buena = _correcta(p)
    for clave in p.votos:                                     # quien ha votado por primera vez entra ahora
        p.gente.setdefault(clave, {"nombre": p.nombres[clave], "vidas": p.vidas, "aciertos": 0, "ronda": 0})
    antes = p.vivos()
    fallan = [c for c in antes if p.votos.get(c) != buena]
    # Si fallan todos, nadie pierde vidas (salvo que solo juegue una persona: entonces es una racha).
    salvados = bool(fallan) and len(fallan) == len(antes) and len(p.gente) > 1
    caidos = []
    for c in antes:
        x = p.gente[c]
        x["ronda"] = p.numero
        if c not in fallan:
            x["aciertos"] += 1
        elif not salvados:
            x["vidas"] -= 1
            if x["vidas"] <= 0:
                caidos.append(c)
    na, nb = (sum(1 for v in p.votos.values() if v == op) for op in "ab")
    p.resultado = {
        "correcta": buena, "votos_a": na, "votos_b": nb, "salvados": salvados, "aciertan": len(antes) - len(fallan),
        "fallan": len(fallan), "caidos": [p.gente[c]["nombre"] for c in caidos][:12], "n_caidos": len(caidos),
        "valor_a": PREGUNTAS[p.pregunta][2](p.a), "valor_b": PREGUNTAS[p.pregunta][2](p.b),
        "streamer": None if STREAMER not in antes else STREAMER not in fallan,
    }
    vivos = p.vivos()
    acaba = not vivos and bool(p.gente) or (len(vivos) == 1 and len(p.gente) > 1 and p.numero >= RONDAS_ENTRADA)
    p.estado = "final" if acaba else "resultado"


def _avanzar(p: Partida) -> None:
    if p.estado != "votando":
        return
    ahora = time.time()
    # Con el chat ya fuera de juego (o sin chat) no hay que esperar a nadie más.
    vivos = p.vivos()
    solo = not p.chat or (vivos == [STREAMER] and not p.entrada_abierta)
    if ahora >= p.fin_en + (0 if solo else MARGEN) or (solo and STREAMER in p.votos):
        _cerrar(p)


# --- Lo que ve la página ---------------------------------------------------------
def publico(p: Partida) -> dict:
    vivos = p.vivos()
    orden = sorted(p.gente.items(), key=lambda kv: (-kv[1]["vidas"], -kv[1]["ronda"], -kv[1]["aciertos"], kv[1]["nombre"].lower()))
    yo = p.gente.get(STREAMER)
    ganador = None
    if p.estado == "final":
        # Con más de una persona, el que queda en pie; si no queda nadie, el que más aguantó.
        ganador = p.gente[vivos[0]]["nombre"] if vivos else orden[0][1]["nombre"]
    return {
        "id": p.id, "numero": p.numero, "segundos": p.segundos, "vidas": p.vidas, "chat": p.chat, "estado": p.estado,
        "pregunta": PREGUNTAS[p.pregunta][0], "a": pd.resumen(p.a), "b": pd.resumen(p.b),
        "queda": max(0.0, round(p.fin_en - time.time(), 2)) if p.estado == "votando" else 0.0,
        "entrada_abierta": p.entrada_abierta if p.estado == "votando" else p.chat and p.numero < RONDAS_ENTRADA,
        "n_votos": len(p.votos), "mi_voto": p.votos.get(STREAMER), "vivos": len(vivos), "total": len(p.gente),
        "yo": yo and {"vidas": yo["vidas"], "aciertos": yo["aciertos"]},
        "gente": [{**x, "streamer": c == STREAMER} for c, x in orden[:14]],
        "resultado": p.resultado or None, "ganador": ganador,
        "gana_streamer": bool(ganador) and (vivos == [STREAMER] or not vivos and orden[0][0] == STREAMER),
    }


# --- Endpoints ---------------------------------------------------------------------
class Ajustes(BaseModel):
    segundos: int = 20
    vidas: int = 2
    chat: bool = True


@router.post("/ultimo/partida")
def crear(body: Ajustes, request: Request):
    if body.segundos not in SEGUNDOS or body.vidas not in VIDAS:
        raise HTTPException(400, "Ajustes no válidos")
    p = PARTIDAS.guardar(Partida(id=PARTIDAS.nueva_id(), segundos=body.segundos, vidas=body.vidas, chat=body.chat))
    if not body.chat:                                        # en solitario se juega desde el primer segundo
        p.gente[STREAMER] = {"nombre": "Tú", "vidas": p.vidas, "aciertos": 0, "ronda": 0}
    registrar("ultimo", jugador_de(request), "twitch" if body.chat else "solo")
    _nueva_ronda(p)
    return publico(p)


class Latido(BaseModel):
    ronda: int
    mensajes: list[Mensaje] = Field(default=[], max_length=300)


@router.post("/ultimo/{pid}/latido")
def latido(pid: str, body: Latido):
    p = PARTIDAS.obtener(pid)
    if p.chat and body.ronda == p.numero and p.estado == "votando":
        for m in body.mensajes:
            voto = leer_voto(m.texto, p.a, p.b)
            if voto:
                _votar(p, m.usuario.lower(), m.nombre, voto)
    _avanzar(p)
    return publico(p)


class Voto(BaseModel):
    opcion: str


@router.post("/ultimo/{pid}/voto")
def voto(pid: str, body: Voto):
    """El voto de quien lleva la página."""
    p = PARTIDAS.obtener(pid)
    _avanzar(p)
    if body.opcion not in ("a", "b"):
        raise HTTPException(400, "Voto no válido")
    if p.estado != "votando":
        raise HTTPException(409, "La votación ya se ha cerrado")
    if not _votar(p, STREAMER, "Streamer" if p.chat else "Tú", body.opcion):
        raise HTTPException(409, "Ya estás fuera de esta partida" if STREAMER in p.gente else "Solo se puede entrar en las dos primeras rondas")
    _avanzar(p)
    return publico(p)


@router.post("/ultimo/{pid}/cerrar")
def cerrar(pid: str):
    """Cierra la votación antes de tiempo."""
    p = PARTIDAS.obtener(pid)
    if p.estado == "votando":
        _cerrar(p)
    return publico(p)


@router.post("/ultimo/{pid}/siguiente")
def siguiente(pid: str):
    p = PARTIDAS.obtener(pid)
    if p.estado == "votando":
        raise HTTPException(409, "Termina antes esta ronda")
    if p.estado == "final":
        raise HTTPException(409, "La partida ya ha terminado")
    _nueva_ronda(p)
    return publico(p)
