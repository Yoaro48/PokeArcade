"""Genera data/entradas.json: las descripciones de la Pokédex en español de cada Pokémon.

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
ESPANOL = "7"
MAX_POR_POKEMON = 6


MAYUSCULAS = re.compile(r"\b[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ.'\-]+\b")


def limpiar(texto: str, nombres: dict[str, str]) -> str:
    t = re.sub(r"\s+", " ", texto.replace("\f", " ").replace("\u00ad", "")).strip()
    t = re.sub(r"POK[ÉéE]MON", "Pokémon", t)
    # Las entradas antiguas escriben los nombres en mayúsculas: «PIKACHU» -> «Pikachu».
    return MAYUSCULAS.sub(lambda m: nombres.get(m.group(0), m.group(0)), t)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="builder/pokeapi_csv/pokemon_species_flavor_text.csv")
    ap.add_argument("--out", default="data/entradas.json")
    args = ap.parse_args()
    if not os.path.exists(args.csv):
        os.makedirs(os.path.dirname(args.csv), exist_ok=True)
        print("Descargando", URL)
        urllib.request.urlretrieve(URL, args.csv)

    with open("data/pokedex.json", encoding="utf-8") as f:
        nombres = {p["name"].upper(): p["name"] for p in json.load(f)}
    entradas: dict[str, list[str]] = {}
    with open(args.csv, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["language_id"] != ESPANOL:
                continue
            lista = entradas.setdefault(r["species_id"], [])
            texto = limpiar(r["flavor_text"], nombres)
            if texto not in lista and len(lista) < MAX_POR_POKEMON:
                lista.append(texto)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(entradas, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(entradas)} Pokémon con descripción -> {args.out}")


if __name__ == "__main__":
    main()
