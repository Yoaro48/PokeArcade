"""Pruebas de la Cuadrícula: que todas se puedan completar y que se corrija bien."""
import datetime
import os
import tempfile
import unittest
from types import SimpleNamespace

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
            casillas = [cu._CUMPLEN[f] & cu._CUMPLEN[c] for f in filas for c in columnas]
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


class Probar(unittest.TestCase):
    def setUp(self):
        self.par, self.cat = cu.categoria(hoy(), 4)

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
        s = cu.soluciones(hoy().isoformat())[4]
        self.assertLess(intento(4, s["tipico"]["name"], quien="x")["puntos"], intento(4, s["raro"]["name"], quien="y")["puntos"])

    def test_cada_persona_cuenta_una_vez(self):
        p = self.cat.validos[1]
        antes = picks_globales(self.cat.clave).get(p["id"], 0)
        for _ in range(3):
            intento(4, p["name"], quien="pesado")
        self.assertEqual(picks_globales(self.cat.clave)[p["id"]], antes + 1)

    def test_una_respuesta_no_hunde_los_puntos_del_siguiente(self):
        for casilla in range(9):
            raro = cu.soluciones(hoy().isoformat())[casilla]["raro"]["name"]
            primero, segundo = (intento(casilla, raro, quien=q)["puntos"] for q in ("primera", "segunda"))
            self.assertLessEqual(primero - segundo, 12)

    def test_fechas(self):
        self.assertIn("ok", intento(0, "Pikachu", fecha=hoy() - datetime.timedelta(days=1)))
        for dias in (2, -1):
            with self.assertRaises(HTTPException) as e:
                intento(0, "Pikachu", fecha=hoy() - datetime.timedelta(days=dias))
            self.assertEqual(e.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
