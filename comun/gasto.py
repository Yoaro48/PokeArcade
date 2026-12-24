"""Tope de gasto del alojamiento: al llegar al límite del mes la web se para sola, y vuelve el día 1.

En Fly.io la máquina y el disco cuestan lo mismo se juegue mucho o poco (GASTO_FIJO). Lo único que puede subir es
el tráfico, así que por aquí pasa todo lo que entra y sale, se convierte en dólares y, al llegar a LIMITE_DOLARES,
las salas abiertas se despiden y quien entre ve `cerrada.html`.

Si aun cerrada siguiera habiendo tráfico (alguien atacando la web), el servidor se apaga del todo y hay que
encenderlo a mano. Sin LIMITE_DOLARES, como en tu PC, no se cuenta nada.
"""
import asyncio
import json
import os
import sqlite3
import time

from fastapi.responses import FileResponse, JSONResponse

from comun.db import get_db

LIMITE = float(os.environ.get("LIMITE_DOLARES") or 0)     # lo que puede costar el mes entero (0: sin tope)
FIJO = float(os.environ.get("GASTO_FIJO") or 0)           # de ese total, lo que se van a llevar la máquina y el disco
APAGADO = 0.25                 # dólares que aún pueden salir con la web cerrada antes de apagar el servidor
CADA_CUANTO = 30.0             # segundos entre apuntes en la base de datos

# Dólares por GB que (sale, entra) según la zona por la que llega cada visita (cabecera Fly-Region). Ya incluye el
# salto entre esa zona y la máquina. https://fly.io/docs/about/pricing/#data-transfer-pricing
PRECIOS = {
    **dict.fromkeys("ams arn cdg fra lhr dfw ewr iad lax ord sjc yyz".split(), (0.026, 0.006)),   # Europa, EE. UU., Canadá
    **dict.fromkeys("gru nrt sin syd".split(), (0.055, 0.015)),                                   # Sudamérica, Asia, Oceanía
}
EL_MAS_CARO = (0.17, 0.05)     # África e India, y cualquier zona que no esté en la lista

ABIERTO_SIEMPRE = {"/salud", "/assets/voltorb.svg"}       # lo que mira Fly.io y el dibujo de cerrada.html
MENSAJE = "PokeArcade ha llegado al tope de este mes y vuelve el día 1"


def mes_actual() -> str:
    return time.strftime("%Y-%m", time.gmtime())


def _peso(mensaje: dict) -> float:
    """Bytes que ocupa en la red, tirando por lo alto: contenido, cabeceras y el envoltorio de la conexión."""
    contenido = mensaje.get("body") or mensaje.get("bytes") or (mensaje.get("text") or "").encode()
    direccion = len(mensaje.get("raw_path") or b"") + len(mensaje.get("query_string") or b"")
    cabeceras = sum(len(nombre) + len(valor) + 4 for nombre, valor in mensaje.get("headers") or ())
    return (len(contenido) + direccion + cabeceras) * 1.05 + 100


def _precios(scope: dict) -> tuple[float, float]:
    zonas = [valor.decode("latin-1") for nombre, valor in scope["headers"] if nombre == b"fly-region"]
    return max((PRECIOS.get(z, EL_MAS_CARO) for z in zonas), default=EL_MAS_CARO)


class Gasto:
    """Lo gastado en tráfico este mes (en hora UTC). Sobrevive a los reinicios: se apunta en la tabla `gasto`."""

    def __init__(self):
        self.mes = ""
        self.trafico = 0.0             # dólares
        self.apuntado = 0.0            # cuándo se guardó por última vez
        self.salas: set = set()        # por dónde hablarle a cada WebSocket abierto
        self.despedida = None          # la tarea que cierra las salas

    def total(self) -> float:
        """Lo que va a costar el mes. Al cambiar de mes empieza de cero, y por eso la web se abre sola el día 1."""
        mes = mes_actual()
        if mes != self.mes:
            self.guardar()
            conn = get_db()
            fila = conn.execute("SELECT trafico FROM gasto WHERE mes = ?", (mes,)).fetchone()
            conn.close()
            self.mes, self.trafico = mes, fila[0] if fila else 0.0
        return FIJO + self.trafico

    def cerrada(self) -> bool:
        return self.total() >= LIMITE

    def guardar(self) -> None:
        self.apuntado = time.monotonic()
        if not self.mes:
            return
        try:
            conn = get_db()
            conn.execute("INSERT INTO gasto (mes, trafico) VALUES (?, ?) "
                         "ON CONFLICT (mes) DO UPDATE SET trafico = excluded.trafico", (self.mes, self.trafico))
            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            print(f"[gasto] no se pudo apuntar: {e}", flush=True)

    def sumar(self, mensaje: dict, precio: float) -> None:
        antes = self.total()
        self.trafico += _peso(mensaje) / 1e9 * precio
        ahora = self.total()
        if antes < LIMITE <= ahora:
            self.guardar()
            print(f"[gasto] tope de {LIMITE:.2f} $ alcanzado: la web se cierra hasta el día 1", flush=True)
            self.despedida = asyncio.get_running_loop().create_task(self.despedir_salas())
        elif ahora >= LIMITE + APAGADO:
            self.guardar()
            print("[gasto] sigue habiendo tráfico con la web cerrada: se apaga el servidor", flush=True)
            os._exit(0)                # con código 0, Fly.io no lo vuelve a encender (ver fly.toml)
        elif time.monotonic() - self.apuntado > CADA_CUANTO:
            self.guardar()

    async def despedir_salas(self) -> None:
        await asyncio.gather(*(despedir(mandar) for mandar in list(self.salas)), return_exceptions=True)


gasto = Gasto()


async def despedir(mandar) -> None:
    """Cierra un WebSocket con el mismo aviso que `salas.rechazar`: la página lo enseña y no intenta volver."""
    await mandar({"type": "websocket.send", "text": json.dumps({"t": "error", "msg": MENSAJE, "fatal": True})})
    await mandar({"type": "websocket.close", "code": 1001})


class TopeDeGasto:
    """La capa de más fuera de la aplicación (se pone en main.py): por aquí pasa todo lo que entra y sale."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if not LIMITE or scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        sale, entra = _precios(scope)
        gasto.sumar(scope, entra)

        async def mandar(mensaje):
            gasto.sumar(mensaje, sale)
            await send(mensaje)

        async def recibir():
            mensaje = await receive()
            gasto.sumar(mensaje, entra)
            return mensaje

        es_sala = scope["type"] == "websocket"
        if gasto.cerrada() and scope["path"] not in ABIERTO_SIEMPRE:
            if es_sala:
                await recibir()                                   # la petición de conexión
                await mandar({"type": "websocket.accept"})
                return await despedir(mandar)
            es_pagina = any(n == b"accept" and b"text/html" in v for n, v in scope["headers"])
            sin_guardar = {"Cache-Control": "no-store"}           # que al volver no salga una copia vieja
            respuesta = (FileResponse("cerrada.html", 503, sin_guardar) if es_pagina
                         else JSONResponse({"detail": MENSAJE}, 503, sin_guardar))
            return await respuesta(scope, recibir, mandar)

        if es_sala:
            gasto.salas.add(mandar)
        try:
            await self.app(scope, recibir, mandar)
        finally:
            gasto.salas.discard(mandar)
