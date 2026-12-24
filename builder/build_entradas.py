"""Genera data/entradas.json y data/entradas_en.json: las descripciones de la Pokédex de cada Pokémon.

Uso (desde la raíz del proyecto):
    python builder/build_entradas.py --csv ruta/pokemon_species_flavor_text.csv

Si no se pasa --csv, descarga el CSV de PokeAPI (unos 19 MB) a builder/pokeapi_csv/.
El nombre del propio Pokémon se tapa al servirlo (ver adivina.py), aquí se guarda el texto limpio.
"""
import argparse
import csv
import json
import os
import re
import urllib.request

URL = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/pokemon_species_flavor_text.csv"
IDIOMAS = {"7": "data/entradas.json", "9": "data/entradas_en.json"}   # id de idioma en PokeAPI -> archivo
MAX_POR_POKEMON = 6


# El CSV en español trae palabras pegadas («dentrode», «importaque»). Cada línea del archivo es un par ya separado.
with open(os.path.join(os.path.dirname(__file__), "palabras_pegadas.txt"), encoding="utf-8") as _f:
    PEGADAS = {par.replace(" ", ""): par.index(" ") for par in _f.read().splitlines()}
SEPARAR = re.compile(r"(?<!\w)(" + "|".join(sorted(PEGADAS, key=len, reverse=True)) + r")(?!\w)", re.I)

MAYUSCULAS = re.compile(r"\b[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ.'\-]+\b")


def separar(texto: str) -> str:
    def par(m):
        n = PEGADAS[m.group(1).lower()]
        return f"{m.group(1)[:n]} {m.group(1)[n:]}"
    return SEPARAR.sub(par, texto)


def limpiar(texto: str, nombres: dict[str, str]) -> str:
    t = re.sub(r"\s+", " ", texto.replace("\f", " ").replace("\u00ad", "")).strip()
    t = re.sub(r"POK[ÉéE]MON", "Pokémon", t)
    # Las entradas antiguas escriben los nombres en mayúsculas: «PIKACHU» -> «Pikachu».
    return MAYUSCULAS.sub(lambda m: nombres.get(m.group(0), m.group(0)), t)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="builder/pokeapi_csv/pokemon_species_flavor_text.csv")
    args = ap.parse_args()
    if not os.path.exists(args.csv):
        os.makedirs(os.path.dirname(args.csv), exist_ok=True)
        print("Descargando", URL)
        urllib.request.urlretrieve(URL, args.csv)

    with open("data/pokedex.json", encoding="utf-8") as f:
        nombres = {p["name"].upper(): p["name"] for p in json.load(f)}
    entradas: dict[str, dict[str, list[str]]] = {i: {} for i in IDIOMAS}
    with open(args.csv, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["language_id"] not in IDIOMAS:
                continue
            lista = entradas[r["language_id"]].setdefault(r["species_id"], [])
            texto = limpiar(r["flavor_text"], nombres)
            if r["language_id"] == "7":
                texto = separar(texto)
            if texto not in lista and len(lista) < MAX_POR_POKEMON:
                lista.append(texto)
    for idioma, destino in IDIOMAS.items():
        with open(destino, "w", encoding="utf-8") as f:
            json.dump(entradas[idioma], f, ensure_ascii=False, separators=(",", ":"))
        print(f"{len(entradas[idioma])} Pokémon con descripción -> {destino}")


if __name__ == "__main__":
    main()
