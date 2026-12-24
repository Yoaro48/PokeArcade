"""¡Mentiroso!: «yo te nombro 5 Pokémon de tipo Lucha», «yo 10», «¡mentiroso!».

Cada ronda sale un tipo. Por turnos, cada jugador sube la apuesta (cuántos Pokémon de ese tipo es capaz
de nombrar) o acusa al anterior de mentiroso. El acusado tiene que nombrarlos contra el reloj:
si lo consigue pierde una vida quien acusó; si no, la pierde él. Último en pie gana.

Salas en memoria con WebSocket, como PokeBomb y la Subasta. Toda la lógica y los tiempos van en el servidor.
"""
import asyncio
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


# --- Estado interno -----------------------------------------------------------
@dataclass
class Jugador(JugadorBase):
    vidas: int = VIDAS
    espectador: bool = False
    eliminado_en: int = 0
    superados: int = 0      # retos que ha demostrado
    pillados: int = 0       # mentirosos que ha cazado

    @property
    def vivo(self) -> bool:
        return self.vidas > 0 and not self.espectador

    def publico(self) -> dict:
        return {**super().publico(), "vidas": self.vidas, "vivo": self.vivo, "espectador": self.espectador,
                "eliminado_en": self.eliminado_en, "superados": self.superados, "pillados": self.pillados}


@dataclass
class Sala(SalaBase):
    # estado: lobby | categoria | pujas | reto | resultado | fin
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

    # --- lo que ve el navegador ---
    def publico(self, para=None) -> dict:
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
        j.eliminado_en = j.superados = j.pillados = 0
    sala.ronda, sala.tipos_usados, sala.ganador, sala.contador_elim = 0, [], None, 0
    sala.abre = random.choice(sala.vivos()).id
    for j in sala.jugadores.values():
        registrar("mentiroso", j.id)
    salas.lanzar_partida(sala, bucle)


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
        if cumplido:
            sala.jugadores[sala.pujador].superados += 1
        else:
            sala.jugadores[sala.acusador].pillados += 1
        if perdedor.vidas == 0:
            sala.contador_elim += 1
            perdedor.eliminado_en = sala.contador_elim
        validos = POR_TIPO[sala.tipo]
        faltaron = [pd.resumen(p) for p in validos if p["id"] not in sala.nombrados]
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
def crear_sala_para(anfitrion: str = "") -> str:
    return salas.nueva_sala(SALAS, Sala, anfitrion)


salas.registrar_juego(salas.Juego(clave="mentiroso", nombre="¡Mentiroso!", salas=SALAS, crear=crear_sala_para,
                                  pagina="mentiroso.html", max_jugadores=MAX_JUGADORES))


@router.post("/mentiroso/salas")
def crear_sala():
    return {"codigo": crear_sala_para()}


@router.websocket("/ws/mentiroso/{codigo}")
async def ws_sala(ws: WebSocket, codigo: str, pid: str, nombre: str = "", avatar: int = 25):
    sala = await salas.abrir(ws, SALAS, codigo)
    if not sala:
        return
    pid = pid[:40]
    j = sala.jugadores.get(pid)
    if j:   # reconexión
        await salas.reconectar(j, ws)
    else:
        if sala.llena(MAX_JUGADORES):
            await salas.rechazar(ws, "La sala está llena")
            return
        en_curso = sala.estado != "lobby"   # si ya ha empezado (o acaba de terminar), entra a mirar
        j = Jugador(id=pid, nombre=salas.limpiar_nombre(nombre), avatar=salas.avatar_valido(avatar), ws=ws,
                    espectador=en_curso, vidas=0 if en_curso else sala.vidas_iniciales)
        sala.jugadores[pid] = j
    sala.reclamar_anfitrion(j)
    sala.vacia_desde = None
    await sala.difundir_estado()

    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            sala.reclamar_anfitrion(j)
            es_anfitrion = sala.anfitrion == j.id
            error = None
            if await salas.mensaje_comun(sala, j, msg):
                pass
            elif t == "pujar":
                error = await pujar(sala, j, int(msg.get("n", 0) or 0))
            elif t == "mentiroso":
                error = await acusar(sala, j)
            elif t == "nombrar":
                await nombrar(sala, j, str(msg.get("texto", ""))[:40])
            elif t == "empezar" and es_anfitrion and sala.en_pausa():
                if len(sala.conectados()) < MIN_JUGADORES:
                    error = "Hacen falta al menos 2 jugadores: pásale el código a alguien"
                else:
                    sala.quitar_ausentes()
                    await empezar(sala)
            elif t == "ajustes" and es_anfitrion and sala.en_pausa():
                if isinstance(msg.get("vidas"), int) and 1 <= msg["vidas"] <= 5:
                    sala.vidas_iniciales = msg["vidas"]
                await sala.volver_a_la_sala()
            if error:
                await sala.enviar(j, {"t": "error", "msg": error})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        salas.al_desconectar(sala, j, ws)
        await sala.difundir_estado()
