"""Pruebas de la rareza de las respuestas: `python -m unittest` desde la raíz del proyecto."""
import os
import statistics
import tempfile
import unittest

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from comun import pokedata as pd, rareza
from comun.db import get_db, inicializar_base_de_datos

inicializar_base_de_datos()


def pregunta(clave: str) -> pd.Categoria:
    condicion = next(c for c in pd.CONDICIONES if c.clave == clave)
    return pd.Categoria(clave, condicion.texto, [p for p in pd.POKEDEX if condicion.cumple(p)])


class Rareza(unittest.TestCase):
    def setUp(self):
        conn = get_db()
        conn.execute("DELETE FROM rareza_respuestas")
        conn.commit()
        conn.close()
        rareza._aprendido = rareza._Aprendido()

    def test_todos_tienen_valor_inicial(self):
        self.assertEqual(set(rareza.INICIAL), {p["id"] for p in pd.POKEDEX})

    def test_casi_todo_queda_en_medio(self):
        for clave in ("tipo:Fuego", "gen:1", "color:rosa"):
            puntos = list(rareza.puntuaciones(pregunta(clave)).values())
            self.assertTrue(all(1 <= x <= 100 for x in puntos))
            self.assertTrue(40 <= statistics.mean(puntos) <= 65, clave)
            self.assertGreater(sum(20 <= x <= 80 for x in puntos) / len(puntos), 0.6, clave)
            self.assertLess(sum(x >= 95 or x <= 5 for x in puntos) / len(puntos), 0.05, clave)

    def test_los_conocidos_valen_menos(self):
        puntos = rareza.puntuaciones(pregunta("tipo:Fuego"))
        valor = lambda nombre: puntos[pd.buscar(nombre)["id"]]
        self.assertLess(valor("Charizard"), valor("Rapidash"))
        self.assertLess(valor("Rapidash"), valor("Carkol"))

    def test_una_respuesta_mueve_poco_y_muchas_mucho(self):
        cat = pregunta("tipo:Fuego")
        pid = pd.buscar("Heatmor")["id"]
        antes = rareza.puntuaciones(cat)[pid]
        rareza.guardar_picks(cat.clave, [pid])
        una = rareza.puntuaciones(cat)[pid]
        self.assertTrue(0 <= antes - una <= 6, (antes, una))
        rareza.guardar_picks(cat.clave, [pid] * 29)
        self.assertLess(rareza.puntuaciones(cat)[pid], antes - 25)

    def test_lo_aprendido_sirve_para_otras_preguntas(self):
        otra, pid = pregunta("gen:5"), pd.buscar("Heatmor")["id"]
        antes = rareza.puntuaciones(otra)[pid]
        rareza.guardar_picks("tipo:Fuego", [pid] * 20)
        despues = rareza.puntuaciones(otra)[pid]
        self.assertLess(despues, antes)
        rareza._aprendido = rareza._Aprendido()                      # como al reiniciar el servidor
        self.assertEqual(rareza.puntuaciones(otra)[pid], despues)

    def test_lo_que_nadie_dice_se_vuelve_mas_raro(self):
        cat, pid = pregunta("tipo:Fuego"), pd.buscar("Charizard")["id"]
        antes = rareza.popularidad(pid)
        rareza.guardar_picks(cat.clave, [p["id"] for p in cat.validos if p["id"] != pid])
        self.assertLess(rareza.popularidad(pid), antes)

    def test_claves_viejas_no_rompen_nada(self):
        rareza.guardar_picks("ya:noexiste", [25])
        self.assertGreater(rareza.puntuaciones(pregunta("gen:1"))[25], 0)


if __name__ == "__main__":
    unittest.main()
