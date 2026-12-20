"""PokeArcade: arranca la aplicación, sirve las páginas e incluye el router de cada juego.

    comun/   lo compartido (base de datos, Pokédex, cuentas, rachas, salas, retos diarios, estadísticas)
    juegos/  un módulo por juego, cada uno con su `router`

Se arranca con `uvicorn main:app` (lo hace iniciar.bat).
"""
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from comun import cuentas, estadisticas
from comun.db import inicializar_base_de_datos
from juegos import adivina, impostor, mentiroso, pokebomb, rastreo, subasta, torre

app = FastAPI(title="PokeArcade")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

inicializar_base_de_datos()

for modulo in (cuentas, estadisticas, torre, pokebomb, rastreo, impostor, subasta, adivina, mentiroso):
    app.include_router(modulo.router)


# ---------------------------------------------------------------------------
# Páginas: el mismo servidor sirve la web, así todo arranca con un solo comando.
# Solo se exponen las páginas y las carpetas de recursos (nunca la base de datos ni el código).
# ---------------------------------------------------------------------------
@app.middleware("http")
async def sin_cache_vieja(request, call_next):
    """Que el navegador pregunte siempre si hay versión nueva de la web (si no ha cambiado, responde 304).
    Sin esto guardaba copias viejas y, con el servidor apagado, enseñaba una página que no funcionaba."""
    respuesta = await call_next(request)
    if request.method == "GET" and (request.url.path.endswith((".html", ".js", ".css")) or request.url.path == "/"):
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


app.mount("/assets", StaticFiles(directory="assets"), name="assets")
app.mount("/templates", StaticFiles(directory="templates"), name="templates")

PAGINAS = {"": "index.html", "index.html": "index.html", "tower.html": "tower.html", "bomb.html": "bomb.html",
           "rastreo.html": "rastreo.html", "impostor.html": "impostor.html", "subasta.html": "subasta.html",
           "mentiroso.html": "mentiroso.html",
           # Los cuatro juegos de adivinar comparten página: cada uno con su dirección.
           "pixel.html": "adivina.html", "sonido.html": "adivina.html", "pokedex.html": "adivina.html",
           "emojis.html": "adivina.html"}


@app.get("/salud", include_in_schema=False)
def salud():
    return {"ok": True}


@app.get("/", include_in_schema=False)
@app.get("/{pagina}.html", include_in_schema=False)
def pagina_web(pagina: str = ""):
    archivo = PAGINAS.get(f"{pagina}.html" if pagina else "")
    if not archivo:
        raise HTTPException(404, "Página no encontrada")
    return FileResponse(archivo)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
