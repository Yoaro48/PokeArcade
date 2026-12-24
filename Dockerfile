# Imagen del servidor de PokeArcade. Ver ALOJAMIENTO.md.
FROM python:3.13-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home pokearcade && mkdir -p /datos cache && chown pokearcade /datos cache
USER pokearcade

# La base de datos va en /datos: ahí hay que montar un disco que no se borre al actualizar.
# FORWARDED_ALLOW_IPS: el servidor va detrás del proxy del alojamiento, que es quien sabe la IP de cada visitante.
ENV POKETOWER_DB=/datos/usuarios.db FORWARDED_ALLOW_IPS=* PORT=8000
EXPOSE 8000
HEALTHCHECK CMD python -c "import os, urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/salud', timeout=3)"

# Un solo proceso, a propósito: las salas y las partidas viven en memoria.
CMD ["python", "main.py"]
