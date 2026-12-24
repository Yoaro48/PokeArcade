"""Tres en raya: el de siempre, pero cada casilla se gana nombrando un Pokémon.

El tablero es como el de la Cuadrícula: una condición en cada fila y en cada columna. En tu turno eliges una
casilla y dices un Pokémon que cumpla las dos. Si aciertas es tuya; si fallas o se acaba el tiempo, pierdes el
turno. No se puede repetir Pokémon en toda la partida. Gana quien haga tres en raya.

Con robos (2 por jugador, se pueden quitar en la sala) también se le puede quitar una casilla al rival diciendo
otro Pokémon que valga en ella.

Toda la lógica vive en el servidor: las respuestas que valen no viajan al navegador hasta el final.

Estado interno: `Jugador` y `Sala` (heredan de comun/salas.py). Lo que ve el navegador: sus `publico()`.
"""
import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, WebSocket

from comun import pokedata as pd
from comun import salas
from comun.estadisticas import registrar
from comun.rareza import guardar_picks, popularidad
from comun.salas import CPU_ID, JugadorBase, SalaDeDos
from juegos import cuadricula

router = APIRouter()

# --- Reglas -----------------------------------------------------------------
LINEAS = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
SEGUNDOS = (20, 30, 45)     # lo que puede durar un turno (lo elige el anfitrión)
ROBOS = (0, 2)              # cuántas casillas puede robar cada uno
FALLOS_PARA_ACABAR = 6      # turnos seguidos sin acertar nadie: empate, que si no no se acaba nunca
CPU_ACIERTA = 0.78
CPU_ELIGE = (1.2, 2.6)      # segundos que tarda en señalar la casilla…
CPU_ESCRIBE = (1.4, 3.2)    # …y en decir el Pokémon

SALAS: dict[str, "Sala"] = {}


# --- Estado interno -----------------------------------------------------------
@dataclass
class Jugador(JugadorBase):
    marca: str = ""               # "x" (quien empieza) u "o"
    robos: int = 0
    victorias: int = 0            # en esta sala, mientras no se vaya

    def publico(self) -> dict:
        return {**super().publico(), "cpu": self.cpu, "marca": self.marca, "robos": self.robos, "victorias": self.victorias}


@dataclass
class Sala(SalaDeDos):
    # estado: lobby | turno | fin
    segundos: int = 30
    robos: int = 2
    filas: list = field(default_factory=list)            # 3 Criterio
    columnas: list = field(default_factory=list)
    tablero: list = field(default_factory=lambda: [None] * 9)    # None o {"jugador": id, "pokemon": p}
    usados: set = field(default_factory=set)             # Pokémon que ya han valido, aunque luego los robaran
    jugadas: list = field(default_factory=list)          # lo que ha pasado en cada turno, para enseñarlo
    empieza: str = ""                                    # quién empezó: en la siguiente le toca al otro
    turno: str = ""
    mirando: Optional[int] = None                        # la casilla que tiene abierta quien juega
    fin_en: float = 0.0
    linea: list = field(default_factory=list)            # las casillas del tres en raya
    ganador: Optional[str] = None

    # --- lo que ve el navegador ---
    def publico(self, para=None) -> dict:
        return {
            "codigo": self.codigo, "estado": self.estado, "anfitrion": self.anfitrion,
            "jugadores": [j.publico() for j in self.jugadores.values()],
            "segundos": self.segundos, "robos": self.robos,
            "filas": [c.publico() for c in self.filas], "columnas": [c.publico() for c in self.columnas],
            "tablero": [c and {"jugador": c["jugador"], **pd.resumen(c["pokemon"])} for c in self.tablero],
            "usados": sorted(self.usados), "jugadas": self.jugadas,
            "turno": self.turno, "mirando": self.mirando, "fin_en": self.fin_en, "ahora": time.time(),
            "linea": self.linea, "ganador": self.ganador,
            "ejemplos": self.ejemplos() if self.estado == "fin" and self.filas else None,
        }

    def ejemplos(self) -> list:
        """Al acabar: en cada casilla que se quedó vacía, un Pokémon conocido de los que valían."""
        salida, dichos = [], set()
        for i, c in enumerate(self.tablero):
            quedan = [] if c else [p for p in self.validos(i) if p["id"] not in dichos]
            p = max(quedan, key=lambda p: popularidad(p["id"]), default=None)
            dichos.add(p and p["id"])
            salida.append(p and pd.resumen(p))
        return salida

    # --- reglas ---
    def rival(self, j: Jugador) -> Jugador:
        return next(x for x in self.jugadores.values() if x.id != j.id)

    def validos(self, casilla: int) -> list[dict]:
        """Los Pokémon que se pueden decir ahora en esa casilla."""
        _, cat = cuadricula.categoria(self.filas, self.columnas, casilla)
        return [p for p in cat.validos if p["id"] not in self.usados]

    def elegibles(self, j: Jugador) -> list[int]:
        """Casillas en las que puede jugar `j`: las vacías y, si le quedan robos, las del rival."""
        return [i for i, c in enumerate(self.tablero) if not c or (j.robos and c["jugador"] != j.id)]

    def lineas_de(self, jid: str) -> list[tuple]:
        return [l for l in LINEAS if all(self.tablero[i] and self.tablero[i]["jugador"] == jid for i in l)]

    def acabada(self) -> bool:
        if self.linea:
            return True
        ultimas = self.jugadas[-FALLOS_PARA_ACABAR:]
        atascados = len(ultimas) == FALLOS_PARA_ACABAR and not any(u["ok"] for u in ultimas)
        return atascados or not any(self.elegibles(j) for j in self.jugadores.values())

    def apuntar(self, j: Jugador, que: str, casilla: Optional[int] = None, pokemon: Optional[dict] = None, **datos) -> None:
        """Se acabó el turno de `j`. `que`: acierto, robo, fallo, tiempo o pasa."""
        self.jugadas.append({"jugador": j.id, "que": que, "ok": que in ("acierto", "robo"), "casilla": casilla,
                             "pokemon": pokemon and pd.resumen(pokemon), **datos})
        self.turno, self.mirando = "", None
        self.evento.set()


# --- Partida ----------------------------------------------------------------
async def empezar(sala: Sala) -> None:
    gente = list(sala.jugadores.values())
    primero = next((j for j in gente if sala.empieza and j.id != sala.empieza), None) or random.choice(gente)
    sala.empieza = primero.id
    for j in gente:
        j.marca, j.robos = "x" if j is primero else "o", sala.robos
    nuevos = [c for c in cuadricula.CRITERIOS if c not in sala.filas + sala.columnas]      # en la revancha, otras distintas
    sala.filas, sala.columnas = cuadricula.generar(random.Random(), nuevos)
    sala.tablero, sala.usados, sala.jugadas = [None] * 9, set(), []
    sala.linea, sala.ganador, sala.mirando = [], None, None
    for j in sala.conectados():
        registrar("raya", j.id, "cpu" if sala.contra_la_cpu() else "online")
    salas.lanzar_partida(sala, bucle)


async def bucle(sala: Sala) -> None:
    j = sala.jugadores[sala.empieza]
    sala.estado = "turno"
    while not sala.acabada():
        if sala.elegibles(j):     # con el tablero lleno y sin robos no tiene nada que hacer
            sala.turno, sala.fin_en = j.id, time.time() + sala.segundos
            await sala.difundir_estado()
            cpu = asyncio.create_task(cpu_jugar(sala, j)) if j.cpu else None
            while sala.turno and time.time() < sala.fin_en:
                await sala.esperar(sala.fin_en)
            if cpu:
                cpu.cancel()
            if sala.turno:
                sala.apuntar(j, "tiempo")
        j = sala.rival(j)
    if sala.ganador:
        sala.jugadores[sala.ganador].victorias += 1
    sala.estado = "fin"
    await sala.difundir_estado()


async def responder(sala: Sala, j: Jugador, casilla, texto: str) -> Optional[str]:
    """Una respuesta. Un nombre que no existe o un Pokémon que ya ha salido no gastan el turno: se puede probar otra vez."""
    if sala.estado != "turno" or sala.turno != j.id:
        return "Ahora no te toca"
    if casilla not in sala.elegibles(j):
        return "Esa casilla no la puedes elegir"
    par, cat = cuadricula.categoria(sala.filas, sala.columnas, casilla)
    validos = {p["id"] for p in cat.validos} - sala.usados
    p, corregido = pd.buscar_tolerante(texto, lambda x: x["id"] in validos)
    if not p or p["id"] in sala.usados:
        await sala.enviar(j, {"t": "repite", "motivo": "Ese ya ha salido en esta partida" if p else "Ese Pokémon no existe"})
        return None
    fallan = [c.publico() for c in par if not c.condicion.cumple(p)]
    if fallan:
        sala.apuntar(j, "fallo", casilla, p, fallan=fallan)
        return None
    robo = sala.tablero[casilla] is not None
    if robo:
        j.robos -= 1
    sala.tablero[casilla] = {"jugador": j.id, "pokemon": p}
    sala.usados.add(p["id"])
    sala.linea = sorted({i for l in sala.lineas_de(j.id) for i in l})
    if sala.linea:
        sala.ganador = j.id
    if not j.cpu:
        guardar_picks(cat.clave, [p["id"]])      # también enseña a la rareza qué se le ocurre a la gente
    sala.apuntar(j, "robo" if robo else "acierto", casilla, p, corregido=corregido)
    return None


# --- CPU --------------------------------------------------------------------
def cpu_casilla(sala: Sala, j: Jugador) -> int:
    """Gana si puede; si no, tapa al rival; si no, centro, esquinas o lo que haya. Solo roba para ganar o si no queda otra."""
    elegibles, rival = sala.elegibles(j), sala.rival(j)
    libres = [i for i in elegibles if not sala.tablero[i]]
    de = lambda i: sala.tablero[i] and sala.tablero[i]["jugador"]

    def completa(jid: str, casillas: list[int]) -> list[int]:
        return [i for i in casillas if any(i in l and all(de(k) == jid for k in l if k != i) for l in LINEAS)]

    if ganar := completa(j.id, libres) or completa(j.id, elegibles):
        return random.choice(ganar)
    if tapar := completa(rival.id, libres):
        return random.choice(tapar)
    if not libres:                          # robar la que más líneas propias deje a medias
        return max(elegibles, key=lambda i: sum(sum(de(k) == j.id for k in l) for l in LINEAS if i in l))
    if 4 in libres and random.random() < 0.7:
        return 4
    esquinas = [i for i in libres if i in (0, 2, 6, 8)]
    return random.choice(esquinas if esquinas and random.random() < 0.6 else libres)


def cpu_pokemon(sala: Sala, casilla: int) -> dict:
    """Uno conocido que valga; a veces se equivoca y dice uno que solo cumple una de las dos condiciones."""
    validos = sala.validos(casilla)
    if not validos or random.random() > CPU_ACIERTA:
        par, _ = cuadricula.categoria(sala.filas, sala.columnas, casilla)
        casi = [p for p in map(pd.POR_ID.get, pd.ADIVINAR_IDS)
                if p["id"] not in sala.usados and sum(c.condicion.cumple(p) for c in par) == 1]
        if casi:
            return random.choice(casi)
    return random.choices(validos or pd.POKEDEX, [popularidad(p["id"]) for p in validos or pd.POKEDEX])[0]


async def cpu_jugar(sala: Sala, j: Jugador) -> None:
    await asyncio.sleep(random.uniform(*CPU_ELIGE))
    sala.mirando = cpu_casilla(sala, j)
    await sala.difundir_estado()
    await asyncio.sleep(random.uniform(*CPU_ESCRIBE))
    await responder(sala, j, sala.mirando, cpu_pokemon(sala, sala.mirando)["name"])


# --- HTTP / WebSocket -------------------------------------------------------
def crear_sala_para(anfitrion: str = "") -> str:
    return salas.nueva_sala(SALAS, Sala, anfitrion)


salas.registrar_juego(salas.Juego(clave="raya", nombre="Tres en raya", salas=SALAS, crear=crear_sala_para,
                                  pagina="tresenraya.html", max_jugadores=2))


@router.post("/raya/salas")
def crear_sala():
    return {"codigo": crear_sala_para()}


async def jugar(sala: Sala, j: Jugador, msg: dict) -> Optional[str]:
    t = msg.get("t")
    le_toca = sala.estado == "turno" and sala.turno == j.id
    if t == "responder":
        return await responder(sala, j, msg.get("casilla"), str(msg.get("texto", ""))[:40])
    if t == "mirar" and le_toca:
        casilla = msg.get("casilla")
        sala.mirando = casilla if casilla in sala.elegibles(j) else None
        await sala.difundir_estado()
    elif t == "pasar" and le_toca:
        sala.apuntar(j, "pasa")
    elif t == "ajustes" and j.id == sala.anfitrion and sala.en_pausa():
        if msg.get("segundos") in SEGUNDOS:
            sala.segundos = msg["segundos"]
        if msg.get("robos") in ROBOS:
            sala.robos = msg["robos"]
        await sala.difundir_estado()
    return None


@router.websocket("/ws/raya/{codigo}")
async def ws_sala(ws: WebSocket, codigo: str, pid: str, nombre: str = "", avatar: int = 25):
    await salas.atender_de_dos(ws, SALAS, codigo, pid, nombre, avatar, Jugador, empezar, jugar)
