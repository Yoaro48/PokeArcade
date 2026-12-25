# PokeArcade

Minijuegos Pokémon en el navegador, con un backend en Python (FastAPI) que también sirve la web.

- **La Pirámide** (`tower.html`): reto diario. Ordena 10 Pokémon por una categoría con 3 vidas.
- **PokeBomb** (`bomb.html`): la bomba pasa de jugador en jugador; escribe un Pokémon con la sílaba (o, en la variante **Tipos**, del tipo o pareja de tipos) antes de que explote. 2 vidas, +1 si usas todas las letras. No se repiten Pokémon y la bomba se acelera con cada acierto. En solitario hay marcador mundial de récords.
- **Rastreo** (`rastreo.html`): adivina el Pokémon secreto del día por pistas (tipos, fase, grupo huevo, color, altura, peso, stats). Cada día una región.
- **Subasta** (`subasta.html`): dos jugadores (o contra la CPU) con 20 de oro pujan por Pokémon, los colocan a ciegas en una estadística y se enfrentan stat contra stat.
- **Impostor** (`impostor.html`): entre 10 Pokémon, 8 comparten un rasgo secreto y 2 son impostores camuflados. Reto diario de 5 rondas.
- **Cuadrícula** (`cuadricula.html`): reto diario. Un 3×3 con una condición en cada fila y columna: pon en cada casilla un Pokémon que cumpla las dos, con 9 intentos y sin repetir. Cuanto más raro, más puntos.
- **Tres en raya** (`tresenraya.html`): dos jugadores (o contra la CPU). Cada fila y columna tiene una condición (hay más de 140): di un Pokémon que cumpla las dos y la casilla es tuya. Si fallas, pierdes el turno. Cada uno puede robar 2 casillas.
- **¡Mentiroso!** (`mentiroso.html`): de 2 a 8 jugadores. Sale un tipo y se puja «yo te nombro N»; el siguiente sube la apuesta o llama mentiroso, y entonces hay que nombrarlos contra el reloj. Quien falla pierde una vida.
- **Pixelado, ¿Quién suena?, Entrada Pokédex y Emojis** (`pixel.html`, `sonido.html`, `pokedex.html`, `emojis.html`, una sola página `adivina.html`): adivina el Pokémon por una imagen pixelada que se aclara, por su grito, por su entrada de la Pokédex o por emojis. Cada fallo o pista resta puntos (máximo 6 por Pokémon). Reto diario de 5 Pokémon y modo libre, en Fácil (1ª gen. y famosos), Normal (hasta la 4ª gen.) y Maestro (los 1025; Emojis no tiene Maestro).
- **Adivina con el chat** (`streamer.html`): el streamer contra su chat de Twitch. Sale una pista (imagen pixelada, emojis, grito o Pokédex) y puntúan los 3 primeros que escriben el Pokémon; los demás aciertos salen en la lista, sin puntos. La página lee el chat de forma anónima; no hace falta cuenta ni clave de Twitch.
- **Rareza con el chat** (`rareza-chat.html`): sale una categoría («de tipo Agua», «que ha tenido Ash»…) y el chat de Twitch escribe Pokémon que la cumplan. Puntúan las 3 respuestas más raras.
- **Último en pie** (`ultimo.html`): dos Pokémon y una pregunta («¿Cuál pesa más?»). El chat vota 1 o 2, quien falla pierde una vida y gana el último que quede. También a solas, como racha.
- **Rareza** (dentro de PokeBomb): supervivencia con categorías muy concretas; cuanto más rara tu respuesta, más puntos. Los peores pierden una Poké Ball. Preguntas fáciles (una condición) o difíciles (combinadas), y el anfitrión elige qué temas salen. Las preguntas pueden incluir «Pokémon que ha tenido Ash», «que han ganado un Mundial» (lista editable en `data/categorias_fan.json`) o «cuyo shiny es de color X» (calculado del sprite shiny al generar la Pokédex; necesita `pillow`).

## Cómo arrancarlo

Haz doble clic en **`iniciar.bat`**. La primera vez crea el entorno de Python (`.venv`) e instala las dependencias; después abre `http://127.0.0.1:8000` en el navegador.

O a mano, desde la carpeta del proyecto:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Necesitas Python 3.11 o superior. Para pararlo, `Ctrl+C` en la ventana del servidor.

## Jugar con amigos

Las salas de PokeBomb, Rareza, Subasta, Tres en raya y ¡Mentiroso! funcionan entre dispositivos conectados al servidor:

- **Misma wifi**: tus amigos abren `http://TU-IP:8000` (tu IP local sale con `ipconfig`, «Dirección IPv4»). La primera vez Windows preguntará si permites el acceso: permítelo solo en redes privadas.
- **Por internet**: hace falta exponer el puerto 8000, por ejemplo con un túnel (Cloudflare Tunnel, ngrok…) o desplegarlo en un servidor. Está todo en [ALOJAMIENTO.md](ALOJAMIENTO.md).

## Cuentas, rachas y tops

- No hace falta cuenta para jugar. Con ella (usuario y contraseña, sin correo) sales en los tops de los retos diarios y guardas tus rachas de La Pirámide, Rastreo y la Cuadrícula (una llama con los días dentro, a partir de 2). Lo que juegas sin cuenta hoy pasa a la tuya si te registras o entras ese mismo día.
- Los tops empiezan con tres rivales de la casa (Meowth, Psyduck y Magikarp, con la etiqueta CPU) fáciles de superar. Se ajustan en `data/rivales.json`.
- Los textos legales están en `legal.html`. Describen lo que hace el código de verdad: si cambias qué se guarda o cuánto tiempo, cámbialos también.

## Pruebas

```powershell
.venv\Scripts\python -m unittest
```

Comprueban las reglas de los juegos de Twitch, las salas, la Cuadrícula, la rareza, la Pirámide, las cuentas, los tops, las rachas y que todas las páginas se sirven. Usan una base de datos temporal, no la tuya. Los juegos de chat se pueden probar sin Twitch con la opción «Con un chat de prueba».

## Contacto

El botón «Contacto» del pie de todas las páginas abre un correo ya empezado (idea, fallo u otra cosa). La dirección y los textos están en `assets/common.js` (`CORREO` y `MOTIVOS`).

## Idiomas e iconos

- La web está en español e inglés (botón ES/EN de la barra; por defecto, el idioma del navegador). Los textos se escriben en español y se traducen en `assets/i18n.js`: si añades uno, pon su traducción en `TEXTOS`. Escribe `faltan` en la consola del navegador para ver los que no la tienen.
- Los iconos son propios: se dibujan en `builder/build_iconos.py`, que genera `assets/iconos.css`. Se usan con `<i class="ic ic-bomba"></i>`.
- El logo, los iconos de pestaña y móvil y la imagen que sale al compartir el enlace los genera `builder/build_logo.py` (necesita Edge o Chrome).
- El logo y la llama del estilo pixelado, el Voltorb de PokeBomb y la moneda de Subasta los dibuja `builder/build_pixelart.py`.

## Estructura

| Archivo | Qué es |
|---|---|
| `main.py` | Arranca la app, sirve las páginas e incluye el router de cada juego |
| `comun/` | Lo compartido: base de datos (`db.py`), cuentas, rachas, tops, salas multijugador, retos diarios, estadísticas y Pokédex (`pokedata.py`) |
| `juegos/torre.py` | La Pirámide |
| `juegos/pokebomb.py` | Salas multijugador por WebSocket (bomba y rareza) y récords en solitario |
| `juegos/subasta.py` | Salas de la Subasta (pujas, CPU y combate final) |
| `juegos/mentiroso.py` | Salas de ¡Mentiroso! (pujas, retos contra el reloj y vidas) |
| `juegos/tres_en_raya.py` | Salas del Tres en raya (turnos, robos y CPU), con el tablero de `cuadricula.py` |
| `juegos/adivina.py` | Pixelado, ¿Quién suena?, Entrada Pokédex y Emojis (el Pokémon solo lo sabe el servidor) |
| `juegos/streamer.py` | Adivina con el chat: rondas contra el chat de Twitch, reutilizando las pistas de `adivina.py` |
| `juegos/rareza_chat.py` | Rareza con el chat de Twitch |
| `juegos/ultimo.py` | Último en pie |
| `juegos/impostor.py` | Rondas del Impostor |
| `juegos/cuadricula.py` | Cuadrícula del día (siempre se puede completar), corrección y puntos |
| `juegos/rastreo.py` | Reto diario de Rastreo (la solución solo la sabe el servidor) |
| `data/categorias_tablero.json` | Listas de la Cuadrícula y el Tres en raya (megas, Gigamax, evolucionan con piedra…); se amplían a mano |
| `data/pokedex.json` | Pokédex ampliada; se regenera con `builder/build_pokedex.py` |
| `data/entradas.json`, `data/entradas_en.json` | Entradas de la Pokédex en español y en inglés; se regeneran con `builder/build_entradas.py` |
| `data/emojis.json` | Pistas de emojis escritas a mano (editable) |
| `data/rareza_inicial.json` | Rareza de partida de cada Pokémon (las respuestas de los jugadores la corrigen); se regenera con `builder/build_rareza.py` |
| `pokemon.csv` | Datos de la Pirámide; se regenera con `builder/csvcreate.py` |
| `builder/requirements.txt` | Lo que necesitan los scripts de `builder/` (el servidor no) |
| `tests/` | Pruebas automáticas |
| `Dockerfile`, `ALOJAMIENTO.md` | Para publicarla en internet (Railway) |
| `fly.toml`, `ALOJAMIENTO-FLY.md` | La alternativa gratuita (Fly.io) |
| `legal.html` | Aviso legal, privacidad, cookies y condiciones |
| `assets/` | CSS y JS compartidos por todas las páginas |

---

© 2026 · Creado por Yoaro48. Proyecto fan; los datos de Pokémon vienen de [PokeAPI](https://pokeapi.co) y Pokémon es propiedad de Nintendo/Game Freak/The Pokémon Company.
