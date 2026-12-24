"""Subasta: dos entrenadores con 20 monedas de oro pujan por los Pokémon que van saliendo.

Cada Pokémon comprado se coloca en una de las 6 estadísticas (PS, Ataque, Defensa, At. Esp.,
Def. Esp., Velocidad), pero el valor no se enseña hasta el final. Al acabar se enfrentan
estadística por estadística; si empatan, gana quien sume más entre sus 6 stats colocadas.

Toda la lógica vive en el servidor: los valores de las stats no viajan al navegador hasta el combate.

Estado interno: `Jugador` y `Sala` (heredan de comun/salas.py). Lo que ve el navegador: sus `publico()`.
"""
import asyncio
import bisect
import random
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from comun import pokedata as pd
from comun import salas
from comun.estadisticas import registrar
from comun.salas import JugadorBase, SalaBase

router = APIRouter()

# --- Reglas -----------------------------------------------------------------
PRESUPUESTO = 20
STATS = [("hp", "PS"), ("atk", "Ataque"), ("def", "Defensa"), ("spa", "At. Esp."), ("spd", "Def. Esp."), ("spe", "Velocidad")]
CLAVES = [c for c, _ in STATS]
TAMANO_LOTE = 12            # 6 huecos x 2 jugadores: como no se salta ninguno, nunca hacen falta más
TIEMPO_ABRIR = 6.0          # segundos para abrir la puja
TIEMPO_PUJA = 8.0           # cada puja vuelve a poner la cuenta atrás en 8 s (no hay tiempo total)
TIEMPO_COLOCAR = 20.0
TIEMPO_TELON = 3.5          # el telón se levanta y deja ver al Pokémon antes de pujar
PAUSA_VENTA = 2.6           # para ver el sello de «vendido» con calma
PAUSA_COLOCADO = 1.6
CPU_ID = "cpu"
MAX_JUGADORES = 2

SALAS: dict[str, "Sala"] = {}

# Percentil de cada stat entre todos los Pokémon: sirve a la CPU para saber cuánto vale cada uno.
_ORDENADAS = {c: sorted(p["stats"][c] for p in pd.POKEDEX) for c in CLAVES}


def percentil(stat: str, valor: int) -> float:
    lista = _ORDENADAS[stat]
    return bisect.bisect_left(lista, valor) / len(lista)


# --- Estado interno -----------------------------------------------------------
@dataclass
class Jugador(JugadorBase):
    dinero: int = PRESUPUESTO
    equipo: dict = field(default_factory=dict)   # stat -> pokemon (dict completo de la pokédex)
    pagado: dict = field(default_factory=dict)   # stat -> oro pagado

    def huecos(self) -> int:
        return len(CLAVES) - len(self.equipo)

    def puja_maxima(self) -> int:
        # Se puede apostar todo: quien se queda sin oro se queda con huecos vacíos.
        return self.dinero if self.huecos() else 0

    def publico(self) -> dict:
        # El equipo va sin stats (pd.resumen solo da id y nombre): así no se pueden mirar antes del combate.
        return {
            **super().publico(),
            "cpu": self.cpu, "dinero": self.dinero, "puja_maxima": self.puja_maxima(),
            "equipo": {s: {**pd.resumen(p), "pagado": self.pagado[s]} for s, p in self.equipo.items()},
        }


@dataclass
class Sala(SalaBase):
    # estado: lobby | telon | subasta | vendido | colocar | fin
    # jugadores: solo los 2 que juegan (uno puede ser la CPU)
    espectadores: dict = field(default_factory=dict)    # id -> ws (los que llegan con la sala llena)
    lote: list = field(default_factory=list)
    actual: Optional[dict] = None
    puja: int = 0
    lider: Optional[str] = None
    pasados: set = field(default_factory=set)
    fin_en: float = 0.0
    colocando: Optional[str] = None
    abridor: Optional[str] = None                       # a quién le toca abrir la puja de este Pokémon
    turno: int = 0
    vendidos: int = 0
    log: list = field(default_factory=list)
    resultado: Optional[dict] = None
    evento: asyncio.Event = field(default_factory=asyncio.Event)   # «alguien ha pujado/pasado/colocado»

    # --- comunicación ---
    def destinos(self) -> list:
        return list(self.jugadores.values()) + list(self.espectadores.values())

    def hay_alguien(self) -> bool:
        return super().hay_alguien() or bool(self.espectadores)

    # --- lo que ve el navegador ---
    def publico(self, para=None) -> dict:
        return {
            "codigo": self.codigo, "estado": self.estado, "anfitrion": self.anfitrion,
            "jugadores": [j.publico() for j in self.jugadores.values()],
            "stats": [{"id": c, "nombre": n} for c, n in STATS],
            "presupuesto": PRESUPUESTO,
            "actual": pd.resumen(self.actual) if self.actual else None,
            "puja": self.puja, "lider": self.lider, "pasados": sorted(self.pasados),
            "fin_en": self.fin_en, "ahora": time.time(),
            "colocando": self.colocando, "abridor": self.abridor, "quedan": len(self.lote), "vendidos": self.vendidos,
            "log": self.log[-6:], "resultado": self.resultado,
        }

    def anotar(self, texto: str) -> None:
        self.log.append(texto)

    def compradores(self) -> list[Jugador]:
        return [j for j in self.jugadores.values() if j.huecos() > 0 and j.dinero > 0]


# --- Partida ----------------------------------------------------------------
def nuevo_lote() -> list[dict]:
    # Mezcla de todo: así hay gangas, trampas (preevoluciones) y bestias que todos quieren.
    return random.sample(pd.POKEDEX, TAMANO_LOTE)


async def empezar(sala: Sala) -> None:
    for j in sala.jugadores.values():
        j.dinero, j.equipo, j.pagado = PRESUPUESTO, {}, {}
    sala.lote, sala.vendidos, sala.log, sala.resultado = nuevo_lote(), 0, [], None
    sala.turno = random.randrange(2)   # quién abre el primero, a suertes
    sala.anotar(f"¡Empieza la subasta! Cada uno tiene {PRESUPUESTO} de oro.")
    cpu = any(j.cpu for j in sala.jugadores.values())
    for j in sala.jugadores.values():
        if not j.cpu:
            registrar("subasta", j.id, "cpu" if cpu else "online")
    salas.lanzar_partida(sala, bucle)


async def esperar(sala: Sala, hasta: float) -> None:
    """Duerme hasta `hasta` o hasta que alguien puje/pase/coloque."""
    sala.evento.clear()
    try:
        await asyncio.wait_for(sala.evento.wait(), max(0.0, hasta - time.time()))
    except asyncio.TimeoutError:
        pass


async def bucle(sala: Sala) -> None:
    while sala.compradores() and sala.lote:
        sala.actual = sala.lote.pop()
        sala.puja, sala.lider, sala.pasados = 0, None, set()
        # Quien ya tiene el equipo completo o no tiene oro no puja.
        sala.pasados = {j.id for j in sala.jugadores.values() if j.huecos() == 0 or j.dinero == 0}
        # Por turnos, a uno le toca abrir la puja (mínimo 1): ningún Pokémon se salta.
        orden = list(sala.jugadores.values())
        candidato = orden[sala.turno % len(orden)]
        sala.turno += 1
        abridor = candidato if candidato in sala.compradores() else sala.compradores()[0]
        sala.abridor = abridor.id
        # Primero se levanta el telón: nadie puede pujar hasta que se ve bien quién es.
        sala.estado = "telon"
        sala.fin_en = time.time() + TIEMPO_TELON
        await sala.difundir_estado()
        await asyncio.sleep(TIEMPO_TELON)
        sala.estado = "subasta"
        sala.fin_en = time.time() + TIEMPO_ABRIR
        sala.anotar(f"Le toca abrir la puja a {abridor.nombre}.")
        await sala.difundir_estado()
        cpu = asyncio.create_task(cpu_pujar(sala)) if any(j.cpu for j in sala.jugadores.values()) else None

        while not subasta_cerrada(sala):
            if time.time() >= sala.fin_en:
                if sala.lider:
                    break
                # Se le acabó el tiempo sin abrir: se abre solo con 1 de oro.
                sala.anotar(f"{abridor.nombre} no abrió a tiempo: se abre solo por 1 de oro.")
                await pujar(sala, abridor, 1)
                continue
            await esperar(sala, sala.fin_en)
        if cpu:
            cpu.cancel()
        sala.abridor = None

        p = sala.actual
        if not sala.lider:
            sala.anotar(f"Nadie quiere a {p['name']}. Se va por donde vino.")
            await sala.difundir({"t": "descartado", "pokemon": pd.resumen(p)})
            await sala.difundir_estado()
            await asyncio.sleep(PAUSA_VENTA)
            continue

        ganador = sala.jugadores[sala.lider]
        ganador.dinero -= sala.puja
        sala.vendidos += 1
        sala.anotar(f"{ganador.nombre} se lleva a {p['name']} por {sala.puja} de oro.")
        sala.estado = "vendido"   # pausa para que se vea quién se lo ha llevado
        await sala.difundir_estado()
        await sala.difundir({"t": "vendido", "pokemon": pd.resumen(p), "jugador": ganador.id, "precio": sala.puja})
        await asyncio.sleep(PAUSA_VENTA)

        # Colocar en una estadística libre.
        sala.estado, sala.colocando = "colocar", ganador.id
        sala.fin_en = time.time() + TIEMPO_COLOCAR
        await sala.difundir_estado()
        if ganador.cpu:
            await asyncio.sleep(random.uniform(1.0, 2.2))
            colocar(ganador, p, cpu_hueco(ganador, p), sala.puja)
        else:
            colocado = lambda: any(x is p for x in ganador.equipo.values())
            while not colocado() and time.time() < sala.fin_en:
                await esperar(sala, sala.fin_en)
            if not colocado():   # se le acabó el tiempo: al azar
                colocar(ganador, p, random.choice([c for c in CLAVES if c not in ganador.equipo]), sala.puja)
        sala.colocando, sala.actual = None, None
        await sala.difundir_estado()
        await asyncio.sleep(PAUSA_COLOCADO)

    for j in sala.jugadores.values():
        if j.huecos():
            sala.anotar(f"{j.nombre} se queda con {j.huecos()} hueco(s) vacío(s): cuentan como 0.")
    terminar(sala)
    await sala.difundir_estado()


def subasta_cerrada(sala: Sala) -> bool:
    """La puja se cierra antes de tiempo si nadie más puede o quiere subir."""
    if not sala.lider:
        return False
    rivales = [j for j in sala.jugadores.values() if j.id != sala.lider and j.id not in sala.pasados]
    return all(j.puja_maxima() <= sala.puja for j in rivales)


def colocar(j: Jugador, p: dict, stat: str, precio: int) -> None:
    j.equipo[stat] = p
    j.pagado[stat] = precio


def terminar(sala: Sala) -> None:
    a, b = list(sala.jugadores.values())[:2]
    duelos, puntos = [], {a.id: 0, b.id: 0}
    for c, nombre in STATS:
        va = a.equipo[c]["stats"][c] if c in a.equipo else 0   # hueco vacío = 0
        vb = b.equipo[c]["stats"][c] if c in b.equipo else 0
        gana = a.id if va > vb else b.id if vb > va else None   # empate en una stat: nadie puntúa
        if gana:
            puntos[gana] += 1
        duelos.append({"stat": c, "nombre": nombre, "valores": {a.id: va, b.id: vb}, "gana": gana})
    # Desempate: la suma de las 6 stats con las que ha competido cada uno (huecos vacíos = 0).
    totales = {j.id: sum(d["valores"][j.id] for d in duelos) for j in (a, b)}
    if puntos[a.id] != puntos[b.id]:
        ganador, por = max(puntos, key=puntos.get), "stats"
    elif totales[a.id] != totales[b.id]:
        ganador, por = max(totales, key=totales.get), "total"
    else:
        ganador, por = None, "empate"
    sala.resultado = {"duelos": duelos, "puntos": puntos, "totales": totales, "ganador": ganador, "por": por}
    sala.estado, sala.actual = "fin", None


async def pujar(sala: Sala, j: Jugador, cantidad: int) -> Optional[str]:
    if sala.estado != "subasta" or j.id not in sala.jugadores:
        return "Ahora no se puede pujar"
    if j.huecos() == 0:
        return "Ya tienes el equipo completo"
    if j.id == sala.lider:
        return "Ya vas ganando la puja"
    if not sala.lider and sala.abridor and j.id != sala.abridor:
        nombre = sala.jugadores[sala.abridor].nombre if sala.abridor in sala.jugadores else "tu rival"
        return f"Le toca abrir la puja a {nombre}"
    if cantidad < sala.puja + 1:
        return f"Tienes que pujar al menos {sala.puja + 1} de oro"
    if cantidad > j.puja_maxima():
        return f"Solo te quedan {j.puja_maxima()} de oro"
    sala.puja, sala.lider = cantidad, j.id
    sala.pasados.discard(j.id)
    sala.fin_en = time.time() + TIEMPO_PUJA
    sala.evento.set()
    await sala.difundir({"t": "puja", "jugador": j.id, "cantidad": cantidad})
    await sala.difundir_estado()
    return None


async def pasar(sala: Sala, j: Jugador) -> Optional[str]:
    if sala.estado != "subasta" or j.id == sala.lider:
        return None
    if not sala.lider:
        return "Te toca abrir la puja: no se puede saltar ningún Pokémon" if j.id == sala.abridor else None
    sala.pasados.add(j.id)
    sala.evento.set()
    await sala.difundir_estado()
    return None


# --- CPU --------------------------------------------------------------------
def cpu_valor(j: Jugador, p: dict) -> tuple[float, str]:
    """Lo bueno que es el Pokémon para el mejor hueco libre (0-1) y cuál es ese hueco."""
    libres = [c for c in CLAVES if c not in j.equipo]
    mejor = max(libres, key=lambda c: percentil(c, p["stats"][c]))
    return percentil(mejor, p["stats"][mejor]), mejor


def cpu_hueco(j: Jugador, p: dict) -> str:
    return cpu_valor(j, p)[1]


async def cpu_pujar(sala: Sala) -> None:
    cpu = sala.jugadores.get(CPU_ID)
    if not cpu or cpu.huecos() == 0:
        return
    valor, _ = cpu_valor(cpu, sala.actual)
    # Reparte el dinero entre los huecos y paga más por lo que es top.
    por_hueco = cpu.dinero / cpu.huecos()
    tope = min(cpu.puja_maxima(), round(por_hueco * (0.3 + 2.2 * valor ** 3)))
    if cpu.huecos() >= len(sala.lote):
        tope = max(tope, min(1, cpu.dinero))   # se acaban los Pokémon: hay que comprar lo que sea
    elif valor < 0.35 and len(sala.lote) > cpu.huecos() * 3:
        tope = 0   # con tantos Pokémon por salir no merece la pena
    while sala.estado == "subasta":
        await asyncio.sleep(random.uniform(1.2, 3.0))
        if sala.estado != "subasta" or sala.lider == CPU_ID:
            continue
        if not sala.lider:
            if sala.abridor == CPU_ID:   # le toca abrir: abre por lo mínimo salvo que le encante
                await pujar(sala, cpu, max(1, min(tope, cpu.dinero) // 2) if valor > 0.85 else 1)
            continue
        if sala.puja + 1 <= tope:
            await pujar(sala, cpu, sala.puja + 1 + (1 if valor > 0.9 and random.random() < 0.4 else 0))
        else:
            await pasar(sala, cpu)
            return


# --- HTTP / WebSocket -------------------------------------------------------
def crear_sala_para(anfitrion: str = "") -> str:
    return salas.nueva_sala(SALAS, Sala, anfitrion)


salas.registrar_juego(salas.Juego(clave="subasta", nombre="La Subasta", salas=SALAS, crear=crear_sala_para,
                                  pagina="subasta.html", max_jugadores=MAX_JUGADORES))


@router.post("/subasta/salas")
def crear_sala():
    return {"codigo": crear_sala_para()}


@router.websocket("/ws/subasta/{codigo}")
async def ws_sala(ws: WebSocket, codigo: str, pid: str, nombre: str = "", avatar: int = 25):
    sala = await salas.abrir(ws, SALAS, codigo)
    if not sala:
        return
    pid = pid[:40]
    j = sala.jugadores.get(pid)
    if not j and sala.estado == "lobby" and len(sala.jugadores) >= MAX_JUGADORES:
        sala.jugadores.pop(CPU_ID, None)   # ha llegado alguien de verdad: la CPU le deja el sitio
    if j:   # reconexión
        await salas.reconectar(j, ws)
    elif len(sala.jugadores) < MAX_JUGADORES and sala.estado == "lobby":
        j = Jugador(id=pid, nombre=salas.limpiar_nombre(nombre), avatar=salas.avatar_valido(avatar), ws=ws)
        sala.jugadores[pid] = j
    else:   # sala llena o partida empezada: mira sin jugar
        j = None
        sala.espectadores[pid] = ws
    if j:
        sala.reclamar_anfitrion(j)
    sala.vacia_desde = None
    await sala.enviar(ws, {"t": "hola", "espectador": j is None})
    await sala.difundir_estado()

    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if not j:
                continue
            sala.reclamar_anfitrion(j)   # por si el anfitrión que venía de otro juego no ha llegado
            error = None
            if await salas.mensaje_comun(sala, j, msg):
                pass
            elif t == "pujar":
                error = await pujar(sala, j, int(msg.get("cantidad", 0) or 0))
            elif t == "pasar":
                error = await pasar(sala, j)
            elif t == "colocar" and sala.estado == "colocar" and sala.colocando == j.id:
                stat = msg.get("stat")
                if stat in CLAVES and stat not in j.equipo and sala.actual:
                    colocar(j, sala.actual, stat, sala.puja)
                    sala.evento.set()
            elif t == "cpu" and j.id == sala.anfitrion and sala.en_pausa():
                if msg.get("activar") and len(sala.jugadores) < 2:
                    sala.jugadores[CPU_ID] = Jugador(id=CPU_ID, nombre="Rival CPU", avatar=random.choice([65, 150, 233, 474]),
                                                     cpu=True)
                elif not msg.get("activar"):
                    sala.jugadores.pop(CPU_ID, None)
                await sala.difundir_estado()
            elif t == "empezar" and j.id == sala.anfitrion and sala.en_pausa():
                if sum(x.conectado for x in sala.jugadores.values()) == 2:
                    sala.quitar_ausentes()
                    await empezar(sala)
                else:
                    error = "Hacen falta 2 jugadores (o activa la CPU)"
            if error:
                await sala.enviar(ws, {"t": "error", "msg": error})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        if j:
            salas.al_desconectar(sala, j, ws)
        elif sala.espectadores.get(pid) is ws:
            sala.espectadores.pop(pid, None)
            sala.parar_si_vacia()
        await sala.difundir_estado()
