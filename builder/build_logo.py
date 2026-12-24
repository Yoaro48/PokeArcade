"""Genera el logo de la web (un joystick de recreativa con una Poké Ball) y las imágenes que salen de él.

    python builder/build_logo.py

Escribe en assets/ logo.svg, favicon.png, icono-180.png, icono-512.png y compartir.png. Los PNG son capturas hechas con
Edge o Chrome sin ventana, así que hace falta tener uno de los dos e internet (la letra de compartir.png es de Google Fonts).
El logo del estilo pixelado, logo-pixel.svg, lo dibuja build_pixelart.py.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ASSETS = Path(__file__).resolve().parent.parent / "assets"
NAVEGADORES = ["msedge", "chrome", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
               r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
CONTORNO = "#171a21"
MENTA, AMARILLO = ("#a4e9de", "#4a9c90"), ("#ffd552", "#bd7f17")      # la cara y el canto


def elipse(x: float, y: float, rx: float, ry: float, color: str, mas: str = "") -> str:
    return f'<ellipse cx="{x:g}" cy="{y:g}" rx="{rx:g}" ry="{ry:g}" fill="{color}"{mas}/>'


def rect(x: float, y: float, w: float, h: float, color: str, r: float = 0) -> str:
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"' + (f' rx="{r:g}"' if r else "") + f' fill="{color}"/>'


def cruceta(x: float, y: float) -> str:
    """La de un mando, vista en la misma perspectiva que la caja: el hueco redondo, el canto y la cara con sus flechas."""
    largo, ancho, alto, grosor, canto = 13, 4.6, 6.2, 2.3, 2.6      # medias medidas: brazo de lado y brazo de fondo
    def cruz(color: str, baja: float) -> str:
        return (rect(x - largo, y - grosor, 2 * largo, 2 * grosor + baja, color, 1.3)
                + rect(x - ancho, y - alto, 2 * ancho, 2 * alto + baja, color, 1.3))
    flechas = "".join(f'<path d="M{x + px:g} {y + py:g}l{a:g} {b:g}l{c:g} {d:g}z" fill="#8594ae"/>' for px, py, a, b, c, d in (
        (-11.2, 0, 3.2, -1.3, 0, 2.6), (11.2, 0, -3.2, -1.3, 0, 2.6), (0, -5.2, 2.3, 1.7, -4.6, 0), (0, 5.2, 2.3, -1.7, -4.6, 0)))
    return (elipse(x, y + 1.2, 16.4, 7.9, "#66758f") + cruz("#11141a", canto) + cruz("#343d4b", 0)
            + elipse(x, y, 2.6, 1.2, "#232a35") + flechas)


def boton(x: float, y: float, colores: tuple[str, str]) -> str:
    cara, canto = colores
    rx, ry, alto = 7.2, 3.5, 2.6
    return (elipse(x, y + 1.6, rx + 1.7, ry + 1.2, "#66758f")
            + f'<path d="M{x - rx:g} {y:g}v{alto}a{rx} {ry} 0 0 0 {2 * rx:g} 0v-{alto}z" fill="{canto}"/>' + elipse(x, y, rx, ry, cara)
            + elipse(x - 2.4, y - 1.3, 2.4, 0.8, "#fff", f' opacity=".75" transform="rotate(-10 {x - 2.4:g} {y - 1.3:g})"'))


def logo() -> str:
    """En un lienzo de 128x128, de atrás a delante: caja, botones, palanca y bola."""
    x, y, r = 64, 44, 42                    # la Poké Ball
    dentro = 37.2
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">'
            '<clipPath id="caja"><rect x="10" y="94" width="108" height="28" rx="8"/></clipPath>'
            f'<clipPath id="bola"><circle cx="{x}" cy="{y}" r="{dentro}"/></clipPath>'
            f'<clipPath id="roja"><rect x="{x - r}" y="{y - r}" width="{2 * r}" height="{r}"/></clipPath>'
            + rect(6.5, 90.5, 115, 35, CONTORNO, 11.5)
            + '<g clip-path="url(#caja)">' + rect(10, 94, 108, 28, "#48556b") + rect(10, 94, 108, 19, "#7f90ad")
            + rect(10, 118, 108, 4, "#364156") + "</g>"
            + elipse(x, 102, 15, 5.4, CONTORNO) + cruceta(29.5, 102.4) + boton(91, 105.8, MENTA) + boton(106.5, 100, AMARILLO)
            + rect(53.5, 78, 21, 23, CONTORNO) + rect(57, 78, 14, 23, "#a5aebb") + rect(57, 78, 7, 23, "#eef2f7")
            + elipse(x, y, r, r, CONTORNO)
            + '<g clip-path="url(#bola)">' + elipse(x, y, dentro, dentro, "#c3cbd8") + elipse(58.1, 38.1, dentro, dentro, "#fff")
            + '<g clip-path="url(#roja)">' + elipse(x, y, dentro, dentro, "#d9423a") + elipse(58.1, 40.4, dentro, dentro, "#ff5a4a")
            + "</g>" + rect(22, 41, 84, 6, CONTORNO) + "</g>"
            + elipse(47.3, 23.2, 7.8, 4.5, "#ffc2b8", ' transform="rotate(-38 47.3 23.2)"')
            + elipse(x, y, 12.6, 12.6, CONTORNO) + elipse(x, y, 7.8, 7.8, "#fff") + "</svg>\n")


def capturar(html: str, ancho: int, alto: int) -> Image.Image:
    """La página `html` (sin nada alrededor) como imagen, con el fondo transparente si no pone otro."""
    navegador = next(filter(None, map(shutil.which, NAVEGADORES)), None)
    if not navegador:
        raise SystemExit("Hace falta Edge o Chrome para sacar los PNG.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as carpeta:
        pagina, foto = Path(carpeta, "pagina.html"), Path(carpeta, "foto.png")
        pagina.write_text(f'<!DOCTYPE html><meta charset="utf-8"><style>body{{margin:0;overflow:hidden}}svg{{display:block}}</style>{html}', encoding="utf-8")
        subprocess.run([navegador, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--default-background-color=00000000", "--virtual-time-budget=6000", f"--user-data-dir={os.path.join(carpeta, 'perfil')}",
                        f"--window-size={ancho},{alto}", f"--screenshot={foto}", pagina.as_uri()],
                       check=True, capture_output=True, timeout=60)
        with Image.open(foto) as im:
            return im.convert("RGBA")


def compartir(svg: str) -> str:
    """La imagen de 1200x630 que sale al compartir el enlace: el logo y el nombre, con una Poké Ball tenue detrás."""
    return f'''<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@700&display=block" rel="stylesheet">
<style>
    main {{ position: relative; width: 1200px; height: 630px; overflow: hidden; background: #171a21; text-align: center; }}
    main > svg {{ position: absolute; }}
    .logo {{ position: absolute; left: 425px; top: 40px; width: 350px; }}
    h1 {{ position: absolute; inset: 395px 0 auto; margin: 0; font: 700 172px/1 Fredoka, 'Trebuchet MS', sans-serif; color: #f4efe6; }}
    h1 span {{ color: #ff7a70; }}
</style>
<main>
    <svg style="left:620px;top:120px" width="760" height="760" viewBox="-100 -100 200 200" fill="#1f242d"><circle r="100"/>
        <path d="M-100 0H100" stroke="#171a21" stroke-width="12"/><circle r="19" stroke="#171a21" stroke-width="10"/></svg>
    <div class="logo">{svg}</div>
    <h1>Poke<span>Arcade</span></h1>
</main>'''


def main() -> None:
    svg = logo()
    (ASSETS / "logo.svg").write_text(svg, encoding="utf-8", newline="\n")
    grande = capturar(f'<div style="width:1024px">{svg}</div>', 1024, 1024)
    grande.resize((64, 64), Image.LANCZOS).save(ASSETS / "favicon.png")
    for lado, margen in ((180, 0.05), (512, 0.10)):          # con aire alrededor: el móvil recorta las esquinas
        icono, dentro = Image.new("RGBA", (lado, lado), "#222834"), round(lado * (1 - 2 * margen))
        icono.alpha_composite(grande.resize((dentro, dentro), Image.LANCZOS), ((lado - dentro) // 2,) * 2)
        icono.convert("RGB").save(ASSETS / f"icono-{lado}.png")
    capturar(compartir(svg), 1200, 630).convert("RGB").save(ASSETS / "compartir.png", optimize=True)
    print("logo.svg, favicon.png, icono-180.png, icono-512.png y compartir.png en assets/")


if __name__ == "__main__":
    main()
