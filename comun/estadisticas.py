"""Cuánto se juega a cada juego: dice cuál es el más jugado y alimenta las estadísticas del admin.

Se apunta una jugada por persona, juego, modo y día (si juegas diez bombas hoy cuenta una), así
que las cifras dicen cuánta gente distinta juega a cada cosa, no quién se vicia más.

La persona se identifica con el id anónimo que guarda el navegador (cabecera X-Jugador, la pone `api()` en
assets/common.js; en las salas, el `pid` del WebSocket). Aquí se guarda disfrazado (`id_publico`).

Cuál va por delante es público (el menú marca el más jugado), pero las cifras solo las ve el admin: la cuenta (o cuentas, separadas
por comas) de la variable de entorno POKEARCADE_ADMIN, por defecto Yoaro48.
"""
import datetime
import hashlib
import os
import sqlite3
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request

from comun.cuentas import usuario_de_cabecera
from comun.db import get_db, limpiar
from comun.presencia import hoy, presencia

router = APIRouter()

ADMINS = {n.strip().lower() for n in os.environ.get("POKEARCADE_ADMIN", "Yoaro48").split(",") if n.strip()}

# Claves de los juegos. A igualdad de jugadas va antes el que sale antes aquí.
JUEGOS = ["torre", "bomba", "rareza", "rastreo", "impostor", "subasta", "mentiroso",
          "raya", "pixel", "sonido", "pokedex", "emoji", "cuadricula", "streamer", "ultimo"]


def id_publico(pid: str) -> str:
    """El id de un navegador, disfrazado: siempre sale igual, pero de él no se puede sacar el de verdad. Es el que
    se guarda en las estadísticas y el que ven los demás en una sala; con el de verdad se podría ocupar el sitio
    de otra persona o quedarse con lo que ha jugado sin cuenta (ver comun/marcas.py)."""
    return hashlib.sha256(f"pokearcade:{pid[:64]}".encode()).hexdigest()[:20]


def jugador_de(request: Request) -> str:
    """Quién juega, para las estadísticas. Vacío si el navegador no manda su id: entonces no se apunta nada."""
    pid = request.headers.get("x-jugador")
    return id_publico(pid) if pid else ""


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
        limpiar()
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


def _solo_admin(authorization: Optional[str]) -> None:
    usuario = usuario_de_cabecera(authorization)
    if not usuario or usuario.lower() not in ADMINS:
        raise HTTPException(403, "Solo el admin puede ver las estadísticas")


@router.get("/estadisticas/orden")
def orden_juegos():
    """Público: los juegos de más a menos jugados en los últimos 30 días, sin cifras (el menú marca el primero)."""
    d = _contar(30)
    return {"orden": [x["juego"] for x in d["juegos"]] if d["total"] else []}


@router.get("/estadisticas/juegos")
def estadisticas_juegos(dias: int = 30, authorization: Optional[str] = Header(None)):
    """Solo el admin: las cifras de cada juego y modo."""
    _solo_admin(authorization)
    return _contar(dias)


@router.get("/estadisticas/personas")
def estadisticas_personas(dias: int = 14, authorization: Optional[str] = Header(None)):
    """Solo el admin: quién hay ahora y, de cada día, cuánta gente distinta ha jugado y cuánta ha coincidido."""
    _solo_admin(authorization)
    dias = max(1, min(dias, 365))
    ultimo = datetime.date.fromisoformat(hoy())
    fechas = [(ultimo - datetime.timedelta(days=i)).isoformat() for i in range(dias)]
    conn = get_db()
    jugaron = dict(conn.execute("SELECT fecha, COUNT(DISTINCT jugador) FROM jugadas WHERE fecha >= ? GROUP BY fecha",
                                (fechas[-1],)).fetchall())
    maximos = {f: (m, s) for f, m, s in conn.execute(
        "SELECT fecha, maximo, en_salas FROM conectados WHERE fecha >= ?", (fechas[-1],)).fetchall()}
    conn.close()
    sin_datos = (None, None)            # ese día no se midió: no es lo mismo que cero
    total, en_salas = presencia.ahora()
    return {"ahora": total, "en_salas": en_salas,
            "dias": [{"fecha": f, "jugaron": jugaron.get(f, 0), "maximo": maximos.get(f, sin_datos)[0],
                      "maximo_salas": maximos.get(f, sin_datos)[1]} for f in fechas]}
