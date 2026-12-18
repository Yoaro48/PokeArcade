# PokeArcade

Minijuegos Pokémon en el navegador, con un backend en Python (FastAPI) que también sirve la web.

- **La Pirámide** (`tower.html`): reto diario. Ordena 10 Pokémon por una categoría con 3 vidas.
- **PokeBomb** (`bomb.html`): la bomba pasa de jugador en jugador; escribe un Pokémon con la sílaba antes de que explote. 2 vidas, +1 si usas todas las letras. No se repiten Pokémon y la bomba se acelera con cada acierto. En solitario hay marcador mundial de récords.
- **Rastreo** (`rastreo.html`): adivina el Pokémon secreto del día por pistas (tipos, fase, grupo huevo, color, altura, peso, stats). Cada día una región.
- **Subasta** (`subasta.html`): dos jugadores (o contra la CPU) con 20 de oro pujan por Pokémon, los colocan a ciegas en una estadística y se enfrentan stat contra stat.
- **Impostor** (`impostor.html`): entre 10 Pokémon, 8 comparten un rasgo secreto y 2 son impostores camuflados. Reto diario de 5 rondas y modo libre.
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

Las salas de PokeBomb y Rareza funcionan entre dispositivos conectados al servidor:

- **Misma wifi**: tus amigos abren `http://TU-IP:8000` (tu IP local sale con `ipconfig`, «Dirección IPv4»). La primera vez Windows preguntará si permites el acceso: permítelo solo en redes privadas.
- **Por internet**: hace falta exponer el puerto 8000, por ejemplo con un túnel (Cloudflare Tunnel, ngrok…) o desplegarlo en un servidor.

## Estructura

| Archivo | Qué es |
|---|---|
| `main.py` | API de la Pirámide, cuentas y servidor de las páginas |
| `pokebomb.py` | Salas multijugador por WebSocket (bomba y rareza) y récords en solitario |
| `subasta.py` | Salas de la Subasta (pujas, CPU y combate final) |
| `impostor.py` | Rondas del Impostor (diarias y libres) |
| `rastreo.py` | Reto diario de Rastreo (la solución solo la sabe el servidor) |
| `pokedata.py` | Nombres, sílabas y generador de categorías |
| `database.py` | SQLite (`usuarios.db`, se crea sola) |
| `data/pokedex.json` | Pokédex ampliada; se regenera con `builder/build_pokedex.py` |
| `pokemon.csv` | Datos de la Pirámide; se regenera con `builder/csvcreate.py` |
| `assets/` | CSS y JS compartidos por todas las páginas |

---

© 2026 · Creado por Yoaro48. Proyecto fan; los datos de Pokémon vienen de [PokeAPI](https://pokeapi.co) y Pokémon es propiedad de Nintendo/Game Freak/The Pokémon Company.
