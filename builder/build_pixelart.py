"""Genera los dibujos en pixel art de la web: el Voltorb de PokeBomb y, para el estilo pixelado, la moneda de Subasta,
la llama de las rachas y el logo.

    python builder/build_pixelart.py

Cada dibujo es una rejilla de colores calculada aquí, y de ella sale su SVG en assets/. El logo del estilo normal y las
imágenes que piden los navegadores y las redes los hace build_logo.py.
"""
import os

ASSETS = os.path.join(os.path.dirname(__file__), "..", "assets")


class Rejilla:
    def __init__(self, ancho: int, alto: int):
        self.ancho, self.alto = ancho, alto
        self.px: dict[tuple[int, int], str] = {}

    def pon(self, x: int, y: int, color: str) -> None:
        if 0 <= x < self.ancho and 0 <= y < self.alto:
            self.px[x, y] = color

    def rect(self, x: int, y: int, w: int, h: int, color: str) -> None:
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.pon(i, j, color)

    def filas(self, x: int, y: int, dibujo: list[str], colores: dict[str, str]) -> None:
        """Dibujo en texto: cada letra es un color de `colores`; el punto deja lo que haya."""
        for j, fila in enumerate(dibujo):
            for i, letra in enumerate(fila):
                if letra != ".":
                    self.pon(x + i, y + j, colores[letra])

    def trazos(self) -> str:
        """Un <path> por color, juntando los píxeles seguidos de cada fila."""
        por_color: dict[str, list[str]] = {}
        for y in range(self.alto):
            x = 0
            while x < self.ancho:
                color = self.px.get((x, y))
                fin = x + 1
                while color and self.px.get((fin, y)) == color:
                    fin += 1
                if color:
                    por_color.setdefault(color, []).append(f"M{x} {y}h{fin - x}v1h-{fin - x}z")
                x = fin
        return "".join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in por_color.items())


def bola(r: Rejilla, cx: float, cy: float, radio: float, color) -> None:
    """Círculo de píxeles; `color(dx, dy, borde)` decide cada uno (dx, dy de -1 a 1)."""
    def dentro(x, y):
        return (x - cx) ** 2 + (y - cy) ** 2 <= radio ** 2
    for y in range(r.alto):
        for x in range(r.ancho):
            if dentro(x, y):
                borde = not all(dentro(x + i, y + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                r.pon(x, y, color((x - cx) / radio, (y - cy) / radio, borde))


# --- Voltorb -------------------------------------------------------------------
def voltorb() -> tuple[Rejilla, Rejilla, Rejilla]:
    """De frente: la junta a media altura y los dos ojos simétricos. Devuelve cuerpo, ojos abiertos y cerrados."""
    n = 32
    cuerpo = Rejilla(n, n)

    def color(dx, dy, borde):
        junta = 0.20 - 0.10 * dx * dx                      # un poco curva: es una bola
        luz = -0.62 * dx - 0.62 * dy                       # la luz viene de arriba a la izquierda
        if borde:
            return "#7d1418" if dy < junta and luz > 0.1 else "#141014"
        if abs(dy - junta) < 0.045:
            return "#7d1418"
        if dy < junta:
            brillo = (dx + 0.40) ** 2 + (dy + 0.56) ** 2
            if brillo < 0.05:
                return "#ffd9cf" if brillo < 0.012 else "#ffb3a3"
            return "#ff5a26" if luz > -0.02 else "#e8430f" if luz > -0.30 else "#c8303a"
        sombra = 0.75 * dx + 0.55 * dy
        return "#ffffff" if sombra < 0.28 else "#ddd5dc" if sombra < 0.58 else "#b3a9bb"

    bola(cuerpo, 15.5, 15.5, 15.6, color)

    colores = {"n": "#141014", "r": "#7d1418", "b": "#ffffff", "g": "#ddd5dc", "p": "#141014"}
    ojo = ["rr........",
           "rrrr......",
           "rbbrrr....",
           "rbbbbrrr..",
           "rbbbppbrrr",
           ".rbbppbbr.",
           "..rrrrrr.."]
    cerrado = ["..........",
               "..........",
               "rr........",
               "rrrr......",
               "..rrrrr...",
               ".....rrrr.",
               ".........."]
    abiertos, cerrados = Rejilla(n, n), Rejilla(n, n)
    for destino, dibujo in ((abiertos, ojo), (cerrados, cerrado)):
        destino.filas(4, 9, dibujo, colores)
        destino.filas(18, 9, [f[::-1] for f in dibujo], colores)
    return cuerpo, abiertos, cerrados


def svg_voltorb() -> str:
    cuerpo, abiertos, cerrados = voltorb()
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32" shape-rendering="crispEdges">'
            "<style>.a{animation:a 4.5s step-end infinite}.c{visibility:hidden;animation:c 4.5s step-end infinite}"
            "@keyframes a{0%,97%{visibility:visible}94%{visibility:hidden}}"
            "@keyframes c{0%,97%{visibility:hidden}94%{visibility:visible}}"
            "@media (prefers-reduced-motion:reduce){.a,.c{animation:none}}</style>"
            f'{cuerpo.trazos()}<g class="a">{abiertos.trazos()}</g><g class="c">{cerrados.trazos()}</g></svg>\n')


# --- Llama de las rachas: en lo amarillo va el número de días (lo pone la página) ----------
def llama() -> Rejilla:
    r = Rejilla(16, 18)
    r.filas(0, 0, ["........k.......",
                   ".......krk......",
                   "......krrk......",
                   "......krrrk.....",
                   "..k..krrrrk.....",
                   ".krk.krroorrk...",
                   ".krrkrroooork.k.",
                   "krrrrrooooorrkrk",
                   "krrroooyyooorrrk",
                   "krroooyyyyooorrk",
                   "krooyyyyyyyyoork",
                   "krooyyyyyyyyoork",
                   "kroyyyyyyyyyyork",
                   "kroyyyyyyyyyyork",
                   "krooyyyyyyyyoork",
                   ".krooyyyyyyoork.",
                   "..krroooooorrk..",
                   "...kkkkkkkkkk..."], {"k": "#7a1f10", "r": "#e8430f", "o": "#ff8a1f", "y": "#ffd54a"})
    return r


# --- Moneda de Subasta: la del emoji (un templo en relieve), para la letra pixelada ----------
def moneda() -> Rejilla:
    r = Rejilla(16, 16)

    def color(dx, dy, borde):
        luz = -0.6 * dx - 0.6 * dy                         # de arriba a la izquierda, como en el resto
        if borde:
            return "#a8621c"
        if dx * dx + dy * dy > 0.47:
            return "#ffe58a" if luz > 0.25 else "#ffcb45" if luz > -0.35 else "#f0a52e"
        return "#d9822f" if luz > 0.1 else "#e6953c"       # el fondo está hundido: la sombra cae al revés

    bola(r, 7.5, 7.5, 8, color)
    r.filas(4, 4, ["...tt...",
                   ".tttttt.",
                   "tttttttt",
                   ".t.tt.t.",
                   ".t.tt.t.",
                   ".t.tt.t.",
                   "tttttttt"], {"t": "#ffd95e"})
    return r


# --- Logo pixelado: un joystick de recreativa con una Poké Ball por bola --------------------
def logo() -> Rejilla:
    r = Rejilla(32, 32)
    contorno = "#171a21"
    # Base de la recreativa, con sus dos botones
    r.rect(3, 24, 26, 8, contorno)
    r.rect(2, 25, 28, 6, contorno)
    r.rect(4, 25, 24, 3, "#6d7e9b")
    r.rect(3, 26, 26, 2, "#6d7e9b")
    r.rect(3, 28, 26, 2, "#48556b")
    r.rect(4, 30, 24, 1, "#364156")
    r.rect(22, 26, 4, 1, "#ffe08a")
    r.rect(22, 27, 4, 1, "#f5c542")
    r.rect(6, 26, 4, 1, "#a9e6dd")
    r.rect(6, 27, 4, 1, "#86cfc4")
    # Palanca
    r.rect(12, 25, 8, 2, contorno)
    r.rect(13, 20, 6, 6, contorno)
    r.rect(14, 22, 2, 4, "#eef2f7")
    r.rect(16, 22, 2, 4, "#a5aebb")

    def color(dx, dy, borde):
        if borde:
            return contorno
        d = (dx * dx + dy * dy) ** 0.5
        if d < 0.19:
            return "#ffffff"
        if d < 0.34 or abs(dy) < 0.10:
            return contorno
        if dy < 0:
            if (dx + 0.40) ** 2 + (dy + 0.52) ** 2 < 0.035:
                return "#ffb3a3"
            return "#ff5a4a" if -0.6 * dx - 0.6 * dy > 0.02 else "#d9423a"
        return "#ffffff" if 0.7 * dx + 0.5 * dy < 0.38 else "#cfd5df"

    bola(r, 15.5, 10.5, 10.7, color)
    return r


def guardar(nombre: str, texto: str) -> None:
    with open(os.path.join(ASSETS, nombre), "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


def main() -> None:
    guardar("voltorb.svg", svg_voltorb())
    for nombre, dibujo in (("logo-pixel.svg", logo()), ("moneda.svg", moneda()), ("llama-pixel.svg", llama())):
        guardar(nombre, f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {dibujo.ancho} {dibujo.alto}" shape-rendering="crispEdges">'
                        f"{dibujo.trazos()}</svg>\n")
    print("voltorb.svg, moneda.svg, llama-pixel.svg y logo-pixel.svg en assets/")


if __name__ == "__main__":
    main()
