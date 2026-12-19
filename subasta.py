"""Subasta: dos entrenadores con 20 monedas de oro pujan por los Pokémon que van saliendo.

Cada Pokémon comprado se coloca en una de las 6 estadísticas (PS, Ataque, Defensa, At. Esp.,
Def. Esp., Velocidad), pero el valor no se enseña hasta el final. Al acabar se enfrentan
estadística por estadística; si empatan, gana quien sume más entre sus 6 stats colocadas.

Toda la lógica vive en el servidor: los valores de las stats no viajan al navegador hasta el combate.
"""
import asyncio
import bisect
import random
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

import pokedata as pd

router = APIRouter()

# --- Reglas -----------------------------------------------------------------
PRESUPUESTO = 20
STATS = [("hp", "PS"), ("atk", "Ataque"), ("def", "Defensa"), ("spa", "At. Esp."), ("spd", "Def. Esp."), ("spe", "Velocidad")]
CLAVES = [c for c, _ in STATS]
TAMANO_LOTE = 12            # 6 huecos x 2 jugadores: como no se salta ninguno, nunca hacen falta más
TIEMPO_ABRIR = 6.0          # segundos para abrir la puja
TIEMPO_PUJA = 6.0           # cada puja vuelve a poner la cuenta atrás en 6 s (no hay tiempo total)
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


@dataclass
class Jugador:
    id: str
    nombre: str
    avatar: int
    ws: Optional[WebSocket] = None
    conectado: bool = True
    cpu: bool = False
    dinero: int = PRESUPUESTO
    equipo: dict = field(default_factory=dict)   # stat -> pokemon (dict completo de la pokédex)
    pagado: dict = field(default_factory=dict)   # stat -> euros

    def huecos(self) -> int:
        return len(CLAVES) - len(self.equipo)

    def puja_maxima(self) -> int:
        # Se puede apostar todo: quien se queda sin oro se queda con huecos vacíos.
        return self.dinero if self.huecos() else 0

    def publico(self) -> dict:
        return {
            "id": self.id, "nombre": self.nombre, "avatar": self.avatar, "conectado": self.conectado,
            "cpu": self.cpu, "dinero": self.dinero, "puja_maxima": self.puja_maxima(),
            "equipo": {s: {**pd.resumen(p), "pagado": self.pagado[s]} for s, p in self.equipo.items()},
        }


@dataclass
class Sala:
    codigo: str
    anfitrion: str = ""
    jugadores: dict = field(default_factory=dict)       # solo los 2 que juegan
    espectadores: dict = field(default_factory=dict)    # id -> ws
    estado: str = "lobby"                               # lobby | subasta | colocar | fin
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
    tarea: Optional[asyncio.Task] = None
    evento: asyncio.Event = field(default_factory=asyncio.Event)
    vacia_desde: Optional[float] = None
    reservado_hasta: float = 0.0    # al venir de otro juego, el anfitrión tiene unos segundos para llegar

    # --- comunicación ---
    async def enviar(self, ws: Optional[WebSocket], msg: dict) -> None:
        if ws:
            try:
                await ws.send_json(msg)
            except Exception:
                pass

    async def difundir(self, msg: dict) -> None:
        destinos = [j.ws for j in self.jugadores.values() if j.ws] + list(self.espectadores.values())
        await asyncio.gather(*(self.enviar(ws, msg) for ws in destinos))

    def estado_publico(self) -> dict:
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

    async def difundir_estado(self) -> None:
        await self.difundir({"t": "estado", "sala": self.estado_publico()})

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
    if sala.tarea:
        sala.tarea.cancel()
    sala.tarea = asyncio.create_task(_proteger(sala))


async def _proteger(sala: Sala) -> None:
    try:
        await bucle(sala)
    except asyncio.CancelledError:
        pass
    except Exception as e:   # que un fallo no deje la sala colgada
        sala.estado = "lobby"
        sala.anotar(f"Error en la partida: {e}")
        await sala.difundir_estado()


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
def generar_codigo() -> str:
    import mentiroso
    from pokebomb import SALAS as SALAS_BOMBA   # los códigos no pueden chocar con los de otros juegos
    letras = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    while True:
        codigo = "".join(secrets.choice(letras) for _ in range(4))
        if codigo not in SALAS and codigo not in SALAS_BOMBA and codigo not in mentiroso.SALAS:
            return codigo


def limpiar_salas() -> None:
    ahora = time.time()
    for codigo, sala in list(SALAS.items()):
        if sala.vacia_desde and ahora - sala.vacia_desde > 300:
            if sala.tarea:
                sala.tarea.cancel()
            del SALAS[codigo]


def crear_sala_para(anfitrion: str = "") -> str:
    limpiar_salas()
    codigo = generar_codigo()
    SALAS[codigo] = Sala(codigo=codigo, anfitrion=anfitrion, vacia_desde=time.time(),
                         reservado_hasta=time.time() + 10 if anfitrion else 0.0)
    return codigo


@router.post("/subasta/salas")
def crear_sala():
    return {"codigo": crear_sala_para()}


def necesita_anfitrion(sala: Sala) -> bool:
    if sala.anfitrion in sala.jugadores:
        return False
    return time.time() > sala.reservado_hasta   # sin anfitrión, o el que venía no ha llegado a tiempo


async def pasar_a_pokebomb(sala: Sala, j: Jugador, modo: str) -> None:
    """Lleva a todos (también a los espectadores) a una sala nueva de PokeBomb en ese modo."""
    import pokebomb
    codigo = pokebomb.crear_sala_para(modo, j.id)
    await sala.difundir({"t": "ir", "juego": modo, "url": f"./bomb.html?sala={codigo}"})


@router.get("/subasta/salas/{codigo}")
def info_sala(codigo: str):
    sala = SALAS.get(codigo.upper())
    if not sala:
        raise HTTPException(404, "Esa sala no existe")
    return {"codigo": sala.codigo, "estado": sala.estado, "jugadores": len(sala.jugadores)}


def _limpiar_nombre(nombre: str) -> str:
    permitido = string.ascii_letters + string.digits + "_-. áéíóúÁÉÍÓÚñÑ"
    return "".join(c for c in nombre if c in permitido).strip()[:16] or "Entrenador"


@router.websocket("/ws/subasta/{codigo}")
async def ws_sala(ws: WebSocket, codigo: str, pid: str, nombre: str = "", avatar: int = 25):
    await ws.accept()
    sala = SALAS.get(codigo.upper())
    if not sala:
        await ws.send_json({"t": "error", "msg": "Esa sala no existe o ha caducado", "fatal": True})
        await ws.close()
        return
    pid = pid[:40]
    j = sala.jugadores.get(pid)
    if j:   # reconexión
        if j.ws and j.ws is not ws:
            try:
                await j.ws.close()
            except Exception:
                pass
        j.ws, j.conectado = ws, True
    elif len(sala.jugadores) < MAX_JUGADORES and sala.estado == "lobby":
        j = Jugador(id=pid, nombre=_limpiar_nombre(nombre), avatar=avatar if avatar in pd.POR_ID else 25, ws=ws)
        sala.jugadores[pid] = j
    else:
        j = None
        sala.espectadores[pid] = ws
    if j and necesita_anfitrion(sala):
        sala.anfitrion = pid
    sala.vacia_desde = None
    await sala.enviar(ws, {"t": "hola", "espectador": j is None})
    await sala.difundir_estado()

    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if not j:
                continue
            if necesita_anfitrion(sala):   # el anfitrión que venía de otro juego no ha llegado
                sala.anfitrion = j.id
            if t == "pujar":
                error = await pujar(sala, j, int(msg.get("cantidad", 0) or 0))
                if error:
                    await sala.enviar(ws, {"t": "error", "msg": error})
            elif t == "pasar":
                error = await pasar(sala, j)
                if error:
                    await sala.enviar(ws, {"t": "error", "msg": error})
            elif t == "colocar" and sala.estado == "colocar" and sala.colocando == j.id:
                stat = msg.get("stat")
                if stat in CLAVES and stat not in j.equipo and sala.actual:
                    colocar(j, sala.actual, stat, sala.puja)
                    sala.evento.set()
            elif t == "cpu" and j.id == sala.anfitrion and sala.estado in ("lobby", "fin"):
                if msg.get("activar") and len(sala.jugadores) < 2:
                    sala.jugadores[CPU_ID] = Jugador(id=CPU_ID, nombre="Rival CPU", avatar=random.choice([65, 150, 233, 474]),
                                                     cpu=True)
                elif not msg.get("activar"):
                    sala.jugadores.pop(CPU_ID, None)
                await sala.difundir_estado()
            elif t == "empezar" and j.id == sala.anfitrion and sala.estado in ("lobby", "fin"):
                if len(sala.jugadores) == 2:
                    await empezar(sala)
                else:
                    await sala.enviar(ws, {"t": "error", "msg": "Hacen falta 2 jugadores (o activa la CPU)"})
            elif t == "avatar" and sala.estado in ("lobby", "fin"):
                nuevo = int(msg.get("avatar", 0) or 0)
                if nuevo in pd.POR_ID:
                    j.avatar = nuevo
                    await sala.difundir_estado()
            elif t == "cambiar_juego" and j.id == sala.anfitrion and sala.estado in ("lobby", "fin"):
                if msg.get("juego") in ("bomb", "rareza"):
                    await pasar_a_pokebomb(sala, j, msg["juego"])
                elif msg.get("juego") == "mentiroso":
                    import mentiroso
                    codigo = mentiroso.crear_sala_para(j.id)
                    await sala.difundir({"t": "ir", "juego": "mentiroso", "url": f"./mentiroso.html?sala={codigo}"})
            elif t == "ping":
                await sala.enviar(ws, {"t": "pong"})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        if j and j.ws is ws:
            j.conectado, j.ws = False, None
            if sala.estado in ("lobby", "fin"):
                sala.jugadores.pop(j.id, None)
                if sala.anfitrion == j.id:
                    otro = next((x for x in sala.jugadores.values() if not x.cpu), None)
                    sala.anfitrion = otro.id if otro else ""
        elif not j and sala.espectadores.get(pid) is ws:
            sala.espectadores.pop(pid, None)
        if not any(x.conectado and not x.cpu for x in sala.jugadores.values()) and not sala.espectadores:
            sala.vacia_desde = time.time()
            if sala.tarea and sala.estado not in ("lobby", "fin"):
                sala.tarea.cancel()
                sala.estado = "lobby"
        await sala.difundir_estado()
