"""Quién está en la web ahora mismo y cuánta gente ha llegado a coincidir cada día (lo enseña el panel del admin).

A cada persona se la reconoce por el id anónimo de su navegador, el mismo que usa comun/estadisticas.py:

    en una sala     mientras tenga abierto el WebSocket (`pid` en la dirección): es exacto
    en lo demás     si ha pedido algo a la API en los últimos 5 minutos (cabecera X-Jugador): es aproximado

Nadie cuenta dos veces: quien está en una sala no cuenta además por lo que pida a la API.
"""
import datetime
import sqlite3
import time
from collections import Counter
from urllib.parse import parse_qs

from comun.db import get_db

ACTIVO = 300.0         # segundos que se da por presente a quien no está en una sala
MAX_PERSONAS = 20000   # que nadie llene la memoria inventándose ids


def hoy() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


class Presencia:
    def __init__(self):
        self.vistos: dict[str, float] = {}      # id → última vez, de más antiguo a más reciente
        self.en_salas: Counter = Counter()      # id → conexiones abiertas (puede tener varias pestañas)
        self.fecha, self.maximo, self.maximo_salas = "", 0, 0

    def ahora(self) -> tuple[int, int]:
        """(personas en la web, de ellas en una sala)"""
        limite = time.monotonic() - ACTIVO
        while self.vistos and next(iter(self.vistos.values())) < limite:
            del self.vistos[next(iter(self.vistos))]
        return len(self.vistos) + len(self.en_salas), len(self.en_salas)

    def visto(self, persona: str) -> None:
        if not persona or persona in self.en_salas:
            return
        self.vistos.pop(persona, None)          # se vuelve a poner al final
        if len(self.vistos) < MAX_PERSONAS:
            self.vistos[persona] = time.monotonic()
        self._apuntar_maximo()

    def entra(self, persona: str) -> None:
        self.vistos.pop(persona, None)
        self.en_salas[persona] += 1
        self._apuntar_maximo()

    def sale(self, persona: str) -> None:
        self.en_salas[persona] -= 1
        if self.en_salas[persona] <= 0:
            del self.en_salas[persona]
            self.visto(persona)                 # ha salido de la sala, pero seguramente siga en la web

    def _apuntar_maximo(self) -> None:
        """Solo escribe en la base de datos cuando se bate el máximo del día."""
        total, salas = self.ahora()
        try:
            if self.fecha != hoy():             # día nuevo o servidor recién arrancado
                conn = get_db()
                fila = conn.execute("SELECT maximo, en_salas FROM conectados WHERE fecha = ?", (hoy(),)).fetchone()
                conn.close()
                self.fecha, (self.maximo, self.maximo_salas) = hoy(), fila or (0, 0)
            if total <= self.maximo and salas <= self.maximo_salas:
                return
            self.maximo, self.maximo_salas = max(total, self.maximo), max(salas, self.maximo_salas)
            conn = get_db()
            conn.execute("INSERT INTO conectados (fecha, maximo, en_salas) VALUES (?, ?, ?) ON CONFLICT (fecha) "
                         "DO UPDATE SET maximo = excluded.maximo, en_salas = excluded.en_salas",
                         (self.fecha, self.maximo, self.maximo_salas))
            conn.commit()
            conn.close()
        except sqlite3.Error as e:              # contar nunca debe romper una partida
            print(f"[presencia] no se pudo apuntar el máximo: {e}", flush=True)


presencia = Presencia()


class ContarPersonas:
    """Capa de la aplicación (se pone en main.py) que ve pasar cada petición y cada conexión a una sala."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            presencia.visto(next((v.decode("latin-1")[:40] for n, v in scope["headers"] if n == b"x-jugador"), ""))
        elif scope["type"] == "websocket":
            persona = parse_qs(scope["query_string"].decode("latin-1")).get("pid", [""])[0][:40]
            if persona:
                presencia.entra(persona)
                try:
                    return await self.app(scope, receive, send)
                finally:
                    presencia.sale(persona)
        await self.app(scope, receive, send)
