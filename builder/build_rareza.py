"""Genera data/rareza_inicial.json: lo raro que es, de partida, que alguien responda cada Pokémon en Rareza.

De 1 (lo primero que se le ocurre a cualquiera: Pikachu) a 99 (casi nadie se acuerda de que existe). Mide si te
viene a la cabeza y es fácil de escribir, no lo fuerte que es ni lo difícil que es encontrarlo en los juegos.

NOTAS está puesto a mano, pensando en jugadores de España y Latinoamérica de 16 a 35 años: anime, iniciales,
legendarios de portada, memes, competitivo, peluches y Pokémon GO. De las notas solo importa el ORDEN: se ponen
todos en fila, del más al menos recordado, y el puesto se convierte en rareza con forma de campana.

Para corregir uno: se cambia de nota y se ejecuta `python builder/build_rareza.py` (con --todo escribe además
cada generación ordenada). Si algo no cuadra (nombre mal escrito o repetido, reparto raro) da error y no guarda.
"""
import json
import math
import os
import random
import sys
from collections import Counter
from statistics import NormalDist, mean, pstdev

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DESTINO = os.path.join(RAIZ, "data", "rareza_inicial.json")

# generación -> nota -> Pokémon. La misma nota vale lo mismo en todas las generaciones y se parece a la rareza que
# acaba saliendo: para mover uno, se busca a qué otros se parece y se pone con ellos.
NOTAS = {
    1: {
        2: "Pikachu",
        4: "Charizard",
        5: "Mewtwo",
        6: "Eevee, Gengar",
        8: "Bulbasaur, Squirtle, Charmander, Snorlax",
        10: "Magikarp, Gyarados, Mew",
        11: "Ditto, Blastoise, Dragonite",
        13: "Jigglypuff, Psyduck, Meowth",
        14: "Venusaur",
        15: "Onix, Geodude",
        16: "Zubat, Pidgey, Raichu",
        17: "Rattata, Vaporeon, Jolteon, Slowpoke, Lapras",
        18: "Flareon, Arcanine, Zapdos, Articuno, Alakazam",
        19: "Moltres, Machamp, Caterpie, Abra, Haunter",
        20: "Diglett, Butterfree, Voltorb, Cubone, Clefairy",
        21: "Koffing, Scyther, Machop, Vulpix",
        22: "Kadabra, Growlithe, Ninetales, Gastly, Chansey",
        23: "Ekans, Magnemite, Mr. Mime, Pidgeot, Nidoking, Dratini",
        25: "Beedrill, Porygon, Ponyta, Aerodactyl, Hitmonlee, Charmeleon",
        28: "Poliwag, Tentacool, Arbok, Weezing, Muk, Electrode",
        30: "Rapidash, Hitmonchan, Kangaskhan, Weedle, Jynx, Dragonair, Starmie",
        31: "Oddish, Slowbro, Mankey, Staryu, Kabutops, Metapod, Dugtrio, Tauros",
        33: "Golem, Primeape, Magmar, Electabuzz, Grimer, Ivysaur, Wartortle",
        36: "Golduck, Vileplume, Pinsir, Magneton, Farfetch’d, Marowak, Exeggutor",
        38: "Nidoqueen, Cloyster, Lickitung, Graveler, Pidgeotto, Bellsprout, Krabby, Hypno, Golbat",
        40: "Horsea, Kabuto, Omanyte, Sandshrew, Machoke, Drowzee, Raticate, Persian, Rhydon, Poliwrath",
        43: "Goldeen, Wigglytuff, Spearow, Rhyhorn, Tentacruel, Victreebel, Doduo, Shellder, Kingler, Nidoran♀",
        46: "Tangela, Paras, Seel, Omastar, Clefable, Fearow, Sandslash, Kakuna",
        50: "Dodrio, Exeggcute, Poliwhirl, Nidorino, Gloom",
        54: "Venonat, Parasect, Venomoth",
        57: "Seadra, Seaking, Nidorina, Nidoran♂",
        62: "Weepinbell, Dewgong",
    },
    2: {
        16: "Lugia",
        17: "Togepi, Umbreon, Tyranitar",
        18: "Cyndaquil, Ho-Oh",
        19: "Totodile, Espeon",
        20: "Wobbuffet, Scizor",
        21: "Chikorita, Pichu",
        22: "Celebi",
        23: "Typhlosion",
        25: "Suicune, Entei, Feraligatr, Wooper",
        28: "Sudowoodo, Raikou",
        30: "Ampharos, Steelix, Unown, Heracross",
        33: "Meganium, Larvitar, Crobat, Shuckle, Marill",
        36: "Mareep, Quagsire, Houndoom, Miltank",
        38: "Blissey, Skarmory, Kingdra, Dunsparce, Smeargle",
        40: "Hoothoot, Misdreavus, Donphan, Slowking, Furret",
        43: "Togetic, Murkrow, Houndour, Azumarill, Sneasel, Noctowl",
        46: "Sentret, Teddiursa, Phanpy, Porygon2, Magby, Elekid, Aipom, Bayleef, Quilava",
        50: "Croconaw, Ursaring, Hitmontop, Bellossom, Sunflora, Gligar, Delibird, Natu, Politoed",
        54: "Sunkern, Snubbull, Ledyba, Spinarak, Cleffa, Igglybuff, Corsola, Hoppip, Pupitar, Swinub, Girafarig",
        59: "Chinchou, Slugma, Smoochum, Tyrogue, Xatu, Jumpluff, Mantine, Yanma",
        63: "Granbull, Flaaffy, Octillery, Ariados, Lanturn, Qwilfish, Forretress, Magcargo, Piloswine, Pineco, "
            "Stantler",
        67: "Ledian, Remoraid",
        82: "Skiploom",
    },
    3: {
        14: "Rayquaza",
        18: "Gardevoir, Blaziken",
        19: "Groudon, Kyogre, Mudkip",
        21: "Torchic, Treecko, Metagross",
        22: "Salamence, Sceptile",
        23: "Absol, Swampert",
        25: "Latios, Latias, Flygon, Milotic",
        28: "Jirachi, Deoxys, Ralts, Aggron",
        30: "Slaking",
        33: "Wailord, Sableye, Ludicolo, Shedinja, Mawile",
        36: "Altaria, Kecleon, Feebas, Bagon, Beldum, Registeel, Sharpedo",
        38: "Castform, Spinda, Plusle, Minun, Luvdisc, Breloom, Wynaut, Torkoal, Regice, Regirock",
        43: "Wailmer, Mightyena, Zigzagoon, Aron, Trapinch, Zangoose, Seviper, Ninjask, Banette, Wurmple, Kirlia",
        46: "Slakoth, Duskull, Combusken, Grovyle, Swablu, Taillow, Swellow, Pelipper, Wingull, Dusclops, "
            "Manectric, Lotad",
        50: "Marshtomp, Skitty, Cacnea, Poochyena, Linoone, Roselia, Camerupt, Lunatone, Solrock, Tropius, Glalie, "
            "Snorunt",
        54: "Numel, Claydol, Spheal, Walrein, Nosepass, Hariyama, Shroomish, Metang, Electrike, Carvanha, Corphish",
        57: "Armaldo, Exploud, Vibrava, Chimecho, Makuhita, Shuppet, Vigoroth, Crawdaunt, Medicham",
        62: "Shiftry, Whismur, Beautifly, Azurill, Cacturne, Relicanth, Cradily, Shelgon, Anorith, Lileep",
        66: "Baltoy, Spoink, Gulpin, Seedot, Dustox, Grumpig, Lairon, Nincada",
        72: "Volbeat, Illumise, Delcatty, Surskit, Whiscash, Barboach, Meditite, Masquerain",
        76: "Swalot, Lombre, Clamperl, Huntail, Gorebyss",
        82: "Nuzleaf, Loudred, Sealeo",
        85: "Silcoon, Cascoon",
    },
    4: {
        12: "Lucario",
        17: "Garchomp",
        18: "Arceus",
        19: "Darkrai, Giratina, Bidoof",
        20: "Piplup, Dialga",
        21: "Infernape, Palkia, Chimchar",
        23: "Turtwig, Riolu, Leafeon",
        25: "Glaceon, Luxray, Empoleon, Torterra, Rotom, Staraptor",
        28: "Shinx, Munchlax, Togekiss, Weavile",
        33: "Gible, Regigigas, Drifloon, Electivire, Gallade",
        36: "Pachirisu, Shaymin, Manaphy, Cresselia, Lopunny",
        38: "Heatran, Mamoswine, Spiritomb, Magnezone, Froslass, Starly, Buneary",
        40: "Rhyperior, Magmortar, Mime Jr., Croagunk, Honchkrow, Toxicroak, Buizel",
        43: "Happiny, Monferno, Porygon-Z, Dusknoir, Roserade, Gliscor, Kricketune, Bibarel",
        46: "Mesprit, Azelf, Uxie, Bonsly, Mismagius, Drifblim, Combee, Abomasnow, Hippowdon",
        50: "Bronzong, Drapion, Vespiquen, Rampardos, Gastrodon, Shellos, Prinplup, Grotle, Luxio, Gabite",
        54: "Budew, Floatzel, Probopass, Kricketot, Phione, Yanmega, Tangrowth, Lickilicky, Staravia, Chatot",
        60: "Cranidos, Cherrim, Burmy, Carnivine, Ambipom, Bastiodon, Snover",
        65: "Shieldon, Hippopotas, Skorupi, Stunky, Skuntank, Bronzor, Cherubi, Glameow",
        72: "Mantyke, Chingling, Wormadam, Purugly",
        81: "Mothim",
        84: "Finneon, Lumineon",
    },
    5: {
        25: "Zekrom, Reshiram",
        28: "Oshawott, Snivy, Zoroark",
        30: "Chandelure, Hydreigon, Tepig, Volcarona",
        33: "Haxorus, Serperior, Victini, Zorua",
        36: "Samurott, Emboar, Kyurem, Excadrill",
        38: "Litwick",
        40: "Krookodile, Axew, Darmanitan",
        43: "Audino, Genesect, Landorus, Ferrothorn, Trubbish",
        46: "Keldeo, Meloetta, Garbodor, Vanillite, Emolga",
        50: "Conkeldurr, Thundurus, Whimsicott, Joltik, Galvantula, Scrafty, Scraggy, Sandile, Vanilluxe, Bisharp",
        54: "Braviary, Cofagrigus, Yamask, Cubchoo, Golurk, Drilbur, Deino, Darumaka, Stunfisk, Minccino",
        57: "Archeops, Stoutland, Lillipup, Amoonguss, Pansage, Klink, Scolipede, Leavanny, Purrloin, Tornadus, "
            "Patrat, Larvesta",
        62: "Pansear, Panpour, Terrakion, Cobalion, Virizion, Cinccino, Reuniclus, Gothitelle, Jellicent, "
            "Lilligant, Pidove, Dewott, Servine, Pignite, Beartic",
        66: "Mienshao, Munna, Sigilyph, Eelektross, Pawniard, Roggenrola, Gigalith, Druddigon, Sawsbuck, Rufflet, "
            "Krokorok, Lampent",
        70: "Mandibuzz, Carracosta, Durant, Zebstrika, Unfezant, Liepard, Watchog, Tirtouga, Archen, Cottonee, "
            "Sewaddle, Venipede, Golett, Throh, Sawk, Basculin, Timburr, Klinklang, Ferroseed",
        74: "Musharna, Woobat, Blitzle, Dwebble, Crustle, Deerling, Swanna, Ducklett, Cryogonal, Bouffalant, "
            "Seismitoad, Solosis, Gothita, Fraxure",
        77: "Foongus, Frillish, Alomomola, Elgyem, Petilil, Maractus, Accelgor, Escavalier, Swoobat",
        83: "Simisage, Simisear, Simipour, Palpitoad, Tympole, Herdier, Mienfoo, Vullaby, Heatmor, Tynamo",
        88: "Beheeyem, Shelmet, Karrablast, Boldore, Vanillish, Zweilous, Klang, Tranquill",
        92: "Gurdurr, Swadloon, Whirlipede, Eelektrik",
        96: "Gothorita, Duosion",
    },
    6: {
        12: "Greninja",
        18: "Sylveon",
        28: "Froakie, Xerneas, Yveltal",
        30: "Aegislash",
        33: "Talonflame, Fennekin, Goodra, Hawlucha, Zygarde",
        36: "Delphox, Chespin, Noivern, Dedenne, Diancie",
        38: "Hoopa, Braixen",
        40: "Goomy, Frogadier, Fletchling, Klefki, Honedge",
        46: "Volcanion, Chesnaught, Tyrantrum, Trevenant",
        50: "Vivillon, Pumpkaboo, Pangoro, Pancham, Furfrou",
        54: "Pyroar, Phantump, Flabébé, Florges, Espurr, Noibat, Floette, Malamar",
        60: "Meowstic, Gourgeist, Aurorus, Litleo, Bunnelby, Tyrunt, Amaura",
        64: "Heliolisk, Inkay, Carbink, Sliggoo, Fletchinder",
        70: "Diggersby, Helioptile, Avalugg, Slurpuff, Swirlix, Doublade, Scatterbug, Gogoat, Quilladin",
        77: "Clawitzer, Dragalge, Aromatisse, Spritzee, Barbaracle, Bergmite, Skiddo",
        88: "Binacle, Skrelp, Clauncher",
        94: "Spewpa",
    },
    7: {
        15: "Mimikyu",
        25: "Rowlet, Incineroar",
        29: "Litten",
        31: "Decidueye, Solgaleo, Lunala, Lycanroc, Popplio",
        36: "Primarina, Tapu Koko, Necrozma, Rockruff",
        43: "Tapu Lele, Zeraora, Marshadow, Cosmog, Bewear, Salazzle",
        46: "Golisopod, Wishiwashi, Toxapex, Togedemaru, Melmetal, Meltan, Pyukumuku, Buzzwole",
        50: "Silvally, Komala, Kartana, Yungoos, Tsareena",
        54: "Type: Null, Tapu Fini, Tapu Bulu, Oricorio, Stufful, Guzzlord, Pheromosa, Kommo-o, Magearna",
        59: "Toucannon, Nihilego, Vikavolt, Gumshoos, Wimpod, Torracat, Dartrix, Brionne, Minior",
        64: "Celesteela, Palossand, Naganadel, Salandit, Poipole, Passimian, Oranguru, Bounsweet, Cosmoem",
        67: "Turtonator, Sandygast, Comfey, Drampa, Jangmo-o, Mudsdale, Xurkitree, Pikipek, Ribombee, Araquanid, "
            "Mareanie",
        74: "Cutiefly, Crabrawler, Mudbray, Dhelmise, Blacephalon, Stakataka, Grubbin",
        79: "Bruxish, Lurantis, Crabominable, Dewpider",
        86: "Fomantis, Morelull, Shiinotic, Charjabug",
        91: "Steenee, Hakamo-o",
        98: "Trumbeak",
    },
    8: {
        25: "Zacian",
        28: "Scorbunny, Cinderace, Dragapult",
        30: "Sobble, Grookey, Zamazenta",
        33: "Corviknight, Yamper, Wooloo, Eternatus",
        36: "Inteleon, Rillaboom, Toxtricity, Snom",
        40: "Urshifu, Grimmsnarl, Hatterene, Morpeko",
        46: "Applin, Calyrex, Dreepy, Sirfetch’d, Falinks, Cramorant, Alcremie, Polteageist, Dracovish",
        50: "Sinistea, Duraludon, Kleavor, Ursaluna",
        54: "Boltund, Obstagoon, Regieleki, Eiscue, Cursola, Coalossal, Toxel",
        59: "Sneasler, Zarude, Perrserker, Drednaw, Frosmoth, Orbeetle, Centiskorch, Wyrdeer, Skwovet, Kubfu, "
            "Rookidee",
        64: "Stonjourner, Indeedee, Basculegion, Regidrago, Glastrier, Spectrier, Appletun, Flapple, Raboot",
        69: "Greedent, Enamorus, Overqwil, Milcery, Copperajah, Nickit, Mr. Rime, Runerigus, Drizzile, Rolycoly",
        74: "Gossifleur, Thwackey, Dracozolt, Arctozolt, Arctovish, Hatenna, Impidimp, Chewtle, Sandaconda, "
            "Drakloak",
        79: "Barraskewda, Clobbopus, Grapploct, Cufant, Thievul, Dubwool, Pincurchin, Eldegoss",
        86: "Silicobra, Arrokuda, Sizzlipede, Blipbug, Corvisquire",
        94: "Morgrem, Dottler, Carkol",
        96: "Hattrem",
    },
    9: {
        25: "Koraidon, Miraidon, Sprigatito",
        28: "Tinkaton, Fuecoco",
        30: "Meowscarada, Quaxly",
        33: "Gholdengo, Lechonk",
        38: "Skeledirge, Fidough, Ceruledge, Pawmi, Clodsire",
        43: "Quaquaval, Kingambit, Annihilape, Ogerpon, Terapagos",
        46: "Armarouge, Gimmighoul, Smoliv, Dondozo",
        50: "Tatsugiri, Palafin, Baxcalibur, Garganacl, Maushold, Flamigo, Tinkatink",
        54: "Flutter Mane, Iron Valiant, Roaring Moon, Greavard, Charcadet, Tandemaus, Chien-Pao, Finizen",
        59: "Great Tusk, Cetitan, Pecharunt, Dudunsparce, Glimmora, Archaludon, Farigiraf, Bellibolt, Cyclizar, "
            "Wiglett",
        64: "Iron Hands, Raging Bolt, Chi-Yu, Ting-Lu, Pawmot, Dachsbun, Houndstone, Frigibax, Oinkologne",
        69: "Wo-Chien, Walking Wake, Scream Tail, Iron Bundle, Toedscool, Klawf, Revavroom, Orthworm, Nacli, "
            "Espathra, Arboliva",
        74: "Hydrapple, Dipplin, Iron Treads, Gouging Fire, Mabosstiff, Maschiff, Lokix, Grafaiai, Squawkabilly, "
            "Bombirdier, Scovillain, Cetoddle, Varoom, Floragato, Crocalor",
        79: "Slither Wing, Iron Moth, Iron Leaves, Iron Crown, Kilowattrel, Glimmet, Sinistcha, Okidogi, "
            "Fezandipiti, Munkidori, Tarountula, Quaxwell, Wugtrio",
        85: "Poltchageist, Iron Boulder, Iron Thorns, Iron Jugulis, Sandy Shocks, Brute Bonnet, Spidops, Wattrel, "
            "Tadbulb, Capsakid, Veluza, Nymble, Pawmo, Tinkatuff",
        90: "Toedscruel, Rabsca, Rellor, Shroodle, Flittle, Brambleghast, Bramblin, Dolliv",
        95: "Arctibax",
        98: "Naclstack",
    },
}

# La campana: dónde está el medio, lo abierta que es y lo lejos del medio que llega (aprieta las puntas)
CENTRO, ANCHO, TOPE = 51, 23, 56


def desempate(p: dict) -> float:
    """Quién se recuerda menos dentro de una misma nota (más alto = más raro)."""
    d = 0.05 * p["gen"] + 0.1 * max(0, len(p["name"]) - 7) - p["stats"]["total"] / 1000
    if p["evolves"] and p["stage"] >= 2:
        d += 1                                # las fases intermedias son las primeras que se olvidan
    elif p["stage"] >= 2:
        d -= 0.3
    if p["starter"]:
        d -= 0.5
    if p["legendary"] or p["mythical"]:
        d -= 0.3
    return d


def leer_notas(pokedex: list[dict]) -> dict[str, int]:
    """{nombre: nota}, comprobando que cada nombre existe, es de su generación y sale una vez (ni dos ni ninguna)."""
    gen_de = {p["name"]: p["gen"] for p in pokedex}
    notas: dict[str, int] = {}
    fallos = []
    for gen, niveles in NOTAS.items():
        for nota, lista in niveles.items():
            for nombre in lista.split(", "):
                if gen_de.get(nombre) != gen:
                    fallos.append(f"'{nombre}' no es un Pokémon de la {gen}ª generación")
                elif nombre in notas:
                    fallos.append(f"'{nombre}' está repetido (notas {notas[nombre]} y {nota})")
                notas[nombre] = nota
    fallos += [f"falta '{p['name']}'" for p in pokedex if p["gen"] in NOTAS and p["name"] not in notas]
    if fallos:
        raise ValueError("NOTAS tiene errores:\n  " + "\n  ".join(fallos))
    return notas


def calcular(pokedex: list[dict], notas: dict[str, int]) -> dict[int, int]:
    """Ordena por nota (y desempate) y reparte los puestos en forma de campana entre 1 y 99."""
    def orden(p):
        # Por fórmula solo van las generaciones que aún no estén en NOTAS (de momento, ninguna)
        nota = notas.get(p["name"], 45 + 3 * p["gen"] + 6 * desempate(p))
        return nota, desempate(p), p["id"]

    rareza = {}
    for i, p in enumerate(sorted(pokedex, key=orden)):
        z = NormalDist().inv_cdf((i + 0.5) / len(pokedex))
        rareza[p["id"]] = max(1, min(99, round(CENTRO + TOPE * math.tanh(z * ANCHO / TOPE))))
    return dict(sorted(rareza.items()))


def comprobar(rareza: dict[int, int], total: int) -> None:
    """Escribe el reparto y da error si hay demasiados en los extremos o amontonados."""
    v = list(rareza.values())
    bandas = Counter(x // 10 for x in v)
    bajos, altos, repetido = sum(x <= 5 for x in v), sum(x >= 95 for x in v), max(Counter(v).values())
    print(f"media {mean(v):.1f} · desviación {pstdev(v):.1f} · {bajos} con 5 o menos · {altos} con 95 o más · "
          f"el valor más repetido sale {repetido} veces")
    for b in range(10):
        print(f"  {max(1, b * 10):2}-{b * 10 + 9}: {bandas[b]:4} ({100 * bandas[b] / total:4.1f} %)")
    reglas = {
        "están todos": len(v) == total,
        "van de 1 a 99": min(v) >= 1 and max(v) <= 99,
        "media entre 48 y 54": 48 <= mean(v) <= 54,
        "desviación entre 19 y 22": 19 <= pstdev(v) <= 22,
        "como mucho 8 con 5 o menos": bajos <= 8,
        "como mucho 8 con 95 o más": altos <= 8,
        "ninguna decena pasa del 22 %": max(bandas.values()) <= 0.22 * total,
        "ningún valor sale más de 30 veces": repetido <= 30,
    }
    mal = [regla for regla, bien in reglas.items() if not bien]
    if mal:
        raise ValueError("El reparto no cumple: " + "; ".join(mal))


def repasar(rareza: dict[int, int], todo: bool) -> None:
    """Escribe lo necesario para revisar a ojo: extremos de cada pregunta, una muestra y (con todo) las listas."""
    sys.path.insert(0, RAIZ)
    os.chdir(RAIZ)                            # pokedata lee data/ desde la raíz del proyecto
    from comun.pokedata import CONDICIONES, CONDICIONES_FAN, POKEDEX

    def lista(ps):
        return ", ".join(f"{p['name']} {rareza[p['id']]}" for p in ps)

    en_orden = sorted(POKEDEX, key=lambda p: (rareza[p["id"]], p["id"]))
    print("\nLos 3 más típicos y los 3 más raros de cada pregunta:")
    for c in CONDICIONES + CONDICIONES_FAN:
        validos = [p for p in en_orden if c.cumple(p)]
        if len(validos) >= 15:
            print(f"  {c.texto} ({len(validos)}): {lista(validos[:3])} … {lista(validos[-3:])}")
    print("\n25 más típicos:", lista(en_orden[:25]))
    print("25 más raros:", lista(en_orden[-25:]))
    print("Muestra:", lista(sorted(random.Random(7).sample(en_orden, 60), key=en_orden.index)))
    if todo:
        for gen in NOTAS:
            print(f"\n{gen}ª generación:", lista(p for p in en_orden if p["gen"] == gen))


def main() -> None:
    with open(os.path.join(RAIZ, "data", "pokedex.json"), encoding="utf-8") as f:
        pokedex = json.load(f)
    notas = leer_notas(pokedex)
    rareza = calcular(pokedex, notas)
    print(f"{len(notas)} Pokémon puestos a mano y {len(pokedex) - len(notas)} por fórmula")
    comprobar(rareza, len(pokedex))
    with open(DESTINO, "w", encoding="utf-8", newline="\n") as f:
        json.dump({str(pid): v for pid, v in rareza.items()}, f)
        f.write("\n")
    print("Guardado en data/rareza_inicial.json")
    repasar(rareza, "--todo" in sys.argv)


if __name__ == "__main__":
    main()
