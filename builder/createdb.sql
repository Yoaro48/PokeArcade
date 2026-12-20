-- Tablas de la primera versión. El resto (sesiones, rachas, récords…) está en comun/db.py (MIGRACIONES).
DROP TABLE IF EXISTS tiempos;
DROP TABLE IF EXISTS perfiles;

-- Cuentas. Las columnas racha_actual, ultima_fecha_jugada y mejor_racha ya no se usan:
-- la racha vive en la tabla `rachas` y la calcula comun/rachas.py.
CREATE TABLE IF NOT EXISTS perfiles (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    racha_actual INTEGER DEFAULT 0 CHECK(racha_actual >= 0),
    ultima_fecha_jugada TEXT,
    mejor_racha INTEGER DEFAULT 0 CHECK(mejor_racha >= 0)
);

-- Tiempos de la Pirámide (una fila por cuenta y día ganado).
CREATE TABLE IF NOT EXISTS tiempos (
    username TEXT,
    completado INTEGER DEFAULT 0 CHECK (completado IN (0, 1)), -- SQLite no tiene BOOLEAN real, usa 0/1
    tiempo REAL CHECK(tiempo >= 0),
    fecha TEXT, -- YYYY-MM-DD
    FOREIGN KEY(username) REFERENCES perfiles(username)
);
