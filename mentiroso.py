"""¡Mentiroso!: «yo te nombro 5 Pokémon de tipo Lucha», «yo 10», «¡mentiroso!».

Cada ronda sale un tipo. Por turnos, cada jugador sube la apuesta (cuántos Pokémon de ese tipo es capaz
de nombrar) o acusa al anterior de mentiroso. El acusado tiene que nombrarlos contra el reloj:
si lo consigue pierde una vida quien acusó; si no, la pierde él. Último en pie gana.

Salas en memoria con WebSocket, como PokeBomb y la Subasta. Toda la lógica y los tiempos van en el servidor.
"""
import asyncio
import random
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

import pokedata as pd

router = APIRouter()

VIDAS = 3
MIN_JUGADORES, MAX_JUGADORES = 2, 8
TIEMPO_TURNO = 15.0          # para subir la apuesta o acusar
TIEMPO_BASE = 8.0            # para nombrarlos: 8 s + 3 s por Pokémon (máximo 2 minutos)
TIEMPO_POR_POKEMON = 3.0
TIEMPO_MAX_RETO = 120.0
PAUSA_RESULTADO = 6.0
PAUSA_CATEGORIA = 2.5

# Categorías: un tipo cada ronda.
TIPOS = sorted({t for p in pd.POKEDEX for t in p["types"]})
POR_TIPO = {t: [p for p in pd.POKEDEX if t in p["types"]] for t in TIPOS}

SALAS: dict[str, "Sala"] = {}


def tiempo_reto(n: int) -> float:
    return min(TIEMPO_MAX_RETO, TIEMPO_BASE + TIEMPO_POR_POKEMON * n)


@dataclass
class Jugador:
    id: str
    nombre: str
    avatar: int
    ws: Optional[WebSocket] = None
    conectado: bool = True
    vidas: int = VIDAS
    espectador: bool = False
    eliminado_en: int = 0

    @property
    def vivo(self) -> bool:
        return self.vidas > 0 and not self.espectador

    def publico(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "avatar": self.avatar, "conectado": self.conectado,
                "vidas": self.vidas, "vivo": self.vivo, "espectador": self.espectador,
                "eliminado_en": self.eliminado_en}


@dataclass
class Sala:
    codigo: str
    anfitrion: str = ""
    jugadores: dict = field(default_factory=dict)
    estado: str = "lobby"            # lobby | categoria | pujas | reto | resultado | fin
    vidas_iniciales: int = VIDAS
    ronda: int = 0
    tipo: str = ""
    tipos_usados: list = field(default_factory=list)
    turno: Optional[str] = None      # a quién le toca pujar
    abre: Optional[str] = None       # quién abrió la ronda (empieza la siguiente quien pierda)
    puja: int = 0
    pujador: Optional[str] = None    # el último que ha pujado (el que tendrá que demostrarlo)
    acusador: Optional[str] = None
    historial: list = field(default_factory=list)   # pujas de la ronda: [{jugador, n}]
    nombrados: list = field(default_factory=list)   # Pokémon nombrados en el reto
    fin_en: float = 0.0
    resultado: Optional[dict] = None
    ganador: Optional[str] = None
    contador_elim: int = 0
    evento: asyncio.Event = field(default_factory=asyncio.Event)
    tarea: Optional[asyncio.Task] = None
    vacia_desde: Optional[float] = None
    reservado_hasta: float = 0.0

    # --- comunicación ---
    async def enviar(self, j: Jugador, msg: dict) -> None:
        if j.ws and j.conectado:
            try:
                await j.ws.send_json(msg)
            except Exception:
                j.conectado = False

    async def difundir(self, msg: dict) -> None:
        await asyncio.gather(*(self.enviar(j, msg) for j in self.jugadores.values()))

    def estado_publico(self) -> dict:
        en_reto = self.estado in ("reto", "resultado", "fin")
        return {
            "codigo": self.codigo, "anfitrion": self.anfitrion, "estado": self.estado,
            "jugadores": [j.publico() for j in self.jugadores.values()],
            "vidas_iniciales": self.vidas_iniciales, "ronda": self.ronda, "tipo": self.tipo,
            "turno": self.turno, "puja": self.puja, "pujador": self.pujador, "acusador": self.acusador,
            "historial": self.historial,
            "nombrados": [pd.resumen(pd.POR_ID[i]) for i in self.nombrados] if en_reto else [],
            "objetivo": self.puja if en_reto else None,
            "fin_en": self.fin_en, "ahora": time.time(),
            "resultado": self.resultado, "ganador": self.ganador,
        }

    async def difundir_estado(self) -> None:
        await self.difundir({"t": "estado", "sala": self.estado_publico()})

    def vivos(self) -> list[Jugador]:
        return [j for j in self.jugadores.values() if j.vivo]

    def siguiente_vivo(self, desde: Optional[str]) -> Optional[str]:
        ids = [j.id for j in self.jugadores.values() if not j.espectador]
        if not ids:
            return None
        i = ids.index(desde) if desde in ids else -1
        for paso in range(1, len(ids) + 1):
            c = self.jugadores[ids[(i + paso) % len(ids)]]
            if c.vivo:
                return c.id
        return None


# --- Partida -----------------------------------------------------------------------
async def empezar(sala: Sala) -> None:
    for j in sala.jugadores.values():
        j.espectador = False
        j.vidas = sala.vidas_iniciales
        j.eliminado_en = 0
    sala.ronda, sala.tipos_usados, sala.ganador, sala.contador_elim = 0, [], None, 0
    sala.abre = random.choice(sala.vivos()).id
    if sala.tarea:
        sala.tarea.cancel()
    sala.tarea = asyncio.create_task(_proteger(sala))


async def _proteger(sala: Sala) -> None:
    try:
        await bucle(sala)
    except asyncio.CancelledError:
        raise
    except Exception as e:   # que un fallo no deje la sala colgada
        print(f"[mentiroso {sala.codigo}] error: {e!r}", flush=True)
        sala.estado = "lobby"
        await sala.difundir({"t": "error", "msg": "Error interno en la partida, volvéis a la sala."})
        await sala.difundir_estado()


async def esperar(sala: Sala, segundos: float) -> bool:
    """Espera hasta que pase algo (evento) o se acabe el tiempo. Devuelve True si pasó algo."""
    sala.evento.clear()
    sala.fin_en = time.time() + segundos
    await sala.difundir_estado()
    try:
        await asyncio.wait_for(sala.evento.wait(), timeout=segundos)
        return True
    except asyncio.TimeoutError:
        return False


async def bucle(sala: Sala) -> None:
    while len(sala.vivos()) > 1:
        sala.ronda += 1
        recientes = sala.tipos_usados[-8:]
        sala.tipo = random.choice([t for t in TIPOS if t not in recientes])
        sala.tipos_usados.append(sala.tipo)
        sala.puja, sala.pujador, sala.acusador, sala.historial, sala.nombrados = 0, None, None, [], []
        sala.resultado = None
        if not sala.jugadores.get(sala.abre) or not sala.jugadores[sala.abre].vivo:
            sala.abre = sala.siguiente_vivo(sala.abre)
        sala.turno = sala.abre
        sala.estado = "categoria"
        sala.fin_en = time.time() + PAUSA_CATEGORIA
        await sala.difundir_estado()
        await asyncio.sleep(PAUSA_CATEGORIA)

        # Pujas: se sube o se acusa, por turnos.
        sala.estado = "pujas"
        while sala.acusador is None:
            quien = sala.jugadores.get(sala.turno)
            plazo = TIEMPO_TURNO if quien and quien.conectado else 2.0   # si se ha ido, no esperamos
            if not await esperar(sala, plazo):
                quien = sala.jugadores.get(sala.turno)
                if sala.puja == 0 or not quien:
                    registrar_puja(sala, sala.turno, sala.puja + 1)   # nadie se queda callado: +1
                else:
                    sala.acusador = sala.turno                       # sin tiempo: acusas
            if sala.acusador is None and sala.turno and not sala.jugadores[sala.turno].vivo:
                sala.turno = sala.siguiente_vivo(sala.turno)

        # Reto: el último que pujó tiene que nombrarlos.
        sala.estado = "reto"
        sala.turno = sala.pujador
        hecho = await esperar(sala, tiempo_reto(sala.puja))
        cumplido = hecho and len(sala.nombrados) >= sala.puja
        perdedor = sala.jugadores[sala.acusador if cumplido else sala.pujador]
        perdedor.vidas = max(0, perdedor.vidas - 1)
        if perdedor.vidas == 0:
            sala.contador_elim += 1
            perdedor.eliminado_en = sala.contador_elim
        validos = POR_TIPO[sala.tipo]
        faltaron = [p["name"] for p in validos if p["id"] not in sala.nombrados]
        sala.resultado = {
            "cumplido": cumplido, "perdedor": perdedor.id, "pujador": sala.pujador, "acusador": sala.acusador,
            "objetivo": sala.puja, "nombrados": len(sala.nombrados), "existen": len(validos),
            "ejemplos": random.sample(faltaron, min(6, len(faltaron))),
        }
        sala.estado = "resultado"
        sala.turno = None
        sala.abre = perdedor.id if perdedor.vivo else sala.siguiente_vivo(perdedor.id)
        sala.fin_en = time.time() + PAUSA_RESULTADO
        await sala.difundir_estado()
        await asyncio.sleep(PAUSA_RESULTADO)

    vivos = sala.vivos()
    sala.ganador = vivos[0].id if vivos else None
    sala.estado = "fin"
    sala.turno = None
    await sala.difundir_estado()


def registrar_puja(sala: Sala, jid: str, n: int) -> None:
    sala.puja, sala.pujador = n, jid
    sala.historial.append({"jugador": jid, "n": n})
    sala.turno = sala.siguiente_vivo(jid)


async def pujar(sala: Sala, j: Jugador, n: int) -> Optional[str]:
    if sala.estado != "pujas" or sala.turno != j.id:
        return "No es tu turno"
    if n <= sala.puja:
        return f"Tienes que decir más de {sala.puja}"
    if n > 200:
        return "Venga ya, eso no te lo crees ni tú"
    registrar_puja(sala, j.id, n)
    sala.evento.set()
    return None


async def acusar(sala: Sala, j: Jugador) -> Optional[str]:
    if sala.estado != "pujas" or sala.turno != j.id:
        return "No es tu turno"
    if not sala.pujador:
        return "Todavía nadie ha apostado: di un número"
    sala.acusador = j.id
    sala.evento.set()
    return None


async def nombrar(sala: Sala, j: Jugador, texto: str) -> None:
    if sala.estado != "reto" or sala.pujador != j.id:
        return
    # Se perdona una letra; con dudas gana el que sí es del tipo y aún no está dicho.
    poke, corregido = pd.buscar_tolerante(
        texto, lambda p: sala.tipo in p["types"] and p["id"] not in sala.nombrados)
    motivo = None
    if not poke:
        motivo = "Ese Pokémon no existe"
    elif sala.tipo not in poke["types"]:
        motivo = f"{poke['name']} no es de tipo {sala.tipo}"
    elif poke["id"] in sala.nombrados:
        motivo = f"{poke['name']} ya lo has dicho"
    if motivo:
        await sala.difundir({"t": "fallo", "jugador": j.id, "texto": texto[:30], "motivo": motivo})
        return
    sala.nombrados.append(poke["id"])
    await sala.difundir({"t": "nombrado", "jugador": j.id, "pokemon": pd.resumen(poke), "corregido": corregido})
    if len(sala.nombrados) >= sala.puja:
        sala.evento.set()
    else:
        await sala.difundir_estado()


# --- HTTP / WebSocket --------------------------------------------------------------
def generar_codigo() -> str:
    import pokebomb
    import subasta
    letras = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    while True:
        codigo = "".join(secrets.choice(letras) for _ in range(4))
        if codigo not in SALAS and codigo not in pokebomb.SALAS and codigo not in subasta.SALAS:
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


@router.post("/mentiroso/salas")
def crear_sala():
    return {"codigo": crear_sala_para()}


@router.get("/mentiroso/salas/{codigo}")
def info_sala(codigo: str):
    sala = SALAS.get(codigo.upper())
    if not sala:
        raise HTTPException(404, "Esa sala no existe")
    return {"codigo": sala.codigo, "estado": sala.estado, "jugadores": len(sala.jugadores)}


def necesita_anfitrion(sala: Sala) -> bool:
    actual = sala.jugadores.get(sala.anfitrion)
    if actual:
        return not actual.conectado
    return time.time() > sala.reservado_hasta


def _limpiar_nombre(nombre: str) -> str:
    permitido = string.ascii_letters + string.digits + "_-. áéíóúÁÉÍÓÚñÑ"
    return "".join(c for c in nombre if c in permitido).strip()[:16] or "Entrenador"


async def cambiar_de_juego(sala: Sala, j: Jugador, juego: str) -> Optional[str]:
    """Lleva a todos a una sala nueva de otro juego (Bomba, Rareza o Subasta)."""
    import pokebomb
    import subasta
    if juego == "subasta":
        conectados = [x for x in sala.jugadores.values() if x.conectado]
        if len(conectados) > subasta.MAX_JUGADORES:
            return f"La Subasta es para {subasta.MAX_JUGADORES} jugadores y aquí sois {len(conectados)}"
        url = f"./subasta.html?sala={subasta.crear_sala_para(j.id)}"
    elif juego in ("bomb", "rareza"):
        url = f"./bomb.html?sala={pokebomb.crear_sala_para(juego, j.id)}"
    else:
        return "Juego desconocido"
    await sala.difundir({"t": "ir", "juego": juego, "url": url})
    return None


@router.websocket("/ws/mentiroso/{codigo}")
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
    else:
        if len(sala.jugadores) >= MAX_JUGADORES:
            await ws.send_json({"t": "error", "msg": "La sala está llena", "fatal": True})
            await ws.close()
            return
        en_curso = sala.estado not in ("lobby", "fin")
        j = Jugador(id=pid, nombre=_limpiar_nombre(nombre), avatar=avatar if avatar in pd.POR_ID else 25, ws=ws,
                    espectador=en_curso, vidas=0 if en_curso else sala.vidas_iniciales)
        sala.jugadores[pid] = j
    if necesita_anfitrion(sala):
        sala.anfitrion = pid
    sala.vacia_desde = None
    await sala.difundir_estado()

    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if necesita_anfitrion(sala):
                sala.anfitrion = j.id
            es_anfitrion = sala.anfitrion == j.id
            error = None
            if t == "pujar":
                error = await pujar(sala, j, int(msg.get("n", 0) or 0))
            elif t == "mentiroso":
                error = await acusar(sala, j)
            elif t == "nombrar":
                await nombrar(sala, j, str(msg.get("texto", ""))[:40])
            elif t == "empezar" and es_anfitrion and sala.estado in ("lobby", "fin"):
                if len([x for x in sala.jugadores.values() if x.conectado]) < MIN_JUGADORES:
                    error = "Hacen falta al menos 2 jugadores: pásale el código a alguien"
                else:
                    await empezar(sala)
            elif t == "ajustes" and es_anfitrion and sala.estado in ("lobby", "fin"):
                if isinstance(msg.get("vidas"), int) and 1 <= msg["vidas"] <= 5:
                    sala.vidas_iniciales = msg["vidas"]
                    for x in sala.jugadores.values():
                        x.vidas = sala.vidas_iniciales
                sala.estado = "lobby"
                await sala.difundir_estado()
            elif t == "cambiar_juego" and es_anfitrion and sala.estado in ("lobby", "fin"):
                error = await cambiar_de_juego(sala, j, str(msg.get("juego", "")))
            elif t == "avatar" and sala.estado in ("lobby", "fin"):
                nuevo = int(msg.get("avatar", 0) or 0)
                if nuevo in pd.POR_ID:
                    j.avatar = nuevo
                    await sala.difundir_estado()
            elif t == "ping":
                await sala.enviar(j, {"t": "pong"})
            if error:
                await sala.enviar(j, {"t": "error", "msg": error})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        if j.ws is ws:
            j.conectado, j.ws = False, None
            if sala.estado in ("lobby", "fin"):
                sala.jugadores.pop(j.id, None)
            if sala.anfitrion == j.id:
                otro = next((x for x in sala.jugadores.values() if x.conectado), None)
                sala.anfitrion = otro.id if otro else ""
            if not any(x.conectado for x in sala.jugadores.values()):
                sala.vacia_desde = time.time()
                if sala.tarea and sala.estado not in ("lobby", "fin"):
                    sala.tarea.cancel()
                    sala.estado = "lobby"
            await sala.difundir_estado()
