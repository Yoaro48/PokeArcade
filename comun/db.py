"""Acceso a SQLite compartido por todos los juegos de la plataforma.

La base de datos solo GUARDA datos. Las reglas (cómo sube una racha, quién gana…) viven en Python,
en el módulo de cada cosa (por ejemplo `comun/rachas.py`), para que se puedan leer y probar.
"""
import os
import sqlite3
import sys

# La base de datos es el archivo usuarios.db de la carpeta del proyecto.
# POKETOWER_DB permite usar otra (por ejemplo, una de pruebas).
DB_PATH = os.environ.get("POKETOWER_DB") or "usuarios.db"

# Tablas que se añadieron después de la primera versión. Se ejecutan en cada arranque
# (todas usan IF NOT EXISTS), así que también sirven para bases de datos ya existentes.
MIGRACIONES = """
CREATE TABLE IF NOT EXISTS sesiones (
    token TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    creado TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS partidas_tower (
    id TEXT PRIMARY KEY,
    username TEXT,
    fecha TEXT NOT NULL,
    inicio REAL NOT NULL,
    vidas INTEGER NOT NULL,
    estado TEXT NOT NULL DEFAULT 'jugando'  -- jugando | ganada | perdida
);
CREATE INDEX IF NOT EXISTS idx_partidas_user_fecha ON partidas_tower(username, fecha);

-- Récords mundiales de las partidas en solitario de PokeBomb (bomba y rareza).
CREATE TABLE IF NOT EXISTS records_solo (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    modo TEXT NOT NULL,            -- bomb | rareza
    dificultad TEXT NOT NULL,      -- facil | normal | dificil (en rareza siempre 'normal')
    nombre TEXT NOT NULL,
    username TEXT,                 -- solo si jugó con la sesión iniciada
    avatar INTEGER,
    puntos INTEGER NOT NULL,       -- bomba: Pokémon colocados; rareza: rondas superadas
    extra INTEGER DEFAULT 0,       -- desempate (rareza: puntos de rareza acumulados)
    fecha TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_records ON records_solo(modo, dificultad, puntos DESC);

-- Cuántas veces se ha respondido cada Pokémon en cada categoría del modo Rareza.
-- Con el tiempo esto mide de verdad qué respuestas son "populares" y cuáles raras.
CREATE TABLE IF NOT EXISTS rareza_respuestas (
    cat_key TEXT NOT NULL,
    pokemon_id INTEGER NOT NULL,
    n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (cat_key, pokemon_id)
);

-- Una fila por persona, juego, modo y día que se ha jugado (ver comun/estadisticas.py).
CREATE TABLE IF NOT EXISTS jugadas (
    juego TEXT NOT NULL,
    modo TEXT NOT NULL DEFAULT '',
    jugador TEXT NOT NULL,         -- id anónimo del navegador
    fecha TEXT NOT NULL,           -- YYYY-MM-DD (UTC)
    PRIMARY KEY (juego, modo, jugador, fecha)
);
CREATE INDEX IF NOT EXISTS idx_jugadas_fecha ON jugadas(fecha);

-- Rachas de días seguidos, de cualquier juego (las calcula comun/rachas.py, no un trigger).
CREATE TABLE IF NOT EXISTS rachas (
    cuenta TEXT NOT NULL,          -- nombre de usuario
    juego TEXT NOT NULL,           -- torre, …
    actual INTEGER NOT NULL DEFAULT 0,
    mejor INTEGER NOT NULL DEFAULT 0,
    ultima_fecha TEXT,             -- YYYY-MM-DD (UTC) del último día que contó
    PRIMARY KEY (cuenta, juego)
);

-- Cuánta gente ha llegado a coincidir en la web cada día (ver comun/presencia.py).
CREATE TABLE IF NOT EXISTS conectados (
    fecha TEXT PRIMARY KEY,        -- YYYY-MM-DD (UTC)
    maximo INTEGER NOT NULL,       -- en toda la web
    en_salas INTEGER NOT NULL      -- máximo de gente dentro de salas
);

-- Lo que lleva gastado en tráfico cada mes el alojamiento (ver comun/gasto.py).
CREATE TABLE IF NOT EXISTS gasto (
    mes TEXT PRIMARY KEY,          -- YYYY-MM (UTC)
    trafico REAL NOT NULL          -- dólares
);

-- La racha de la Pirámide antes vivía en `perfiles` y la subía un trigger. Se copia una vez a `rachas`
-- (INSERT OR IGNORE: si ya está copiada no hace nada) y el trigger se quita.
INSERT OR IGNORE INTO rachas (cuenta, juego, actual, mejor, ultima_fecha)
    SELECT username, 'torre', racha_actual, mejor_racha, ultima_fecha_jugada FROM perfiles
    WHERE ultima_fecha_jugada IS NOT NULL OR mejor_racha > 0;
DROP TRIGGER IF EXISTS actualizar_racha;
"""


def get_db() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def inicializar_base_de_datos() -> None:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='perfiles'")
    if not cursor.fetchone():
        print("Base de datos vacía. Creando tablas desde createdb.sql...")
        try:
            with open("./builder/createdb.sql", "r", encoding="utf-8") as f:
                cursor.executescript(f.read())
            conn.commit()
            print("Tablas creadas con éxito.")
        except Exception as e:
            print(f"Error al leer createdb.sql: {e}")
    cursor.executescript(MIGRACIONES)
    conn.commit()
    conn.close()
    sys.stdout.flush()
