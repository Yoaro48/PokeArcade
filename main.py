"""PokeArcade: arranca la aplicación, sirve las páginas e incluye el router de cada juego.

    comun/   lo compartido (base de datos, Pokédex, cuentas, rachas, salas, retos diarios, estadísticas)
    juegos/  un módulo por juego, cada uno con su `router`

Se arranca con `uvicorn main:app` (lo hace iniciar.bat).
"""
import os
from html import escape

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as ErrorHTTP

from comun import cuentas, estadisticas, salas, tops
from comun.db import inicializar_base_de_datos
from comun.gasto import TopeDeGasto
from comun.presencia import ContarPersonas
from juegos import (adivina, cuadricula, impostor, mentiroso, pokebomb, rareza_chat, rastreo, streamer, subasta,
                    torre, tres_en_raya, ultimo)

app = FastAPI(title="PokeArcade")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Los HTML, el JavaScript y las listas de Pokémon viajan comprimidos (ocupan entre 4 y 6 veces menos).
app.add_middleware(GZipMiddleware, minimum_size=1000)

inicializar_base_de_datos()

for modulo in (cuentas, estadisticas, tops, salas, torre, pokebomb, rastreo, impostor, subasta, adivina, mentiroso, streamer,
               ultimo, rareza_chat, cuadricula, tres_en_raya):
    app.include_router(modulo.router)


# ---------------------------------------------------------------------------
# Páginas: el mismo servidor sirve la web, así todo arranca con un solo comando.
# Solo se exponen las páginas y las carpetas de recursos (nunca la base de datos ni el código).
# ---------------------------------------------------------------------------
@app.middleware("http")
async def sin_cache_vieja(request, call_next):
    """Que el navegador pregunte siempre si hay versión nueva de la web (si no ha cambiado, responde 304).
    Sin esto guardaba copias viejas (también de las imágenes: seguía saliendo el logo anterior) y, con el
    servidor apagado, enseñaba una página que no funcionaba."""
    respuesta = await call_next(request)
    ruta = request.url.path
    if request.method == "GET" and (ruta in ("/", "/favicon.ico") or ruta.endswith(".html") or ruta.startswith("/assets/")):
        respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


app.add_middleware(ContarPersonas)
# La última capa que se añade es la de más fuera: así cuenta todo lo que entra y sale (ver comun/gasto.py).
app.add_middleware(TopeDeGasto)


app.mount("/assets", StaticFiles(directory="assets"), name="assets")
app.mount("/templates", StaticFiles(directory="templates"), name="templates")

PAGINAS = {"": "index.html", "index.html": "index.html", "tower.html": "tower.html", "bomb.html": "bomb.html",
           "rastreo.html": "rastreo.html", "impostor.html": "impostor.html", "subasta.html": "subasta.html",
           "mentiroso.html": "mentiroso.html", "streamer.html": "streamer.html",
           "ultimo.html": "ultimo.html", "rareza-chat.html": "rareza-chat.html", "cuadricula.html": "cuadricula.html",
           "tresenraya.html": "tresenraya.html", "legal.html": "legal.html",
           # Los cuatro juegos de adivinar comparten página: cada uno con su dirección.
           "pixel.html": "adivina.html", "sonido.html": "adivina.html", "pokedex.html": "adivina.html",
           "emojis.html": "adivina.html"}

# Título y descripción de esas cuatro (salen en la pestaña, en Google y al compartir el enlace).
FICHAS = {
    "pixel.html": ("Pixelado", "El Pokémon empieza en 4×4 píxeles y se aclara con cada fallo. ¿Cuánto tardas en reconocerlo?"),
    "sonido.html": ("¿Quién suena?", "Escucha el grito del Pokémon y adivina quién es. Cinco cada día."),
    "pokedex.html": ("Entrada Pokédex", "Lee la entrada de la Pokédex, con el nombre tapado, y adivina de qué Pokémon habla."),
    "emojis.html": ("Emojis", "Tres emojis y un Pokémon detrás: adivina cuál es. Cinco cada día."),
}


def _leer(archivo: str) -> str:
    with open(archivo, encoding="utf-8") as f:
        return f.read()


ADIVINA_TITULO, ADIVINA_TEXTO = "Adivina el Pokémon · PokeArcade", (
    "Adivina el Pokémon por su imagen pixelada, su grito, su entrada de la Pokédex o tres emojis.")


def direccion_publica(request: Request) -> str:
    """https://… sin la barra final. Manda POKEARCADE_URL (dominio propio); Railway dice la suya él solo."""
    railway = os.environ.get("RAILWAY_PUBLIC_DOMAIN")
    return (os.environ.get("POKEARCADE_URL") or (f"https://{railway}" if railway else str(request.base_url))).rstrip("/")


@app.get("/salud", include_in_schema=False)
def salud():
    return {"ok": True}


@app.head("/", include_in_schema=False)          # con lo que preguntan los vigilantes tipo UptimeRobot
@app.get("/", include_in_schema=False)
@app.get("/{pagina}.html", include_in_schema=False)
def pagina_web(request: Request, pagina: str = ""):
    direccion = f"{pagina}.html" if pagina else ""
    archivo = PAGINAS.get(direccion)
    if not archivo:
        raise HTTPException(404, "Página no encontrada")
    html = _leer(archivo)
    if direccion in FICHAS:
        nombre, texto = FICHAS[direccion]
        html = html.replace(ADIVINA_TITULO, f"{nombre} · PokeArcade").replace(ADIVINA_TEXTO, texto)
    # Para que Discord o WhatsApp enseñen la imagen al compartir, su dirección tiene que ser completa.
    base = escape(direccion_publica(request))
    html = html.replace('content="./assets/compartir.png"', f'content="{base}/assets/compartir.png"')
    # La dirección buena de la página: así Google no toma por páginas distintas las salas (?sala=XXXX) ni los modos.
    buena = f"{base}/{'' if archivo == 'index.html' else direccion}"
    cabeza = f'<link rel="canonical" href="{buena}">\n    <meta property="og:url" content="{buena}">\n'
    if os.environ.get("GOOGLE_VERIFICACION"):    # el código que da Google Search Console para saber que es tuya
        cabeza += f'    <meta name="google-site-verification" content="{escape(os.environ["GOOGLE_VERIFICACION"])}">\n'
    return HTMLResponse(html.replace("</head>", f"    {cabeza}</head>", 1))


@app.get("/robots.txt", include_in_schema=False)
def robots(request: Request):
    return PlainTextResponse(f"User-agent: *\nAllow: /\n\nSitemap: {direccion_publica(request)}/sitemap.xml\n")


@app.get("/sitemap.xml", include_in_schema=False)
def mapa_del_sitio(request: Request):
    """La lista de páginas que se le da a Google."""
    base = escape(direccion_publica(request))
    paginas = "".join(f"<url><loc>{base}/{p}</loc></url>" for p in PAGINAS if p != "index.html")
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f"{paginas}</urlset>", media_type="application/xml")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse("assets/favicon.png")


@app.exception_handler(ErrorHTTP)
async def no_encontrada(request: Request, error: ErrorHTTP):
    """Quien abre en el navegador una dirección que no existe ve una página; la API sigue respondiendo JSON."""
    if error.status_code == 404 and request.method == "GET" and "text/html" in request.headers.get("accept", ""):
        return FileResponse("404.html", status_code=404)
    return await http_exception_handler(request, error)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    # Sin apuntar cada visita: esa lista llevaría la IP de todo el mundo (ver legal.html).
    uvicorn.run(app, host="0.0.0.0", port=port, access_log=False)
