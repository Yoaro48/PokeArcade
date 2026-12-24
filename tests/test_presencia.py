"""Pruebas de cuánta gente hay conectada y del máximo de cada día."""
import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException

import main                                                    # crea las tablas
from comun import estadisticas, presencia as modulo
from comun.db import get_db
from comun.presencia import ACTIVO, ContarPersonas, Presencia


class Personas(unittest.TestCase):
    def setUp(self):
        self.p, self.reloj = Presencia(), 1000.0
        for parche in (patch.object(modulo, "hoy", side_effect=lambda: self.dia),
                       patch.object(modulo.time, "monotonic", side_effect=lambda: self.reloj)):
            parche.start()
            self.addCleanup(parche.stop)
        self.dia = "2030-01-01"
        conn = get_db()
        conn.execute("DELETE FROM conectados WHERE fecha LIKE '2030-%'")
        conn.commit()
        conn.close()

    def guardado(self):
        conn = get_db()
        filas = conn.execute("SELECT * FROM conectados WHERE fecha LIKE '2030-%' ORDER BY fecha").fetchall()
        conn.close()
        return filas

    def test_nadie_cuenta_dos_veces(self):
        for _ in range(3):
            self.p.visto("ana")
        self.p.entra("ana")
        self.p.entra("ana")                                    # otra pestaña
        self.p.visto("ana")
        self.assertEqual(self.p.ahora(), (1, 1))
        self.p.sale("ana")
        self.assertEqual(self.p.ahora(), (1, 1))
        self.p.sale("ana")
        self.assertEqual(self.p.ahora(), (1, 0))

    def test_a_los_cinco_minutos_se_va(self):
        self.p.visto("ana")
        self.p.entra("eva")
        self.reloj += ACTIVO - 1
        self.p.visto("leo")
        self.reloj += 2
        self.assertEqual(self.p.ahora(), (2, 1))               # leo, y eva que sigue en su sala

    def test_el_maximo_aguanta_reinicios_y_cambia_con_el_dia(self):
        for quien in ("ana", "eva", "leo"):
            self.p.entra(quien)
        self.p.sale("ana")
        otra = Presencia()                                     # servidor reiniciado
        otra.visto("ana")
        self.assertEqual(self.guardado(), [("2030-01-01", 3, 3)])
        self.dia = "2030-01-02"
        otra.visto("ana")
        self.assertEqual(self.guardado(), [("2030-01-01", 3, 3), ("2030-01-02", 1, 0)])

    def test_si_la_sala_falla_no_se_queda_contado(self):
        async def rota(*_):
            self.assertEqual(self.p.ahora(), (1, 1))
            raise RuntimeError
        with patch.object(modulo, "presencia", self.p), self.assertRaises(RuntimeError):
            asyncio.run(ContarPersonas(rota)({"type": "websocket", "query_string": b"pid=ana&nombre=Ana"}, None, None))
        self.assertEqual(self.p.ahora()[1], 0)

    def test_solo_lo_ve_el_admin(self):
        with self.assertRaises(HTTPException) as e:
            estadisticas.estadisticas_personas(14, None)
        self.assertEqual(e.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
