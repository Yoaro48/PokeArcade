"""Lo rara que es cada respuesta: lo usan Rareza (en salas y con el chat) y la Cuadrícula.

Se parte de una estimación y las respuestas de los jugadores la van corrigiendo:

    inicial     data/rareza_inicial.json (la genera builder/build_rareza.py): de 1, lo primero que se le
                ocurre a cualquiera, a 99, el que casi nadie recuerda.
    aprendido   tabla `rareza_respuestas`: cuántas veces se ha respondido cada Pokémon en cada pregunta.

Cómo salen los puntos de una pregunta (`puntuaciones`):
    1. Cada Pokémon que vale tiene una popularidad: la inicial, más alta si se responde más de lo que se
       esperaba y más baja si se responde menos. Cuentan todas las preguntas en las que podía salir y, además,
       esta en concreto. Cada respuesta mueve un poco: hacen falta varias para cambiar de verdad un Pokémon.
    2. Se ordenan de más a menos popular y el puesto se convierte en puntos con forma de campana: la mayoría
       cae entre 25 y 75, y las puntas se aprietan (tanh) para que casi nada llegue a 1 ni a 100.
"""
import json
from collections import Counter, defaultdict
from functools import lru_cache
from math import exp, log, tanh
from statistics import NormalDist
from threading import Lock
from typing import Optional

from comun import pokedata as pd
from comun.db import get_db

VOTOS = 8                 # respuestas de la gente que hacen falta para pesar tanto como la estimación inicial
ANCHO = 28                # lo abierta que es la campana de los puntos

PASO = 0.05               # popularidades que se dan por iguales (en logaritmo: un 5 %)
SUAVE = 0.3               # cuánto cuenta como «parecido de popular» (0.3: entre 1 y 1,35 veces)

with open("data/rareza_inicial.json", encoding="utf-8") as _f:
    INICIAL: dict[int, int] = {int(k): v for k, v in json.load(_f).items()}

# De rareza a popularidad: 40 puntos menos de rareza son 10 veces más respuestas.
BASE = {pid: 10 ** ((50 - r) / 40) for pid, r in INICIAL.items()}


class _Aprendido:
    """Resumen de todas las respuestas guardadas. Se lee una vez y luego se va poniendo al día."""

    def __init__(self):
        self.cerrojo = Lock()
        self.leido = False
        self.dadas: Counter = Counter()                          # Pokémon -> veces que se ha respondido
        self.esperadas: defaultdict = defaultdict(float)         # Pokémon -> veces que se esperaba según INICIAL

    def leer(self) -> None:
        with self.cerrojo:
            if self.leido:
                return
            conn = get_db()
            filas = conn.execute("SELECT cat_key, pokemon_id, n FROM rareza_respuestas").fetchall()
            conn.close()
            por_pregunta: dict[str, Counter] = defaultdict(Counter)
            for clave, pid, n in filas:
                por_pregunta[clave][pid] += n
            for clave, veces in por_pregunta.items():
                self._sumar(clave, veces)
            self.leido = True

    def _sumar(self, clave: str, veces: Counter) -> None:
        validos = pd.ids_de_clave(clave)
        veces = Counter({pid: n for pid, n in veces.items() if pid in validos})
        if not veces:
            return
        por_respuesta = veces.total() / sum(BASE[pid] for pid in validos)
        self.dadas.update(veces)
        for pid in validos:
            self.esperadas[pid] += BASE[pid] * por_respuesta

    def apuntar(self, clave: str, veces: Counter) -> None:
        with self.cerrojo:
            self._sumar(clave, veces)


_aprendido = _Aprendido()


def _correccion(dadas: float, esperadas: float) -> float:
    return (VOTOS + dadas) / (VOTOS + esperadas)


@lru_cache(maxsize=None)
def _mas_tipico(pasos: int) -> float:
    """De 0 a 1, cuánto más típico es un Pokémon que está a esos pasos de popularidad (0.5 si son iguales)."""
    return 1 / (1 + exp(-pasos * PASO / SUAVE))


def popularidad(pid: int) -> float:
    """La de un Pokémon en general, contando lo que se ha respondido en cualquier pregunta."""
    _aprendido.leer()
    return BASE[pid] * _correccion(_aprendido.dadas[pid], _aprendido.esperadas.get(pid, 0.0))


def picks_globales(clave: str) -> dict[int, int]:
    """Cuántas veces se ha respondido cada Pokémon en esa pregunta."""
    conn = get_db()
    filas = conn.execute("SELECT pokemon_id, n FROM rareza_respuestas WHERE cat_key=?", (clave,)).fetchall()
    conn.close()
    return dict(filas)


def guardar_picks(clave: str, ids: list[int], tope: Optional[int] = None) -> None:
    """Apunta lo que se ha respondido. `tope` limita cuánto suma un mismo Pokémon de una vez: en un chat con
    mil personas copiándose, una sola ronda no puede cambiar la rareza para todos."""
    veces = Counter(ids)
    if tope:
        veces = Counter({pid: min(n, tope) for pid, n in veces.items()})
    if not veces:
        return
    _aprendido.leer()
    conn = get_db()
    conn.executemany(
        "INSERT INTO rareza_respuestas (cat_key, pokemon_id, n) VALUES (?, ?, ?) "
        "ON CONFLICT(cat_key, pokemon_id) DO UPDATE SET n = n + excluded.n",
        [(clave, pid, n) for pid, n in veces.items()],
    )
    conn.commit()
    conn.close()
    _aprendido.apuntar(clave, veces)


def puntuaciones(cat: pd.Categoria) -> dict[int, int]:
    """Puntos de 1 a 100 de cada respuesta válida de una pregunta (ver arriba cómo se calculan)."""
    popular = {p["id"]: popularidad(p["id"]) for p in cat.validos}
    total = sum(popular.values())
    picks = {pid: n for pid, n in picks_globales(cat.clave).items() if pid in popular}
    if picks:
        n = sum(picks.values())
        popular = {pid: v * _correccion(picks.get(pid, 0), n * v / total) for pid, v in popular.items()}
        total = sum(popular.values())

    # El puesto se mide a medias entre «cuántos Pokémon hay más típicos que este» y «cuánta gente diría uno
    # más típico». Solo con lo primero, casi todo lo que se responde estaría cerca de 0; solo con lo
    # segundo, casi todos los Pokémon estarían cerca de 100.
    # «Más típico» no es sí o no, sino gradual (`_mas_tipico`): si no, en una pregunta con pocos Pokémon una
    # sola respuesta haría saltar el puesto de golpe.
    grupos = defaultdict(list)                       # con popularidad casi igual se llevan lo mismo
    for pid, v in popular.items():
        grupos[round(log(v) / PASO)].append(pid)
    pesos = {g: (len(ids), sum(popular[pid] for pid in ids)) for g, ids in grupos.items()}
    puntos = {}
    for g, ids in grupos.items():
        puesto = sum(_mas_tipico(otro - g) * (cuantos / len(popular) + gente / total)
                     for otro, (cuantos, gente) in pesos.items()) / 2
        valor = round(50 + 50 * tanh(NormalDist(0, ANCHO).inv_cdf(min(0.9999, max(0.0001, puesto))) / 50))
        puntos.update(dict.fromkeys(ids, max(1, min(100, valor))))
    return puntos
