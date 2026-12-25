# Publicar PokeArcade en Railway

Nada está publicado todavía. Railway lee el repositorio de GitHub, construye el servidor con el `Dockerfile` y lo deja encendido. Si prefieres la opción gratuita, está en [ALOJAMIENTO-FLY.md](ALOJAMIENTO-FLY.md).

## Qué pasa al desplegar

- **Railway solo lee `master` de GitHub.** Cada vez que subes un cambio, la web se actualiza sola en un par de minutos.
- **Al actualizar hay un pequeño corte** y se pierden las salas y partidas en marcha, que viven en memoria. Mejor a una hora tranquila.
- **Las cuentas, rachas y récords se guardan en un disco aparte** (*volume*). Si no lo creas, la web funciona igual, pero **se borra todo en cada actualización**.
- **La base de datos empieza vacía.** La `usuarios.db` de tu PC no se sube. Los tops salen con las marcas de Magikarp, Psyduck y Meowth.
- **Un solo proceso**, sin réplicas: con dos copias, la mitad de tus amigos no encontraría la sala.

## La dirección

Railway no la crea sola: hay que pulsar **Generate Domain**. Es del tipo `https://algo.up.railway.app`, con HTTPS incluido. La sabrás en ese momento, y la web la usa ella sola al compartir enlaces y para Google.

Si quieres una tuya (`pokearcade.lo-que-sea`), se compra aparte (suele costar entre 10 y 15 € al año) y se pone en el mismo sitio (**Custom Domain**). Entonces añade la variable `POKEARCADE_URL` con esa dirección.

## Cuánto cuesta

| Plan | Al mes | Para qué sirve |
|---|---|---|
| **Free** | 0 $ | Para probar. Se duerme a los 5-10 minutos sin nadie y la primera visita tiene que esperar. Un solo proyecto, sin región ni dominio propio |
| **Hobby** | 5 $ | **El recomendado.** Siempre encendida, disco de hasta 5 GB, región de Europa y dominio propio |

**Si ya gastaste la prueba de 30 días**, el plan Free sigue disponible: se elige en la página *Plans* y después hay que hacer *Redeploy*. Da 5 $ de uso cada mes; si se acaban, la web se para hasta el mes siguiente.

Los 5 $ de Hobby incluyen 5 $ de uso. PokeArcade gasta unos 65 MB de memoria y muy poco procesador, así que con poca gente debería costar entre 1 y 2 $ de esos 5: no pagarías nada más.

| Lo que se cobra | Precio |
|---|---|
| Memoria | 10 $ por GB al mes |
| Procesador | 20 $ por núcleo al mes |
| Disco | 0,15 $ por GB al mes |
| Tráfico | 0,05 $ por GB |

**Para no llevarte un susto:** en *Workspace → Usage* pon un límite duro (*hard limit*), por ejemplo 10 $. Al llegar, Railway apaga la web, y te escribe al 75 %, al 90 % y al 100 %. No uses aquí `LIMITE_DOLARES`: calcula con los precios de Fly.io.

## El día del despliegue

1. **Entra en [railway.com](https://railway.com) con tu GitHub** y elige el plan.
2. **New Project → Deploy from GitHub repo → PokeArcade.** El `Dockerfile` lo encuentra solo. El primer intento puede fallar: faltan los pasos 3 y 4.
3. **Crea el disco.** Clic derecho en el lienzo → *Volume*, conéctalo al servicio y pon como ruta `/datos`.
4. **Pon las variables** (pestaña *Variables*):

   | Variable | Valor |
   |---|---|
   | `RAILWAY_RUN_UID` | `0`. Sin ella el servidor no puede escribir en el disco |
   | `POKETOWER_SAL` | Una clave secreta tuya, para que nadie pueda calcular las soluciones de los retos. **No la cambies después** |

   Para crear la clave, en PowerShell y en la carpeta del proyecto:
   ```powershell
   .venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
   ```
5. **Settings del servicio:** región *EU West (Amsterdam)*, *Healthcheck Path* `/salud` y *Serverless* apagado.
6. **Networking → Generate Domain.** Ya tienes la dirección.
7. **Registra tu cuenta `Yoaro48` antes de pasar el enlace a nadie.** Quien coja primero ese nombre ve las estadísticas.
8. **Comprueba el disco:** haz *Redeploy* y mira que tu cuenta sigue ahí.
9. **Activa las copias de seguridad** en la pestaña *Backups* del disco (la diaria guarda 6 días).
10. Entra con dos dispositivos, crea una sala y prueba un juego de Twitch con tu canal.

Para que alguien te avise si se cae, crea en [UptimeRobot](https://uptimerobot.com/pricing/) (gratis) un monitor *HTTP(s)* con la dirección de la portada.

## Que salga en Google

No sale sola el primer día. La web ya está preparada (títulos, descripciones, `robots.txt` y `sitemap.xml`), pero Google tiene que descubrirla:

1. Entra en [Google Search Console](https://search.google.com/search-console) y añade la web como **Prefijo de la URL**.
2. Elige verificar con **Etiqueta HTML**. Copia solo lo que va dentro de `content="…"` y ponlo en Railway como variable `GOOGLE_VERIFICACION`. Espera a que se actualice y pulsa *Verificar*.
3. En *Sitemaps*, envía `sitemap.xml`.
4. En *Inspección de URLs*, pega la dirección de la portada y pulsa *Solicitar indexación*.

Suele tardar entre unos días y unas semanas. Buscar «PokeArcade» será lo fácil; salir con «juegos de Pokémon» es muy difícil, porque compites con webs enormes. Ayudan los enlaces desde otros sitios: Reddit, Discord, TikTok, tu GitHub o un streamer jugándola.

Un dominio propio también ayuda, y más vale ponerlo desde el principio: si cambias de dirección, Google tiene que volver a aprendérsela. Mejor que no lleve «pokemon», que es una marca registrada.

## Antes de abrirla al público

- **El acuerdo de datos de Railway.** Se pide en [railway.com/legal/dpa](https://railway.com/legal/dpa) y hay que firmarlo.
- **Los días de los registros.** `legal.html` dice «entre 3 y 30, según el plan». En Hobby son 7: cámbialo cuando elijas.
- **Las copias de seguridad.** Si activas las del paso 9, dilo en `legal.html`: guardan también las cuentas borradas durante esos días.

## Todas las variables

| Variable | Para qué |
|---|---|
| `POKETOWER_SAL` | Semilla secreta de los retos diarios |
| `RAILWAY_RUN_UID` | `0`, para poder escribir en el disco de Railway |
| `GOOGLE_VERIFICACION` | El código de Google Search Console |
| `POKEARCADE_URL` | La dirección pública, solo con dominio propio |
| `POKEARCADE_ADMIN` | Cuentas que ven las estadísticas, separadas por comas. Por defecto, `Yoaro48` |
| `POKETOWER_DB`, `FORWARDED_ALLOW_IPS` | Ya las pone el `Dockerfile` |
| `PORT`, `RAILWAY_PUBLIC_DOMAIN` | Las pone Railway |

## Otras opciones

Precios de diciembre de 2026, sin impuestos.

| Opción | Precio al mes | A favor | En contra |
|---|---|---|---|
| **[Fly.io](ALOJAMIENTO-FLY.md)** | 0 $ si gastas menos de 5 $ | Gratis, y la web se cierra sola antes de llegar | Se maneja desde la terminal |
| **[Render](https://render.com/pricing)** | 7 $ + 0,25 $ por GB de disco | Precio fijo | El gratuito se duerme y no tiene disco |
| **VPS, por ejemplo [Hetzner](https://www.hetzner.com/cloud/cost-optimized)** | unos 6 € | Mucha más máquina; caben otros proyectos | Las actualizaciones, el HTTPS y las copias corren de tu cuenta |
| **Tu PC + Cloudflare Tunnel** | gratis | Ideal para enseñarla a unos amigos | Solo funciona con tu PC encendido |

No sirven GitHub Pages, Netlify ni Vercel: las salas necesitan un proceso de Python siempre encendido.

## De dónde salen los datos

Documentación de Railway, leída el 24 de diciembre de 2026: [planes y precios](https://docs.railway.com/pricing/plans), [plan gratuito](https://docs.railway.com/reference/pricing/free-trial), [límites de gasto](https://docs.railway.com/reference/usage-limits), [discos](https://docs.railway.com/volumes/reference), [copias](https://docs.railway.com/volumes/backups), [dominios](https://docs.railway.com/networking/domains/working-with-domains), [regiones](https://docs.railway.com/deployments/regions) y [despliegue desde GitHub](https://docs.railway.com/deployments/github-autodeploys). De Google: [cuánto tarda](https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl).
