"""Pruebas de la Cuadrícula: que todas se puedan completar y que se corrija bien."""
import datetime
import os
import random
import re
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException

import main                                                    # crea las tablas
from comun import pokedata as pd
from comun.diario import hoy
from comun.rareza import picks_globales
from juegos import cuadricula as cu


def persona(nombre: str):
    return SimpleNamespace(client=None, headers={"x-jugador": nombre})


def intento(casilla: int, texto: str, usados=(), quien="ana", fecha=None):
    return cu.probar(cu.Intento(fecha=(fecha or hoy()).isoformat(), casilla=casilla, texto=texto, usados=list(usados)),
                     persona(quien))


class Generar(unittest.TestCase):
    def test_todas_las_del_trimestre_se_pueden_completar(self):
        for d in range(90):
            filas, columnas = cu.del_dia(hoy() + datetime.timedelta(days=d))
            self.assertEqual(len({c.texto for c in filas + columnas}), 6)
            casillas = [cu.cumplen(f) & cu.cumplen(c) for f in filas for c in columnas]
            self.assertTrue(all(len(x) >= cu.MIN_VALIDOS for x in casillas))
            self.assertTrue(cu.se_puede_completar(casillas))

    def test_se_puede_completar(self):
        a, b, c = frozenset({1}), frozenset({1, 2}), frozenset({1, 2, 3})
        self.assertTrue(cu.se_puede_completar([c, b, a]))
        self.assertFalse(cu.se_puede_completar([a, b, frozenset({2})]))

    def test_es_la_misma_para_todo_el_mundo(self):
        antes = cu.cuadricula_hoy()
        cu.del_dia.cache_clear()
        self.assertEqual(antes, cu.cuadricula_hoy())


class Categorias(unittest.TestCase):
    def nombre(self, texto):
        c = next(c for c in cu.CRITERIOS if c.texto == texto)
        return lambda nombre: pd.buscar(nombre)["id"] in cu.cumplen(c)

    def test_no_se_repiten_y_todas_tienen_respuestas(self):
        for que in (lambda c: c.texto, lambda c: c.condicion.clave):
            self.assertEqual(len({que(c) for c in cu.CRITERIOS}), len(cu.CRITERIOS))
        for c in cu.CRITERIOS:
            self.assertGreaterEqual(len(cu.cumplen(c)), 10, c.texto)
            self.assertEqual(pd.ids_de_clave(c.condicion.clave), cu.cumplen(c), c.texto)     # la rareza las conoce
            self.assertIn(c.grupo, {*cu.TEMAS, "tipo"})

    def test_debilidades_y_resistencias(self):
        self.assertEqual([pd.multiplicador(pd.buscar(n), t) for n, t in (
            ("Charizard", "Roca"), ("Gengar", "Normal"), ("Magnezone", "Volador"), ("Pikachu", "Tierra"), ("Gyarados", "Tierra"))],
            [4, 0, 0.25, 2, 0])
        for texto, si, no in (("Débil a Hielo", "Garchomp", "Lapras"), ("Resiste Fuego", "Charizard", "Venusaur"),
                              ("Con una debilidad ×4", "Gyarados", "Pikachu"), ("Tiene forma Mega", "Lucario", "Groudon"),
                              ("Evolucionó con piedra", "Raichu", "Pikachu"), ("Sin familia evolutiva", "Mewtwo", "Charizard"),
                              ("Letra doble (ll, ee…)", "Weedle", "Pikachu")):
            self.assertTrue(self.nombre(texto)(si), texto)
            self.assertFalse(self.nombre(texto)(no), texto)

    def test_salen_las_nuevas_y_siempre_se_puede_completar(self):
        propias, salen, azar = set(pd.CONDICIONES_TABLERO), set(), random.Random(3)
        for _ in range(200):
            filas, columnas = cu.generar(azar)
            casillas = [cu.cumplen(f) & cu.cumplen(c) for f in filas for c in columnas]
            self.assertTrue(cu.se_puede_completar(casillas))
            salen |= {c.condicion for c in filas + columnas}
        self.assertGreater(len(salen & propias), 25)

    def test_los_retos_de_antes_de_la_ampliacion_no_cambian(self):
        dia = lambda n: {c for grupo in cu.del_dia(cu.AMPLIACION + datetime.timedelta(days=n)) for c in grupo}
        nuevos = set(cu.CRITERIOS) - set(cu.CRITERIOS_ANTES)
        self.assertEqual(len(cu.CRITERIOS_ANTES), 71)
        self.assertFalse(set().union(*(dia(-n) for n in range(1, 60))) & nuevos)
        self.assertGreater(len(set().union(*(dia(n) for n in range(60))) & nuevos), 20)

    def test_todas_tienen_ingles(self):
        with open("assets/i18n.js", encoding="utf-8") as f:
            textos = set(re.findall(r"'((?:[^'\\\\]|\\\\.)*)':", f.read()))
        patrones = [re.compile("^" + re.sub(r"\\{t?\\}", ".+", re.escape(t)) + "$") for t in textos if "{" in t and len(t) > 6]
        for c in cu.CRITERIOS:
            if c.grupo != "tipo":
                self.assertTrue(c.texto in textos or any(p.match(c.texto) for p in patrones), c.texto)


class Probar(unittest.TestCase):
    def setUp(self):
        self.par, self.cat = cu.categoria(*cu.del_dia(hoy()), 4)

    def test_acierto(self):
        r = intento(4, self.cat.validos[0]["name"])
        self.assertTrue(r["ok"])
        self.assertTrue(1 <= r["puntos"] <= 100)

    def test_fallo_dice_que_condicion_no_cumple(self):
        malo = next(p for p in pd.POKEDEX if self.par[0].condicion.cumple(p) and not self.par[1].condicion.cumple(p))
        r = intento(4, malo["name"])
        self.assertEqual((r["ok"], r["gasta"], r["fallan"]), (False, True, [self.par[1].texto]))

    def test_no_existe_o_repetido_no_gastan_intento(self):
        self.assertFalse(intento(4, "Perrachu")["gasta"])
        p = self.cat.validos[0]
        self.assertFalse(intento(4, p["name"], usados=[p["id"]])["gasta"])

    def test_lo_raro_da_mas_puntos(self):
        s = cu.soluciones(hoy().isoformat(), persona("ana"))[4]
        self.assertLess(intento(4, s["tipico"]["name"], quien="x")["puntos"], intento(4, s["raro"]["name"], quien="y")["puntos"])

    def test_cada_persona_cuenta_una_vez(self):
        p = self.cat.validos[1]
        antes = picks_globales(self.cat.clave).get(p["id"], 0)
        for _ in range(3):
            intento(4, p["name"], quien=type(self).__name__)     # una por clase: a veces las dos caen en el mismo día
        self.assertEqual(picks_globales(self.cat.clave)[p["id"]], antes + 1)

    def test_una_respuesta_no_hunde_los_puntos_del_siguiente(self):
        for casilla in range(9):
            raro = cu.soluciones(hoy().isoformat(), persona("ana"))[casilla]["raro"]["name"]
            primero, segundo = (intento(casilla, raro, quien=q)["puntos"] for q in ("primera", "segunda"))
            self.assertLessEqual(primero - segundo, 12)

    def test_fechas(self):
        self.assertIn("ok", intento(0, "Pikachu", fecha=hoy() - datetime.timedelta(days=1)))
        for dias in (2, -1):
            with self.assertRaises(HTTPException) as e:
                intento(0, "Pikachu", fecha=hoy() - datetime.timedelta(days=dias))
            self.assertEqual(e.exception.status_code, 409)


class ProbarConLasNuevas(Probar):
    """Lo mismo, un día en que la casilla del centro cruza una de las categorías de la ampliación."""
    def setUp(self):
        fecha = cu.AMPLIACION
        while not set(cu.categoria(*cu.del_dia(fecha), 4)[0]) - set(cu.CRITERIOS_ANTES):
            fecha += datetime.timedelta(days=1)
        for donde in (f"{__name__}.hoy", "juegos.cuadricula.hoy"):
            parche = mock.patch(donde, lambda: fecha)
            parche.start()
            self.addCleanup(parche.stop)
        super().setUp()


if __name__ == "__main__":
    unittest.main()
