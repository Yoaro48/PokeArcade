"""PokeBomb: salas multijugador por WebSocket.

Dos modos:
  - "bomb":   la bomba pasa de jugador en jugador; hay que escribir un Pokémon que contenga
              la sílaba antes de que explote. 2 vidas (máx. 3); gastar todas las letras da +1 vida.
  - "rareza": supervivencia. Cada ronda hay una categoría muy específica y todos responden en
              secreto. Cuanto más rara la respuesta, más puntos. Los peores pierden una Poké Ball.

Toda la lógica y los tiempos viven en el servidor; los clientes solo pintan el estado.
Las salas están en memoria: si el servidor se reinicia, las partidas en curso se pierden.
"""
import asyncio
import random
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

import pokedata as pd
from database import get_db, usuario_de_token

router = APIRouter()

# --- Reglas -----------------------------------------------------------------
VIDAS_INICIALES = 2
VIDAS_MAX = 3
MECHA_MIN, MECHA_MAX = 10.0, 28.0   # la mecha de cada bomba es aleatoria y secreta…
TURNO_MIN = 5.0                     # …pero cada jugador tiene al menos estos segundos
# La bomba se acelera: cada Pokémon acertado en la partida acorta la mecha un 3 % (hasta un 40 % de la
# original). En solitario la bomba no pasa a nadie, así que ahí es lo que pone la dificultad.
ACELERACION = 0.97
RITMO_MIN = 0.4
TURNO_MIN_FINAL = 2.5
PAUSA_EXPLOSION = 2.0

BALLS_INICIALES = 3
TIEMPO_RONDA = 35.0
PAUSA_RESULTADOS = 10.0
UMBRAL_SOLO = 40                    # en solitario pierdes Poké Ball si sacas menos de esto

MAX_JUGADORES = 10
SALAS: dict[str, "Sala"] = {}


@dataclass
class Jugador:
    id: str
    nombre: str
    avatar: int
    ws: Optional[WebSocket] = None
    conectado: bool = True
    vivo: bool = True
    espectador: bool = False
    # bomba
    vidas: int = VIDAS_INICIALES
    letras: set = field(default_factory=set)
    palabras: int = 0
    escribiendo: str = ""
    # rareza
    balls: int = BALLS_INICIALES
    respuesta: Optional[int] = None
    puntos_total: int = 0
    rondas: int = 0
    eliminado_en: int = 0           # orden de eliminación para la clasificación final
    username: Optional[str] = None  # cuenta con sesión iniciada (para el marcador mundial)

    def publico(self) -> dict:
        return {
            "id": self.id, "nombre": self.nombre, "avatar": self.avatar,
            "conectado": self.conectado, "vivo": self.vivo, "espectador": self.espectador,
            "vidas": self.vidas, "letras": "".join(sorted(self.letras)), "palabras": self.palabras,
            "balls": self.balls, "respondido": self.respuesta is not None,
            "puntos_total": self.puntos_total, "rondas": self.rondas, "eliminado_en": self.eliminado_en,
        }


@dataclass
class Sala:
    codigo: str
    anfitrion: str
    modo: str = "bomb"
    variante: str = "silabas"       # en la bomba: "silabas" o "tipos"
    dificultad: str = "normal"
    estado: str = "lobby"           # lobby | jugando | resultados | fin
    jugadores: dict = field(default_factory=dict)   # id -> Jugador (orden de llegada)
    tarea: Optional[asyncio.Task] = None
    rng: random.Random = field(default_factory=random.Random)
    vacia_desde: Optional[float] = None
    # bomba
    portador: Optional[str] = None
    silaba: str = ""
    usados: set = field(default_factory=set)
    explota_en: float = 0.0
    turno_resuelto: Optional[asyncio.Event] = None
    ultimo: Optional[dict] = None   # último evento (para quien se reconecta)
    # rareza
    ronda: int = 0
    categoria: Optional[pd.Categoria] = None
    fin_ronda: float = 0.0
    todos_respondieron: Optional[asyncio.Event] = None
    resultados: Optional[dict] = None
    ganador: Optional[str] = None
    contador_elim: int = 0
    record: Optional[dict] = None   # resultado de la partida en solitario en el marcador mundial
    temas: set = field(default_factory=lambda: set(pd.TEMAS))   # temas de pregunta activos en Rareza
    balls_iniciales: int = BALLS_INICIALES                        # Poké Balls de cada jugador en Rareza (1-9)
    claves_usadas: set = field(default_factory=set)              # preguntas ya salidas en la partida
    reservado_hasta: float = 0.0    # al venir de otro juego, el anfitrión tiene unos segundos para llegar

    # --- utilidades ---
    def ritmo(self) -> float:
        """1.0 al principio; baja con cada Pokémon colocado en la partida."""
        return max(RITMO_MIN, ACELERACION ** len(self.usados))

    def mecha_nueva(self) -> float:
        return time.time() + self.rng.uniform(MECHA_MIN, MECHA_MAX) * self.ritmo()

    def activos(self) -> list[Jugador]:
        return [j for j in self.jugadores.values() if j.vivo and not j.espectador]

    def participantes(self) -> list[Jugador]:
        return [j for j in self.jugadores.values() if not j.espectador]

    def estado_publico(self, para: Jugador) -> dict:
        datos = {
            "codigo": self.codigo, "anfitrion": self.anfitrion, "modo": self.modo,
            "dificultad": self.dificultad, "estado": self.estado,
            "jugadores": [j.publico() for j in self.jugadores.values()],
            "ganador": self.ganador, "ultimo": self.ultimo, "record": self.record,
            "letras_bonus": pd.LETRAS_BONUS,
            "ahora": time.time(),
        }
        if self.modo == "bomb":
            datos.update({"portador": self.portador, "silaba": self.silaba, "variante": self.variante,
                          "usados": len(self.usados),
                          "ritmo": round(1 / self.ritmo(), 2)})
        else:
            datos.update({
                "ronda": self.ronda,
                "temas": sorted(self.temas),
                "balls_iniciales": self.balls_iniciales,
                "temas_disponibles": pd.TEMAS,
                "categoria": self.categoria.texto if self.categoria else None,
                "n_validos": len(self.categoria.validos) if self.categoria else 0,
                "fin_ronda": self.fin_ronda,
                "resultados": self.resultados if self.estado in ("resultados", "fin") else None,
                "mi_respuesta": pd.resumen(pd.POR_ID[para.respuesta]) if para.respuesta else None,
            })
        return datos

    async def enviar(self, j: Jugador, msg: dict) -> None:
        if j.ws and j.conectado:
            try:
                await j.ws.send_json(msg)
            except Exception:
                j.conectado = False

    async def difundir_estado(self) -> None:
        await asyncio.gather(*(self.enviar(j, {"t": "estado", "sala": self.estado_publico(j)})
                               for j in self.jugadores.values()))

    async def difundir(self, msg: dict, excepto: Optional[str] = None) -> None:
        await asyncio.gather(*(self.enviar(j, msg) for j in self.jugadores.values() if j.id != excepto))

    def siguiente_vivo(self, desde: Optional[str]) -> Optional[str]:
        ids = [j.id for j in self.participantes()]
        if not ids:
            return None
        i = ids.index(desde) if desde in ids else -1
        for paso in range(1, len(ids) + 1):
            candidato = self.jugadores[ids[(i + paso) % len(ids)]]
            if candidato.vivo:
                return candidato.id
        return None

    def eliminar(self, j: Jugador) -> None:
        j.vivo = False
        self.contador_elim += 1
        j.eliminado_en = self.contador_elim

    def partida_acabada(self) -> bool:
        vivos = len(self.activos())
        return vivos == 0 or (len(self.participantes()) > 1 and vivos <= 1)


# ---------------------------------------------------------------------------
# Modo bomba (variantes: sílabas o tipos)
# ---------------------------------------------------------------------------

def nuevo_reto(sala: "Sala", evitar: str = "") -> str:
    if sala.variante == "tipos":
        return pd.reto_tipos(sala.dificultad, sala.rng, evitar, frozenset(sala.usados))
    return pd.silaba_aleatoria(sala.dificultad, sala.rng, evitar=evitar)


def cumple_reto(sala: "Sala", p: dict) -> bool:
    return pd.cumple_tipos(sala.silaba, p) if sala.variante == "tipos" else sala.silaba in p["norm"]


def soluciones_reto(sala: "Sala") -> int:
    return pd.soluciones_tipos(sala.silaba) if sala.variante == "tipos" else pd.soluciones_silaba(sala.silaba)


async def bucle_bomba(sala: Sala) -> None:
    sala.portador = sala.rng.choice(sala.activos()).id
    sala.explota_en = sala.mecha_nueva()
    sala.silaba = nuevo_reto(sala)
    while not sala.partida_acabada():
        # Cada turno tiene un mínimo garantizado aunque a la mecha le quede poco.
        minimo = max(TURNO_MIN_FINAL, TURNO_MIN * sala.ritmo())
        sala.explota_en = max(sala.explota_en, time.time() + minimo)
        sala.turno_resuelto = asyncio.Event()
        for j in sala.jugadores.values():
            j.escribiendo = ""
        await sala.difundir_estado()
        try:
            await asyncio.wait_for(sala.turno_resuelto.wait(), timeout=sala.explota_en - time.time())
            # Respuesta correcta: la bomba (con la misma mecha) pasa al siguiente.
            sala.portador = sala.siguiente_vivo(sala.portador)
            sala.silaba = nuevo_reto(sala, evitar=sala.silaba)
        except asyncio.TimeoutError:
            victima = sala.jugadores[sala.portador]
            victima.vidas -= 1
            sala.ultimo = {"tipo": "explosion", "jugador": victima.id, "silaba": sala.silaba,
                           "soluciones": soluciones_reto(sala), "variante": sala.variante,
                           "ejemplo": _ejemplo_silaba(sala), "t": time.time()}
            if victima.vidas <= 0:
                sala.eliminar(victima)
            await sala.difundir({"t": "explosion", "jugador": victima.id})
            await sala.difundir_estado()
            await asyncio.sleep(PAUSA_EXPLOSION)
            if sala.partida_acabada():
                break
            # Bomba nueva, mecha nueva y secreta.
            sala.portador = sala.siguiente_vivo(victima.id)
            sala.explota_en = sala.mecha_nueva()
            sala.silaba = nuevo_reto(sala, evitar=sala.silaba)
    await terminar(sala)


def _ejemplo_silaba(sala: Sala) -> Optional[str]:
    opciones = [p["name"] for p in pd.POKEDEX if cumple_reto(sala, p) and p["id"] not in sala.usados]
    return sala.rng.choice(opciones) if opciones else None


async def intentar_palabra(sala: Sala, j: Jugador, texto: str) -> None:
    if sala.estado != "jugando" or sala.modo != "bomb" or sala.portador != j.id:
        return
    if sala.turno_resuelto is None or sala.turno_resuelto.is_set():
        return
    # Una letra de error se perdona; si hay dudas, gana el Pokémon que sí valdría aquí.
    poke, corregido = pd.buscar_tolerante(
        texto, lambda p: cumple_reto(sala, p) and p["id"] not in sala.usados)
    motivo = None
    if not poke:
        motivo = "Ese Pokémon no existe"
    elif not cumple_reto(sala, poke):
        motivo = (f"{poke['name']} no es de tipo {sala.silaba.replace('/', ' y ')}" if sala.variante == "tipos"
                  else f"No contiene «{sala.silaba.upper()}»")
    elif poke["id"] in sala.usados:
        motivo = "Ya se ha usado en esta partida"
    if motivo:
        await sala.difundir({"t": "fallo", "jugador": j.id, "texto": texto[:30], "motivo": motivo})
        return

    sala.usados.add(poke["id"])
    j.palabras += 1
    j.letras |= set(poke["norm"]) & set(pd.LETRAS_BONUS)
    vida_extra = False
    if set(pd.LETRAS_BONUS) <= j.letras:
        j.letras = set()
        if j.vidas < VIDAS_MAX:
            j.vidas += 1
            vida_extra = True
    sala.ultimo = {"tipo": "acierto", "jugador": j.id, "pokemon": pd.resumen(poke),
                   "silaba": sala.silaba, "vida_extra": vida_extra, "corregido": corregido, "t": time.time()}
    await sala.difundir({"t": "acierto", "jugador": j.id, "pokemon": pd.resumen(poke), "vida_extra": vida_extra,
                         "corregido": corregido})
    sala.turno_resuelto.set()


# ---------------------------------------------------------------------------
# Modo rareza (supervivencia)
# ---------------------------------------------------------------------------

def _picks_por_pokemon() -> dict[int, int]:
    """Cuántas veces se ha respondido cada Pokémon en cualquier pregunta de Rareza."""
    conn = get_db()
    filas = conn.execute("SELECT pokemon_id, SUM(n) FROM rareza_respuestas GROUP BY pokemon_id").fetchall()
    conn.close()
    return dict(filas)


def _picks_globales(clave: str) -> dict[int, int]:
    conn = get_db()
    filas = conn.execute("SELECT pokemon_id, n FROM rareza_respuestas WHERE cat_key=?", (clave,)).fetchall()
    conn.close()
    return dict(filas)


def _guardar_picks(clave: str, ids: list[int]) -> None:
    if not ids:
        return
    conn = get_db()
    conn.executemany(
        "INSERT INTO rareza_respuestas (cat_key, pokemon_id, n) VALUES (?, ?, 1) "
        "ON CONFLICT(cat_key, pokemon_id) DO UPDATE SET n = n + 1",
        [(clave, pid) for pid in ids],
    )
    conn.commit()
    conn.close()


async def bucle_rareza(sala: Sala) -> None:
    while not sala.partida_acabada():
        sala.ronda += 1
        # Fácil: una sola condición. Difícil: condiciones combinadas.
        modo = "facil" if sala.dificultad == "facil" else "dificil"
        sala.categoria = pd.generar_categoria(sala.rng, modo, sala.temas, sala.claves_usadas)
        sala.claves_usadas.add(sala.categoria.clave)
        sala.resultados = None
        sala.estado = "jugando"
        for j in sala.jugadores.values():
            j.respuesta = None
        sala.todos_respondieron = asyncio.Event()
        sala.fin_ronda = time.time() + TIEMPO_RONDA
        await sala.difundir_estado()
        try:
            await asyncio.wait_for(sala.todos_respondieron.wait(), timeout=TIEMPO_RONDA)
        except asyncio.TimeoutError:
            pass
        resolver_ronda(sala)
        sala.estado = "resultados"
        await sala.difundir_estado()
        await asyncio.sleep(PAUSA_RESULTADOS)
    await terminar(sala)


def resolver_ronda(sala: Sala) -> None:
    cat = sala.categoria
    rareza = pd.puntuaciones_rareza(cat, _picks_globales(cat.clave), _picks_por_pokemon())
    vivos = sala.activos()
    elecciones: dict[int, int] = {}
    for j in vivos:
        if j.respuesta:
            elecciones[j.respuesta] = elecciones.get(j.respuesta, 0) + 1

    filas = []
    for j in vivos:
        if j.respuesta:
            base = rareza[j.respuesta]
            repetidos = elecciones[j.respuesta]
            puntos = base // repetidos     # si coincidís, os repartís los puntos
        else:
            base, repetidos, puntos = None, 0, -1
        j.rondas += 1
        j.puntos_total += max(puntos, 0)
        filas.append({"jugador": j.id, "pokemon": pd.resumen(pd.POR_ID[j.respuesta]) if j.respuesta else None,
                      "rareza": base, "repetido": repetidos, "puntos": puntos})

    # ¿Quién pierde Poké Ball?
    perdedores: set[str] = set()
    if len(sala.participantes()) == 1:
        perdedores = {f["jugador"] for f in filas if f["puntos"] < UMBRAL_SOLO}
    elif filas:
        n_pierden = 2 if len(vivos) >= 4 else 1
        ordenadas = sorted(filas, key=lambda f: f["puntos"])
        corte = ordenadas[n_pierden - 1]["puntos"]
        candidatos = {f["jugador"] for f in filas if f["puntos"] <= corte}
        nadie_respondio = all(f["puntos"] < 0 for f in filas)
        # Si todos empatan no pierde nadie (salvo que nadie haya respondido).
        if len(candidatos) < len(filas) or nadie_respondio:
            perdedores = candidatos

    for f in filas:
        f["pierde"] = f["jugador"] in perdedores
        j = sala.jugadores[f["jugador"]]
        if f["pierde"]:
            j.balls -= 1
            if j.balls <= 0:
                sala.eliminar(j)
    filas.sort(key=lambda f: -f["puntos"])

    ordenados = sorted(cat.validos, key=lambda p: -rareza[p["id"]])
    sala.resultados = {
        "categoria": cat.texto,
        "filas": filas,
        "mas_raros": [dict(pd.resumen(p), rareza=rareza[p["id"]]) for p in ordenados[:3]],
        "mas_populares": [dict(pd.resumen(p), rareza=rareza[p["id"]]) for p in ordenados[-3:][::-1]],
        "total_validos": len(cat.validos),
    }
    _guardar_picks(cat.clave, [j.respuesta for j in vivos if j.respuesta])


async def responder_rareza(sala: Sala, j: Jugador, texto: str) -> None:
    if sala.estado != "jugando" or sala.modo != "rareza" or not j.vivo or j.espectador:
        return
    if j.respuesta is not None:
        return
    poke, corregido = pd.buscar_tolerante(texto, sala.categoria.es_valido)
    if not poke:
        await sala.enviar(j, {"t": "respuesta", "ok": False, "motivo": "Ese Pokémon no existe"})
        return
    if not sala.categoria.es_valido(poke):
        await sala.enviar(j, {"t": "respuesta", "ok": False, "motivo": f"{poke['name']} no cumple la categoría"})
        return
    j.respuesta = poke["id"]
    await sala.enviar(j, {"t": "respuesta", "ok": True, "pokemon": pd.resumen(poke), "corregido": corregido})
    await sala.difundir_estado()
    if all(x.respuesta is not None for x in sala.activos() if x.conectado):
        sala.todos_respondieron.set()


# ---------------------------------------------------------------------------
# Ciclo de vida de la sala
# ---------------------------------------------------------------------------

async def empezar(sala: Sala) -> None:
    sala.estado = "jugando"
    sala.usados = set()
    sala.ronda = 0
    sala.ganador = None
    sala.ultimo = None
    sala.resultados = None
    sala.contador_elim = 0
    sala.record = None
    sala.claves_usadas = set()
    for j in sala.jugadores.values():
        j.espectador = not j.conectado
        j.vivo = not j.espectador
        j.vidas, j.letras, j.palabras = VIDAS_INICIALES, set(), 0
        j.balls, j.respuesta, j.puntos_total, j.rondas, j.eliminado_en = sala.balls_iniciales, None, 0, 0, 0
    bucle = bucle_bomba if sala.modo == "bomb" else bucle_rareza
    sala.tarea = asyncio.create_task(_proteger(sala, bucle))


async def _proteger(sala: Sala, bucle) -> None:
    try:
        await bucle(sala)
    except asyncio.CancelledError:
        raise
    except Exception as e:  # que un fallo no deje la sala colgada para siempre
        print(f"[sala {sala.codigo}] error: {e!r}", flush=True)
        sala.estado = "lobby"
        await sala.difundir({"t": "error", "msg": "Error interno en la partida, volvéis a la sala."})
        await sala.difundir_estado()


async def terminar(sala: Sala) -> None:
    vivos = sala.activos()
    sala.ganador = vivos[0].id if len(vivos) == 1 and len(sala.participantes()) > 1 else None
    sala.estado = "fin"
    sala.portador = None
    participantes = sala.participantes()
    if len(participantes) == 1:
        sala.record = guardar_record(sala, participantes[0])
    await sala.difundir_estado()


def guardar_record(sala: Sala, j: Jugador) -> Optional[dict]:
    """Apunta la partida en solitario en el marcador mundial. Todo lo calcula el servidor, no el cliente."""
    modo_record = "tipos" if sala.modo == "bomb" and sala.variante == "tipos" else sala.modo
    if sala.modo == "bomb":
        dificultad, puntos, extra = sala.dificultad, j.palabras, 0
    else:
        if sala.balls_iniciales != BALLS_INICIALES:   # con más o menos Poké Balls no sería justo comparar
            return {"puntos": j.rondas, "posicion": None, "mejor_personal": False, "sin_record": True}
        dificultad = "facil" if sala.dificultad == "facil" else "dificil"
        puntos, extra = j.rondas, j.puntos_total
    if puntos <= 0:
        return {"puntos": 0, "posicion": None, "mejor_personal": False}
    quien = j.username or j.nombre
    conn = get_db()
    previo = conn.execute(
        "SELECT MAX(puntos) FROM records_solo WHERE modo=? AND dificultad=? AND COALESCE(username, nombre)=?",
        (modo_record, dificultad, quien)).fetchone()[0]
    conn.execute(
        "INSERT INTO records_solo (modo, dificultad, nombre, username, avatar, puntos, extra) VALUES (?,?,?,?,?,?,?)",
        (modo_record, dificultad, j.nombre, j.username, j.avatar, puntos, extra))
    # Posición = cuántos jugadores distintos tienen una marca mejor que esta, +1.
    mejores = conn.execute(
        "SELECT COUNT(*) FROM (SELECT COALESCE(username, nombre) q, MAX(puntos * 100000 + extra) m "
        "FROM records_solo WHERE modo=? AND dificultad=? GROUP BY q) WHERE m > ? AND q != ?",
        (modo_record, dificultad, puntos * 100000 + extra, quien)).fetchone()[0]
    conn.commit()
    conn.close()
    return {"puntos": puntos, "posicion": mejores + 1, "mejor_personal": previo is None or puntos > previo}


@router.get("/pokebomb/records")
def records(modo: str = "bomb", dificultad: str = "normal", limite: int = 20):
    """Marcador mundial del modo solitario: la mejor marca de cada jugador."""
    if modo not in ("bomb", "tipos", "rareza") or dificultad not in pd.DIFICULTADES:
        raise HTTPException(400, "Modo o dificultad desconocidos")
    conn = get_db()
    filas = conn.execute(
        """SELECT nombre, username, avatar, puntos, extra, fecha FROM (
               SELECT *, ROW_NUMBER() OVER (PARTITION BY COALESCE(username, nombre)
                                            ORDER BY puntos DESC, extra DESC, fecha ASC) AS rn
               FROM records_solo WHERE modo=? AND dificultad=?)
           WHERE rn = 1 ORDER BY puntos DESC, extra DESC, fecha ASC LIMIT ?""",
        (modo, dificultad, max(1, min(limite, 100)))).fetchall()
    conn.close()
    return [{"nombre": n, "registrado": u is not None, "avatar": a, "puntos": p, "extra": e, "fecha": f[:10]}
            for n, u, a, p, e, f in filas]


def codigo_ocupado(codigo: str) -> bool:
    import mentiroso
    import subasta   # los códigos no pueden chocar con los de otros juegos
    return codigo in SALAS or codigo in subasta.SALAS or codigo in mentiroso.SALAS


def generar_codigo() -> str:
    letras = "ABCDEFGHJKLMNPQRSTUVWXYZ"   # sin I ni O para no confundir con 1 y 0
    while True:
        codigo = "".join(secrets.choice(letras) for _ in range(4))
        if not codigo_ocupado(codigo):
            return codigo


def limpiar_salas() -> None:
    ahora = time.time()
    for codigo, sala in list(SALAS.items()):
        if sala.vacia_desde and ahora - sala.vacia_desde > 300:
            if sala.tarea:
                sala.tarea.cancel()
            del SALAS[codigo]


class CrearSala(BaseModel):
    modo: str = "bomb"
    variante: str = "silabas"


def crear_sala_para(modo: str, anfitrion: str = "") -> str:
    limpiar_salas()
    codigo = generar_codigo()
    SALAS[codigo] = Sala(codigo=codigo, anfitrion=anfitrion, modo=modo, vacia_desde=time.time(),
                         dificultad="facil" if modo == "rareza" else "normal",
                         reservado_hasta=time.time() + 10 if anfitrion else 0.0)
    return codigo


@router.post("/pokebomb/salas")
def crear_sala(body: CrearSala):
    if body.modo not in ("bomb", "rareza"):
        raise HTTPException(400, "Modo desconocido")
    codigo = crear_sala_para(body.modo)
    if body.variante == "tipos":
        SALAS[codigo].variante = "tipos"
    return {"codigo": codigo}


@router.get("/pokebomb/pokedex")
def lista_pokedex():
    """Lista ligera (id y nombre) para el buscador de avatares."""
    return [pd.resumen(p) for p in pd.POKEDEX]


@router.get("/pokebomb/salas/{codigo}")
def info_sala(codigo: str):
    sala = SALAS.get(codigo.upper())
    if not sala:
        raise HTTPException(404, "Esa sala no existe")
    return {"codigo": sala.codigo, "modo": sala.modo, "estado": sala.estado,
            "jugadores": len(sala.jugadores)}


def necesita_anfitrion(sala: Sala) -> bool:
    actual = sala.jugadores.get(sala.anfitrion)
    if actual:
        return not actual.conectado
    return time.time() > sala.reservado_hasta   # sin anfitrión, o el que venía no ha llegado a tiempo


async def pasar_a_subasta(sala: Sala, j: Jugador) -> Optional[str]:
    """Lleva a todos los de la sala a una sala nueva de Subasta (que es solo para 2)."""
    import subasta
    conectados = [x for x in sala.jugadores.values() if x.conectado]
    if len(conectados) > subasta.MAX_JUGADORES:
        return f"La Subasta es para {subasta.MAX_JUGADORES} jugadores y aquí sois {len(conectados)}"
    codigo = subasta.crear_sala_para(j.id)
    await sala.difundir({"t": "ir", "juego": "subasta", "url": f"./subasta.html?sala={codigo}"})
    return None


async def pasar_a_mentiroso(sala: Sala, j: Jugador) -> None:
    import mentiroso
    codigo = mentiroso.crear_sala_para(j.id)
    await sala.difundir({"t": "ir", "juego": "mentiroso", "url": f"./mentiroso.html?sala={codigo}"})


def _limpiar_nombre(nombre: str) -> str:
    permitido = string.ascii_letters + string.digits + "_-. áéíóúÁÉÍÓÚñÑ"
    limpio = "".join(c for c in nombre if c in permitido).strip()[:16]
    return limpio or "Entrenador"


@router.websocket("/ws/pokebomb/{codigo}")
async def ws_sala(ws: WebSocket, codigo: str, pid: str, nombre: str = "", avatar: int = 25, token: str = ""):
    await ws.accept()
    sala = SALAS.get(codigo.upper())
    if not sala:
        await ws.send_json({"t": "error", "msg": "Esa sala no existe o ha caducado", "fatal": True})
        await ws.close()
        return

    pid = pid[:40]
    j = sala.jugadores.get(pid)
    if j:   # reconexión
        if j.ws and j.conectado and j.ws is not ws:
            try:
                await j.ws.close()
            except Exception:
                pass
        j.ws, j.conectado = ws, True
        j.nombre = _limpiar_nombre(nombre) if nombre else j.nombre
    else:
        if len(sala.jugadores) >= MAX_JUGADORES:
            await ws.send_json({"t": "error", "msg": "La sala está llena", "fatal": True})
            await ws.close()
            return
        en_curso = sala.estado in ("jugando", "resultados")
        j = Jugador(id=pid, nombre=_limpiar_nombre(nombre), avatar=avatar if avatar in pd.POR_ID else 25,
                    ws=ws, espectador=en_curso, vivo=not en_curso)
        sala.jugadores[pid] = j
    j.username = usuario_de_token(token) or None
    if j.username:   # con sesión iniciada sales con tu nombre de cuenta en el marcador
        j.nombre = j.username
    if necesita_anfitrion(sala):
        sala.anfitrion = pid
    sala.vacia_desde = None
    await sala.difundir_estado()

    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if necesita_anfitrion(sala):   # el anfitrión que venía de otro juego no ha llegado
                sala.anfitrion = j.id
            es_anfitrion = sala.anfitrion == j.id
            if t == "escribiendo" and sala.portador == j.id:
                j.escribiendo = str(msg.get("texto", ""))[:30]
                await sala.difundir({"t": "escribiendo", "jugador": j.id, "texto": j.escribiendo}, excepto=j.id)
            elif t == "palabra":
                await intentar_palabra(sala, j, str(msg.get("texto", ""))[:40])
            elif t == "respuesta":
                await responder_rareza(sala, j, str(msg.get("texto", ""))[:40])
            elif t == "ajustes" and es_anfitrion and sala.estado in ("lobby", "fin"):
                if msg.get("variante") in ("silabas", "tipos"):
                    sala.variante = msg["variante"]
                if msg.get("modo") in ("bomb", "rareza"):
                    if msg["modo"] != sala.modo and "dificultad" not in msg:
                        sala.dificultad = "facil" if msg["modo"] == "rareza" else "normal"
                    sala.modo = msg["modo"]
                if isinstance(msg.get("temas"), list):
                    temas = {t for t in msg["temas"] if t in pd.TEMAS}
                    if temas:   # al menos un tema
                        sala.temas = temas
                if isinstance(msg.get("balls"), int) and 1 <= msg["balls"] <= 9:
                    sala.balls_iniciales = msg["balls"]
                if msg.get("dificultad") in pd.DIFICULTADES:
                    sala.dificultad = msg["dificultad"]
                sala.estado = "lobby"
                await sala.difundir_estado()
            elif t == "empezar" and es_anfitrion and sala.estado in ("lobby", "fin"):
                await empezar(sala)
            elif t == "cambiar_juego" and es_anfitrion and sala.estado in ("lobby", "fin"):
                if msg.get("juego") == "subasta":
                    error = await pasar_a_subasta(sala, j)
                    if error:
                        await sala.enviar(j, {"t": "error", "msg": error})
                elif msg.get("juego") == "mentiroso":
                    await pasar_a_mentiroso(sala, j)
            elif t == "avatar" and sala.estado in ("lobby", "fin"):
                nuevo = int(msg.get("avatar", 0) or 0)
                if nuevo in pd.POR_ID:
                    j.avatar = nuevo
                    await sala.difundir_estado()
            elif t == "ping":
                await sala.enviar(j, {"t": "pong"})
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        if j.ws is ws:
            j.conectado = False
            j.ws = None
            if sala.estado in ("lobby", "fin"):
                sala.jugadores.pop(j.id, None)
            if sala.anfitrion == j.id:
                otro = next((x for x in sala.jugadores.values() if x.conectado), None)
                sala.anfitrion = otro.id if otro else ""
            if not any(x.conectado for x in sala.jugadores.values()):
                sala.vacia_desde = time.time()
                if sala.tarea and sala.estado != "fin":
                    sala.tarea.cancel()
                    sala.estado = "lobby"
            else:
                # En rareza, si el que falta era el último por responder, no hacemos esperar al resto.
                if sala.modo == "rareza" and sala.todos_respondieron and sala.estado == "jugando":
                    if all(x.respuesta is not None for x in sala.activos() if x.conectado):
                        sala.todos_respondieron.set()
                await sala.difundir_estado()
