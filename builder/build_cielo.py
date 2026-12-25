"""Dibuja el paisaje en píxeles de la portada (assets/cielo/*.png). Todo es dibujo propio, hecho aquí a mano o con reglas.

    python builder/build_cielo.py

Necesita Pillow. Cada imagen se guarda a tamaño real, sin suavizar: el CSS la amplía con image-rendering: pixelated.
"""
import math
import random
from pathlib import Path

from PIL import Image

SALIDA = Path(__file__).resolve().parent.parent / 'assets' / 'cielo'
ANCHO, ALTO = 320, 64

PALETAS = {
    'noche': dict(lejos='#26365f', monte='#1f2d4f', copa='#1c4a44', luz='#276055', sombra='#143733', tronco='#2b2433',
                  prado='#256b4c', claro='#38895c', oscuro='#1b5140', hierba='#4aa368', flor='#f5c542', flor2='#e8e4f5', suelo='#171a21'),
    'dia': dict(lejos='#8cc6dc', monte='#74b9a4', copa='#3f9a5c', luz='#62bd6c', sombra='#2b7a4e', tronco='#8a5a3c',
                prado='#7ccb5f', claro='#a2e074', oscuro='#58ad50', hierba='#3f9a4a', flor='#e2483f', flor2='#ffffff', suelo='#f8f2e2'),
}


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def paisaje(p):
    """Tira que se repite en horizontal: montes, arboleda, prado con hierba alta y el borde con el suelo."""
    c = {k: rgb(v) for k, v in p.items()}
    im = Image.new('RGBA', (ANCHO, ALTO))
    px = im.load()

    def punto(x, y, col):
        if 0 <= y < ALTO:
            px[x % ANCHO, y] = col

    for x in range(ANCHO):
        a = 2 * math.pi * x / ANCHO
        alto_lejos = 11 + int(round((5 * math.sin(2 * a) + 4 * math.sin(3 * a + 1)) / 2) * 2)
        alto_monte = 21 + int(round((4 * math.sin(3 * a + 2) + 3 * math.sin(5 * a)) / 2) * 2)
        for y in range(max(0, alto_lejos), ALTO - 4):
            punto(x, y, c['lejos'])
        for y in range(alto_monte, ALTO - 4):
            punto(x, y, c['monte'])
        for y in range(38, ALTO - 4):
            punto(x, y, c['prado'])

    azar = random.Random(48)

    def pino(cx, base, pisos):
        """Un árbol en capas, con la luz a la izquierda."""
        for y in range(base - 3, base + 1):
            for x in range(cx - 1, cx + 1):
                punto(x, y, c['tronco'])
        y = base - 4
        for piso in range(pisos):
            medio = 7 - piso * 2 if pisos > 2 else 5 - piso * 2
            for fila in range(5):
                m = max(1, medio - fila)
                for x in range(cx - m, cx + m):
                    col = c['sombra'] if fila == 0 or x >= cx + m - 2 else c['luz'] if x < cx - m + 2 else c['copa']
                    punto(x, y - fila, col)
            y -= 4

    x = 4
    while x < ANCHO - 4:
        pino(x, 40 + azar.choice((0, 1, 2)), azar.choice((2, 3, 3)))
        x += azar.choice((9, 11, 13, 13, 30))

    # Prado: manchas claras, matas de hierba alta en grupos y flores
    for _ in range(46):
        x0, y0 = azar.randrange(ANCHO), azar.randrange(44, 58)
        for d in range(azar.choice((3, 5, 7))):
            punto(x0 + d, y0, c['claro'])
    mata = ['..#..#..', '#.#..#.#', '##.##.##', '.######.', '..####..']
    for grupo in range(7):
        gx, gy = azar.randrange(ANCHO), azar.choice((44, 47, 50))
        for fila in range(2):
            for n in range(azar.choice((3, 4, 5))):
                for dy, linea in enumerate(mata):
                    for dx, ch in enumerate(linea):
                        if ch == '#':
                            punto(gx + n * 8 + dx + fila * 4, gy + fila * 4 + dy, c['hierba'] if dy < 3 else c['oscuro'])
    for _ in range(22):
        x0, y0 = azar.randrange(ANCHO), azar.randrange(43, 57)
        col = c[azar.choice(('flor', 'flor2'))]
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            punto(x0 + dx, y0 + dy, col)
        punto(x0, y0, c['claro'])

    # Borde: el prado cae a dientes sobre el suelo de la página
    for x in range(ANCHO):
        diente = (0, 1, 2, 2, 1, 0, 1, 1)[x % 8]
        for y in range(ALTO - 7 + diente, ALTO):
            punto(x, y, c['suelo'])
        punto(x, ALTO - 8 + diente, c['oscuro'])
        punto(x, ALTO - 9 + diente, c['oscuro'])
    return im


def dibujo(filas, colores):
    im = Image.new('RGBA', (len(filas[0]), len(filas)))
    for y, fila in enumerate(filas):
        for x, ch in enumerate(fila):
            if ch in colores:
                im.putpixel((x, y), rgb(colores[ch]))
    return im


def nube(col):
    """Nube hecha con discos en rejilla: contorno, cuerpo y sombra por debajo."""
    w, h = 36, 16
    discos = ((8, 10, 5), (15, 7, 6), (23, 8, 5), (29, 11, 4))
    dentro = {(x, y) for x in range(w) for y in range(h - 1)
              if y <= 13 and (any((x - a) ** 2 + (y - b) ** 2 <= r * r for a, b, r in discos) or (4 <= x <= 32 and 11 <= y <= 13))}
    im = Image.new('RGBA', (w, h))
    for x, y in dentro:
        borde = any((x + a, y + b) not in dentro for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        im.putpixel((x, y), rgb(col[0] if borde else col[2] if y >= 11 or (x + 1, y + 2) not in dentro else col[1]))
    return im


def redondo(d, colores, manchas=()):
    r = d / 2
    im = Image.new('RGBA', (d, d))
    for x in range(d):
        for y in range(d):
            if (x + .5 - r) ** 2 + (y + .5 - r) ** 2 <= r * r:
                im.putpixel((x, y), rgb(colores[1] if (x + .5 - r + 3) ** 2 + (y + .5 - r + 3) ** 2 <= r * r else colores[0]))
    for x, y, w, h in manchas:
        for i in range(w):
            for j in range(h):
                im.putpixel((x + i, y + j), rgb(colores[0]))
    return im


if __name__ == '__main__':
    SALIDA.mkdir(exist_ok=True)
    for nombre, p in PALETAS.items():
        paisaje(p).save(SALIDA / f'{nombre}-suelo.png')
    nube(('#3d4b7d', '#56659b', '#485689')).save(SALIDA / 'noche-nube.png')
    nube(('#9cc4de', '#ffffff', '#e3f1fe')).save(SALIDA / 'dia-nube.png')
    redondo(24, ('#d9c98a', '#f7ecc0'), ((6, 7, 4, 3), (14, 5, 2, 2), (12, 13, 5, 3), (6, 15, 2, 2))).save(SALIDA / 'noche-astro.png')
    redondo(24, ('#f2a93b', '#ffd95a')).save(SALIDA / 'dia-astro.png')
    azar, cielo = random.Random(7), Image.new('RGBA', (200, 90))
    for _ in range(46):
        cielo.putpixel((azar.randrange(200), azar.randrange(90)), rgb(azar.choice(('#ffffff', '#b9c6f2', '#7f8fc9'))))
    for _ in range(5):
        x, y = azar.randrange(2, 198), azar.randrange(2, 88)
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            cielo.putpixel((x + dx, y + dy), rgb('#ffffff'))
    cielo.save(SALIDA / 'noche-estrellas.png')
