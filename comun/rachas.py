"""Rachas de días seguidos de cualquier juego, guardadas en la tabla `rachas`.

Las reglas están aquí (y no en un trigger de SQLite) para que se lean de un vistazo y valgan para
cualquier juego que quiera rachas con cuenta:

  - Ganas un día y el último que contó fue ayer → +1.
  - Ganas otra vez el mismo día (o acabas uno anterior a destiempo) → se queda igual.
  - Ganas y el último fue antes de ayer (o nunca) → vuelve a 1.
  - Perder no toca nada: ese día no suma y al día siguiente se ve que se cortó.

Al enseñarla, `racha_efectiva` da 0 si el último día que contó no fue ni hoy ni ayer.
"""
import datetime
from typing import Optional

from comun.db import get_db
from comun.diario import hoy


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
    """La racha que se enseña: la guardada si sigue viva (último día hoy o ayer), si no 0."""
    conn = get_db()
    try:
        actual, _, ultima = _leer(conn, cuenta, juego)
    finally:
        conn.close()
    ayer = (hoy() - datetime.timedelta(days=1)).isoformat()
    return actual if ultima and ultima >= ayer else 0


def de(cuenta: str) -> dict:
    """Todas las rachas de una cuenta: {juego: {actual, mejor}}."""
    conn = get_db()
    try:
        juegos = conn.execute("SELECT juego, mejor FROM rachas WHERE cuenta=? AND mejor > 0", (cuenta,)).fetchall()
    finally:
        conn.close()
    return {j: {"actual": racha_efectiva(cuenta, j), "mejor": m} for j, m in juegos}


def mejores(juego: str, limite: int = 5) -> list[tuple[str, int]]:
    """Las mejores rachas de siempre en `juego`: [(cuenta, mejor), …]."""
    conn = get_db()
    try:
        return conn.execute(
            "SELECT cuenta, mejor FROM rachas WHERE juego=? AND mejor > 0 ORDER BY mejor DESC LIMIT ?",
            (juego, limite),
        ).fetchall()
    finally:
        conn.close()
