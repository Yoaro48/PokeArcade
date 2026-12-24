"""Pruebas del tope de gasto: que cuenta bien, que cierra a tiempo y que vuelve a abrir."""
import asyncio
import json
import os
import re
import tempfile
import tomllib
import unittest
from unittest.mock import patch

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

import main                                                    # crea las tablas
from comun import gasto as modulo
from comun.db import get_db
from comun.gasto import EL_MAS_CARO, MENSAJE, PRECIOS, Gasto, _precios
from juegos import pokebomb


def ambito(tipo: str, ruta: str, acepta: str = "*/*", zona: str = "cdg", consulta: bytes = b"") -> dict:
    return {"type": tipo, "method": "GET", "path": ruta, "raw_path": ruta.encode(), "query_string": consulta,
            "root_path": "", "scheme": "http", "http_version": "1.1", "server": ("localhost", 80), "client": ("1.1.1.1", 1),
            "headers": [(b"host", b"localhost"), (b"accept", acepta.encode()), (b"fly-region", zona.encode())]}


async def pedir(ruta: str, acepta: str = "*/*", zona: str = "cdg") -> tuple[int, bytes]:
    """Una petición a la aplicación entera, sin servidor. Devuelve el código y el contenido."""
    salida = []

    async def recibir():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def mandar(mensaje):
        salida.append(mensaje)

    await main.app(ambito("http", ruta, acepta, zona), recibir, mandar)
    return salida[0]["status"], b"".join(m.get("body", b"") for m in salida)


class EnUnaSala:
    """Un navegador conectado a una sala de PokeBomb."""

    def __init__(self, codigo: str):
        self.llega, self.visto = asyncio.Queue(), []
        self.llega.put_nowait({"type": "websocket.connect"})
        self.tarea = asyncio.create_task(main.app(
            ambito("websocket", f"/ws/pokebomb/{codigo}", consulta=b"pid=ana&nombre=Ana"), self.llega.get, self.mandar))

    async def mandar(self, mensaje):
        self.visto.append(mensaje)
        if mensaje["type"] == "websocket.close":
            self.llega.put_nowait({"type": "websocket.disconnect", "code": 1001})

    def comprobar_despedida(self, prueba: unittest.TestCase):
        prueba.assertEqual([m["type"] for m in self.visto[-2:]], ["websocket.send", "websocket.close"])
        prueba.assertEqual(json.loads(self.visto[-2]["text"]), {"t": "error", "msg": MENSAJE, "fatal": True})


class Tope(unittest.TestCase):
    def setUp(self):
        self.gasto = Gasto()
        for parche in (patch.multiple(modulo, LIMITE=4.5, FIJO=2.72, gasto=self.gasto),
                       patch.object(modulo, "mes_actual", return_value="2030-01")):
            parche.start()
            self.addCleanup(parche.stop)
        conn = get_db()                                    # sin lo que dejara apuntado otra prueba
        conn.execute("DELETE FROM gasto WHERE mes LIKE '2030-%'")
        conn.commit()
        conn.close()
        self.gasto.total()                                 # empieza el mes, a cero

    def casi_al_tope(self):
        self.gasto.trafico = 4.5 - 2.72 - 1e-9             # el siguiente mensaje lo pasa

    def test_sin_limite_no_se_cuenta(self):
        with patch.object(modulo, "LIMITE", 0):
            self.assertEqual(asyncio.run(pedir("/", "text/html"))[0], 200)
        self.assertEqual(self.gasto.trafico, 0)

    def test_precio_por_zona(self):
        self.assertEqual(_precios(ambito("http", "/", zona="cdg")), PRECIOS["cdg"])
        self.assertEqual(_precios(ambito("http", "/", zona="una-nueva")), EL_MAS_CARO)
        self.assertEqual(_precios({"headers": []}), EL_MAS_CARO)
        dos = ambito("http", "/", zona="cdg")
        dos["headers"].append((b"fly-region", b"jnb"))     # si alguien manda la suya, vale la más cara
        self.assertEqual(_precios(dos), EL_MAS_CARO)

    def test_cuenta_lo_que_sale_y_un_poco_mas(self):
        _, pagina = asyncio.run(pedir("/bomb.html", "text/html"))
        justo = len(pagina) / 1e9 * PRECIOS["cdg"][0]
        self.assertGreater(self.gasto.trafico, justo)
        self.assertLess(self.gasto.trafico, justo * 1.2)

    def test_al_llegar_al_tope_se_cierra(self):
        async def visitas():
            self.casi_al_tope()
            return [await pedir("/", "text/html"), await pedir("/", "text/html"), await pedir("/estadisticas/orden"),
                    await pedir("/salud"), await pedir("/assets/voltorb.svg"), await pedir("/assets/common.js")]

        ultima, pagina, api, salud, dibujo, script = asyncio.run(visitas())
        self.assertEqual(ultima[0], 200)                   # la que llega al tope aún se sirve entera
        self.assertEqual(pagina[0], 503)
        self.assertIn("Volvemos el día 1", pagina[1].decode())
        self.assertEqual((api[0], json.loads(api[1])), (503, {"detail": MENSAJE}))
        self.assertEqual((salud[0], dibujo[0], script[0]), (200, 200, 503))

    def test_las_salas_se_despiden(self):
        async def partida():
            dentro = EnUnaSala(pokebomb.crear_sala_para("bomb"))
            await asyncio.sleep(0.05)
            self.assertFalse(dentro.tarea.done())
            self.casi_al_tope()
            await pedir("/salud")
            await asyncio.wait_for(dentro.tarea, 2)
            dentro.comprobar_despedida(self)

            tarde = EnUnaSala(pokebomb.crear_sala_para("bomb"))
            await asyncio.wait_for(tarde.tarea, 2)
            self.assertEqual(tarde.visto[0]["type"], "websocket.accept")
            tarde.comprobar_despedida(self)

        asyncio.run(partida())

    def test_vuelve_a_abrir_al_mes_siguiente(self):
        self.gasto.trafico = 3.0
        self.assertTrue(self.gasto.cerrada())
        with patch.object(modulo, "mes_actual", return_value="2030-02"):
            self.assertFalse(self.gasto.cerrada())
            self.assertEqual(asyncio.run(pedir("/", "text/html"))[0], 200)

    def test_un_reinicio_no_pone_la_cuenta_a_cero(self):
        self.gasto.trafico = 3.0
        self.gasto.guardar()
        self.assertTrue(Gasto().cerrada())

    def test_si_sigue_el_trafico_se_apaga(self):
        self.gasto.trafico = 4.5 - 2.72 + modulo.APAGADO
        with patch.object(modulo.os, "_exit", side_effect=SystemExit) as apagar, self.assertRaises(SystemExit):
            asyncio.run(pedir("/", "text/html"))
        apagar.assert_called_once_with(0)


class Despliegue(unittest.TestCase):
    def test_los_archivos_estan_en_utf8(self):
        """En Windows se guardan sin querer en otra codificación, y entonces la instalación falla en Linux."""
        for archivo in ("requirements.txt", "Dockerfile", ".dockerignore", "fly.toml"):
            with open(archivo, "rb") as f:
                f.read().decode("utf-8")

    def test_fly_toml_respeta_el_plan_gratuito(self):
        with open("fly.toml", "rb") as f:
            fly = tomllib.load(f)
        fijo, limite = float(fly["env"]["GASTO_FIJO"]), float(fly["env"]["LIMITE_DOLARES"])
        self.assertLess(fijo, limite)
        self.assertLess(limite + modulo.APAGADO, 5)
        self.assertEqual(PRECIOS[fly["primary_region"]], min(PRECIOS.values()))
        self.assertEqual(fly["restart"][0]["policy"], "on-failure")
        self.assertFalse(fly["http_service"]["auto_start_machines"])

    def test_la_pagina_de_cierre_no_pide_nada_cerrado(self):
        html = main._leer("cerrada.html")
        self.assertLessEqual(set(re.findall(r'(?:src|href)="(/[^"]+)"', html)), modulo.ABIERTO_SIEMPRE)


if __name__ == "__main__":
    unittest.main()
