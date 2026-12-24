"""Pruebas de las salas: cambiar de modo sin perder el código, volver a la sala y quién se queda dentro."""
import asyncio
import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException, WebSocketDisconnect

import main  # noqa: F401  (registra los juegos)
from comun import salas
from juegos import mentiroso, pokebomb, subasta, tres_en_raya

id_publico, salas.id_publico = salas.id_publico, str      # aquí cada uno se ve con su nombre, sin disfrazar

SOCKETS = {"bomb": pokebomb.ws_sala, "rareza": pokebomb.ws_sala, "mentiroso": mentiroso.ws_sala, "subasta": subasta.ws_sala,
           "raya": tres_en_raya.ws_sala}


class Navegador:
    """Lo justo de un WebSocket para hablar con `ws_sala` sin red."""

    def __init__(self, juego: str, codigo: str, pid: str):
        self.recibidos, self.cola = [], asyncio.Queue()
        self.tarea = asyncio.create_task(SOCKETS[juego](self, codigo, pid=pid, nombre=pid, avatar=25))

    async def accept(self): pass
    async def close(self): self.cola.put_nowait(None)
    async def send_json(self, msg): self.recibidos.append(msg)

    async def receive_json(self):
        msg = await self.cola.get()
        if msg is None:
            raise WebSocketDisconnect()
        return msg

    async def manda(self, **msg):
        self.cola.put_nowait(msg)
        await respiro()

    async def se_va(self):
        self.cola.put_nowait(None)
        await self.tarea
        await respiro()

    def ultimo(self, t: str) -> dict:
        return next((m for m in reversed(self.recibidos) if m["t"] == t), None)

    @property
    def sala(self) -> dict:
        return self.ultimo("estado")["sala"]


async def respiro():
    for _ in range(10):
        await asyncio.sleep(0)


async def abrir(juego: str, *pids: str):
    codigo = salas.JUEGOS[juego].crear("")
    gente = []
    for pid in pids:
        gente.append(Navegador(juego, codigo, pid))
        await respiro()
    return codigo, gente


class IdDelNavegador(unittest.IsolatedAsyncioTestCase):
    async def test_los_demas_no_ven_el_de_verdad(self):
        secreto = "id-secreto-de-ana"
        with mock.patch.object(salas, "id_publico", id_publico):
            for juego in SOCKETS:
                _, (ana, blas) = await abrir(juego, secreto, "id-secreto-de-blas")
                yo = ana.ultimo("tu")["id"]
                self.assertIn(yo, [j["id"] for j in blas.sala["jugadores"]], juego)
                for m in blas.recibidos:        # el nombre sí es el que cada uno pone: aquí, recortado
                    self.assertNotIn(secreto, str(m).replace(f"'nombre': '{salas.limpiar_nombre(secreto)}'", ""), juego)
                self.assertNotEqual(yo, secreto)


class CambiarDeModo(unittest.IsolatedAsyncioTestCase):
    async def test_de_cualquiera_a_cualquiera_con_el_mismo_codigo(self):
        for origen in SOCKETS:
            for destino in SOCKETS:
                for estado in ("lobby", "fin"):
                    codigo, (ana, blas) = await abrir(origen, "ana", "blas")
                    salas.JUEGOS[origen].salas[codigo].estado = estado
                    await ana.manda(t="cambiar_juego", juego=destino)
                    caso = (origen, destino, estado)
                    for n in (ana, blas):
                        self.assertEqual(n.ultimo("ir")["url"], f"./{salas.JUEGOS[destino].pagina}?sala={codigo}", caso)
                    self.assertEqual(salas.buscar_sala(codigo.lower())["url"], ana.ultimo("ir")["url"], caso)
                    self.assertEqual(sum(codigo in d for d in {id(j.salas): j.salas for j in salas.JUEGOS.values()}.values()), 1, caso)
                    # Llega antes el invitado: el anfitrión sigue siendo quien cambió el modo.
                    b2 = Navegador(destino, codigo, "blas"); await respiro()
                    a2 = Navegador(destino, codigo, "ana"); await respiro()
                    self.assertEqual((a2.sala["anfitrion"], len(a2.sala["jugadores"])), ("ana", 2), caso)
                    # Las conexiones viejas se cierran sin tocar la sala nueva.
                    await ana.se_va(); await blas.se_va()
                    self.assertEqual(len(b2.sala["jugadores"]), 2, caso)
                    await a2.se_va(); await b2.se_va()

    async def test_solo_el_anfitrion_y_solo_en_pausa(self):
        codigo, (ana, blas) = await abrir("mentiroso", "ana", "blas")
        await blas.manda(t="cambiar_juego", juego="bomb")
        self.assertIsNone(ana.ultimo("ir"))
        mentiroso.SALAS[codigo].estado = "pujas"
        await ana.manda(t="cambiar_juego", juego="bomb")
        await ana.manda(t="sala")
        self.assertIsNone(ana.ultimo("ir"))
        self.assertEqual(mentiroso.SALAS[codigo].estado, "pujas")

    async def test_si_no_cabeis_no_se_cambia(self):
        codigo, (ana, *_) = await abrir("bomb", "ana", "blas", "carla")
        await ana.manda(t="cambiar_juego", juego="subasta")
        self.assertIn("es para 2 jugadores y aquí sois 3", ana.ultimo("error")["msg"])
        self.assertIn(codigo, pokebomb.SALAS)

    async def test_codigo_que_no_existe(self):
        with self.assertRaises(HTTPException):
            salas.buscar_sala("ZZZZ")


class DespuesDeJugar(unittest.IsolatedAsyncioTestCase):
    async def test_quien_se_va_al_final_sigue_en_la_clasificacion_y_no_en_la_sala(self):
        for juego in ("bomb", "rareza", "mentiroso", "subasta", "raya"):
            codigo, (ana, blas) = await abrir(juego, "ana", "blas")
            sala = salas.JUEGOS[juego].salas[codigo]
            sala.estado = "fin"
            if juego == "subasta":
                sala.resultado = {}
            await blas.se_va()
            self.assertEqual([j["conectado"] for j in ana.sala["jugadores"]], [True, False], juego)
            await ana.manda(t="sala")
            self.assertEqual((ana.sala["estado"], [j["id"] for j in ana.sala["jugadores"]]), ("lobby", ["ana"]), juego)
            await ana.se_va()

    async def test_recargar_al_final_no_te_echa(self):
        for juego in ("bomb", "mentiroso", "subasta", "raya"):
            codigo, (ana, blas) = await abrir(juego, "ana", "blas")
            salas.JUEGOS[juego].salas[codigo].estado = "fin"
            await blas.se_va()
            blas = Navegador(juego, codigo, "blas"); await respiro()
            self.assertEqual(len(blas.sala["jugadores"]), 2, juego)
            self.assertFalse(any(j.get("espectador") for j in blas.sala["jugadores"]), juego)

    async def test_el_anfitrion_que_recarga_sigue_mandando(self):
        for juego in ("bomb", "mentiroso", "subasta", "raya"):
            codigo, (ana, blas) = await abrir(juego, "ana", "blas")
            await ana.se_va()
            self.assertEqual(blas.sala["anfitrion"], "blas", juego)   # mientras falta, la sala no se queda sin nadie al mando
            ana = Navegador(juego, codigo, "ana"); await respiro()
            self.assertEqual(blas.sala["anfitrion"], "ana", juego)
            await blas.se_va()
            blas = Navegador(juego, codigo, "blas"); await respiro()
            self.assertEqual(blas.sala["anfitrion"], "ana", juego)

    async def test_el_anfitrion_vuelve_despues_de_un_cambio_de_modo(self):
        codigo, (ana, blas) = await abrir("bomb", "ana", "blas")
        await ana.se_va()
        await blas.manda(t="cambiar_juego", juego="mentiroso")
        await blas.se_va()
        blas = Navegador("mentiroso", codigo, "blas"); await respiro()
        self.assertEqual(blas.sala["anfitrion"], "blas")
        ana = Navegador("mentiroso", codigo, "ana"); await respiro()
        self.assertEqual(blas.sala["anfitrion"], "ana")

    async def test_quien_llega_al_final_no_sale_en_la_clasificacion_pero_juega_la_siguiente(self):
        for juego in ("bomb", "mentiroso"):
            codigo, (ana, blas) = await abrir(juego, "ana", "blas")
            sala = salas.JUEGOS[juego].salas[codigo]
            sala.estado = "fin"
            carla = Navegador(juego, codigo, "carla"); await respiro()
            self.assertTrue(carla.sala["jugadores"][2]["espectador"], juego)
            await ana.manda(t="empezar")
            self.assertFalse(sala.jugadores["carla"].espectador, juego)
            sala.tarea.cancel()

    async def test_otra_partida_no_cuenta_con_los_que_se_fueron(self):
        codigo, (ana, blas, carla) = await abrir("mentiroso", "ana", "blas", "carla")
        sala = mentiroso.SALAS[codigo]
        sala.estado = "resultado"
        await carla.se_va()          # se cae a media partida: su sitio se guarda
        self.assertIn("carla", sala.jugadores)
        sala.estado = "fin"
        await ana.manda(t="empezar")
        self.assertNotIn("carla", sala.jugadores)
        sala.tarea.cancel()


class JuegosDeDos(unittest.IsolatedAsyncioTestCase):
    async def test_la_cpu_cede_el_sitio_a_una_persona(self):
        for juego in ("subasta", "raya"):
            codigo, (ana,) = await abrir(juego, "ana")
            await ana.manda(t="cpu", activar=True)
            self.assertTrue(ana.sala["jugadores"][1]["cpu"], juego)
            await abrir_en(juego, codigo, "blas")
            self.assertEqual([j["id"] for j in ana.sala["jugadores"]], ["ana", "blas"], juego)

    async def test_recargar_no_quita_la_cpu(self):
        for juego in ("subasta", "raya"):
            codigo, (ana,) = await abrir(juego, "ana")
            await ana.manda(t="cpu", activar=True)
            await ana.se_va()
            ana = await abrir_en(juego, codigo, "ana")
            self.assertEqual({j["id"] for j in ana.sala["jugadores"]}, {"ana", "cpu"}, juego)
            self.assertEqual(ana.sala["anfitrion"], "ana", juego)

    async def test_el_tercero_mira_y_no_puede_tocar_nada(self):
        for juego in ("subasta", "raya"):
            codigo, (ana, blas, carla) = await abrir(juego, "ana", "blas", "carla")
            self.assertTrue(carla.ultimo("hola")["espectador"], juego)
            self.assertEqual(len(ana.sala["jugadores"]), 2, juego)
            await carla.manda(t="empezar")
            self.assertEqual(carla.sala["estado"], "lobby", juego)

    async def test_solo_no_se_puede_empezar(self):
        for juego in ("subasta", "raya"):
            _, (ana,) = await abrir(juego, "ana")
            await ana.manda(t="empezar")
            self.assertIn("Hacen falta 2 jugadores", ana.ultimo("error")["msg"], juego)


class FinDeLaSubasta(unittest.TestCase):
    """`hay_mas` le dice a la página si Meowth anuncia otro Pokémon o el combate."""

    def setUp(self):
        self.sala = subasta.Sala("AAAA", anfitrion="ana")
        self.ana, self.blas = subasta.Jugador("ana", "Ana", None), subasta.Jugador("blas", "Blas", None)
        self.sala.jugadores = {"ana": self.ana, "blas": self.blas}
        self.sala.lote = subasta.nuevo_lote()

    def test_hay_mas_mientras_alguien_pueda_comprar(self):
        self.ana.dinero = 0
        self.assertTrue(self.sala.publico()["hay_mas"])

    def test_se_acaba_sin_pokemon_sin_oro_o_con_los_equipos_llenos(self):
        lote, self.sala.lote = self.sala.lote, []
        self.assertFalse(self.sala.hay_mas())
        self.sala.lote = lote
        self.ana.dinero = 0
        self.blas.equipo = dict.fromkeys(subasta.CLAVES, lote[0])
        self.assertFalse(self.sala.hay_mas())

class PartidaDeSubastaEntera(unittest.IsolatedAsyncioTestCase):
    async def test_el_final_solo_se_anuncia_una_vez_y_justo_antes_del_combate(self):
        sala, vistos = subasta.Sala("AAAA", anfitrion="ana"), []
        sala.jugadores = {i: subasta.Jugador(i, i, None) for i in ("ana", "blas")}
        sala.lote = subasta.nuevo_lote()

        async def anotar():
            p = sala.publico()
            vistos.append("fin" if p["estado"] == "fin" else "anuncio" if not p["actual"] and not p["hay_mas"] else "subasta")

        sala.difundir_estado = anotar
        relojes = [c for c in vars(subasta) if c.startswith(("TIEMPO_", "PAUSA_"))]
        with mock.patch.multiple(subasta, **dict.fromkeys(relojes, 0)):
            await subasta.bucle(sala)
        self.assertEqual(vistos[-2:], ["anuncio", "fin"])
        self.assertEqual(vistos.count("anuncio"), 1)


async def abrir_en(juego: str, codigo: str, pid: str) -> Navegador:
    n = Navegador(juego, codigo, pid)
    await respiro()
    return n


if __name__ == "__main__":
    unittest.main()
