"""Juegos de adivinar el Pokémon a partir de una pista que va mejorando.

    - pixel:   su ilustración empieza con muy pocos píxeles y gana resolución con cada fallo.
    - sonido:  su grito; con cada fallo llega una pista más (generación, tipos, color, silueta, inicial).
    - pokedex: su descripción de la Pokédex con el nombre tapado.
    - emoji:   tres emojis que lo describen.

Cada ronda tiene NIVELES oportunidades: cada fallo (o cada pista pedida) destapa el siguiente nivel
y resta un punto. Hay un reto diario de 5 rondas igual para todos y un modo libre infinito.

El Pokémon de cada ronda vive solo en el servidor: la imagen pixelada, la silueta y el grito se sirven
desde aquí, así que en el navegador no hay nada que mirar para hacer trampas.
"""
import asyncio
import datetime
import hashlib
import io
import json
import os
import random
import re
import secrets
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

import pokedata as pd

router = APIRouter()

RONDAS_DIA = 5
NIVELES = 6                                  # oportunidades por ronda (6 puntos si aciertas a la primera)
PIXELES = [4, 7, 11, 17, 27, 44]             # resolución de la imagen en cada nivel del juego de píxeles
INICIO = datetime.date(2026, 1, 1)
SAL = os.environ.get("POKETOWER_SAL", "poketower-adivina")
CADUCIDAD = 6 * 3600
CACHE = os.path.join("cache", "adivina")

with open("data/emojis.json", encoding="utf-8") as f:
    EMOJIS: dict[int, str] = {pd.buscar(n)["id"]: e for n, e in json.load(f).items()}
with open("data/entradas.json", encoding="utf-8") as f:
    ENTRADAS: dict[int, list[str]] = {int(k): v for k, v in json.load(f).items()}

JUEGOS = {
    "pixel": {"nombre": "Pixelado", "modos": ["facil", "normal", "maestro"]},
    "sonido": {"nombre": "¿Quién suena?", "modos": ["facil", "normal", "maestro"]},
    "pokedex": {"nombre": "Entrada Pokédex", "modos": ["facil", "normal", "maestro"]},
    "emoji": {"nombre": "Emojis", "modos": ["facil", "normal"]},
}

# Qué pista se añade en cada nivel (el nivel 0 es solo el «medio» principal del juego).
PISTAS = {
    "pixel": [None, None, None, "tipos", None, "inicial"],
    "sonido": [None, "gen", "tipos", "color", "silueta", "inicial"],
    "pokedex": [None, "entrada2", "gen", "tipos", "silueta", "inicial"],
    "emoji": [None, "gen", "tipos", "color", "silueta", "inicial"],
}


def grupo(juego: str, modo: str) -> list[int]:
    if juego == "emoji":
        ids = sorted(EMOJIS)
        return [i for i in ids if i in pd.FACIL_IDS] if modo == "facil" else ids
    return pd.GRUPOS_ADIVINAR[modo]


def hoy() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def del_dia(juego: str, modo: str, fecha: datetime.date) -> list[int]:
    semilla = int(hashlib.sha256(f"{SAL}:{juego}:{modo}:{fecha.isoformat()}".encode()).hexdigest(), 16)
    return random.Random(semilla).sample(grupo(juego, modo), RONDAS_DIA)


# --- Partidas (en memoria) -----------------------------------------------------
@dataclass
class Partida:
    id: str
    juego: str
    modo: str
    diario: bool
    fecha: Optional[str] = None
    cola: list = field(default_factory=list)      # reto diario: los 5 del día
    vistos: set = field(default_factory=set)      # modo libre: para no repetir
    ronda: int = 0
    actual: int = 0
    nivel: int = 0
    fallos: list = field(default_factory=list)    # nombres ya probados en esta ronda
    terminada: bool = False
    acertada: bool = False
    usado: float = field(default_factory=time.time)

    def pokemon(self) -> dict:
        return pd.POR_ID[self.actual]


PARTIDAS: dict[str, Partida] = {}


def _limpiar() -> None:
    limite = time.time() - CADUCIDAD
    for k in [k for k, p in PARTIDAS.items() if p.usado < limite]:
        del PARTIDAS[k]


def _obtener(pid: str) -> Partida:
    p = PARTIDAS.get(pid)
    if not p:
        raise HTTPException(404, "La partida ha caducado: vuelve a empezar")
    p.usado = time.time()
    return p


def _nueva_ronda(p: Partida) -> None:
    if p.diario:
        p.actual = p.cola[p.ronda]
    else:
        opciones = [i for i in grupo(p.juego, p.modo) if i not in p.vistos] or grupo(p.juego, p.modo)
        p.actual = random.choice(opciones)
        p.vistos.add(p.actual)
    p.nivel, p.fallos, p.terminada, p.acertada = 0, [], False, False


# --- Lo que ve el jugador --------------------------------------------------------
def tapar_nombre(texto: str, p: dict) -> str:
    nombres = {p["name"], p["name"].upper(), p["slug"].replace("-", " ")}
    for n in sorted(nombres, key=len, reverse=True):
        texto = re.sub(rf"(?i)\b{re.escape(n)}\b", "▇▇▇", texto)
    return texto


def _pista(tipo: str, p: dict, partida: Partida) -> Optional[dict]:
    if tipo == "gen":
        return {"tipo": "gen", "texto": f"Es de la {p['gen']}ª generación"}
    if tipo == "tipos":
        return {"tipo": "tipos", "texto": "Tipo " + " / ".join(p["types"]), "tipos": p["types"]}
    if tipo == "color":
        return {"tipo": "color", "texto": f"Su color en la Pokédex es {p['color']}"}
    if tipo == "inicial":
        return {"tipo": "inicial", "texto": f"Empieza por «{p['name'][0]}» y tiene {len(pd.normalizar(p['name']))} letras"}
    if tipo == "silueta":
        return {"tipo": "silueta", "texto": "Su silueta", "imagen": f"/adivina/{partida.id}/silueta?r={partida.ronda}"}
    if tipo == "entrada2":
        entradas = ENTRADAS.get(p["id"], [])
        if len(entradas) > 1:
            return {"tipo": "entrada", "texto": tapar_nombre(entradas[-1], p)}
        return {"tipo": "gen", "texto": f"Es de la {p['gen']}ª generación"}
    return None


def estado(partida: Partida) -> dict:
    p = partida.pokemon()
    nivel = NIVELES - 1 if partida.terminada else partida.nivel
    medio: dict = {}
    if partida.juego == "pixel":
        medio["imagen"] = f"/adivina/{partida.id}/imagen?r={partida.ronda}&n={nivel}"
        medio["pixeles"] = PIXELES[nivel]
    elif partida.juego == "sonido":
        medio["audio"] = f"/adivina/{partida.id}/audio?r={partida.ronda}"
    elif partida.juego == "pokedex":
        entradas = ENTRADAS.get(p["id"]) or ["(sin descripción)"]
        medio["entrada"] = tapar_nombre(entradas[0], p)
    elif partida.juego == "emoji":
        medio["emojis"] = EMOJIS[p["id"]]
    pistas = [x for x in (_pista(t, p, partida) for t in PISTAS[partida.juego][1:partida.nivel + 1] if t) if x]
    datos = {
        "partida": partida.id, "juego": partida.juego, "modo": partida.modo, "diario": partida.diario,
        "fecha": partida.fecha, "ronda": partida.ronda, "total": RONDAS_DIA if partida.diario else None,
        "nivel": partida.nivel, "niveles": NIVELES, "medio": medio, "pistas": pistas,
        "fallos": partida.fallos, "terminada": partida.terminada, "acertada": partida.acertada,
        "puntos": NIVELES - partida.nivel if partida.acertada else 0,
    }
    if partida.terminada:
        datos["solucion"] = {**pd.resumen(p), "types": p["types"], "gen": p["gen"]}
    return datos


# --- Endpoints ---------------------------------------------------------------------
class Empezar(BaseModel):
    juego: str
    modo: str = "normal"
    diario: bool = True
    ronda: int = 0          # para retomar el reto diario por donde ibas


@router.post("/adivina/partida")
def empezar(body: Empezar):
    juego = JUEGOS.get(body.juego)
    if not juego or body.modo not in juego["modos"]:
        raise HTTPException(400, "Juego o dificultad desconocidos")
    _limpiar()
    fecha = hoy()
    partida = Partida(id=secrets.token_urlsafe(12), juego=body.juego, modo=body.modo, diario=body.diario)
    if body.diario:
        partida.fecha = fecha.isoformat()
        partida.cola = del_dia(body.juego, body.modo, fecha)
        partida.ronda = max(0, min(body.ronda, RONDAS_DIA - 1))
    _nueva_ronda(partida)
    PARTIDAS[partida.id] = partida
    manana = datetime.datetime.combine(fecha + datetime.timedelta(days=1), datetime.time(),
                                       tzinfo=datetime.timezone.utc)
    return {**estado(partida), "numero": (fecha - INICIO).days + 1, "siguiente_en": int(manana.timestamp())}


class Intento(BaseModel):
    nombre: str


@router.post("/adivina/{pid}/intento")
def intentar(pid: str, body: Intento):
    partida = _obtener(pid)
    if partida.terminada:
        raise HTTPException(409, "Esta ronda ya ha terminado")
    poke, corregido = pd.buscar_tolerante(body.nombre[:40])
    if not poke:
        raise HTTPException(404, "Ese Pokémon no existe")
    if poke["name"] in partida.fallos:
        raise HTTPException(409, f"Ya has probado con {poke['name']}")
    acierto = poke["id"] == partida.actual
    if acierto:
        partida.terminada = partida.acertada = True
    else:
        partida.fallos.append(poke["name"])
        _subir_nivel(partida)
    return {**estado(partida), "intento": pd.resumen(poke), "acierto": acierto, "corregido": corregido}


def _subir_nivel(partida: Partida) -> None:
    if partida.nivel >= NIVELES - 1:
        partida.terminada = True
    else:
        partida.nivel += 1


@router.post("/adivina/{pid}/pista")
def pedir_pista(pid: str):
    """Destapar el siguiente nivel sin probar nombre (cuesta lo mismo que un fallo)."""
    partida = _obtener(pid)
    if not partida.terminada:
        _subir_nivel(partida)
    return estado(partida)


@router.post("/adivina/{pid}/rendirse")
def rendirse(pid: str):
    partida = _obtener(pid)
    partida.terminada = True
    return estado(partida)


@router.post("/adivina/{pid}/siguiente")
def siguiente(pid: str):
    partida = _obtener(pid)
    if not partida.terminada:
        raise HTTPException(409, "Termina antes esta ronda")
    if partida.diario:
        if partida.ronda >= RONDAS_DIA - 1:
            raise HTTPException(409, "El reto de hoy ya está completo")
        partida.ronda += 1
    else:
        partida.ronda += 1
    _nueva_ronda(partida)
    return estado(partida)


# --- Imágenes y sonidos (pasan por el servidor para no delatar al Pokémon) ---------
ARTWORK = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"
GRITO = "https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/latest/{}.ogg"


def _descargar(url: str, ruta: str) -> bytes:
    if os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return f.read()
    req = urllib.request.Request(url, headers={"User-Agent": "PokeArcade"})
    with urllib.request.urlopen(req, timeout=15) as r:
        datos = r.read()
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(datos)
    return datos


async def _recurso(url: str, ruta: str) -> bytes:
    try:
        return await asyncio.to_thread(_descargar, url, ruta)
    except Exception:
        raise HTTPException(502, "No se ha podido descargar el recurso (¿hay internet?)")


def _png(img) -> Response:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


async def _artwork(pid: int):
    from PIL import Image
    datos = await _recurso(ARTWORK.format(pid), os.path.join(CACHE, "art", f"{pid}.png"))
    return Image.open(io.BytesIO(datos)).convert("RGBA")


@router.get("/adivina/{pid}/imagen")
async def imagen(pid: str, r: int = 0, n: int = 0):
    """Ilustración pixelada al nivel actual (o entera si la ronda ya ha acabado)."""
    from PIL import Image
    partida = _obtener(pid)
    if partida.juego != "pixel":
        raise HTTPException(404, "Este juego no tiene imagen")
    img = await _artwork(partida.actual)
    if partida.terminada:
        return _png(img)
    lado = PIXELES[partida.nivel]          # nunca más resolución de la que te has ganado
    peque = img.resize((lado, lado), Image.BOX)
    # El fondo transparente se rellena para que la silueta no sea una pista extra.
    fondo = Image.new("RGBA", peque.size, (235, 238, 245, 255))
    fondo.alpha_composite(peque)
    return _png(fondo)


@router.get("/adivina/{pid}/silueta")
async def silueta(pid: str, r: int = 0):
    from PIL import Image
    partida = _obtener(pid)
    if "silueta" not in PISTAS[partida.juego][1:partida.nivel + 1] and not partida.terminada:
        raise HTTPException(403, "Aún no has llegado a esa pista")
    img = (await _artwork(partida.actual)).resize((240, 240), Image.LANCZOS)
    alfa = img.getchannel("A").point(lambda a: 255 if a > 40 else 0)
    negro = Image.new("RGBA", img.size, (20, 22, 40, 255))
    negro.putalpha(alfa)
    return _png(negro)


@router.get("/adivina/{pid}/audio")
async def audio(pid: str, r: int = 0):
    partida = _obtener(pid)
    if partida.juego != "sonido":
        raise HTTPException(404, "Este juego no tiene sonido")
    datos = await _recurso(GRITO.format(partida.actual), os.path.join(CACHE, "gritos", f"{partida.actual}.ogg"))
    return Response(datos, media_type="audio/ogg", headers={"Cache-Control": "no-store"})
