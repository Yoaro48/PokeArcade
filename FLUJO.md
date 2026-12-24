# Cómo funciona PokeArcade por dentro

Guía rápida del flujo de trabajo: qué hace el servidor, qué endpoints hay, cuándo los llama cada página y dónde se guarda cada cosa (rachas incluidas).

---

## 1. La idea general

```
 Navegador (HTML + JS)                    Servidor (FastAPI, un solo proceso)
 ────────────────────                     ──────────────────────────────────
 index.html, tower.html, …   ── HTTP ──▶  main.py  (+ routers de juegos/: torre, pokebomb, rastreo,
 assets/common.js / .css     ◀── JSON ──            impostor, subasta)
                             ── WebSocket ─▶ salas en memoria (los juegos online)
                                              │
                                              ├─ data/pokedex.json  (se carga al arrancar)
                                              └─ usuarios.db (SQLite: cuentas, rachas, récords)
```

- **Un único servidor** sirve las páginas HTML *y* la API. No hay frontend separado ni build: cada `.html` lleva su CSS y JS dentro, y lo común está en `assets/common.js` y `assets/common.css`.
- **La Pokédex** (`data/pokedex.json`) se carga en memoria una vez al arrancar (`comun/pokedata.py`). Ningún endpoint lee el disco para buscar Pokémon.
- **Retos diarios** (Pirámide, Rastreo, Impostor, Cuadrícula y los de adivinar): el servidor los genera con una semilla `sha256(SAL + fecha)`. Así son iguales para todo el mundo y **no hace falta guardarlos** en la base de datos. Cambian a medianoche **UTC** (las 01:00 o 02:00 en España).
- **Juegos online** (PokeBomb, Rareza, ¡Mentiroso! y Subasta): viven en memoria, en un diccionario `SALAS`. Si reinicias el servidor, las partidas en curso se pierden (las cuentas y los récords no, que están en SQLite).
- **Lo que guarda tu navegador** (`localStorage`): tu partida del día, tus estadísticas, tu Pokémon avatar, tu nombre y la sesión. Por eso puedes recargar sin perder nada.

### Arranque

`iniciar.bat` → crea `.venv` si no existe → instala `requirements.txt` → genera la Pokédex si falta (`builder/build_pokedex.py`) → `uvicorn main:app --port 8000` → abre el navegador.

Al arrancar, `main.py` carga la Pokédex, crea las tablas que falten en `usuarios.db` e incluye los routers de cada juego.

---

## 2. Endpoints

### Páginas y estáticos (`main.py`)

| Ruta | Qué devuelve |
|---|---|
| `GET /` y `GET /{pagina}.html` | La página HTML (solo las de la lista `PAGINAS`). |
| `/assets/…`, `/templates/…` | CSS, JS e imágenes. |
| `GET /salud` | `{"ok": true}`. Sirve para comprobar que el servidor está vivo. |

Un *middleware* pone `Cache-Control: no-cache` para que el navegador siempre coja la última versión de los HTML, y otro comprime las respuestas. Una dirección que no existe enseña `404.html` (la API responde JSON).

### Cuentas (`comun/cuentas.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `POST /register` | Al crear cuenta en el modal de inicio de sesión. Devuelve un **token**. |
| `POST /login` | Al iniciar sesión. Devuelve el token y tu racha. |
| `POST /logout` | Al cerrar sesión (borra el token del servidor). |
| `GET /get_streak?username=` | Al cargar `index.html` y `tower.html`, para pintar la racha. |

Los nombres no distinguen mayúsculas («Ana» y «ana» son la misma cuenta). Tras 10 contraseñas malas desde una IP hay que esperar 10 minutos (`comun/limites.py`).

El token se guarda en `localStorage` y viaja en la cabecera `Authorization: Bearer …` (o como `?token=` en el WebSocket de PokeBomb).

### La Pirámide (`juegos/torre.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `POST /start_tower` | Al pulsar **Empezar**. Devuelve los 10 Pokémon y la categoría de hoy (sin valores), crea la partida y pone en marcha el cronómetro **en el servidor**. Si recargas, te devuelve tus vidas y el tiempo que llevas; si ya la has jugado hoy, devuelve `played`. |
| `GET /get_tower` | Lo mismo pero sin empezar partida. La web ya no lo usa; queda por compatibilidad. |
| `POST /verify` | Cada vez que compruebas el orden. El servidor compara, resta vidas y calcula el tiempo. Solo revela la solución al ganar o al perder. |
| `GET /leaderboard_tiempo` | Pestaña **Hoy** del ranking (mejores tiempos del día). |
| `GET /leaderboard_racha` | Pestaña **Rachas** (mejores rachas de siempre). |

### Rastreo (`juegos/rastreo.py`)

Todos aceptan `modo=region` (por defecto) o `modo=maestro`.

| Endpoint | Cuándo se llama |
|---|---|
| `GET /rastreo/hoy` | Al abrir la página: región del día, columnas y **la lista completa de Pokémon posibles** (ver el apartado 3). |
| `POST /rastreo/intento` | Cada intento. Devuelve las celdas verde/amarillo/rojo con flechas y si has acertado. El Pokémon secreto nunca sale del servidor. |
| `GET /rastreo/pista?nivel=1\|2` | Cuando pides pista (1: primera letra y longitud; 2: silueta). |
| `GET /rastreo/solucion` | Al rendirte, para enseñarte cuál era. |

### Impostor (`juegos/impostor.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `GET /impostor/hoy` | Al abrir el reto diario: las 5 rondas (10 Pokémon por ronda, sin decir quién es impostor). |
| `POST /impostor/desenmascarar` | Al acusar a tus 2 sospechosos. Devuelve quiénes eran, los dos rasgos y tus aciertos. |

### Cuadrícula (`juegos/cuadricula.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `GET /cuadricula/hoy` | Al abrir la página: las 3 condiciones de las filas y las 3 de las columnas. |
| `POST /cuadricula/probar` | Cada respuesta: `{fecha, casilla (0-8), texto, usados}`. Devuelve si vale y sus puntos, o qué condición no cumple. `gasta` dice si cuesta un intento: un nombre que no existe o un Pokémon repetido no cuestan. |
| `GET /cuadricula/soluciones` | Al terminar: cuántos valían en cada casilla, el más típico y el más raro. |

- **La cuadrícula del día** se busca al azar (con la semilla del día) hasta dar con una en la que cada casilla tiene al menos 4 respuestas, 2 de ellas conocidas, y se puede completar con 9 Pokémon distintos.
- **Los puntos** (1 a 100) los da `comun/rareza.py`, igual que en Rareza (ver «Cómo se calcula la rareza»).
- **Los intentos los lleva el navegador**, como en los demás retos diarios sin ranking.

### Las salas (`comun/salas.py` y `assets/sala.js`)

Los cuatro juegos online comparten la portada con tu perfil, la sala de espera y los botones del final. Cada página llama a `montarSala({...})` y solo aporta sus ajustes y su partida.

- **Cambiar de modo:** el anfitrión lo elige en la sala de espera (desde el final se vuelve a ella con **Cambiar de modo**). El servidor crea la sala del otro juego **con el mismo código**, borra la vieja y manda `ir` a todos con la página nueva. Entre Bomba y Rareza ni siquiera cambia la sala: es un ajuste. No deja si sois más de los que admite el otro modo.
- **`GET /salas/{codigo}`** dice en qué página está una sala. Lo usan el menú, al poner un código, y las invitaciones antiguas, si la sala ha cambiado de juego.
- **Mensajes que entienden todas:** `avatar`, `ping`, `sala` (del final a la sala de espera) y `cambiar_juego`.
- **Si el anfitrión se desconecta** manda otro mientras tanto, y al volver recupera el puesto.
- **Quien se va** en la sala de espera desaparece. En partida se le guarda el sitio y al final sigue en la clasificación, hasta que se vuelve a la sala o empieza otra.

### PokeBomb y Rareza (`juegos/pokebomb.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `POST /pokebomb/salas` | Al pulsar **Crear sala** o **Jugar solo**. Devuelve un código de 4 letras. |
| `WS /ws/pokebomb/{codigo}` | **Toda la partida**: te conectas y a partir de ahí todo son mensajes (ver abajo). |
| `GET /pokebomb/records?modo=&dificultad=` | Ranking mundial del modo solitario. |
| `GET /pokebomb/pokedex` | Lista ligera `{id, name}` de todos los Pokémon (para el buscador del avatar). |

Mensajes del WebSocket:

- **Del navegador al servidor:** `ajustes` (modo, variante `silabas`/`tipos`, dificultad, temas, Poké Balls), `empezar`, `palabra` (bomba), `escribiendo` (para que los demás vean lo que tecleas), `respuesta` (rareza) y los comunes a todas las salas.
- **Del servidor al navegador:** `estado` (la foto completa de la sala, cada vez que cambia algo), `acierto`, `fallo`, `explosion`, `respuesta`, `escribiendo`, `error` e `ir` (redirige a todos a otro juego).

En la **Bomba de tipos** el reto es un tipo (`Fuego`) o una pareja (`Bicho/Roca`) en vez de una sílaba. La bomba (sílabas y tipos) solo tiene Normal y Difícil. En Normal salen tipos y parejas comunes y vale cualquier Pokémon que los tenga (`Tierra` → Mamoswine); en Difícil siempre es una pareja y el Pokémon tiene que tener exactamente esos dos tipos, en cualquier orden (`cumple_tipos(..., exacto=True)`). Sus récords van aparte (`modo=tipos`).

El récord del modo solitario lo guarda el **servidor** al acabar la partida. El navegador no puede mandarte una puntuación inventada.

### Cómo se calcula la rareza (`comun/rareza.py`)

Lo usan Rareza, Rareza con el chat y la Cuadrícula.

1. Cada Pokémon empieza con un valor escrito en `data/rareza_inicial.json` (de 1, el que se le ocurre a cualquiera, a 99, el que casi nadie recuerda). Lo genera `builder/build_rareza.py`.
2. Cada respuesta de los jugadores se guarda en la tabla `rareza_respuestas`. Un Pokémon que se responde más de lo esperado baja de rareza, y uno que se responde menos, sube. Hacen falta unas 8 respuestas para pesar tanto como el valor inicial.
3. En cada pregunta se ordenan los Pokémon que valen y el puesto se convierte en puntos con forma de campana: casi todos quedan en medio y muy pocos cerca de 1 o de 100.

### Subasta (`juegos/subasta.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `POST /subasta/salas` | Al crear sala (o jugar contra la CPU). |
| `WS /ws/subasta/{codigo}` | Toda la partida. |

Mensajes del WebSocket:

- **Del navegador al servidor:** `pujar`, `pasar`, `colocar`, `cpu`, `empezar` y los comunes a todas las salas.
- **Del servidor al navegador:** `estado`, `hola` (si entras como espectador), `puja`, `vendido`, `descartado`, `error` e `ir`.

Las stats de cada Pokémon **no se envían** hasta el combate final, así que no se pueden mirar con las herramientas del navegador.

El escenario (telón, tarima, focos, Meowth y el público de entrenadores) lo dibuja `assets/teatro.js` píxel a píxel en dos canvas: uno detrás del Pokémon y otro delante. `subasta.html` solo le dice qué pasa: `Teatro.sacar(id)`, `cofre(n)`, `paleta(color)`, `adjudicar()` y, cuando el servidor dice que ya no `hay_mas`, `despedida()`.

### ¡Mentiroso! (`juegos/mentiroso.py`)

| Endpoint | Cuándo se llama |
|---|---|
| `POST /mentiroso/salas` | Al crear sala. |
| `WS /ws/mentiroso/{codigo}` | Toda la partida. |

Fases: `lobby` → `categoria` (sale un tipo) → `pujas` → `reto` → `resultado` → … → `fin`.

- **Del navegador al servidor:** `pujar {n}`, `mentiroso`, `nombrar {texto}` (durante el reto), `empezar`, `ajustes {vidas}` y los comunes a todas las salas.
- **Del servidor al navegador:** `estado`, `nombrado`, `fallo`, `error` e `ir`.

El servidor comprueba cada nombre (con la misma búsqueda tolerante a erratas) y lleva el reloj del reto: 8 s + 3 s por Pokémon apostado.

### Juegos de adivinar (`juegos/adivina.py`)

Los cuatro comparten página (`adivina.html`) y endpoints; cambia el parámetro `juego` (`pixel`, `sonido`, `pokedex`, `emoji`).

| Endpoint | Cuándo se llama |
|---|---|
| `POST /adivina/partida` | Al entrar o cambiar de modo. `{juego, modo, diario, ronda}`. Devuelve un id de partida; el Pokémon se queda en el servidor. |
| `POST /adivina/{pid}/intento` | Cada vez que pruebas un nombre. Si fallas, sube un nivel (más píxeles o una pista más). |
| `POST /adivina/{pid}/pista` | Botón «Pista». |
| `POST /adivina/{pid}/rendirse` | Botón «Me rindo». |
| `POST /adivina/{pid}/siguiente` | Siguiente Pokémon. |
| `GET /adivina/{pid}/imagen` | La imagen pixelada del nivel actual (se genera en el servidor, así no se puede ver la buena). |
| `GET /adivina/{pid}/silueta` | La silueta, solo cuando esa pista ya está desbloqueada. |
| `GET /adivina/{pid}/audio` | El grito del Pokémon (el servidor lo trae de PokeAPI para que la URL no revele el número). |

El reto diario sale de una semilla con la fecha, así que es el mismo para todo el mundo. Las imágenes generadas se guardan en `cache/adivina/`.

> Para ver y probar todos los endpoints con formularios, abre **http://127.0.0.1:8000/docs** con el servidor encendido (lo genera FastAPI solo).

### Modo streamer (`juegos/streamer.py`)

El navegador del streamer se conecta al chat de Twitch como invitado (solo lectura) y manda los mensajes cortos al servidor cada medio segundo. Quién acierta lo decide el servidor, así que el nombre del Pokémon no llega al navegador hasta que acaba la ronda.

| Endpoint | Cuándo se llama |
|---|---|
| `POST /streamer/partida` | Al empezar. `{juegos, segundos, rondas}`. Crea la primera ronda. |
| `POST /streamer/{id}/latido` | Cada 0,5 s con `{ronda, mensajes}`. Devuelve cómo va la ronda; las pistas mejoran con el tiempo. |
| `POST /streamer/{id}/respuesta` | Cuando responde el streamer. Si acierta antes, el chat tiene 10 s para empatar. |
| `POST /streamer/{id}/saltar` | Botón «Saltar ronda». |
| `POST /streamer/{id}/siguiente` | Siguiente ronda (sola a los 8 s, salvo que se pause). |

Del chat solo puntúan los **3 primeros** (3, 2 y 1 puntos; `PREMIOS` en `comun/directo.py`). Tras el primer acierto la ronda sigue abierta 8 s (`VENTANA`): los que llegan después salen en la lista de la derecha, sin puntos.

### Rareza con el chat (`juegos/rareza_chat.py`)

Sale una categoría y todo el chat escribe Pokémon que la cumplan. Se puede cambiar de respuesta (vale la última) y, si varios dicen el mismo Pokémon, se reparten sus puntos. Al cerrar se llevan premio los 3 más raros. Quien lleva la página también juega: gana la ronda si el suyo es más raro que la media del chat.

| Endpoint | Cuándo se llama |
|---|---|
| `POST /rareza-chat/partida` | Al empezar. Crea la primera ronda. |
| `POST /rareza-chat/{id}/latido` | Cada 0,5 s con `{ronda, mensajes}`. El chat tiene 4 s de margen, porque el directo va con retraso. |
| `POST /rareza-chat/{id}/respuesta` | Cuando responde quien lleva la página. |
| `POST /rareza-chat/{id}/cerrar` y `/siguiente` | Cerrar la ronda antes de tiempo y pasar a la siguiente. |

Lo que responde el chat también enseña a la rareza, pero cada Pokémon suma como mucho 5 por ronda para que un chat enorme no lo descoloque todo. Con el chat de prueba no se aprende nada.

### Último en pie (`juegos/ultimo.py`)

Lee el chat igual que el modo streamer: lo común está en `assets/directo.js` y `directo.css` (navegador) y en `comun/directo.py` (servidor). Con `chat: false` se juega a solas.

| Endpoint | Cuándo se llama |
|---|---|
| `POST /ultimo/partida` | Al empezar. `{vidas, segundos, chat}`. |
| `POST /ultimo/{id}/latido` | Cada 0,5 s con `{ronda, mensajes}`. Los votos del chat tienen 4 s de margen, porque el directo va con retraso. |
| `POST /ultimo/{id}/voto` | Cuando vota quien lleva la página (`a` o `b`). |
| `POST /ultimo/{id}/cerrar` y `/siguiente` | Cerrar la votación antes de tiempo y pasar de ronda. |

Los valores de «Último en pie» no se mandan al navegador hasta que se cierra la votación.

---

## 3. ¿Cómo salen todos los Pokémon al escribir una letra?

**No se pregunta al servidor en cada tecla.** El filtrado se hace en el navegador, y por eso es instantáneo:

1. Al abrir Rastreo, `GET /rastreo/hoy` devuelve en `opciones` **todos los Pokémon posibles de hoy**: los de la región del día, o los ~1000 en Maestro. Cada uno lleva solo `id` y `name`, así que pesa muy poco.
2. Cada vez que escribes (`input`), la función `filtrar()` de `rastreo.html`:
   - Normaliza lo escrito con `normalizarTexto()` (de `common.js`): quita tildes, mayúsculas, espacios y guiones. Así `"mr mime"`, `"Mr. Mime"` y `"mrmime"` valen igual.
   - Recorre la lista y separa los que **empiezan** por el texto de los que solo lo **contienen**.
   - Salta los que ya has probado.
   - Se queda con los **8 primeros**: primero los que empiezan, luego los que contienen.
3. `pintarSugerencias()` dibuja la lista con el sprite de cada uno (la imagen sale del repositorio de sprites de PokeAPI a partir del `id`). Se navega con ↑/↓ y Enter.
4. Al elegir uno se manda el intento al servidor (`POST /rastreo/intento`). Si escribes un nombre a mano con una letra mal, el servidor lo corrige con `buscar_tolerante()` y te avisa.

El selector de avatar funciona igual: descarga una vez `GET /pokebomb/pokedex` y `pintarGridAvatar()` filtra en el navegador (muestra hasta 60; también acepta el número de la Pokédex).

---

## 4. ¿Dónde se guardan las rachas?

| Juego | Racha | Dónde se guarda | ¿Necesita cuenta? |
|---|---|---|---|
| **La Pirámide** | Días seguidos completándola | **Servidor** (`usuarios.db`, tabla `rachas`: `actual`, `mejor`, `ultima_fecha`, con `juego='torre'`) | **Sí.** Sin sesión juegas, pero no cuenta ni para la racha ni para el ranking. |
| **Rastreo** | Días seguidos resolviéndolo, mejor racha, partidas y % de victorias | **Solo en tu navegador** (`localStorage`: `rastreo_stats`, y `rastreo_maestro_stats` aparte para Maestro) | No |
| **Juegos de adivinar** | Reto diario: partidas, mejor puntuación y perfectos. Modo libre: racha de aciertos por dificultad | **Solo en tu navegador** (`adivina_{juego}_stats`, `adivina_{juego}_libre_{modo}`, y el progreso del día en `adivina_{juego}_{modo}`) | No |
| **Último en pie** | A solas: mejor racha (por vidas) | **Solo en tu navegador** (`ultimo_record_{vidas}`) | No |
| **Impostor** | Reto diario: partidas, perfectas y mejor puntuación | **Solo en tu navegador** (`impostor_stats`) | No |
| **Cuadrícula** | Partidas, cuadrículas completas y mejor puntuación | **Solo en tu navegador** (`cuadricula_stats`, y la del día en `cuadricula_partida`) | No |

**Cómo funciona la de la Pirámide:**

- Al ganar, `/verify` mete una fila en la tabla `tiempos` (para el ranking) y llama a `rachas.apuntar_victoria()` (`comun/rachas.py`), que aplica las reglas en Python:
  - Si el último día que contó fue ayer: **+1**.
  - Si ya contaba la de hoy: se queda igual.
  - Si no: vuelve a **1**.
  - La mejor racha se actualiza a la vez.
- Al mostrarla, `rachas.racha_efectiva()` comprueba si tu última victoria fue hoy o ayer; si no, la racha ya está rota y enseña **0**.
- Perder no rompe la racha en el momento: simplemente ese día no suma, y al día siguiente se ve que se cortó.

**Cómo funciona la de Rastreo:** `anotarEstadistica()` la apunta al acabar:

- Si ganas y la última fue ayer: **+1**.
- Si ganas y no jugaste ayer: **1**.
- Si te rindes: **0**.

**Ojo:** las rachas de Rastreo e Impostor **se pierden si borras los datos del navegador o cambias de móvil o de PC**, y no salen en ningún ranking. Si algún día quieres que cuenten con la cuenta (como la Pirámide), se pueden subir al servidor con un endpoint nuevo.

---

## 5. Qué hay en cada archivo

El backend está en dos carpetas: `comun/` (lo que comparten todos los juegos) y `juegos/` (un módulo por juego, cada uno con su `router`). `main.py` solo crea la aplicación, incluye esos routers y sirve las páginas.

| Archivo | Para qué sirve |
|---|---|
| `main.py` | Arranque, páginas y estáticos. Incluye el `router` de cada módulo. |
| `comun/db.py` | Conexión a SQLite y creación de tablas (`sesiones`, `partidas_tower`, `records_solo`, `rareza_respuestas`, `jugadas`, `rachas`, `gasto`, `conectados`). Solo guarda datos: las reglas están en Python. |
| `comun/cuentas.py` | Registro, login, logout, `get_streak` y `usuario_de_token()`. |
| `comun/rachas.py` | Rachas de días seguidos de cualquier juego (tabla `rachas`). |
| `comun/salas.py` | Base de los juegos con salas: `JugadorBase`, `SalaBase`, códigos únicos, anfitrión, desconexiones, cambio de juego y mensajes comunes (`avatar`, `ping`, `sala`, `cambiar_juego`). |
| `comun/diario.py` | Retos diarios: `hoy()`, número del reto, hora del siguiente y semilla `sha256(SAL:…)`. |
| `comun/estadisticas.py` | Cuánta gente juega a cada juego (ordena el menú). |
| `comun/presencia.py` | Quién está conectado ahora y el máximo simultáneo de cada día (tabla `conectados`). Lo ve el admin en la portada. |
| `comun/rareza.py` | Lo raro que es cada Pokémon en cada pregunta: valor inicial más lo que responde la gente. |
| `comun/pokedata.py` | Pokédex en memoria, búsqueda tolerante a erratas, categorías y temas de Rareza. |
| `juegos/torre.py` | La Pirámide y sus rankings. |
| `juegos/pokebomb.py` | Salas de Bomba y Rareza, bucles de juego, récords. |
| `juegos/subasta.py` | Salas de 2, pujas, temporizadores, CPU y combate final. |
| `juegos/mentiroso.py` | Salas de ¡Mentiroso!: pujas, reto contra el reloj, vidas. |
| `juegos/rastreo.py` | Pokémon secreto del día, comparación de columnas, pistas. |
| `juegos/impostor.py` | Generación de rondas (rasgo real + rasgo señuelo). |
| `juegos/cuadricula.py` | Cuadrícula del día, corrección y puntos. |
| `juegos/adivina.py` | Pixelado, ¿Quién suena?, Entrada Pokédex y Emojis. |
| `juegos/streamer.py` | Modo streamer contra el chat de Twitch. |
| `juegos/rareza_chat.py` | Rareza con el chat de Twitch. |
| `juegos/ultimo.py` | Último en pie, con el chat o a solas. |
| `comun/directo.py` | Lo común a los juegos de chat: partidas en memoria, mensajes, premios, clasificación y reconocer un Pokémon en un mensaje. |
| `comun/limites.py` | Límite de intentos por IP. |
| `comun/gasto.py` | Tope de gasto del alojamiento: cuenta el tráfico del mes (tabla `gasto`), cierra la web al llegar a `LIMITE_DOLARES` y la abre el día 1. En tu PC no actúa. |
| `assets/directo.js` / `directo.css` | Conexión al chat de Twitch, chat de prueba y aspecto común de los juegos de chat. |
| `assets/sala.js` / `sala.css` | Lo común a los juegos online en el navegador: perfil, conexión, sala de espera, cambio de modo y botones del final. |
| `assets/teatro.js` | El escenario de Subasta en píxeles: telón, tarima, subastador, público y el cofre de la puja. |
| `assets/cuadros.js` | Los cuadros de la pared del escenario: paisajes y emblemas propios. Salen dos al azar en cada partida. |
| `assets/publico.js` | El público del escenario: líderes, campeones, villanos y entrenadores de espaldas. Cada partida se sienta un grupo distinto al azar. |
| `assets/combate.js` | El combate final de Subasta en píxeles: estadio, un ataque por cada stat, desempate y equipo ganador. |
| `assets/explosion.js` | La explosión del Voltorb de PokeBomb, dibujada en un canvas. |
| `assets/i18n.js` | Traducción al inglés de toda la web. |
| `assets/iconos.css` | Iconos propios (los genera `builder/build_iconos.py`). |
| `builder/createdb.sql` | Tablas `perfiles` y `tiempos` (las de la primera versión). |
| `data/entradas.json` / `data/emojis.json` | Entradas de la Pokédex en español y pistas de emojis. |
| `data/rareza_inicial.json` | Rareza de partida de cada Pokémon (la genera `builder/build_rareza.py`). |
| `assets/common.js` | `api()`, sesión (`Auth`), avatar, `normalizarTexto`, toasts, modales y retratos. |
| `data/pokedex.json` | Todos los Pokémon con stats, tipos, generación, color, etc. |
| `usuarios.db` | La base de datos (no se sube a GitHub). |

### Las tres clases de «modelos» que hay en cada juego

| Qué | Cómo se escribe | Ejemplos |
|---|---|---|
| **Lo que llega** del navegador por HTTP | `pydantic.BaseModel` (FastAPI lo valida solo) | `UserAuth`, `VerifyBody`, `CrearSala`, `Intento`, `Acusacion` |
| **Estado interno** (con secretos) | `@dataclass` | `Jugador`, `Sala`, `Partida` |
| **Lo que sale** al navegador | método `publico()` que devuelve un `dict` | `Jugador.publico()`, `Sala.publico()` |

Los mensajes del WebSocket no tienen modelo: son dicts con un campo `t` (el tipo) que el bucle de `ws_sala` reparte con `if/elif`.
