"""Retos diarios: el mismo para todo el mundo y sin guardarlo en ningún sitio.

El reto de un día sale de una semilla `sha256(SAL:partes…)`. Con la misma fecha siempre da lo mismo,
y sin conocer la SAL no se puede calcular desde fuera. Cambian a medianoche UTC.
"""
import datetime
import hashlib
import os
import random

INICIO = datetime.date(2026, 1, 1)   # día 1 de los retos diarios


def hoy() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def numero_del_dia(fecha: datetime.date) -> int:
    """Reto nº 1 el 1 de enero de 2026, nº 2 el día siguiente…"""
    return (fecha - INICIO).days + 1


def siguiente_en(fecha: datetime.date) -> int:
    """Marca de tiempo (segundos) de la medianoche UTC en la que cambia el reto."""
    manana = datetime.datetime.combine(fecha + datetime.timedelta(days=1), datetime.time(),
                                       tzinfo=datetime.timezone.utc)
    return int(manana.timestamp())


def sal(por_defecto: str) -> str:
    """Cada juego tiene su sal por defecto; POKETOWER_SAL la cambia para todos."""
    return os.environ.get("POKETOWER_SAL", por_defecto)


def rng(sal_juego: str, *partes) -> random.Random:
    """Generador aleatorio determinista para `sal_juego:parte1:parte2…`."""
    base = ":".join([sal_juego, *(str(p) for p in partes)])
    return random.Random(int(hashlib.sha256(base.encode()).hexdigest(), 16))
