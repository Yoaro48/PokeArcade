"""Límite de intentos por dirección IP, en memoria: para que no se puedan probar contraseñas a lo bruto."""
import time
from collections import defaultdict, deque

from fastapi import Request


class Limite:
    """Como mucho `veces` apuntes por IP cada `segundos`."""

    def __init__(self, veces: int, segundos: float):
        self.veces, self.segundos = veces, segundos
        self.apuntes: dict[str, deque] = defaultdict(deque)

    def _recientes(self, ip: str) -> deque:
        cola, desde = self.apuntes[ip], time.time() - self.segundos
        while cola and cola[0] < desde:
            cola.popleft()
        return cola

    def superado(self, ip: str) -> bool:
        return len(self._recientes(ip)) >= self.veces

    def apuntar(self, ip: str) -> None:
        if len(self.apuntes) > 5000:                      # que el diccionario no crezca sin fin
            for otra in [k for k in self.apuntes if not self._recientes(k)]:
                del self.apuntes[otra]
        self._recientes(ip).append(time.time())


def ip_de(request: Request) -> str:
    """La IP de quien llama. Detrás de un proxy hace falta arrancar uvicorn con --proxy-headers."""
    return request.client.host if request.client else ""
