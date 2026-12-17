"""Acceso a SQLite compartido por todos los juegos de la plataforma."""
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
"""


def get_db() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def usuario_de_token(token):
    """Usuario de una sesión iniciada, o None si el token no es válido."""
    if not token:
        return None
    conn = get_db()
    row = conn.execute("SELECT username FROM sesiones WHERE token=?", (token,)).fetchone()
    conn.close()
    return row[0] if row else None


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
