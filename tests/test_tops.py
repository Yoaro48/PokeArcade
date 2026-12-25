"""Pruebas de las sesiones, las rachas, los tops de los retos diarios y el borrado de cuentas."""
import datetime
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("POKETOWER_DB", os.path.join(tempfile.mkdtemp(), "pruebas.db"))

from fastapi import HTTPException

import main                                                    # crea las tablas
from comun import cuentas, db, marcas, rachas, tops
from comun.cuentas import Borrar, UserAuth
from comun.db import get_db
from comun.diario import hoy
from juegos import adivina, cuadricula, impostor, pokebomb, rastreo, torre

cuentas.pwd_context.update(bcrypt__rounds=4)      # contraseñas rápidas, solo en las pruebas
HOY = hoy()
AYER, ANTEAYER = HOY - datetime.timedelta(days=1), HOY - datetime.timedelta(days=2)


def pide(jugador="", token="", ip="9.9.9.9"):
    cabeceras = {"x-jugador": jugador} if jugador else {}
    if token:
        cabeceras["authorization"] = f"Bearer {token}"
    return SimpleNamespace(client=SimpleNamespace(host=ip), headers=cabeceras, base_url="http://localhost/")


def bearer(token):
    return f"Bearer {token}"


class Base(unittest.TestCase):
    def setUp(self):
        cuentas.FALLOS.apuntes.clear()
        cuentas.ALTAS.apuntes.clear()
        adivina._EN_CURSO.clear()
        conn = get_db()
        for tabla in ("perfiles", "sesiones", "rachas", "pasos_dia", "marcas_dia", "partidas_tower", "records_solo", "tiempos"):
            conn.execute(f"DELETE FROM {tabla}")
        conn.commit()
        conn.close()

    def alta(self, nombre="Ana", jugador=""):
        return cuentas.register(UserAuth(username=nombre, password="secreta1"), pide(jugador))

    def impostor(self, quien, puntos=10, rondas=range(5), fecha=HOY):
        """Juega el Impostor acertando los `puntos` primeros."""
        for i in rondas:
            r = impostor.rondas_del_dia(fecha)[i]
            buenos = r["impostores"]
            malos = [p["id"] for p in r["pokemon"] if p["id"] not in buenos]
            n = max(0, min(2, puntos - 2 * i))
            impostor.desenmascarar(impostor.Acusacion(elegidos=buenos[:n] + malos[:2 - n], fecha=fecha.isoformat(), ronda=i), quien)

    def torre(self, quien, bien=True):
        p = torre.start_tower(quien)
        t = torre.torre_de_hoy()
        valores = {x["name"].lower(): int(x[t.categoria_reto.value]) for x in torre.POKEMON}
        orden = sorted((x.name.lower() for x in t.pokemon_list), key=valores.get, reverse=bien)
        for _ in range(1 if bien else 3):
            r = torre.verify_order(torre.VerifyBody(game_id=p["game_id"], orden=orden))
        return r


class Sesiones(Base):
    def test_la_sesion_dice_quien_eres_y_tus_rachas(self):
        t = self.alta()["token"]
        self.torre(pide(token=t))
        self.assertEqual(cuentas.sesion(bearer(t)), {"usuario": "Ana", "rachas": {}})      # con un día aún no hay
        for d in range(3, 0, -1):
            rachas.apuntar_victoria("Ana", "rastreo", (HOY - datetime.timedelta(days=d)).isoformat())
        self.assertEqual(cuentas.sesion(bearer(t))["rachas"], {"rastreo": 3})

    def test_una_sesion_cerrada_o_inventada_ya_no_vale(self):
        t = self.alta()["token"]
        cuentas.logout(bearer(t))
        for token in (t, "inventado"):
            self.assertEqual(cuentas.sesion(bearer(token)), {"usuario": None})
        self.assertEqual(cuentas.sesion(None), {"usuario": None})

    def test_cerrar_sesion_en_un_sitio_no_la_cierra_en_otro(self):
        movil, pc = self.alta()["token"], cuentas.login(UserAuth(username="ana", password="secreta1"), pide())["token"]
        cuentas.logout(bearer(movil))
        self.assertEqual(cuentas.sesion(bearer(pc))["usuario"], "Ana")

    def test_caduca_sin_usarla_y_se_renueva_al_usarla(self):
        vieja, usada = self.alta()["token"], cuentas.login(UserAuth(username="Ana", password="secreta1"), pide())["token"]
        conn = get_db()
        conn.execute("UPDATE sesiones SET usado=date('now', '-181 days'), creado=datetime('now', '-300 days')")
        conn.commit()
        cuentas.sesion(bearer(usada))
        with patch.object(db, "_limpiado", ""):
            db.limpiar()
        self.assertEqual([cuentas.usuario_de_token(t) for t in (vieja, usada)], [None, "Ana"])


class Rachas(Base):
    def test_dias_seguidos_fallo_y_vuelta(self):
        self.assertEqual([rachas.apuntar_victoria("Ana", "torre", f"2026-05-{d:02}") for d in (1, 2, 2, 3, 5, 6)], [1, 2, 2, 3, 1, 2])
        self.assertEqual(rachas.mejores("torre"), [("Ana", 3)])

    def test_un_dia_atrasado_no_la_estropea(self):
        rachas.apuntar_victoria("Ana", "torre", AYER.isoformat())
        rachas.apuntar_victoria("Ana", "torre", HOY.isoformat())
        rachas.apuntar_victoria("Ana", "torre", AYER.isoformat())
        self.assertEqual(rachas.racha_efectiva("Ana", "torre"), 2)

    def test_sigue_viva_si_ayer_ganaste_y_se_apaga_al_segundo_dia(self):
        for quien, ultimo in (("Ana", AYER), ("Bea", ANTEAYER)):
            for d in (1, 0):
                rachas.apuntar_victoria(quien, "torre", (ultimo - datetime.timedelta(days=d)).isoformat())
        self.assertEqual([rachas.racha_efectiva(q, "torre") for q in ("Ana", "Bea")], [2, 0])

    def test_un_solo_dia_no_es_una_racha(self):
        rachas.apuntar_victoria("Ana", "torre", HOY.isoformat())
        self.assertEqual((rachas.racha_efectiva("Ana", "torre"), rachas.de("Ana"), rachas.mejores("torre")), (0, {}, []))

    def test_solo_en_tres_juegos_y_con_cero_no_cuenta(self):
        for juego in marcas.RETOS:
            for dia in (AYER, HOY):
                marcas.anotar("Ana", juego, dia.isoformat(), 5)
        self.assertEqual(rachas.de("Ana"), {"torre": 2, "rastreo": 2, "cuadricula": 2})
        for dia in (AYER, HOY):
            marcas.anotar("Bea", "cuadricula", dia.isoformat(), 0)
        self.assertEqual(rachas.de("Bea"), {})
        self.assertEqual({j for j in marcas.RETOS if tops.top(j, pide())["rachas"]}, {"torre", "rastreo", "maestro", "cuadricula"})

    def test_los_dos_modos_de_rastreo_llevan_la_misma(self):
        marcas.anotar("Ana", "rastreo", AYER.isoformat(), 6)
        for juego in ("maestro", "rastreo"):            # los dos el mismo día cuentan una vez
            marcas.anotar("Ana", juego, HOY.isoformat(), 9)
        self.assertEqual(rachas.de("Ana"), {"rastreo": 2})
        for juego in ("rastreo", "maestro"):
            self.assertIn(("Ana", 2), self.rachas_de_personas(juego))

    def rachas_de_personas(self, juego):
        return [(f["nombre"], f["valor"]) for f in tops.top(juego, pide())["rachas"] if not f.get("cpu")]

    def test_perder_la_piramide_no_suma(self):
        t = self.alta()["token"]
        self.assertEqual(self.torre(pide(token=t), bien=False)["status"], "gameover")
        self.assertEqual((rachas.de("Ana"), marcas.del_dia("torre", HOY.isoformat())), ({}, []))


class Tops(Base):
    def personas(self, juego, quien=None, lista="hoy"):
        return [(f["nombre"], f["valor"]) for f in tops.top(juego, quien or pide())[lista] if not f["cpu"]]

    def test_todos_empiezan_con_tres_rivales_marcados(self):
        for juego in marcas.RETOS:
            d = tops.top(juego, pide())
            self.assertEqual({f["nombre"] for f in d["hoy"]}, {"Meowth", "Psyduck", "Magikarp"}, juego)
            self.assertTrue(all(f["cpu"] and f["valor"] > 0 for f in d["hoy"]), juego)
            self.assertTrue(all(f["cpu"] and f["valor"] >= rachas.MINIMO for f in d["rachas"] or []), juego)
            self.assertEqual([f["puesto"] for f in d["hoy"]], [1, 2, 3])
        with self.assertRaises(HTTPException):
            tops.top("inventado", pide())

    def test_los_rivales_no_se_guardan(self):
        tops.top("impostor", pide())
        conn = get_db()
        self.assertEqual(conn.execute("SELECT (SELECT COUNT(*) FROM marcas_dia) + (SELECT COUNT(*) FROM rachas)").fetchone()[0], 0)

    def test_una_partida_normal_les_gana(self):
        t = self.alta()["token"]
        self.impostor(pide(token=t), puntos=7)
        d = tops.top("impostor", pide(token=t))
        self.assertEqual((d["hoy"][0]["nombre"], d["hoy"][0]["yo"]), ("Ana", True))

    def test_a_igualdad_la_persona_va_delante(self):
        rival = tops.rivales_del_dia("impostor", HOY.isoformat())[0]
        marcas.anotar("Ana", "impostor", HOY.isoformat(), rival["valor"])
        self.assertEqual(tops.top("impostor", pide())["hoy"][0]["nombre"], "Ana")

    def test_solo_cuenta_la_primera_vez(self):
        yo = pide(token=self.alta()["token"])
        self.impostor(yo, puntos=4)
        self.impostor(yo, puntos=10)
        self.assertEqual(self.personas("impostor"), [("Ana", 4)])

    def test_impostor_a_medias_no_sale(self):
        self.impostor(pide(token=self.alta()["token"]), rondas=range(4))
        self.assertEqual(self.personas("impostor"), [])

    def test_rastreo_cuenta_intentos_y_ver_la_solucion_te_saca(self):
        for modo, juego in (("region", "rastreo"), ("maestro", "maestro")):
            ana, bea = pide(token=self.alta(f"Ana_{modo}")["token"]), pide(token=self.alta(f"Bea_{modo}")["token"])
            secreto = rastreo.secreto_del_dia(HOY, modo)
            otros = [p for p in rastreo.candidatos(rastreo.gen_de(HOY, modo)) if p["id"] != secreto["id"]][:2]
            for p in (otros[0], otros[0], otros[1], secreto):
                rastreo.rastreo_intento(rastreo.Intento(nombre=p["name"], modo=modo), ana)
            rastreo.rastreo_solucion(bea, modo=modo)
            rastreo.rastreo_intento(rastreo.Intento(nombre=secreto["name"], modo=modo), bea)
            self.assertEqual(self.personas(juego), [(f"Ana_{modo}", 3)])

    def test_adivinar_suma_las_cinco_rondas(self):
        yo = pide(token=self.alta()["token"])
        for i in range(5):
            p = adivina.empezar(adivina.Empezar(juego="pixel", ronda=i), yo)
            if i == 0:
                adivina.pedir_pista(p["partida"], yo)
                self.assertEqual(adivina.empezar(adivina.Empezar(juego="pixel"), yo)["nivel"], 1)     # recargar no devuelve el punto
            adivina.intentar(p["partida"], adivina.Intento(nombre=adivina.PARTIDAS[p["partida"]].pokemon()["name"]), yo)
        self.assertEqual(self.personas("pixel"), [("Ana", 29)])

    def test_una_ronda_suelta_del_modo_streamer_no_cuenta(self):
        yo = pide(token=self.alta()["token"])
        p = adivina.ronda_suelta("pixel", set())
        adivina.rendirse(p.id, yo)
        self.assertEqual(marcas._marca(get_db(), "pixel", HOY.isoformat(), "Ana"), None)
        self.assertEqual(get_db().execute("SELECT COUNT(*) FROM pasos_dia").fetchone()[0], 0)

    def test_cuadricula_al_plantarse_vale_lo_que_llevas(self):
        yo = pide(token=self.alta()["token"])
        _, cat = cuadricula.categoria(*cuadricula.del_dia(HOY), 0)
        r = cuadricula.probar(cuadricula.Intento(fecha=HOY.isoformat(), casilla=0, texto=cat.validos[0]["name"]), yo)
        self.assertEqual(self.personas("cuadricula"), [])
        cuadricula.soluciones(HOY.isoformat(), yo)
        otra = cuadricula.categoria(*cuadricula.del_dia(HOY), 1)[1].validos[0]["name"]
        cuadricula.probar(cuadricula.Intento(fecha=HOY.isoformat(), casilla=1, texto=otra), yo)      # ya ha visto las soluciones
        self.assertEqual(self.personas("cuadricula"), [("Ana", r["puntos"])])

    def test_la_piramide_ordena_por_tiempo(self):
        marcas.anotar("Lento", "torre", HOY.isoformat(), 90.5)
        marcas.anotar("Rapido", "torre", HOY.isoformat(), 30.2)
        self.assertEqual(self.personas("torre"), [("Rapido", 30.2), ("Lento", 90.5)])

    def test_si_no_llegas_a_los_diez_sales_al_final_con_tu_puesto(self):
        for i in range(12):
            marcas.anotar(f"Crack{i}", "impostor", HOY.isoformat(), 10)
        t = self.alta()["token"]
        self.impostor(pide(token=t), puntos=8)
        filas = tops.top("impostor", pide(token=t))["hoy"]
        self.assertEqual((len(filas), filas[-1]["nombre"], filas[-1]["puesto"]), (11, "Ana", 13))

    def test_records_de_pokebomb_con_rivales(self):
        filas = pokebomb.records("bomb", "normal")
        self.assertTrue(len(filas) == 3 and all(f["cpu"] for f in filas))
        sala = pokebomb.Sala(codigo="TEST", modo="bomb")
        j = pokebomb.Jugador(id="x", nombre="Ana", avatar=25)
        j.palabras = filas[1]["puntos"]
        self.assertEqual(pokebomb.guardar_record(sala, j)["posicion"], 2)
        self.assertEqual([f["nombre"] for f in pokebomb.records("bomb", "normal")][1], "Ana")


class SinCuenta(Base):
    def test_se_ve_el_puesto_y_al_registrarse_se_queda(self):
        self.impostor(pide("nav1"), puntos=9)
        d = tops.top("impostor", pide("nav1"))
        self.assertEqual((d["sin_guardar"], d["hoy"][0]["yo"], d["hoy"][0]["nombre"]), (True, True, ""))
        self.assertFalse(any(f["yo"] for f in tops.top("impostor", pide("nav2"))["hoy"]))      # los demás no la ven
        r = self.alta(jugador="nav1")
        self.assertEqual(r["recuperado"], ["impostor"])
        d = tops.top("impostor", pide("nav1", r["token"]))
        self.assertEqual((d["sin_guardar"], d["hoy"][0]["nombre"]), (False, "Ana"))

    def test_la_piramide_tambien_y_no_se_puede_repetir(self):
        self.torre(pide("nav1"))
        r = self.alta(jugador="nav1")
        self.assertEqual(r["recuperado"], ["torre"])
        for quien in (pide("nav1", r["token"]), pide("otro_navegador", r["token"])):
            self.assertEqual(torre.start_tower(quien), {"status": "played"})

    def test_recargar_sin_cuenta_no_devuelve_vidas(self):
        p = torre.start_tower(pide("nav1"))
        nombres = [x["name"] for x in p["pokemon_list"]]
        for orden in (nombres, nombres[::-1]):          # una de las dos falla seguro
            torre.verify_order(torre.VerifyBody(game_id=p["game_id"], orden=orden))
        otra = torre.start_tower(pide("nav1"))
        self.assertEqual((otra["game_id"], otra["vidas"] < 3), (p["game_id"], True))

    def test_a_medias_sigue_en_la_cuenta(self):
        self.impostor(pide("nav1"), rondas=range(3))
        t = self.alta(jugador="nav1")["token"]
        self.impostor(pide("nav1", t), rondas=range(3, 5))
        self.assertEqual(marcas.de("Ana", "impostor", HOY.isoformat()), 10)

    def test_si_la_cuenta_ya_habia_jugado_se_queda_con_lo_suyo(self):
        self.impostor(pide(token=self.alta()["token"]), puntos=3)
        self.impostor(pide("nav1"), puntos=10)
        r = cuentas.login(UserAuth(username="Ana", password="secreta1"), pide("nav1"))
        self.assertEqual((r["recuperado"], marcas.de("Ana", "impostor", HOY.isoformat())), ([], 3))

    def test_ayer_y_hoy_recuperados_hacen_racha_de_dos(self):
        for f in (AYER, HOY):
            marcas.anotar("#nav1", "cuadricula", f.isoformat(), 8)
        self.alta(jugador="nav1")
        self.assertEqual(rachas.racha_efectiva("Ana", "cuadricula"), 2)

    def test_lo_anonimo_se_borra_a_los_dos_dias_y_lo_de_las_cuentas_no(self):
        for quien in ("#nav1", "Ana"):
            marcas.anotar(quien, "impostor", "2026-01-05", 8)
            marcas.anotar(quien, "impostor", HOY.isoformat(), 8)
        with patch.object(db, "_limpiado", ""):
            db.limpiar()
        quedan = get_db().execute("SELECT quien, COUNT(*) FROM marcas_dia GROUP BY quien ORDER BY quien").fetchall()
        self.assertEqual(quedan, [("#nav1", 1), ("Ana", 2)])


class BorrarCuenta(Base):
    def test_se_borra_todo_y_el_nombre_queda_libre(self):
        t = self.alta()["token"]
        self.torre(pide(token=t))
        self.impostor(pide(token=t))
        marcas.anotar("Bea", "impostor", HOY.isoformat(), 5)
        conn = get_db()
        conn.execute("INSERT INTO records_solo (modo, dificultad, nombre, username, puntos) VALUES ('bomb', 'normal', 'Ana', 'Ana', 9)")
        conn.commit()
        with self.assertRaises(HTTPException) as e:
            cuentas.borrar_cuenta(Borrar(password="mala"), pide(), bearer(t))
        self.assertEqual(e.exception.status_code, 403)
        self.assertEqual(cuentas.borrar_cuenta(Borrar(password="secreta1"), pide(), bearer(t)), {"ok": True})
        db.inicializar_base_de_datos()                      # ni al reiniciar vuelve nada
        volcado = "\n".join(get_db().iterdump())
        self.assertNotIn("'Ana'", volcado)
        self.assertIn("'Bea'", volcado)
        self.assertEqual(cuentas.sesion(bearer(t)), {"usuario": None})
        self.assertEqual(self.alta()["status"], "success")

    def test_sin_sesion_no_se_puede(self):
        with self.assertRaises(HTTPException) as e:
            cuentas.borrar_cuenta(Borrar(password="secreta1"), pide(), None)
        self.assertEqual(e.exception.status_code, 401)


class BaseDeDatosAntigua(unittest.TestCase):
    def test_se_actualiza_sin_perder_nada(self):
        ruta = os.path.join(tempfile.mkdtemp(), "vieja.db")
        with patch.object(db, "DB_PATH", ruta):
            conn = get_db()
            with open("builder/createdb.sql", encoding="utf-8") as f:
                conn.executescript(f.read())
            conn.executescript("""CREATE TABLE sesiones (token TEXT PRIMARY KEY, username TEXT NOT NULL, creado TEXT DEFAULT CURRENT_TIMESTAMP);
                INSERT INTO sesiones (token, username) VALUES ('t', 'Ana');
                INSERT INTO perfiles (username, password_hash, racha_actual, mejor_racha, ultima_fecha_jugada) VALUES ('Ana', 'x', 2, 4, '2026-05-01');
                INSERT INTO tiempos (username, completado, tiempo, fecha) VALUES ('Ana', 1, 50.5, '2026-05-01'), ('Ana', 1, 40.5, '2026-05-01');""")
            conn.close()
            for _ in range(2):
                db.inicializar_base_de_datos()
            self.assertEqual(marcas.del_dia("torre", "2026-05-01"), [("Ana", 40.5)])
            self.assertEqual(rachas.mejores("torre"), [("Ana", 4)])
            self.assertEqual(cuentas.usuario_de_token("t"), "Ana")


if __name__ == "__main__":
    unittest.main()
