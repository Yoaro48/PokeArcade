"""Pruebas de los juegos con chat de Twitch: `python -m unittest` desde la raíz del proyecto."""
import os
import tempfile
import time
import unittest

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException

from comun import pokedata as pd, rareza
from comun.db import inicializar_base_de_datos
from comun.directo import STREAMER, Mensaje, pokemon_en
from juegos import rareza_chat, streamer, ultimo

inicializar_base_de_datos()


def msj(usuario: str, texto: str) -> Mensaje:
    return Mensaje(usuario=usuario, nombre=usuario.capitalize(), texto=texto)


class LeerElChat(unittest.TestCase):
    def test_nombres(self):
        for texto, nombre in (("pikachu", "Pikachu"), ("CHARIZRD", "Charizard"), ("usa mr mime ya", "Mr. Mime"), ("ho oh", "Ho-Oh")):
            self.assertEqual(pokemon_en(texto)["name"], nombre)

    def test_la_conversacion_no_cuenta(self):
        for texto in ("hola que tal", "jajaja", "esto es una frase larga con pikachu dentro", "", "gg", "vamos!!"):
            self.assertIsNone(pokemon_en(texto), texto)

    def test_votos(self):
        a, b = pd.buscar("Pikachu"), pd.buscar("Eevee")
        for texto, voto in (("1", "a"), ("2", "b"), ("111", "a"), (" 2 ", "b"), ("A", "a"), ("b", "b"), ("eevee", "b"), ("12", ""), ("hola", ""), ("", "")):
            self.assertEqual(ultimo.leer_voto(texto, a, b), voto, texto)


class UltimoEnPie(unittest.TestCase):
    def nueva(self, vidas=1, chat=True):
        p = ultimo.Partida(id="u", segundos=20, vidas=vidas, chat=chat)
        if not chat:
            p.gente[STREAMER] = {"nombre": "Tú", "vidas": vidas, "aciertos": 0, "ronda": 0}
        ultimo._nueva_ronda(p)
        return p

    def ronda(self, p, aciertan=(), fallan=()):
        buena = ultimo._correcta(p)
        for quien in aciertan:
            ultimo._votar(p, quien, quien, buena)
        for quien in fallan:
            ultimo._votar(p, quien, quien, "b" if buena == "a" else "a")
        ultimo._cerrar(p)
        if p.estado == "resultado":
            ultimo._nueva_ronda(p)

    def test_gana_el_ultimo(self):
        p = self.nueva()
        self.ronda(p, ["ana", "blas"], ["cris"])
        self.assertEqual(sorted(p.vivos()), ["ana", "blas"])
        self.ronda(p, ["ana"], ["blas"])
        self.assertEqual((p.estado, ultimo.publico(p)["ganador"]), ("final", "ana"))

    def test_no_votar_quita_vida_y_no_se_entra_tarde(self):
        p = self.nueva(vidas=2)
        self.ronda(p, ["ana", "blas"])
        self.ronda(p, ["ana"])
        self.assertEqual(p.gente["blas"]["vidas"], 1)
        self.assertFalse(ultimo._votar(p, "tarde", "tarde", "a"))
        self.ronda(p, ["ana"])
        self.assertEqual(p.estado, "final")

    def test_quien_cae_no_vuelve(self):
        p = self.nueva()
        self.ronda(p, ["ana", "blas"], ["cris"])
        self.assertFalse(ultimo._votar(p, "cris", "cris", "a"))

    def test_si_fallan_todos_no_cae_nadie(self):
        p = self.nueva()
        self.ronda(p, [], ["ana", "blas"])
        self.assertEqual(len(p.vivos()), 2)

    def test_vale_el_ultimo_voto(self):
        p = self.nueva()
        ultimo._votar(p, "ana", "ana", "a")
        ultimo._votar(p, "ana", "ana", "b")
        self.assertEqual(p.votos, {"ana": "b"})

    def test_nadie_vota(self):
        p = self.nueva()
        for _ in range(4):
            self.ronda(p)
        self.assertTrue(p.entrada_abierta)      # se sigue pudiendo entrar
        self.assertEqual(p.estado, "votando")

    def test_en_solitario_es_una_racha(self):
        p = self.nueva(vidas=2, chat=False)
        self.ronda(p, [STREAMER])
        self.ronda(p, [], [STREAMER])
        self.assertEqual(p.gente[STREAMER]["vidas"], 1)
        self.ronda(p, [], [STREAMER])
        self.assertEqual((p.estado, p.gente[STREAMER]["aciertos"]), ("final", 1))

    def test_parejas_distintas_y_cada_vez_mas_parecidas(self):
        def media(numero):
            p = self.nueva()
            difs = []
            for _ in range(150):
                p.numero = numero
                clave, a, b = ultimo._pareja(p)
                va, vb = (ultimo.PREGUNTAS[clave][1](x) for x in (a, b))
                self.assertNotEqual(va, vb)
                p.pregunta = clave
                difs.append(abs(va - vb) / max(va, vb))
            return sum(difs) / len(difs)
        self.assertGreater(media(1), media(20) + 0.2)

    def test_margen_para_los_votos_del_chat(self):
        p = self.nueva()
        ultimo._votar(p, "ana", "ana", "a")
        p.fin_en = time.time() - 1
        ultimo._avanzar(p)
        self.assertEqual(p.estado, "votando")
        p.fin_en = time.time() - ultimo.MARGEN - 0.1
        ultimo._avanzar(p)
        self.assertNotEqual(p.estado, "votando")


class RarezaConElChat(unittest.TestCase):
    def nueva(self, **mas):
        p = rareza_chat.PARTIDAS.guardar(rareza_chat.Partida(id="r", dificultad="facil", segundos=20, rondas=3, **mas))
        rareza_chat._nueva_ronda(p)
        orden = sorted(p.validos, key=rareza.puntuaciones(p.categoria).get)
        return p, [pd.POR_ID[i]["name"] for i in orden]              # de más típico a más raro

    def cerrar(self, *mensajes):
        rareza_chat.latido("r", rareza_chat.Latido(ronda=1, mensajes=list(mensajes)))
        return rareza_chat.cerrar("r")

    def test_puntuan_los_tres_mas_raros(self):
        p, orden = self.nueva()
        gente = ["ana", "blas", "cris", "dani"]
        r = self.cerrar(*(msj(g, orden[i * (len(orden) - 1) // 3]) for i, g in enumerate(gente)))["resultado"]
        self.assertEqual([(x["nombre"], x["puntos"]) for x in r["chat"]], [("Dani", 3), ("Cris", 2), ("Blas", 1), ("Ana", 0)])
        self.assertEqual({x["nombre"] for x in rareza_chat.publico(p)["ranking"]}, {"Dani", "Cris", "Blas"})
        self.assertEqual(r["gana"], "chat")

    def test_repetir_reparte_los_puntos(self):
        _, orden = self.nueva()
        r = self.cerrar(msj("ana", orden[-1]), msj("blas", orden[-1]), msj("cris", orden[-1]), msj("dani", orden[len(orden) // 2]))
        valor = {x["nombre"]: x["valor"] for x in r["resultado"]["chat"]}
        self.assertEqual(valor["Ana"], r["resultado"]["raros"][0]["rareza"] // 3)
        self.assertEqual(r["resultado"]["chat"][0]["nombre"], "Dani")

    def test_vale_la_ultima_que_cumple(self):
        p, orden = self.nueva()
        fuera = next(x["name"] for x in pd.POKEDEX if x["id"] not in p.validos and pd.buscar(x["name"]) is x)
        r = self.cerrar(msj("ana", orden[0]), msj("ana", orden[-1]), msj("ana", fuera), msj("blas", fuera), msj("cris", "hola"))["resultado"]
        self.assertEqual([x["pokemon"]["name"] for x in r["chat"]], [orden[-1]])
        self.assertEqual(r["fallidos"], 1)

    def test_en_juego_no_se_ve_lo_que_dice_cada_uno(self):
        _, orden = self.nueva()
        rareza_chat.respuesta("r", rareza_chat.Respuesta(nombre=orden[-1]))
        r = rareza_chat.latido("r", rareza_chat.Latido(ronda=1, mensajes=[msj("ana", orden[0])]))
        self.assertEqual((r["dentro"], r["yo"], r["resultado"]), (["Ana"], True, None))
        self.assertNotIn(orden[-1], str(r))
        self.assertEqual(rareza_chat.cerrar("r")["resultado"]["gana"], "streamer")

    def test_el_chat_tiene_margen_tras_el_cero(self):
        p, orden = self.nueva()
        p.fin_en = time.time() - 1
        self.assertEqual(rareza_chat.latido("r", rareza_chat.Latido(ronda=1, mensajes=[msj("ana", orden[0])]))["estado"], "jugando")
        p.fin_en = time.time() - rareza_chat.MARGEN - 1
        self.assertEqual(rareza_chat.latido("r", rareza_chat.Latido(ronda=1))["estado"], "resultado")

    def test_el_chat_de_prueba_no_ensena_nada(self):
        p, orden = self.nueva(prueba=True)
        self.cerrar(msj("ana", orden[0]))
        self.assertNotIn(pd.buscar(orden[0])["id"], rareza.picks_globales(p.categoria.clave))
        p, orden = self.nueva()
        self.cerrar(*(msj(f"u{i}", orden[0]) for i in range(40)))    # y copiarse no cuenta como 40 opiniones
        self.assertEqual(rareza.picks_globales(p.categoria.clave)[pd.buscar(orden[0])["id"]], rareza_chat.TOPE_APRENDER)


class ModoStreamer(unittest.TestCase):
    def test_solo_puntuan_los_tres_primeros(self):
        d = streamer.DIRECTOS.guardar(streamer.Directo(id="d", juegos=["emoji"], segundos=30, rondas=5))
        streamer._nueva_ronda(d)
        nombre = d.partida.pokemon()["name"]
        gente = ["ana", "blas", "cris", "dani", "eva"]
        r = streamer.latido("d", streamer.Latido(ronda=1, mensajes=[msj("zoe", "ni idea")] + [msj(g, nombre) for g in gente]))
        self.assertTrue(r["activa"])                                 # sigue abierta un poco para los demás
        self.assertLessEqual(r["queda"], streamer.VENTANA)
        self.assertEqual([(a["nombre"], a["puntos"]) for a in r["acertantes"]],
                         [("Ana", 3), ("Blas", 2), ("Cris", 1), ("Dani", 0), ("Eva", 0)])
        self.assertEqual([x["nombre"] for x in r["ranking"]], ["Ana", "Blas", "Cris"])
        self.assertEqual(r["marcador"], {"chat": 1, "streamer": 0})
        d.fin_en = time.time() - 1
        r = streamer.latido("d", streamer.Latido(ronda=1))
        self.assertFalse(r["activa"])
        self.assertEqual(r["ronda"]["solucion"]["name"], nombre)

    def test_partida_que_no_existe(self):
        with self.assertRaises(HTTPException) as e:
            streamer.DIRECTOS.obtener("nada")
        self.assertEqual(e.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
