"""Marcas de los retos diarios: de aquí salen los tops de cada juego y las rachas.

El servidor va apuntando cada paso de la partida (tabla `pasos_dia`) y, cuando el reto está acabado, su
resultado (tabla `marcas_dia`). Así la marca no la manda el navegador, y solo cuenta la primera vez.

Quién juega (`quien`) es el nombre de la cuenta o, sin cuenta, «#» y el id anónimo del navegador (en los
nombres de usuario no puede haber «#»). Al entrar o crear la cuenta, `reclamar` le pasa a la cuenta lo que se
acababa de jugar sin ella: nadie pierde su marca de hoy por registrarse después.
"""
import datetime
import sqlite3
import time
from dataclasses import dataclass
from typing import Callable, Optional

from comun import rachas
from comun.db import get_db
from comun.diario import hoy

TERMINADO = -1      # paso especial: se ha rendido o ha pedido ver la solución


@dataclass(frozen=True)
class Reto:
    """`marca` recibe los pasos {ronda: puntos} y devuelve el resultado, o None si el reto no está acabado."""
    marca: Callable[[dict], Optional[int]]
    menos_es_mejor: bool = False


def _cinco_rondas(pasos: dict) -> Optional[int]:
    return sum(pasos.values()) if len(pasos) >= 5 else None


def _rastreo(pasos: dict) -> Optional[int]:        # cada Pokémon probado es un paso, y el acierto vale 1
    return len(pasos) if 1 in pasos.values() and TERMINADO not in pasos else None


def _cuadricula(pasos: dict) -> Optional[int]:     # nueve intentos, o los que gastara antes de plantarse
    return sum(pasos.values()) if TERMINADO in pasos or len(pasos) >= 9 else None


RETOS = {
    "torre": Reto(lambda pasos: None, menos_es_mejor=True),       # segundos: los apunta juegos/torre.py con `anotar`
    "rastreo": Reto(_rastreo, menos_es_mejor=True),               # intentos
    "maestro": Reto(_rastreo, menos_es_mejor=True),
    "impostor": Reto(_cinco_rondas),                              # puntos, de aquí para abajo
    "pixel": Reto(_cinco_rondas),
    "sonido": Reto(_cinco_rondas),
    "pokedex": Reto(_cinco_rondas),
    "emoji": Reto(_cinco_rondas),
    "cuadricula": Reto(_cuadricula),
}


def anonimo(jugador: Optional[str]) -> Optional[str]:
    return f"#{jugador[:64]}" if jugador else None


def es_cuenta(quien: str) -> bool:
    return not quien.startswith("#")


def _marca(conn, juego: str, fecha: str, quien: str) -> Optional[float]:
    fila = conn.execute("SELECT valor FROM marcas_dia WHERE juego=? AND fecha=? AND quien=?", (juego, fecha, quien)).fetchone()
    return fila[0] if fila else None


def _sumar_racha(quien: str, juego: str, fecha: str, valor: float) -> None:
    racha = rachas.RACHA_DE.get(juego)
    if racha and es_cuenta(quien) and valor > 0:      # con un cero no se mantiene la racha
        rachas.apuntar_victoria(quien, racha, fecha)


def anotar(quien: Optional[str], juego: str, fecha: str, valor: float) -> bool:
    """Guarda el resultado de un reto acabado. Devuelve False si ya tenía uno (solo cuenta el primero)."""
    if not quien:
        return False
    conn = get_db()
    try:
        nueva = conn.execute("INSERT OR IGNORE INTO marcas_dia (juego, fecha, quien, valor, momento) VALUES (?, ?, ?, ?, ?)",
                             (juego, fecha, quien, valor, time.time())).rowcount > 0
        conn.commit()
    finally:
        conn.close()
    if nueva:
        _sumar_racha(quien, juego, fecha, valor)
    return nueva


def paso(quien: Optional[str], juego: str, fecha: str, ronda: int, puntos: int) -> None:
    """Apunta un paso (una ronda, un intento…). Repetirlo no lo cambia, y tras acabar el reto ya no cuenta nada.
    Nunca rompe la partida si la base de datos falla."""
    if not quien:
        return
    try:
        conn = get_db()
        try:
            if _marca(conn, juego, fecha, quien) is not None:
                return
            conn.execute("INSERT OR IGNORE INTO pasos_dia (juego, fecha, quien, ronda, puntos) VALUES (?, ?, ?, ?, ?)",
                         (juego, fecha, quien, ronda, puntos))
            conn.commit()
            pasos = dict(conn.execute("SELECT ronda, puntos FROM pasos_dia WHERE juego=? AND fecha=? AND quien=?",
                                      (juego, fecha, quien)).fetchall())
        finally:
            conn.close()
        valor = RETOS[juego].marca(pasos)
        if valor is not None:
            anotar(quien, juego, fecha, valor)
    except sqlite3.Error as e:
        print(f"[marcas] no se pudo apuntar {juego}: {e}", flush=True)


def reclamar(cuenta: str, jugador: Optional[str]) -> list[str]:
    """Al entrar: lo jugado hoy (o ayer) en este navegador sin cuenta pasa a la cuenta. Si la cuenta ya había
    empezado ese reto por su lado, se queda con lo suyo. Devuelve los juegos que ha recuperado."""
    yo = anonimo(jugador)
    if not yo:
        return []
    desde = (hoy() - datetime.timedelta(days=1)).isoformat()
    ganadas = []
    conn = get_db()
    try:
        def jugados(quien: str) -> set:
            return set(conn.execute(
                "SELECT juego, fecha FROM pasos_dia WHERE quien=:q AND fecha>=:d UNION "
                "SELECT juego, fecha FROM marcas_dia WHERE quien=:q AND fecha>=:d UNION "
                "SELECT 'torre', fecha FROM partidas_tower WHERE username=:q AND fecha>=:d", {"q": quien, "d": desde}))

        for juego, fecha in sorted(jugados(yo) - jugados(cuenta), key=lambda x: x[1]):
            for tabla in ("pasos_dia", "marcas_dia"):
                conn.execute(f"UPDATE {tabla} SET quien=? WHERE quien=? AND juego=? AND fecha=?", (cuenta, yo, juego, fecha))
            if juego == "torre":
                conn.execute("UPDATE partidas_tower SET username=? WHERE username=? AND fecha=?", (cuenta, yo, fecha))
            valor = _marca(conn, juego, fecha, cuenta)
            if valor is not None:
                ganadas.append((juego, fecha, valor))
        conn.commit()
    finally:
        conn.close()
    for juego, fecha, valor in ganadas:
        _sumar_racha(cuenta, juego, fecha, valor)
    return [j for j, _, _ in ganadas]


def del_dia(juego: str, fecha: str) -> list[tuple[str, float]]:
    """[(quien, valor), …] de las cuentas, de mejor a peor. A igualdad va antes quien acabó antes."""
    orden = "ASC" if RETOS[juego].menos_es_mejor else "DESC"
    conn = get_db()
    try:
        return conn.execute(f"SELECT quien, valor FROM marcas_dia WHERE juego=? AND fecha=? AND valor > 0 "
                            f"AND quien NOT LIKE '#%' ORDER BY valor {orden}, momento", (juego, fecha)).fetchall()
    finally:
        conn.close()


def de(quien: Optional[str], juego: str, fecha: str) -> Optional[float]:
    if not quien:
        return None
    conn = get_db()
    try:
        return _marca(conn, juego, fecha, quien)
    finally:
        conn.close()
