"""Genera data/pokedex.json a partir de los CSV públicos de PokeAPI.

Uso (desde la raíz del proyecto):
    python builder/build_pokedex.py --cache builder/pokeapi_csv --out data/pokedex.json

Los CSV se descargan una vez en la carpeta --cache (https://github.com/PokeAPI/pokeapi,
data/v2/csv). Solo usa la librería estándar.
"""
import argparse
import csv
import json
import os
import urllib.request

BASE = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/"
ARCHIVOS = [
    "pokemon.csv",
    "pokemon_species.csv",
    "pokemon_types.csv",
    "types.csv",
    "pokemon_stats.csv",
    "pokemon_colors.csv",
    "pokemon_habitats.csv",
    "pokemon_species_names.csv",
    "pokemon_egg_groups.csv",
    "egg_groups.csv",
]

TIPOS_ES = {
    "normal": "Normal", "fire": "Fuego", "water": "Agua", "grass": "Planta", "electric": "Eléctrico",
    "ice": "Hielo", "fighting": "Lucha", "poison": "Veneno", "ground": "Tierra", "flying": "Volador",
    "psychic": "Psíquico", "bug": "Bicho", "rock": "Roca", "ghost": "Fantasma", "dragon": "Dragón",
    "dark": "Siniestro", "steel": "Acero", "fairy": "Hada",
}
COLORES_ES = {
    "black": "negro", "blue": "azul", "brown": "marrón", "gray": "gris", "green": "verde",
    "pink": "rosa", "purple": "morado", "red": "rojo", "white": "blanco", "yellow": "amarillo",
}
HABITATS_ES = {
    "cave": "cuevas", "forest": "bosques", "grassland": "praderas", "mountain": "montañas",
    "rare": "lugares raros", "rough-terrain": "terreno agreste", "sea": "el mar",
    "urban": "ciudades", "waters-edge": "la orilla del agua",
}
HUEVO_ES = {
    "monster": "Monstruo", "water1": "Agua 1", "water2": "Agua 2", "water3": "Agua 3", "bug": "Bicho",
    "flying": "Volador", "ground": "Campo", "fairy": "Hada", "plant": "Planta", "humanshape": "Humanoide",
    "mineral": "Mineral", "indeterminate": "Amorfo", "ditto": "Ditto", "dragon": "Dragón", "no-eggs": "Desconocido",
}
STATS = {1: "hp", 2: "atk", 3: "def", 4: "spa", 5: "spd", 6: "spe"}
# Primeras fases de los iniciales de cada generación (sus evoluciones se marcan también).
INICIALES = {1, 4, 7, 152, 155, 158, 252, 255, 258, 387, 390, 393, 495, 498, 501,
             650, 653, 656, 722, 725, 728, 810, 813, 816, 906, 909, 912, 172, 133}  # + Pichu y Eevee
LENGUA_EN = "9"


def descargar(cache: str) -> None:
    os.makedirs(cache, exist_ok=True)
    for nombre in ARCHIVOS:
        destino = os.path.join(cache, nombre)
        if os.path.exists(destino):
            continue
        print("Descargando", nombre)
        urllib.request.urlretrieve(BASE + nombre, destino)


def leer(cache: str, nombre: str):
    with open(os.path.join(cache, nombre), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def construir(cache: str) -> list:
    especies = {int(r["id"]): r for r in leer(cache, "pokemon_species.csv")}
    tipos_id = {r["id"]: r["identifier"] for r in leer(cache, "types.csv")}
    colores = {r["id"]: r["identifier"] for r in leer(cache, "pokemon_colors.csv")}
    habitats = {r["id"]: r["identifier"] for r in leer(cache, "pokemon_habitats.csv")}
    nombres = {
        int(r["pokemon_species_id"]): r["name"]
        for r in leer(cache, "pokemon_species_names.csv")
        if r["local_language_id"] == LENGUA_EN
    }

    # Solo la forma por defecto de cada especie.
    pokemon = {int(r["species_id"]): r for r in leer(cache, "pokemon.csv") if r["is_default"] == "1"}
    poke_a_especie = {int(r["id"]): s for s, r in pokemon.items()}

    tipos = {}
    for r in leer(cache, "pokemon_types.csv"):
        s = poke_a_especie.get(int(r["pokemon_id"]))
        if s:
            tipos.setdefault(s, []).append((int(r["slot"]), TIPOS_ES[tipos_id[r["type_id"]]]))

    grupos_id = {r["id"]: r["identifier"] for r in leer(cache, "egg_groups.csv")}
    huevos = {}
    for r in leer(cache, "pokemon_egg_groups.csv"):
        huevos.setdefault(int(r["species_id"]), []).append(HUEVO_ES[grupos_id[r["egg_group_id"]]])

    stats = {}
    for r in leer(cache, "pokemon_stats.csv"):
        s = poke_a_especie.get(int(r["pokemon_id"]))
        if s and int(r["stat_id"]) in STATS:
            stats.setdefault(s, {})[STATS[int(r["stat_id"])]] = int(r["base_stat"])

    padre = {s: int(e["evolves_from_species_id"]) for s, e in especies.items() if e["evolves_from_species_id"]}
    hijos = {}
    for s, p in padre.items():
        hijos.setdefault(p, []).append(s)

    def fase(s):
        n = 1
        while s in padre:
            s = padre[s]
            n += 1
        return n

    def raiz(s):
        while s in padre:
            s = padre[s]
        return s

    def profundidad_linea(s):
        """Número de fases de la línea evolutiva más larga que pasa por s."""
        def bajar(x):
            return 1 + max((bajar(h) for h in hijos.get(x, [])), default=0)
        return bajar(raiz(s))

    salida = []
    for s in sorted(pokemon):
        if s not in especies or s not in nombres:
            continue
        e, p = especies[s], pokemon[s]
        st = stats.get(s, {})
        st["total"] = sum(st.values())
        salida.append({
            "id": s,
            "name": nombres[s],
            "slug": e["identifier"],
            "gen": int(e["generation_id"]),
            "types": [t for _, t in sorted(tipos.get(s, []))],
            "color": COLORES_ES.get(colores.get(e["color_id"], ""), None),
            "habitat": HABITATS_ES.get(habitats.get(e["habitat_id"], ""), None) if e["habitat_id"] else None,
            "legendary": e["is_legendary"] == "1",
            "mythical": e["is_mythical"] == "1",
            "baby": e["is_baby"] == "1",
            "height": int(p["height"]) / 10,   # metros
            "weight": int(p["weight"]) / 10,   # kg
            "stats": st,
            "stage": fase(s),
            "evolves": s in hijos,
            "line": profundidad_linea(s),
            "starter": raiz(s) in INICIALES,
            "capture_rate": int(e["capture_rate"]),
            "egg_groups": sorted(huevos.get(s, ["Desconocido"])),
        })
    return salida


SHINY_URL = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/shiny/{}.png"


def _color_pixel(r, g, b):
    """Nombre de color en español para un píxel (None si es contorno casi negro)."""
    import colorsys
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    h *= 360
    if v < 0.25 or (v < 0.42 and s < 0.35):
        return "negro"
    if s < 0.13:
        return "blanco" if v > 0.82 else "gris"
    if h < 15 or h >= 340:
        return "rosa" if s < 0.45 and v > 0.75 else "rojo"
    if h < 45:
        return "marrón" if v < 0.62 else "naranja"
    if h < 70:
        return "amarillo" if v >= 0.55 else "marrón"
    if h < 165:
        return "verde"
    if h < 255:
        return "azul"
    if h < 290:
        return "morado"
    return "rosa"


def colores_shiny(cache: str, ids: list[int]) -> dict[int, str]:
    """Color dominante del sprite shiny de cada Pokémon (calculado contando píxeles)."""
    import collections
    import concurrent.futures
    from PIL import Image

    carpeta = os.path.join(cache, "shiny")
    os.makedirs(carpeta, exist_ok=True)

    def bajar(pid):
        ruta = os.path.join(carpeta, f"{pid}.png")
        if not os.path.exists(ruta):
            try:
                urllib.request.urlretrieve(SHINY_URL.format(pid), ruta)
            except Exception as e:
                print(f"  sin shiny para {pid}: {e}")
                return pid, None
        return pid, ruta

    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        rutas = dict(ex.map(bajar, ids))

    colores = {}
    for pid, ruta in rutas.items():
        if not ruta:
            continue
        img = Image.open(ruta).convert("RGBA")
        w, h = img.size
        px = img.load()
        cuenta = collections.Counter()
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a <= 128:
                    continue
                # El contorno negro del sprite (píxeles pegados al fondo transparente) no cuenta.
                borde = any(not (0 <= x + dx < w and 0 <= y + dy < h) or px[x + dx, y + dy][3] <= 128
                            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if borde:
                    continue
                cuenta[_color_pixel(r, g, b)] += 1
        if cuenta:
            colores[pid] = cuenta.most_common(1)[0][0]
    return colores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="builder/pokeapi_csv")
    ap.add_argument("--out", default="data/pokedex.json")
    args = ap.parse_args()
    descargar(args.cache)
    datos = construir(args.cache)
    print("Calculando el color de los shiny…")
    shiny = colores_shiny(args.cache, [p["id"] for p in datos])
    for p in datos:
        p["shiny_color"] = shiny.get(p["id"])
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(datos)} Pokémon exportados a {args.out}")


if __name__ == "__main__":
    main()
