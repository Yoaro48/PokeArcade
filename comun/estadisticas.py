"""Cuánto se juega a cada juego: ordena el menú principal y alimenta sus estadísticas.

Se apunta una jugada por persona, juego, modo y día (si juegas diez bombas hoy cuenta una), así
que las cifras dicen cuánta gente distinta juega a cada cosa, no quién se vicia más.

La persona se identifica con el id anónimo que guarda el navegador (cabecera X-Jugador, la pone
`api()` en assets/common.js; en las salas es el mismo `pid` del WebSocket).

El orden del menú es público, pero las cifras solo las ve el admin: la cuenta (o cuentas, separadas
por comas) de la variable de entorno POKEARCADE_ADMIN, por defecto Yoaro48.
"""
import os
import sqlite3
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request

from comun.cuentas import usuario_de_cabecera
from comun.db import get_db

router = APIRouter()

ADMINS = {n.strip().lower() for n in os.environ.get("POKEARCADE_ADMIN", "Yoaro48").split(",") if n.strip()}

# Claves de los juegos, en el orden por defecto del menú (el de antes de que hubiera datos).
JUEGOS = ["torre", "bomba", "rareza", "rastreo", "impostor", "subasta", "mentiroso",
          "pixel", "sonido", "pokedex", "emoji"]


def jugador_de(request: Request) -> str:
    """Id anónimo del navegador; si no lo manda, su IP (cuenta como una persona)."""
    return (request.headers.get("x-jugador") or (request.client.host if request.client else ""))[:64]


def registrar(juego: str, jugador: Optional[str], modo: str = "") -> None:
    """Apunta que `jugador` ha jugado hoy a `juego`. Nunca rompe la partida si la base de datos falla."""
    if juego not in JUEGOS or not jugador:
        return
    try:
        conn = get_db()
        conn.execute("INSERT OR IGNORE INTO jugadas (juego, modo, jugador, fecha) VALUES (?, ?, ?, date('now'))",
                     (juego, modo or "", jugador[:64]))
        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        print(f"[estadisticas] no se pudo apuntar {juego}: {e}", flush=True)


def _contar(dias: int) -> dict:
    """Jugadas de cada juego en los últimos `dias` días, de más a menos jugado, con el desglose por modo."""
    dias = max(1, min(dias, 365))
    conn = get_db()
    filas = conn.execute(
        "SELECT juego, modo, COUNT(*) FROM jugadas WHERE fecha >= date('now', ?) GROUP BY juego, modo",
        (f"-{dias - 1} days",),
    ).fetchall()
    conn.close()
    por_juego = {j: {"juego": j, "jugadas": 0, "modos": {}} for j in JUEGOS}
    for juego, modo, n in filas:
        if juego in por_juego:
            por_juego[juego]["jugadas"] += n
            if modo:
                por_juego[juego]["modos"][modo] = n
    # De más a menos jugado; a igualdad, el orden de siempre.
    juegos = sorted(por_juego.values(), key=lambda x: (-x["jugadas"], JUEGOS.index(x["juego"])))
    return {"dias": dias, "total": sum(x["jugadas"] for x in juegos), "juegos": juegos}


@router.get("/estadisticas/orden")
def orden_juegos():
    """Público: los juegos de más a menos jugados en los últimos 30 días, sin cifras (ordena el menú)."""
    d = _contar(30)
    return {"orden": [x["juego"] for x in d["juegos"]] if d["total"] else []}


@router.get("/estadisticas/juegos")
def estadisticas_juegos(dias: int = 30, authorization: Optional[str] = Header(None)):
    """Solo el admin: las cifras de cada juego y modo."""
    usuario = usuario_de_cabecera(authorization)
    if not usuario or usuario.lower() not in ADMINS:
        raise HTTPException(403, "Solo el admin puede ver las estadísticas")
    return _contar(dias)
