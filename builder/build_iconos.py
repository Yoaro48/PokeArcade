"""Genera assets/iconos.css: los iconos de la web, dibujados aquí en SVG (rejilla de 24x24, trazo recto).

Se usan como `<i class="ic ic-bomba"></i>` y toman el color y el tamaño del texto que tienen al lado.
Para añadir uno: se escribe su dibujo en ICONOS y se ejecuta `python builder/build_iconos.py`.
"""
import os
from urllib.parse import quote

R = "<rect x='{}' y='{}' width='{}' height='{}'/>"
F = " fill='#000' stroke='none'"      # partes rellenas

ICONOS = {
    # --- juegos ---
    "piramide": "<path d='M12 3 22 21H2z'/><path d='M7 12h10M12 12v9'/>",
    # Un Voltorb: la bola con la línea del medio y los ojos enfadados recortados
    "bomba": "<path fill-rule='evenodd' d='M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20zM2.200 13.500h19.600v1.700H2.200z"
             "M4.800 6.800l5.800 3-1.200 2.200H6zM19.200 6.800l-5.800 3 1.200 2.200H18z'" + F + "/>",
    "lupa": "<circle cx='10' cy='10' r='7'/><path d='m15 15 6 6'/>",
    "huella": "<g" + F + "><ellipse cx='4.600' cy='11' rx='2.300' ry='3' transform='rotate(-20 4.600 11)'/>"
              "<ellipse cx='9' cy='5.500' rx='2.400' ry='3.400' transform='rotate(-6 9 5.500)'/>"
              "<ellipse cx='15' cy='5.500' rx='2.400' ry='3.400' transform='rotate(6 15 5.500)'/>"
              "<ellipse cx='19.400' cy='11' rx='2.300' ry='3' transform='rotate(20 19.400 11)'/>"
              "<path d='M12 11c3.200 0 6.500 4 6.500 7.200 0 2.300-1.600 3.300-3.300 3.300-1.300 0-2-.6-3.200-.6s-1.900.6-3.200.6"
              "c-1.700 0-3.300-1-3.300-3.300C5.500 15 8.800 11 12 11z'/></g>",
    "mascara": "<path d='M3 5h18v7c0 5-4 8-9 9-5-1-9-4-9-9z'/><path d='M7 10h3M14 10h3M9 15h6'/>",
    "martillo": "<path d='m13 4 7 7-4 4-7-7zM11 10l-8 8 3 3 8-8M13 21h8'/>",
    "bocadillo": "<path d='M3 4h18v13h-9l-5 4v-4H3z'/><path d='m9 8 6 5M15 8l-6 5'/>",
    "pixeles": "<path d='M3 3h18v18H3z'/><path d='M3 3h6v6H3zM15 3h6v6h-6zM9 9h6v6H9zM3 15h6v6H3zM15 15h6v6h-6z'" + F + "/>",
    "altavoz": "<path d='M3 9h4l6-5v16l-6-5H3zM17 9v6M21 6v12'/>",
    "silencio": "<path d='M3 9h4l6-5v16l-6-5H3zM17 9l5 6M22 9l-5 6'/>",
    "libro": "<path d='M4 3h16v18H4zM8 3v18M12 8h4M12 12h4'/>",
    # Emoji de ojos de corazón: la cara rellena, con los corazones y la boca recortados
    "cara": "<path fill-rule='evenodd' d='M12 1.500a10.500 10.500 0 1 0 0 21 10.500 10.500 0 1 0 0-21z"
            "M7.600 11.800l-3.100-3.100a1.800 1.800 0 0 1 3.100-1.900 1.800 1.800 0 0 1 3.100 1.900z"
            "M16.400 11.800l-3.100-3.100a1.800 1.800 0 0 1 3.100-1.900 1.800 1.800 0 0 1 3.100 1.900z"
            "M6 13.700h12c0 3.600-2.600 6-6 6s-6-2.400-6-6z'" + F + "/>",
    "directo": "<path d='M3 5h18v12H3zM8 21h8M12 17v4'/><path d='m10 8 5 3-5 3z'" + F + "/>",
    "cuadricula": "<path d='M3 3h18v18H3zM9 3v18M15 3v18M3 9h18M3 15h18'/><path d='M10 10h4v4h-4z'" + F + "/>",
    # Dos equis y un círculo en la rejilla
    "raya": "<path d='M9 2v20M15 2v20M2 9h20M2 15h20' stroke-width='1.400'/><path d='m3 3 4 4M7 3 3 7M10 10l4 4M14 10l-4 4'/>"
            "<circle cx='19' cy='19' r='2'/>",
    # --- acciones ---
    "mando": "<path d='M2 7h20v10h-6l-2-3h-4l-2 3H2zM7 9v4M5 11h4M16 10h.1M18.500 12h.1'/>",
    "dado": "<path d='M3 3h18v18H3z'/><path d='M7 7h2v2H7zM15 7h2v2h-2zM11 11h2v2h-2zM7 15h2v2H7zM15 15h2v2h-2z'" + F + "/>",
    "grupo": "<circle cx='9' cy='7' r='4'/><path d='M2 21v-6h14v6M16 3h3v7h-3M19 14h3v7'/>",
    "persona": "<circle cx='12' cy='7' r='4'/><path d='M4 21v-6h16v6'/>",
    "diana": "<circle cx='12' cy='12' r='9'/><circle cx='12' cy='12' r='4'/><path d='M12 1v5M12 18v5M1 12h5M18 12h5'/>",
    "correo": "<path d='M2 5h20v14H2zM2 6l10 8 10-8'/>",
    "enlace": "<path d='M10 7H3v10h7M14 7h7v10h-7M8 12h8'/>",
    "copiar": "<path d='M8 8h13v13H8zM16 8V3H3v13h5'/>",
    "compartir": "<path d='M12 15V3M7 8l5-5 5 5M4 13v8h16v-8'/>",
    "repetir": "<path d='M4 11V6h14M14 2l4 4-4 4M20 13v5H6M10 22l-4-4 4-4'/>",
    "ajustes": "<path d='M3 7h9M18 7h3M3 17h3M12 17h9M12 4h6v6h-6zM6 14h6v6H6z'/>",
    "bandera": "<path d='M5 22V3h14l-4 5 4 5H5'/>",
    "bombilla": "<path d='M8 16c-6-5-2-13 4-13s10 8 4 13zM9 20h6'/>",
    "avanzar": "<path d='m4 5 8 7-8 7zM13 5l8 7-8 7z'/>",
    "flecha": "<path d='M3 12h17M14 6l6 6-6 6'/>",
    "arriba": "<path d='M12 21V4M6 10l6-6 6 6'/>",
    "cruz": "<path d='m5 5 14 14M19 5 5 19'/>",
    "check": "<path d='m4 13 5 5L20 6'/>",
    "lapiz": "<path d='M4 20v-4L16 4l4 4L8 20z'/>",
    "enchufe": "<path d='M8 2v6M16 2v6M5 8h14v5l-4 4H9l-4-4zM12 17v5'/>",
    "aviso": "<path d='M12 3 22 21H2zM12 10v5M12 18v.1'/>",
    "engranes": "<path d='M4 6h16v12H4zM8 2v4M16 2v4M8 18v4M16 18v4M9 10v2M15 10v2'/>",
    # --- datos ---
    "letras": "<path d='m2 18 4-12 4 12M3.500 14h5M14 6v12h7v-6h-7 6V6z'/>",
    # Fuego, agua y planta
    "tipos": "<path d='M12 1c.5 3 4.500 5 4.500 8.500a4.500 4.500 0 0 1-9 0c0-2 1-3 1.600-4.700l1.500 1.500C11.300 4.700 11.600 3 12 1z"
             "M6 12.500c2.600 3.200 4.200 5 4.200 7a4.200 3.900 0 0 1-8.400 0c0-2 1.600-3.800 4.200-7z"
             "M22.500 13.500c0 6-2.500 9.500-6 9.500-2.600 0-4-1.700-4-3.900 0-3.600 4-5.600 10-5.600z'" + F + "/>",
    "lista": "<path d='M8 5h13M8 12h13M8 19h13M3 5h1M3 12h1M3 19h1'/>",
    "rayo": "<path d='M13 2 4 14h7l-1 8 9-12h-7z'" + F + "/>",
    "corazon": "<path d='M4 4h6l2 2 2-2h6l2 2v6L12 22 2 12V6z'" + F + "/>",
    "corona": "<path d='M3 19h18V6l-5 5-4-7-4 7-5-5z'" + F + "/>",
    "trofeo": "<path d='M7 3h10v8l-3 4h-4l-3-4zM7 5H3v5h4M17 5h4v5h-4M12 15v5M7 21h10'/>",
    "calavera": "<path d='M4 3h16v12h-3v6H7v-6H4zM11 17v4M14 17v4'/><path d='M7 8h3v3H7zM14 8h3v3h-3z'" + F + "/>",
    "explosion": "<path d='m12 1 3 6 6-3-3 6 5 3-6 2 2 7-6-4-5 4v-6l-7-1 5-4-3-6 6 2z'/>",
    "barras": "<path d='M4 21V11h4v10zM10 21V3h4v18zM16 21v-7h4v7z'/>",
    "gema": "<path d='M6 3h12l4 6-10 12L2 9zM2 9h20M9 9l3 11 3-11'/>",
    "reloj": "<circle cx='12' cy='13' r='8'/><path d='M12 8v5h4M9 2h6'/>",
    "calendario": "<path d='M3 5h18v16H3zM3 10h18M8 2v5M16 2v5'/>",
    "mapa": "<path d='m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15'/>",
    "gota": "<path d='M12 2c5 6 7 9 7 12a7 7 0 0 1-14 0c0-3 2-6 7-12z'/>",
    "moneda": "<circle cx='12' cy='12' r='9'/><path d='M12 7v10'/>",
    "espadas": "<path d='M4 3 17 16M20 3 7 16M14 19l6-6M10 19l-6-6M17 16l4 5M7 16l-4 5'/>",
    "peso": "<path d='M5 9h14l2 12H3zM9 9V4h6v5'/>",
    "regla": "<path d='M8 2h8v20H8zM8 7h4M8 12h4M8 17h4'/>",
    "escudo": "<path d='M4 4h16v8c0 5-4 8-8 10-4-2-8-5-8-10z'/>",
    "llama": "<path d='M12 2c1 5 7 7 7 13a7 7 0 0 1-14 0c0-3 2-4 3-7l3 3c1-3 1-6 1-9z'/>",
    "ojo": "<path d='M2 12 8 6h8l6 6-6 6H8z'/><circle cx='12' cy='12' r='2.500'/>",
    "igual": "<path d='M4 9h16M4 15h16'/>",
    "luna": "<path d='M14 3a9 9 0 1 0 7 13A9 9 0 0 1 14 3z'/>",
    "pizza": "<path d='M3 6c6-4 12-4 18 0L12 22zM5 9c5-2 9-2 14 0'/><path d='M10 12h2v2h-2zM13 15h2v2h-2z'" + F + "/>",
    "idioma": "<circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18'/>",
}

CABECERA = """/* Generado por builder/build_iconos.py: no lo edites a mano. */
.ic {
    display: inline-block; width: 1.15em; height: 1.15em; flex: none; vertical-align: -0.2em;
    background: currentColor; -webkit-mask: var(--ic) center / contain no-repeat; mask: var(--ic) center / contain no-repeat;
}
"""


def main() -> None:
    lineas = [CABECERA]
    for nombre, dibujo in ICONOS.items():
        svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#000' "
               f"stroke-width='2' stroke-linejoin='miter'>{dibujo}</svg>")
        lineas.append(f'.ic-{nombre} {{ --ic: url("data:image/svg+xml,{quote(svg, safe=chr(39) + " =:/")}"); }}\n')
    destino = os.path.join(os.path.dirname(__file__), "..", "assets", "iconos.css")
    with open(destino, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(lineas)
    print(f"{len(ICONOS)} iconos en assets/iconos.css")


if __name__ == "__main__":
    main()
