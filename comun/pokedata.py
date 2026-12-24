"""Datos de Pokémon compartidos por los juegos: normalización de nombres, sílabas y categorías."""
import json
import random
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Optional

with open("data/pokedex.json", encoding="utf-8") as f:
    POKEDEX: list[dict] = json.load(f)

POR_ID = {p["id"]: p for p in POKEDEX}


def normalizar(texto: str) -> str:
    """'Mr. Mime' -> 'mrmime', 'Flabébé' -> 'flabebe'. Así da igual cómo lo escriba el jugador."""
    t = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t)


for _p in POKEDEX:
    _p["norm"] = normalizar(_p["name"])

# Nombre normalizado (y el identificador de PokeAPI como alias) -> Pokémon.
# 'nidoran' es ambiguo (♀ y ♂): se queda con el primero, el resto se escribe 'nidoranm'.
POR_NOMBRE: dict[str, dict] = {}
for _p in POKEDEX:
    for clave in (_p["norm"], normalizar(_p["slug"])):
        POR_NOMBRE.setdefault(clave, _p)


def buscar(texto: str) -> Optional[dict]:
    return POR_NOMBRE.get(normalizar(texto.replace("♂", "m")))


def _a_una_letra(a: str, b: str) -> bool:
    """¿Se pasa de a a b con un solo cambio? (una letra de más, de menos, distinta o dos letras intercambiadas)"""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1 or a == b:
        return False
    if la == lb:
        dif = [i for i in range(la) if a[i] != b[i]]
        return len(dif) == 1 or (len(dif) == 2 and dif[1] == dif[0] + 1
                                 and a[dif[0]] == b[dif[1]] and a[dif[1]] == b[dif[0]])
    if la > lb:
        a, b = b, a
    i = 0   # a es la corta: quitar una letra de b tiene que dar a
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


MIN_LETRAS_CORRECCION = 4


def buscar_tolerante(texto: str, valido: Optional[Callable[[dict], bool]] = None) -> tuple[Optional[dict], bool]:
    """Busca un Pokémon perdonando una letra de error.

    Devuelve (pokemon, corregido). Si el nombre exacto existe, se usa tal cual. Si no, se busca a una letra
    de distancia; cuando se pasa `valido` (p. ej. "contiene la sílaba y no está usado") se prefieren los que
    lo cumplen. Solo se corrige si queda un único candidato: con dudas, no se adivina.
    """
    exacto = buscar(texto)
    if exacto:
        return exacto, False
    t = normalizar(texto)
    if len(t) < MIN_LETRAS_CORRECCION:
        return None, False
    vistos, cerca = set(), []
    for clave, p in POR_NOMBRE.items():
        if p["id"] not in vistos and _a_una_letra(t, clave):
            vistos.add(p["id"])
            cerca.append(p)
    if valido:
        buenos = [p for p in cerca if valido(p)]
        if buenos:
            cerca = buenos
    return (cerca[0], True) if len(cerca) == 1 else (None, False)


def sprite(pid: int) -> str:
    return f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{pid}.png"


def resumen(p: dict) -> dict:
    return {"id": p["id"], "name": p["name"]}


# ---------------------------------------------------------------------------
# PokeBomb: sílabas
# ---------------------------------------------------------------------------

def _subcadenas(nombre: str) -> set[str]:
    return {nombre[i:i + k] for k in (2, 3) for i in range(len(nombre) - k + 1)}


SILABAS: Counter = Counter()
for _n in {p["norm"] for p in POKEDEX}:
    SILABAS.update(s for s in _subcadenas(_n) if s.isalpha())

# Mínimo de Pokémon que deben contener la sílaba según la dificultad.
DIFICULTADES = {"facil": 40, "normal": 15, "dificil": 6}

# Letras que hay que gastar para ganar una vida extra (las raras como q, j, x, z no cuentan).
LETRAS_BONUS = "abcdefghiklmnoprstuvwy"


def silaba_aleatoria(dificultad: str, rng: random.Random, evitar: str = "") -> str:
    minimo = DIFICULTADES.get(dificultad, DIFICULTADES["normal"])
    candidatas = [s for s, n in SILABAS.items() if n >= minimo and s != evitar]
    return rng.choice(candidatas)


def soluciones_silaba(silaba: str) -> int:
    return SILABAS.get(silaba, 0)


# ---------------------------------------------------------------------------
# PokeBomb: variante de tipos ("Bicho/Roca")
# ---------------------------------------------------------------------------

def _claves_tipo(p: dict) -> list[str]:
    claves = list(p["types"])
    if len(p["types"]) == 2:
        claves.append("/".join(sorted(p["types"])))
    return claves


RETOS_TIPO: Counter = Counter()
for _p in POKEDEX:
    RETOS_TIPO.update(_claves_tipo(_p))

# Normal: un tipo, o una pareja con muchos Pokémon; vale cualquiera que los tenga (Tierra → Mamoswine).
# Difícil: siempre una pareja, y el Pokémon tiene que tener exactamente esos dos tipos, en cualquier orden.
_RETOS_POR_DIFICULTAD = {
    "normal": [r for r, n in RETOS_TIPO.items() if "/" not in r or n >= 7],
    "dificil": [r for r, n in RETOS_TIPO.items() if "/" in r and n >= 4],
}


def cumple_tipos(reto: str, p: dict, exacto: bool = False) -> bool:
    pedidos = set(reto.split("/"))
    return pedidos == set(p["types"]) if exacto else pedidos <= set(p["types"])


def reto_tipos(dificultad: str, rng: random.Random, evitar: str = "", usados: frozenset = frozenset()) -> str:
    """Un tipo o una pareja de tipos que todavía tenga Pokémon sin usar en la partida (2 si es posible)."""
    exacto = dificultad == "dificil"
    candidatos = [r for r in _RETOS_POR_DIFICULTAD.get(dificultad, _RETOS_POR_DIFICULTAD["normal"]) if r != evitar]
    rng.shuffle(candidatos)
    libres = {r: sum(1 for p in POKEDEX if cumple_tipos(r, p, exacto) and p["id"] not in usados) for r in candidatos}
    for minimo in (2, 1):
        for r in candidatos:
            if libres[r] >= minimo:
                return r
    return rng.choice(candidatos)


def soluciones_tipos(reto: str, exacto: bool = False) -> int:
    return sum(1 for p in POKEDEX if cumple_tipos(reto, p, exacto))


# ---------------------------------------------------------------------------
# Rareza: categorías muy específicas
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Condicion:
    familia: str           # no se combinan dos condiciones de la misma familia
    clave: str             # identificador estable para las estadísticas de respuestas
    texto: str
    cumple: Callable[[dict], bool]


def _condiciones() -> list[Condicion]:
    c: list[Condicion] = []
    tipos = sorted({t for p in POKEDEX for t in p["types"]})
    for t in tipos:
        c.append(Condicion("tipo", f"tipo:{t}", f"de tipo {t}", lambda p, t=t: t in p["types"]))
    c.append(Condicion("ntipos", "mono", "con un solo tipo", lambda p: len(p["types"]) == 1))
    c.append(Condicion("ntipos", "dual", "con dos tipos", lambda p: len(p["types"]) == 2))
    for g in range(1, 10):
        c.append(Condicion("gen", f"gen:{g}", f"de la {g}ª generación", lambda p, g=g: p["gen"] == g))
    for color in sorted({p["color"] for p in POKEDEX if p["color"]}):
        c.append(Condicion("color", f"color:{color}", f"de color {color}", lambda p, col=color: p["color"] == col))
    c.append(Condicion("especial", "legendario", "legendarios o singulares", lambda p: p["legendary"] or p["mythical"]))
    c.append(Condicion("especial", "bebe", "bebé", lambda p: p["baby"]))
    c.append(Condicion("especial", "inicial", "de la línea de un inicial (o Pikachu/Eevee)", lambda p: p["starter"]))
    c.append(Condicion("fase", "sin_evo", "que ni evolucionan ni vienen de otro",
                       lambda p: p["line"] == 1 and not p["legendary"] and not p["mythical"]))
    c.append(Condicion("fase", "basico", "en su primera fase que sí evolucionan", lambda p: p["stage"] == 1 and p["evolves"]))
    c.append(Condicion("fase", "final3", "que son la evolución final de una línea de 3", lambda p: p["stage"] == 3))
    c.append(Condicion("fase", "medio", "en fase intermedia (evolucionan y vienen de otro)",
                       lambda p: p["stage"] >= 2 and p["evolves"]))
    for kg in (100, 200):
        c.append(Condicion("peso", f"peso>{kg}", f"que pesan más de {kg} kg", lambda p, kg=kg: p["weight"] > kg))
    for kg in (1, 5):
        c.append(Condicion("peso", f"peso<{kg}", f"que pesan menos de {kg} kg", lambda p, kg=kg: p["weight"] < kg))
    for m in (2, 3):
        c.append(Condicion("altura", f"alt>{m}", f"que miden más de {m} m", lambda p, m=m: p["height"] > m))
    c.append(Condicion("altura", "alt<0.4", "que miden menos de 40 cm", lambda p: p["height"] < 0.4))
    stats = [("spe", "velocidad"), ("atk", "ataque"), ("def", "defensa"), ("spa", "ataque especial"),
             ("spd", "defensa especial"), ("hp", "PS")]
    for clave, nombre in stats:
        c.append(Condicion(f"stat-{clave}", f"{clave}>=110", f"con {nombre} base de 110 o más",
                           lambda p, k=clave: p["stats"].get(k, 0) >= 110))
        c.append(Condicion(f"stat-{clave}", f"{clave}<=40", f"con {nombre} base de 40 o menos",
                           lambda p, k=clave: p["stats"].get(k, 0) <= 40))
    c.append(Condicion("total", "total>=600", "con 600 o más de estadísticas totales", lambda p: p["stats"]["total"] >= 600))
    c.append(Condicion("total", "total<300", "con menos de 300 de estadísticas totales", lambda p: p["stats"]["total"] < 300))
    c.append(Condicion("captura", "captura<=3", "casi imposibles de capturar (ratio 3)", lambda p: p["capture_rate"] <= 3))
    iniciales = Counter(p["norm"][0] for p in POKEDEX)
    for letra, n in iniciales.items():
        if n >= 20:
            c.append(Condicion("nombre", f"empieza:{letra}", f"cuyo nombre empieza por {letra.upper()}",
                               lambda p, l=letra: p["norm"].startswith(l)))
    for letra in "aeiorsnx":
        c.append(Condicion("nombre-fin", f"termina:{letra}", f"cuyo nombre termina en {letra.upper()}",
                           lambda p, l=letra: p["norm"].endswith(l)))
    c.append(Condicion("largo", "largo<=5", "con un nombre de 5 letras o menos", lambda p: len(p["norm"]) <= 5))
    c.append(Condicion("largo", "largo>=10", "con un nombre de 10 letras o más", lambda p: len(p["norm"]) >= 10))
    return c


def _ids_por_nombre(nombres: list[str], lista: str) -> frozenset:
    ids = set()
    for n in nombres:
        p = buscar(n)
        if p:
            ids.add(p["id"])
        else:
            print(f"[categorias_fan] '{n}' de la lista '{lista}' no es un Pokémon", flush=True)
    return frozenset(ids)


def _condiciones_fan() -> list[Condicion]:
    """Condiciones frikis: Pokémon de Ash, ganadores de Mundiales y color del shiny."""
    c: list[Condicion] = []
    try:
        with open("data/categorias_fan.json", encoding="utf-8") as f:
            fan = json.load(f)
    except FileNotFoundError:
        fan = {}
    if fan.get("ash"):
        ash = _ids_por_nombre(fan["ash"], "ash")
        c.append(Condicion("fan", "fan:ash", "que ha tenido Ash", lambda p: p["id"] in ash))
    mundiales = [n for anyo, equipo in fan.get("mundiales", {}).items() if not anyo.startswith("_") for n in equipo]
    if mundiales:
        campeones = _ids_por_nombre(mundiales, "mundiales")
        c.append(Condicion("fan", "fan:mundial", "que han ganado un Mundial de VGC", lambda p: p["id"] in campeones))
    for color in sorted({p.get("shiny_color") for p in POKEDEX} - {None}):
        c.append(Condicion("shiny", f"shiny:{color}", f"cuyo shiny es {color}",
                           lambda p, color=color: p.get("shiny_color") == color))
    return c


CONDICIONES = _condiciones()
CONDICIONES_FAN = [x for x in _condiciones_fan() if x.familia == "fan"]
CONDICIONES += [x for x in _condiciones_fan() if x.familia != "fan"]


# Tabla de tipos vista desde quien recibe el golpe: a qué es débil, qué resiste y a qué es inmune.
_DEFENSA = {
    "Normal": ("Lucha", "", "Fantasma"),
    "Fuego": ("Agua Tierra Roca", "Fuego Planta Hielo Bicho Acero Hada", ""),
    "Agua": ("Planta Eléctrico", "Fuego Agua Hielo Acero", ""),
    "Planta": ("Fuego Hielo Veneno Volador Bicho", "Agua Planta Eléctrico Tierra", ""),
    "Eléctrico": ("Tierra", "Eléctrico Volador Acero", ""),
    "Hielo": ("Fuego Lucha Roca Acero", "Hielo", ""),
    "Lucha": ("Volador Psíquico Hada", "Bicho Roca Siniestro", ""),
    "Veneno": ("Tierra Psíquico", "Planta Lucha Veneno Bicho Hada", ""),
    "Tierra": ("Agua Planta Hielo", "Veneno Roca", "Eléctrico"),
    "Volador": ("Eléctrico Hielo Roca", "Planta Lucha Bicho", "Tierra"),
    "Psíquico": ("Bicho Fantasma Siniestro", "Lucha Psíquico", ""),
    "Bicho": ("Fuego Volador Roca", "Planta Lucha Tierra", ""),
    "Roca": ("Agua Planta Lucha Tierra Acero", "Normal Fuego Veneno Volador", ""),
    "Fantasma": ("Fantasma Siniestro", "Veneno Bicho", "Normal Lucha"),
    "Dragón": ("Hielo Dragón Hada", "Fuego Agua Planta Eléctrico", ""),
    "Siniestro": ("Lucha Bicho Hada", "Fantasma Siniestro", "Psíquico"),
    "Acero": ("Fuego Lucha Tierra", "Normal Planta Hielo Volador Psíquico Bicho Roca Dragón Acero Hada", "Veneno"),
    "Hada": ("Veneno Acero", "Lucha Bicho Siniestro", "Dragón"),
}


def multiplicador(p: dict, ataque: str) -> float:
    """Cuánto daño le hace un ataque de ese tipo (0, ¼, ½, 1, 2 o 4). Solo cuentan los tipos, no las habilidades."""
    total = 1.0
    for t in p["types"]:
        for efecto, tipos in zip((2, 0.5, 0), _DEFENSA[t]):
            if ataque in tipos.split():
                total *= efecto
    return total


def _condiciones_tablero() -> list[Condicion]:
    """Categorías que solo salen en la Cuadrícula y el Tres en raya. Aquí `texto` es ya el rótulo de la fila o la columna."""
    with open("data/categorias_tablero.json", encoding="utf-8") as f:
        listas = {k: _ids_por_nombre(v, k) for k, v in json.load(f).items() if not k.startswith("_")}
    c = [Condicion(familia, f"lista:{lista}", texto, lambda p, ids=listas[lista]: p["id"] in ids)
         for familia, lista, texto in (
             ("formas", "mega", "Tiene forma Mega"), ("formas", "gigamax", "Tiene Gigamax"),
             ("formas", "regional", "Tiene forma regional"),
             ("evolucion", "piedra", "Evolucionó con piedra"), ("evolucion", "intercambio", "Evolucionó por intercambio"),
             ("evolucion", "amistad", "Evolucionó por amistad"),
             ("especial", "fosil", "Fósil"), ("especial", "pseudolegendario", "Línea pseudo-legendaria"),
             ("fan", "rocket", "Team Rocket (anime)"))]
    c.append(Condicion("fase", "sin_familia", "Sin familia evolutiva", lambda p: p["line"] == 1))
    c.append(Condicion("nombre", "doble", "Letra doble (ll, ee…)", lambda p: re.search(r"([a-z])\1", p["norm"]) is not None))
    for letra in "kwxyz":
        c.append(Condicion("nombre", f"lleva:{letra}", f"Lleva una {letra.upper()}", lambda p, l=letra: l in p["norm"]))
    for t in _DEFENSA:
        if t != "Normal":       # nadie es débil a Normal
            c.append(Condicion("debil", f"debil:{t}", f"Débil a {t}", lambda p, t=t: multiplicador(p, t) > 1))
        c.append(Condicion("resiste", f"resiste:{t}", f"Resiste {t}", lambda p, t=t: multiplicador(p, t) < 1))
    c.append(Condicion("debil", "debil:x4", "Con una debilidad ×4", lambda p: any(multiplicador(p, t) == 4 for t in _DEFENSA)))
    return c


CONDICIONES_TABLERO = _condiciones_tablero()


@lru_cache(maxsize=None)
def _ids_de_condicion(clave: str) -> frozenset:
    return frozenset(p["id"] for c in CONDICIONES + CONDICIONES_FAN + CONDICIONES_TABLERO if c.clave == clave for p in POKEDEX if c.cumple(p))


@lru_cache(maxsize=4096)
def ids_de_clave(clave: str) -> frozenset:
    """Los Pokémon que valen en la pregunta con esa clave («color:rosa|gen:1»). Vacío si ya no existe."""
    return frozenset.intersection(*(_ids_de_condicion(c) for c in clave.split("|")))


PROB_FAN = 0.3   # en Rareza, a menudo una de las condiciones es "de Ash" o "ganador de Mundial"


@dataclass
class Categoria:
    clave: str
    texto: str
    validos: list[dict]

    def es_valido(self, p: dict) -> bool:
        return any(v["id"] == p["id"] for v in self.validos)


# Temas de pregunta que puede activar/desactivar el anfitrión de la sala.
TEMAS = {
    "tipos": "Tipos",
    "generacion": "Generación",
    "evolucion": "Evolución y especiales",
    "stats": "Estadísticas (BST)",
    "tamano": "Altura y peso",
    "color": "Color",
    "nombre": "Nombre",
    "shiny": "Color del shiny",
    "ash": "Pokémon de Ash",
    "mundial": "Ganadores del Mundial",
}
_TEMA_FAMILIA = {
    "tipo": "tipos", "ntipos": "tipos", "gen": "generacion", "fase": "evolucion", "especial": "evolucion",
    "total": "stats", "captura": "stats", "altura": "tamano", "peso": "tamano",
    "color": "color", "nombre": "nombre", "nombre-fin": "nombre", "largo": "nombre", "shiny": "shiny",
}


def tema_de(cond: Condicion) -> str:
    if cond.clave == "fan:ash":
        return "ash"
    if cond.clave == "fan:mundial":
        return "mundial"
    if cond.familia.startswith("stat-"):
        return "stats"
    return _TEMA_FAMILIA.get(cond.familia, "evolucion")


RANGO_FACIL = (4, 200)      # una sola condición: puede tener muchas respuestas, es lo divertido
RANGO_DIFICIL = (5, 45)


def _categoria(elegidas: list[Condicion]) -> tuple[str, str]:
    clave = "|".join(sorted(e.clave for e in elegidas))
    elegidas = sorted(elegidas, key=lambda x: _ORDEN_TEXTO.get(x.familia.split("-")[0], 50))
    return clave, "Pokémon " + _unir([e.texto for e in elegidas])


def generar_categoria(rng: random.Random, modo: str = "dificil", temas: Optional[set] = None,
                      evitar: Optional[set] = None) -> Categoria:
    """Fácil: una sola condición («Pokémon de tipo Fuego»).
    Difícil: 2 (a veces 3) condiciones de familias distintas, con un número razonable de respuestas.
    `temas` limita de qué temas salen las preguntas y `evitar` son claves ya usadas en la partida."""
    evitar = evitar or set()
    todas = [c for c in CONDICIONES + CONDICIONES_FAN if not temas or tema_de(c) in temas]
    if not todas:
        todas = CONDICIONES + CONDICIONES_FAN
    fan = [c for c in todas if c.familia == "fan"]
    normales = [c for c in todas if c.familia != "fan"]

    def probar(elegidas, rango):
        validos = [p for p in POKEDEX if all(c.cumple(p) for c in elegidas)]
        if rango[0] <= len(validos) <= rango[1]:
            clave, texto = _categoria(elegidas)
            if clave not in evitar:
                return Categoria(clave, texto, validos)
        return None

    if modo == "dificil":
        for _ in range(600):
            n = 3 if rng.random() < 0.25 else 2
            elegidas: list[Condicion] = []
            if fan and (rng.random() < PROB_FAN or not normales):
                elegidas.append(rng.choice(fan))
            for cond in rng.sample(todas, len(todas)):
                if len(elegidas) >= n:
                    break
                if all(cond.familia != e.familia for e in elegidas):
                    elegidas.append(cond)
            if len(elegidas) < 2:
                break   # con los temas elegidos no se puede combinar: se juega con una sola condición
            cat = probar(elegidas, RANGO_DIFICIL)
            if cat:
                return cat
    # Fácil (o difícil sin combinaciones posibles): una sola condición.
    for cond in rng.sample(todas, len(todas)):
        cat = probar([cond], RANGO_FACIL)
        if cat:
            return cat
    for cond in rng.sample(todas, len(todas)):   # todas usadas: se permite repetir
        validos = [p for p in POKEDEX if cond.cumple(p)]
        if validos:
            return Categoria(*_categoria([cond]), validos)
    raise RuntimeError("No se pudo generar una categoría")


_ORDEN_TEXTO = {f: i for i, f in enumerate(
    ["especial", "tipo", "ntipos", "color", "fase", "gen", "peso", "altura",
     "stat", "total", "captura", "shiny", "fan", "nombre", "largo"])}


def _unir(partes: list[str]) -> str:
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " y " + partes[-1]


# ---------------------------------------------------------------------------
# Juegos de adivinar: qué Pokémon salen en cada dificultad
# ---------------------------------------------------------------------------

# Muy conocidos aunque no sean de 1ª generación: iniciales, legendarios de portada y los más populares.
_ICONICOS = """
Chikorita Bayleef Meganium Cyndaquil Quilava Typhlosion Totodile Croconaw Feraligatr Pichu Cleffa Igglybuff
Togepi Togetic Marill Azumarill Sudowoodo Wobbuffet Espeon Umbreon Steelix Scizor Heracross Ampharos Mareep
Raikou Entei Suicune Larvitar Tyranitar Lugia Ho-Oh Celebi Treecko Grovyle Sceptile Torchic Combusken Blaziken
Mudkip Marshtomp Swampert Ralts Kirlia Gardevoir Sableye Mawile Aggron Wailord Flygon Milotic Absol Bagon
Salamence Metagross Latias Latios Kyogre Groudon Rayquaza Jirachi Deoxys Turtwig Grotle Torterra Chimchar
Monferno Infernape Piplup Prinplup Empoleon Bidoof Shinx Luxray Pachirisu Drifloon Gible Garchomp Munchlax
Riolu Lucario Weavile Togekiss Leafeon Glaceon Gallade Mamoswine Rotom Dialga Palkia Giratina Darkrai Arceus
Snivy Serperior Tepig Emboar Oshawott Samurott Victini Zorua Zoroark Litwick Chandelure Axew Haxorus Reshiram
Zekrom Kyurem Froakie Frogadier Greninja Chespin Fennekin Delphox Sylveon Hawlucha Goodra Aegislash Dedenne
Xerneas Yveltal Rowlet Decidueye Litten Incineroar Popplio Primarina Mimikyu Rockruff Lycanroc Solgaleo Lunala
Grookey Rillaboom Scorbunny Cinderace Sobble Inteleon Wooloo Yamper Corviknight Zacian Zamazenta Eternatus
Sprigatito Fuecoco Quaxly Pawmi Fidough Tinkatink Gholdengo Koraidon Miraidon
""".split()

ICONICOS_IDS = {buscar(n)["id"] for n in _ICONICOS}

# Pokémon que pueden salir en los juegos de adivinar: hasta la 4ª generación + los famosos (~550).
ADIVINAR_IDS: list[int] = sorted({p["id"] for p in POKEDEX if p["gen"] <= 4} | ICONICOS_IDS)
