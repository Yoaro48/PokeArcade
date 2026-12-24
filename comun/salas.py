"""Lo común de los juegos con salas (PokeBomb/Rareza, Subasta, ¡Mentiroso!).

Cada juego tiene su `Jugador` y su `Sala`, que heredan de `JugadorBase` y `SalaBase`. Aquí está lo que
es igual en todos:

  - Códigos de sala de 4 letras, únicos entre TODOS los juegos (registro `JUEGOS`).
  - Mandar mensajes por WebSocket (`enviar`, `difundir`, `difundir_estado`).
  - Quién es el anfitrión y qué pasa cuando alguien se va (`al_desconectar`).
  - Mensajes que entienden todas las salas: `avatar`, `ping`, `sala` y `cambiar_juego` (`mensaje_comun`).
  - El bucle de la partida corre en una tarea de asyncio protegida (`lanzar_partida`).

Hay dos clases de cosas en cada juego:
  - Estado interno: los dataclasses (`Jugador`, `Sala`). Tienen TODO, incluidos los secretos.
  - Lo que ve el navegador: el método `publico()`, que devuelve un dict solo con lo que se puede enseñar.
"""
import asyncio
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

from fastapi import APIRouter, HTTPException, WebSocket

from comun import pokedata as pd

router = APIRouter()

LETRAS_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ"   # sin I ni O para no confundir con 1 y 0
CADUCIDAD_VACIA = 300      # una sala vacía se borra a los 5 minutos
MAX_SALAS = 500            # por juego: más de esto es alguien creando salas a lo loco
TIEMPO_RESERVA = 10.0      # al venir de otro juego, el anfitrión tiene estos segundos para llegar
AVATAR_POR_DEFECTO = 25    # Pikachu


# --- Estado interno común ------------------------------------------------------
@dataclass
class JugadorBase:
    id: str                         # el `pid` anónimo del navegador
    nombre: str
    avatar: int
    ws: Optional[WebSocket] = None
    conectado: bool = True
    cpu: bool = False

    def publico(self) -> dict:
        return {"id": self.id, "nombre": self.nombre, "avatar": self.avatar, "conectado": self.conectado}


@dataclass
class SalaBase:
    codigo: str
    anfitrion: str = ""
    anfitrion_ausente: str = ""                       # el anfitrión que se ha desconectado: si vuelve, lo recupera
    estado: str = "lobby"
    jugadores: dict = field(default_factory=dict)    # id -> Jugador, en orden de llegada
    tarea: Optional[asyncio.Task] = None              # el bucle de la partida en curso
    vacia_desde: Optional[float] = None
    reservado_hasta: float = 0.0

    # --- lo que ve el navegador ---
    def publico(self, para: Optional[JugadorBase] = None) -> dict:
        raise NotImplementedError

    # --- estado ---
    def en_pausa(self) -> bool:
        """En la sala de espera o con la partida acabada: se puede cambiar ajustes, avatar, de juego…"""
        return self.estado in ("lobby", "fin")

    def hay_alguien(self) -> bool:
        return any(j.conectado and not j.cpu for j in self.jugadores.values())

    def conectados(self) -> list:
        return [j for j in self.jugadores.values() if j.conectado and not j.cpu]

    def llena(self, maximo: int) -> bool:
        """En partida se guarda el sitio de quien se ha caído; en pausa solo cuentan los que están."""
        return len(self.conectados() if self.en_pausa() else self.jugadores) >= maximo

    def quitar_ausentes(self) -> None:
        """Antes de otra partida o de volver a la sala: fuera los que se fueron."""
        for j in [j for j in self.jugadores.values() if not j.conectado and not j.cpu]:
            del self.jugadores[j.id]

    async def volver_a_la_sala(self) -> None:
        """De la pantalla final a la sala de espera, donde se cambian los ajustes o el juego."""
        self.estado = "lobby"
        self.quitar_ausentes()
        await self.difundir_estado()

    # --- comunicación ---
    def destinos(self) -> list:
        """A quién le llegan los mensajes de la sala (jugadores o WebSockets sueltos de espectadores)."""
        return list(self.jugadores.values())

    async def enviar(self, destino, msg: dict) -> None:
        """Manda `msg` a un jugador o a un WebSocket. Si falla, ese jugador pasa a desconectado."""
        es_jugador = isinstance(destino, JugadorBase)
        ws = destino.ws if es_jugador else destino
        if not ws or (es_jugador and not destino.conectado):
            return
        try:
            await ws.send_json(msg)
        except Exception:
            if es_jugador:
                destino.conectado = False

    async def difundir(self, msg: dict, excepto: Optional[str] = None) -> None:
        await asyncio.gather(*(self.enviar(d, msg) for d in self.destinos()
                               if not (isinstance(d, JugadorBase) and d.id == excepto)))

    async def difundir_estado(self) -> None:
        await self.difundir({"t": "estado", "sala": self.publico()})

    def parar_si_vacia(self) -> None:
        """Si ya no queda nadie mirando, apunta desde cuándo está vacía y para la partida."""
        if self.hay_alguien():
            return
        self.vacia_desde = time.time()
        if self.tarea and not self.en_pausa():
            self.tarea.cancel()
            self.estado = "lobby"
            self.quitar_ausentes()

    # --- anfitrión ---
    def necesita_anfitrion(self) -> bool:
        actual = self.jugadores.get(self.anfitrion)
        if actual:
            return not actual.conectado
        return time.time() > self.reservado_hasta   # sin anfitrión, o el que venía no ha llegado a tiempo

    def reclamar_anfitrion(self, j: JugadorBase) -> None:
        """Al entrar y con cada mensaje: manda `j` si no hay nadie al mando o si era el anfitrión y ha vuelto."""
        if j.id == self.anfitrion_ausente:
            self.anfitrion, self.anfitrion_ausente = j.id, ""
        elif self.necesita_anfitrion():
            self.anfitrion = j.id


# --- Registro de juegos con salas -----------------------------------------------
@dataclass
class Juego:
    clave: str                       # "bomb", "rareza", "subasta", "mentiroso"
    nombre: str                      # para los mensajes ("La Subasta es para 2…")
    salas: dict                      # el diccionario SALAS del módulo del juego
    crear: Callable[[str], str]      # crear(anfitrion) -> código de la sala nueva
    pagina: str                      # "subasta.html"
    max_jugadores: int


JUEGOS: dict[str, Juego] = {}


def registrar_juego(juego: Juego) -> None:
    JUEGOS[juego.clave] = juego


def generar_codigo() -> str:
    """Código de 4 letras que no usa ninguna sala de ningún juego."""
    ocupados = [j.salas for j in JUEGOS.values()]
    while True:
        codigo = "".join(secrets.choice(LETRAS_CODIGO) for _ in range(4))
        if not any(codigo in salas for salas in ocupados):
            return codigo


def limpiar_salas(salas: dict) -> None:
    ahora = time.time()
    for codigo, sala in list(salas.items()):
        if sala.vacia_desde and ahora - sala.vacia_desde > CADUCIDAD_VACIA:
            if sala.tarea:
                sala.tarea.cancel()
            del salas[codigo]


def nueva_sala(salas: dict, clase: type, anfitrion: str = "", **ajustes) -> str:
    """Crea una sala de `clase` en `salas` y devuelve su código.

    `anfitrion` es el pid de quien viene de otro juego: tiene TIEMPO_RESERVA segundos para llegar.
    """
    limpiar_salas(salas)
    if len(salas) >= MAX_SALAS:
        raise HTTPException(503, "Hay demasiadas partidas a la vez, prueba en un rato")
    codigo = generar_codigo()
    ahora = time.time()
    salas[codigo] = clase(codigo=codigo, anfitrion=anfitrion, vacia_desde=ahora,
                          reservado_hasta=ahora + TIEMPO_RESERVA if anfitrion else 0.0, **ajustes)
    return codigo


@router.get("/salas/{codigo}")
def buscar_sala(codigo: str):
    """En qué página está una sala. Hace falta porque el código no dice el juego, y además puede cambiar."""
    codigo = codigo.upper()
    for juego in JUEGOS.values():
        if codigo in juego.salas:
            return {"codigo": codigo, "url": f"./{juego.pagina}?sala={codigo}"}
    raise HTTPException(404, "Esa sala no existe")


async def cambiar_de_juego(sala: SalaBase, j: JugadorBase, clave: str) -> Optional[str]:
    """Cambia la sala por una del juego `clave`, con el mismo código y con `j` de anfitrión, y manda a todos allí.

    Devuelve un error o None. Como el código no cambia, las invitaciones ya enviadas siguen valiendo.
    """
    destino = JUEGOS.get(clave)
    if not destino:
        return "Juego desconocido"
    n = len(sala.conectados())
    if n > destino.max_jugadores:
        return f"{destino.nombre} es para {destino.max_jugadores} jugadores y aquí sois {n}"
    try:
        nueva = destino.salas.pop(destino.crear(j.id))
    except HTTPException as e:
        return e.detail
    for juego in JUEGOS.values():
        if juego.salas.get(sala.codigo) is sala:
            del juego.salas[sala.codigo]
    nueva.codigo, nueva.anfitrion_ausente = sala.codigo, sala.anfitrion_ausente
    destino.salas[nueva.codigo] = nueva
    await sala.difundir({"t": "ir", "juego": clave, "url": f"./{destino.pagina}?sala={nueva.codigo}"})
    return None


# --- Partida ----------------------------------------------------------------------
async def _proteger(sala: SalaBase, bucle) -> None:
    try:
        await bucle(sala)
    except asyncio.CancelledError:
        raise
    except Exception as e:   # que un fallo no deje la sala colgada para siempre
        print(f"[sala {sala.codigo}] error: {e!r}", flush=True)
        sala.estado = "lobby"
        await sala.difundir({"t": "error", "msg": "Error interno en la partida, volvéis a la sala."})
        await sala.difundir_estado()


def lanzar_partida(sala: SalaBase, bucle) -> None:
    """Arranca `bucle(sala)` en segundo plano (cancelando el anterior si lo hubiera)."""
    if sala.tarea:
        sala.tarea.cancel()
    sala.tarea = asyncio.create_task(_proteger(sala, bucle))


# --- WebSocket ----------------------------------------------------------------------
def limpiar_nombre(nombre: str) -> str:
    permitido = string.ascii_letters + string.digits + "_-. áéíóúÁÉÍÓÚñÑ"
    return "".join(c for c in nombre if c in permitido).strip()[:16] or "Entrenador"


def avatar_valido(avatar) -> int:
    return avatar if avatar in pd.POR_ID else AVATAR_POR_DEFECTO


async def abrir(ws: WebSocket, salas: dict, codigo: str) -> Optional[SalaBase]:
    """Acepta el WebSocket y devuelve la sala; si no existe, avisa y cierra."""
    await ws.accept()
    sala = salas.get(codigo.upper())
    if not sala:
        await ws.send_json({"t": "error", "msg": "Esa sala no existe o ha caducado", "fatal": True})
        await ws.close()
    return sala


async def rechazar(ws: WebSocket, motivo: str) -> None:
    await ws.send_json({"t": "error", "msg": motivo, "fatal": True})
    await ws.close()


async def reconectar(j: JugadorBase, ws: WebSocket) -> None:
    """El mismo pid vuelve (recarga la página, otra pestaña…): se queda el WebSocket nuevo."""
    if j.ws and j.ws is not ws:
        try:
            await j.ws.close()
        except Exception:
            pass
    j.ws, j.conectado = ws, True


async def mensaje_comun(sala: SalaBase, j: JugadorBase, msg: dict) -> bool:
    """Atiende los mensajes que son iguales en todas las salas. Devuelve True si era uno de ellos."""
    t = msg.get("t")
    if t == "ping":
        await sala.enviar(j, {"t": "pong"})
    elif t == "avatar":
        nuevo = int(msg.get("avatar", 0) or 0)
        if sala.en_pausa() and nuevo in pd.POR_ID:
            j.avatar = nuevo
            await sala.difundir_estado()
    elif t == "sala":
        if sala.anfitrion == j.id and sala.en_pausa():
            await sala.volver_a_la_sala()
    elif t == "cambiar_juego":
        if sala.anfitrion == j.id and sala.en_pausa():
            error = await cambiar_de_juego(sala, j, str(msg.get("juego", "")))
            if error:
                await sala.enviar(j, {"t": "error", "msg": error})
    else:
        return False
    return True


def al_desconectar(sala: SalaBase, j: JugadorBase, ws: WebSocket) -> None:
    """Se cierra el WebSocket `ws` de `j`: lo marca desconectado, pasa el anfitrión y para la sala si se vacía."""
    if j.ws is not ws:   # ya se había reconectado con otro WebSocket
        return
    j.conectado, j.ws = False, None
    if sala.estado == "lobby":   # si ya se ha jugado se queda apuntado: sale en la clasificación
        sala.jugadores.pop(j.id, None)
    if sala.anfitrion == j.id:
        otro = next(iter(sala.conectados()), None)
        sala.anfitrion = otro.id if otro else ""
        sala.anfitrion_ausente = sala.anfitrion_ausente or j.id   # recargar o apagar la pantalla no quita el mando
    sala.parar_si_vacia()
