"""Pruebas de cuentas, límites, salas, la Pirámide y las páginas."""
import os
import re
import tempfile
import unittest
from types import SimpleNamespace

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException

import main                                                    # crea las tablas
from comun import cuentas, limites, salas
from comun.cuentas import UserAuth
from juegos import torre


def desde(ip: str):
    return SimpleNamespace(client=SimpleNamespace(host=ip), headers={}, base_url="http://localhost/")


class Cuentas(unittest.TestCase):
    def setUp(self):
        cuentas.FALLOS.apuntes.clear()
        cuentas.ALTAS.apuntes.clear()
        cuentas.register(UserAuth(username="Ana_Test", password="secreta1"), desde("1.1.1.1"))

    def test_no_se_repiten_nombres_cambiando_mayusculas(self):
        r = cuentas.register(UserAuth(username="ana_test", password="otra1234"), desde("2.2.2.2"))
        self.assertEqual((r["status"], r["message"]), ("error", "Ese nombre de usuario ya existe"))

    def test_se_entra_escribiendo_el_nombre_de_cualquier_forma(self):
        r = cuentas.login(UserAuth(username="ANA_TEST", password="secreta1"), desde("1.1.1.1"))
        self.assertEqual((r["status"], r["username"]), ("success", "Ana_Test"))
        self.assertEqual(cuentas.usuario_de_token(r["token"]), "Ana_Test")

    def test_demasiadas_contrasenas_malas(self):
        for _ in range(cuentas.FALLOS.veces):
            self.assertIn("incorrectos", cuentas.login(UserAuth(username="Ana_Test", password="mala"), desde("3.3.3.3"))["message"])
        # Ni con la buena desde esa IP; desde otra sí.
        self.assertEqual(cuentas.login(UserAuth(username="Ana_Test", password="secreta1"), desde("3.3.3.3")), cuentas.DEMASIADOS)
        self.assertEqual(cuentas.login(UserAuth(username="Ana_Test", password="secreta1"), desde("4.4.4.4"))["status"], "success")

    def test_el_limite_caduca(self):
        lim = limites.Limite(2, 0.0)
        lim.apuntar("x"), lim.apuntar("x"), lim.apuntar("x")
        self.assertFalse(lim.superado("x"))


class Salas(unittest.TestCase):
    def test_tope_de_salas(self):
        llenas = {f"S{i}": SimpleNamespace(vacia_desde=None) for i in range(salas.MAX_SALAS)}
        with self.assertRaises(HTTPException) as e:
            salas.nueva_sala(llenas, salas.SalaBase)
        self.assertEqual(e.exception.status_code, 503)


class Piramide(unittest.TestCase):
    def orden(self, reves=False):
        t = torre.torre_de_hoy()
        valores = {p["name"].lower(): int(p[t.categoria_reto.value]) for p in torre.POKEMON}
        return sorted((p.name.lower() for p in t.pokemon_list), key=valores.get, reverse=not reves)

    def test_es_la_misma_para_todo_el_mundo(self):
        t = torre.torre_de_hoy()
        self.assertEqual(t, torre.torre_de_hoy())
        self.assertEqual(len({p.id for p in t.pokemon_list}), 10)

    def test_ganar(self):
        p = torre.start_tower(desde("1.1.1.1"), None)
        r = torre.verify_order(torre.VerifyBody(game_id=p["game_id"], orden=self.orden()))
        self.assertEqual((r["status"], len(r["info"])), ("correct", 10))

    def test_perder_ensena_la_solucion(self):
        p = torre.start_tower(desde("1.1.1.1"), None)
        for vidas in (2, 1):
            r = torre.verify_order(torre.VerifyBody(game_id=p["game_id"], orden=self.orden(reves=True)))
            self.assertEqual((r["status"], r["vidas"], "info" in r), ("wrong", vidas, False))
        r = torre.verify_order(torre.VerifyBody(game_id=p["game_id"], orden=self.orden(reves=True)))
        self.assertEqual(r["status"], "gameover")
        # Se comparan los valores y no los nombres: puede haber empates.
        info = {n.lower(): v for n, v in r["info"].items()}
        self.assertEqual([info[n] for n in r["correct_order"]], [info[n] for n in self.orden()])


class Paginas(unittest.TestCase):
    def test_todas_se_sirven_y_sus_archivos_existen(self):
        for direccion, archivo in main.PAGINAS.items():
            html = main.pagina_web(desde("1.1.1.1"), direccion.removesuffix(".html")).body.decode()
            self.assertIn('content="http://localhost/assets/compartir.png"', html, direccion)
            for recurso in re.findall(r'(?:src|href)="\./(assets/[^"?]+|templates/[^"?]+)', html):
                self.assertTrue(os.path.exists(recurso), (direccion, recurso))
            for enlace in re.findall(r'href="\./([a-z]+\.html)', html):
                self.assertIn(enlace, main.PAGINAS, direccion)

    def test_todas_usan_la_misma_version_de_los_archivos(self):
        versiones = {v for a in {*main.PAGINAS.values(), "404.html"} for v in re.findall(r"\?v=(\d+)", main._leer(a))}
        self.assertEqual(len(versiones), 1, versiones)

    def test_cada_juego_de_adivinar_tiene_su_titulo(self):
        self.assertIn("<title>Emojis · PokeArcade</title>", main.pagina_web(desde("1.1.1.1"), "emojis").body.decode())


if __name__ == "__main__":
    unittest.main()
