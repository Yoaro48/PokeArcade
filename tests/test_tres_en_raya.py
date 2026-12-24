"""Pruebas del Tres en raya: turnos, robos, final y CPU."""
import asyncio
import os
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

import main  # noqa: F401  (crea las tablas)
from comun import pokedata as pd
from juegos import tres_en_raya as raya


class ConSala(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sala = raya.Sala("AAAA", anfitrion="ana")
        self.avisos = []
        async def enviar(j, msg): self.avisos.append(msg)
        async def difundir_estado(): pass
        self.sala.enviar, self.sala.difundir_estado = enviar, difundir_estado
        self.ana, self.blas = raya.Jugador("ana", "Ana", 25), raya.Jugador("blas", "Blas", 25)
        self.sala.jugadores = {"ana": self.ana, "blas": self.blas}
        self.sala.empieza = "blas"          # así que ahora empieza Ana
        await raya.empezar(self.sala)
        await self.respiro()

    async def asyncTearDown(self):
        self.sala.tarea.cancel()

    async def respiro(self):
        for _ in range(6):
            await asyncio.sleep(0)

    async def acierta(self, casilla):
        j = self.sala.jugadores[self.sala.turno]
        p = self.sala.validos(casilla)[0]
        self.assertIsNone(await raya.responder(self.sala, j, casilla, p["name"]))
        await self.respiro()
        return p

    def malo(self, casilla):
        """Uno que no cumple alguna de las dos condiciones."""
        ids = {p["id"] for p in self.sala.validos(casilla)} | self.sala.usados
        return next(p for p in pd.POKEDEX if p["id"] not in ids and len(p["name"]) > 5)


class Turnos(ConSala):
    async def test_empieza_quien_no_empezo_la_anterior_y_lleva_las_x(self):
        self.assertEqual((self.sala.turno, self.ana.marca, self.blas.marca), ("ana", "x", "o"))

    async def test_acertar_da_la_casilla_y_pasa_el_turno(self):
        p = await self.acierta(4)
        self.assertEqual(self.sala.publico()["tablero"][4], {"jugador": "ana", "id": p["id"], "name": p["name"]})
        self.assertEqual(self.sala.turno, "blas")

    async def test_fallar_pierde_el_turno_y_dice_que_no_cumple(self):
        await raya.responder(self.sala, self.ana, 0, self.malo(0)["name"])
        await self.respiro()
        jugada = self.sala.jugadas[-1]
        self.assertEqual((jugada["que"], self.sala.tablero[0], self.sala.turno), ("fallo", None, "blas"))
        self.assertTrue(jugada["fallan"])

    async def test_inventado_o_repetido_no_gasta_el_turno(self):
        p = await self.acierta(4)
        for texto in ("zzzzzz", p["name"]):
            await raya.responder(self.sala, self.blas, 0, texto)
            self.assertEqual((self.avisos[-1]["t"], self.sala.turno), ("repite", "blas"), texto)

    async def test_no_se_juega_fuera_de_turno_ni_sobre_lo_tuyo(self):
        nombre = self.sala.validos(0)[0]["name"]
        self.assertIn("no te toca", await raya.responder(self.sala, self.blas, 0, nombre))
        await self.acierta(0), await self.acierta(1)
        self.assertIsNotNone(await raya.responder(self.sala, self.ana, 0, nombre))
        for rara in (None, 9, -1, "0", [0]):
            self.assertIsNotNone(await raya.responder(self.sala, self.ana, rara, nombre), rara)

    async def test_pasar_y_quedarse_sin_tiempo(self):
        await raya.jugar(self.sala, self.ana, {"t": "pasar"})
        await self.respiro()
        self.assertEqual((self.sala.turno, self.sala.jugadas[-1]["que"]), ("blas", "pasa"))
        self.sala.fin_en = time.time() - 1
        self.sala.evento.set()
        await self.respiro()
        self.assertEqual((self.sala.turno, self.sala.jugadas[-1]["que"]), ("ana", "tiempo"))


class Final(ConSala):
    async def test_tres_en_raya(self):
        for casilla in (0, 3, 1, 4, 2):
            await self.acierta(casilla)
        self.assertEqual((self.sala.estado, self.sala.ganador, self.sala.linea), ("fin", "ana", [0, 1, 2]))
        self.assertEqual((self.ana.victorias, self.blas.victorias), (1, 0))
        ejemplos = self.sala.publico()["ejemplos"]
        self.assertEqual([bool(e) for e in ejemplos], [False] * 5 + [True] * 4)

    async def test_robar_quita_la_casilla_y_gasta_un_robo(self):
        p = await self.acierta(0)
        self.assertIn(0, self.sala.elegibles(self.blas))
        await self.acierta(0)
        self.assertEqual((self.sala.tablero[0]["jugador"], self.blas.robos, self.sala.jugadas[-1]["que"]), ("blas", 1, "robo"))
        self.assertIn(p["id"], self.sala.usados)      # el robado no se puede volver a decir

    async def test_lleno_sin_robos_es_empate(self):
        self.ana.robos = self.blas.robos = 0
        for casilla in (0, 1, 2, 4, 3, 5, 7, 6, 8):    # X O X / X O O / O X X
            await self.acierta(casilla)
        self.assertEqual((self.sala.estado, self.sala.ganador, self.sala.linea), ("fin", None, []))

    async def test_lleno_pero_con_robos_se_sigue_y_quien_no_tiene_se_salta(self):
        self.ana.robos, self.blas.robos = 0, 1
        for casilla in (0, 1, 2, 4, 3, 5, 7, 6, 8):
            await self.acierta(casilla)
        self.assertEqual((self.sala.estado, self.sala.turno), ("turno", "blas"))
        await raya.responder(self.sala, self.blas, 0, self.malo(0)["name"])
        await self.respiro()
        self.assertEqual(self.sala.turno, "blas")      # Ana no puede hacer nada: le vuelve a tocar
        await self.acierta(3)                          # O en 3, 4 y 5
        self.assertEqual((self.sala.estado, self.sala.ganador), ("fin", "blas"))

    async def test_si_nadie_acierta_se_acaba(self):
        for _ in range(raya.FALLOS_PARA_ACABAR):
            await raya.jugar(self.sala, self.sala.jugadores[self.sala.turno], {"t": "pasar"})
            await self.respiro()
        self.assertEqual((self.sala.estado, self.sala.ganador), ("fin", None))


class Revancha(ConSala):
    async def test_cambian_todas_las_condiciones(self):
        for _ in range(5):
            antes = self.sala.filas + self.sala.columnas
            self.sala.tarea.cancel()
            await raya.empezar(self.sala)
            self.assertFalse(set(antes) & set(self.sala.filas + self.sala.columnas))


class Ajustes(ConSala):
    async def test_solo_en_pausa_y_con_valores_que_existen(self):
        await raya.jugar(self.sala, self.ana, {"t": "ajustes", "segundos": 45})
        self.assertEqual(self.sala.segundos, 30)
        self.sala.estado = "lobby"
        await raya.jugar(self.sala, self.ana, {"t": "ajustes", "segundos": 45, "robos": 0})
        await raya.jugar(self.sala, self.ana, {"t": "ajustes", "segundos": 1, "robos": 99})
        await raya.jugar(self.sala, self.blas, {"t": "ajustes", "segundos": 20})
        self.assertEqual((self.sala.segundos, self.sala.robos), (45, 0))


class CPU(ConSala):
    def pon(self, dibujo):
        quien = {"x": "ana", "o": "blas"}
        self.sala.tablero = [quien.get(c) and {"jugador": quien[c], "pokemon": pd.POKEDEX[0]} for c in dibujo]

    async def test_gana_si_puede_y_si_no_tapa(self):
        self.pon("oo.xx....")
        self.assertEqual(raya.cpu_casilla(self.sala, self.blas), 2)
        self.pon("xx.o.....")
        self.assertEqual(raya.cpu_casilla(self.sala, self.blas), 2)

    async def test_roba_solo_para_ganar(self):
        self.pon("oox.x....")
        self.assertEqual(raya.cpu_casilla(self.sala, self.blas), 2)
        self.blas.robos = 0
        self.assertIsNone(self.sala.tablero[raya.cpu_casilla(self.sala, self.blas)])

    async def test_partidas_enteras_entre_dos_cpus(self):
        with mock.patch.multiple(raya, CPU_ELIGE=(0, 0), CPU_ESCRIBE=(0, 0)):
            finales = set()
            for n in range(25):
                self.sala.tarea.cancel()
                self.ana.cpu = self.blas.cpu = True
                await raya.empezar(self.sala)
                await asyncio.wait_for(self.sala.tarea, 10)
                self.assertEqual(self.sala.estado, "fin")
                aciertos = [u["pokemon"]["id"] for u in self.sala.jugadas if u["ok"]]
                self.assertEqual(len(aciertos), len(set(aciertos)))
                finales.add(bool(self.sala.ganador))
            self.assertIn(True, finales)


if __name__ == "__main__":
    unittest.main()
