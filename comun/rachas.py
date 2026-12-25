"""Rachas de días seguidos de La Pirámide, Rastreo y la Cuadrícula, guardadas en la tabla `rachas`.

Las reglas están aquí (y no en un trigger de SQLite) para que se lean de un vistazo:

  - Ganas un día y el último que contó fue ayer → +1.
  - Ganas otra vez el mismo día (o acabas uno anterior a destiempo) → se queda igual.
  - Ganas y el último fue antes de ayer (o nunca) → vuelve a 1.
  - Perder no toca nada: ese día no suma y al día siguiente se ve que se cortó.

Un solo día no es una racha: se apunta, para poder sumar el siguiente, pero no se enseña hasta que son MINIMO.
Tampoco se enseña si el último día que contó no fue ni hoy ni ayer.
"""
import datetime
from typing import Optional

from comun.db import get_db
from comun.diario import hoy

# A qué racha suma cada reto: los dos modos de Rastreo, a la misma. Los demás retos tienen top, pero no racha.
RACHA_DE = {"torre": "torre", "rastreo": "rastreo", "maestro": "rastreo", "cuadricula": "cuadricula"}
MINIMO = 2


def _leer(conn, cuenta: str, juego: str) -> tuple[int, int, Optional[str]]:
    fila = conn.execute("SELECT actual, mejor, ultima_fecha FROM rachas WHERE cuenta=? AND juego=?",
                        (cuenta, juego)).fetchone()
    return fila or (0, 0, None)


def apuntar_victoria(cuenta: str, juego: str, fecha: str) -> int:
    """Suma el día `fecha` (YYYY-MM-DD) a la racha de `cuenta` en `juego`. Devuelve la racha nueva."""
    conn = get_db()
    try:
        actual, mejor, ultima = _leer(conn, cuenta, juego)
        ayer = (datetime.date.fromisoformat(fecha) - datetime.timedelta(days=1)).isoformat()
        if ultima and ultima >= fecha:
            return actual
        if ultima == ayer:
            nueva = actual + 1
        else:
            nueva = 1
        conn.execute(
            "INSERT INTO rachas (cuenta, juego, actual, mejor, ultima_fecha) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(cuenta, juego) DO UPDATE SET actual=excluded.actual, mejor=excluded.mejor, "
            "ultima_fecha=excluded.ultima_fecha",
            (cuenta, juego, nueva, max(mejor, nueva), fecha),
        )
        conn.commit()
        return nueva
    finally:
        conn.close()


def racha_efectiva(cuenta: str, juego: str) -> int:
    """La racha que se enseña: la guardada si sigue viva (último día hoy o ayer) y llega a MINIMO, si no 0."""
    conn = get_db()
    try:
        actual, _, ultima = _leer(conn, cuenta, juego)
    finally:
        conn.close()
    ayer = (hoy() - datetime.timedelta(days=1)).isoformat()
    return actual if ultima and ultima >= ayer and actual >= MINIMO else 0


def de(cuenta: str) -> dict[str, int]:
    """Las rachas vivas de una cuenta: {juego: días}."""
    return {j: n for j in dict.fromkeys(RACHA_DE.values()) if (n := racha_efectiva(cuenta, j))}


def mejores(juego: str, limite: int = 5) -> list[tuple[str, int]]:
    """Las mejores rachas de siempre en `juego`: [(cuenta, mejor), …]."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT cuenta, mejor FROM rachas WHERE juego=? AND mejor >= ? ORDER BY mejor DESC LIMIT ?",
            (juego, MINIMO, limite),
        ).fetchall()
    finally:
        conn.close()
