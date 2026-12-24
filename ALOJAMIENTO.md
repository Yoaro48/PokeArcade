# Publicar PokeArcade en Fly.io

Nada está publicado todavía. Decidido el 23 de diciembre de 2026: **Fly.io, con su [plan gratuito](https://fly.io/docs/about/free-plan/)**. La configuración está en `fly.toml` y la imagen se construye con el `Dockerfile`.

## Por qué ahí

- **Un proceso de Python siempre encendido.** Las salas y las partidas viven en memoria y usan WebSockets, así que no sirven GitHub Pages, Netlify ni Vercel, ni los planes que apagan el servidor cuando nadie entra.
- **Un solo proceso.** Con dos copias, la mitad de tus amigos no encontraría la sala. Por eso se despliega siempre con `--ha=false`: Fly.io crea dos máquinas por defecto.
- **Un disco que no se borra** para la base de datos (cuentas, rachas y récords), con copia diaria que se guarda 30 días.
- **Poca máquina.** Probado con los recortes de la gratuita (256 MB y un 6,25 % de procesador): 48 jugadores simulados a la vez van fluidos y con 100 ya va a tirones, aunque no se cae nadie. En ratos cortos aguanta más, porque Fly.io guarda reserva para los picos.

## Cuánto cuesta

| | Al mes |
|---|---|
| Máquina de 256 MB en París, siempre encendida | 2,57 $ |
| Disco de 1 GB | 0,15 $ |
| Tráfico | 0,026 $ por GB en Europa y Norteamérica, 0,055 $ en Sudamérica y Asia, 0,17 $ en África e India |

Con 100 personas jugando 3 horas al día salen unos 10 GB, menos de 0,30 $. Todo lo que quede por debajo de **5 $** es gratis, pero hace falta poner una tarjeta.

Lo que hay que evitar es pasarse: Fly.io no para nada al llegar a 5 $, sino que [cobra el mes entero desde el primer céntimo](https://fly.io/docs/about/free-plan/).

## El tope: la web se para sola

La máquina y el disco cuestan siempre lo mismo, así que lo único que puede disparar la factura es el tráfico. `comun/gasto.py` lo cuenta, lo pasa a dólares y lo suma a la parte fija:

1. **Al llegar a 4,50 $ la web se cierra.** Las salas abiertas reciben un aviso y quien entre ve `cerrada.html`. La cuenta se guarda en la base de datos, así que reiniciar no la pone a cero.
2. **El día 1 se abre sola**, a las 00:00 UTC (la 1:00 o las 2:00 en España).
3. **Si la siguen atacando ya cerrada**, a los 4,75 $ el servidor se apaga del todo. Se enciende a mano, a partir del día 1, con `fly machine start`.

Cuenta siempre un poco de más: en las pruebas, entre un 5 % y un 50 % sobre el tráfico real. Prefiere cerrar antes de tiempo que cobrarte.

Para abrirla antes o cambiar el límite, edita `LIMITE_DOLARES` en `fly.toml` y vuelve a desplegar. A partir de 5 $ se paga el mes entero.

Lo que no puede hacer:

- Solo cuenta PokeArcade. Otra aplicación en la misma cuenta de Fly.io gastaría de los mismos 5 $.
- No ve el tráfico que Fly.io corte antes de llegar al servidor. Si un ataque te dejara una factura, [Fly.io se ofrece a hablar de la devolución](https://fly.io/docs/about/billing/).
- Si está cerrada más de un día, se cortan las rachas diarias de todo el mundo.

## Los correos

Son dos avisos distintos y ninguno necesita la contraseña de tu Gmail:

- **Que te acercas al límite**, de Fly.io. En su panel, *Billing* → *Spend Alert*, pon `4`. Escribe al correo de tu cuenta al llegar a 3,60 $ y a 4 $.
- **Que la web se ha parado, y que ha vuelto**, de [UptimeRobot](https://uptimerobot.com/pricing/) (gratis y sin tarjeta). Crea un monitor *HTTP(s)* con la dirección de la portada; no uses `/salud`, que contesta siempre. Mira cada 5 minutos y también avisa si se cae por otro motivo.

El segundo hace falta porque el de Fly.io solo mira el gasto real: si la web se cierra a mitad de mes, aún no habrá llegado a 3,60 $ y no escribiría.

## El día del despliegue

Desde PowerShell, en la carpeta del proyecto. No hace falta subir nada a GitHub.

1. Instala el programa de Fly.io y vuelve a abrir la terminal:
   ```powershell
   powershell -Command "iwr https://fly.io/install.ps1 -useb | iex"
   ```
2. Crea la cuenta con tu Gmail y añade la tarjeta en *Billing*:
   ```powershell
   fly auth signup
   ```
3. Reserva el nombre. Si está cogido, elige otro y cámbialo también en la primera línea de `fly.toml`:
   ```powershell
   fly apps create pokearcade
   ```
4. Pon la semilla secreta de los retos diarios. **No te la saltes**: la que viene por defecto está en el código, y con ella se puede calcular la solución de cualquier día. Tampoco la cambies después, porque cambiaría el reto del día.
   ```powershell
   fly secrets set "POKETOWER_SAL=$(.venv\Scripts\python -c 'import secrets; print(secrets.token_hex(32))')"
   ```
5. Despliega. La primera vez crea también el disco:
   ```powershell
   fly deploy --ha=false
   ```
6. **Registra tu cuenta de admin antes de dar la dirección a nadie.** La base de datos empieza vacía, y quien registre primero ese nombre se queda con el permiso.
   ```powershell
   fly apps open
   ```
7. Pon los dos avisos por correo y pruébalos: `fly machine stop`, espera a que llegue el de UptimeRobot y `fly machine start`.
8. Entra con dos dispositivos, crea una sala y prueba un juego de Twitch con tu canal.

Para actualizar la web se repite el paso 5. Se cortan las partidas en curso, así que mejor a una hora tranquila.

## Variables de entorno

| Variable | Para qué | Dónde está |
|---|---|---|
| `LIMITE_DOLARES` | Lo que puede costar el mes antes de cerrar la web. Sin ella no hay tope | `fly.toml` |
| `GASTO_FIJO` | Lo que se van a llevar la máquina y el disco. Cámbialo si cambias alguno | `fly.toml` |
| `POKETOWER_SAL` | Semilla secreta de los retos diarios | `fly secrets` (paso 4) |
| `POKEARCADE_ADMIN` | Cuentas que ven las estadísticas, separadas por comas | Por defecto, `Yoaro48` |
| `POKEARCADE_URL` | Dirección pública, para la imagen que sale al compartir el enlace | Solo si pones un dominio propio |
| `POKETOWER_DB` | Dónde está la base de datos | `Dockerfile`: `/datos/usuarios.db` |
| `PORT` | Puerto | `Dockerfile`: 8000 |
| `FORWARDED_ALLOW_IPS` | De qué proxy se fía para saber la IP de cada visitante | `Dockerfile`: `*`. Vale si el servidor solo es accesible a través del proxy |

## Si algún día no encaja

Precios de diciembre de 2026, sin impuestos.

| Opción | Precio al mes | A favor | En contra |
|---|---|---|---|
| **[Railway](https://docs.railway.com/pricing/plans)** (Hobby) | desde 5 $ | Todo se hace desde su web | No hay parte gratuita que sirva: ese plan se duerme |
| **[Render](https://render.com/pricing)** | 7 $ + 0,25 $ por GB de disco | Precio fijo | El gratuito se duerme y no tiene disco |
| **VPS, por ejemplo [Hetzner](https://www.hetzner.com/cloud/cost-optimized)** | unos 6 € | Mucha más máquina; caben otros proyectos | Las actualizaciones, el HTTPS y las copias corren de tu cuenta |
| **Tu PC + Cloudflare Tunnel** | gratis | Ideal para enseñarla a unos amigos | Solo funciona con tu PC encendido |

Si cambias de sitio, quita `LIMITE_DOLARES`: los precios de `comun/gasto.py` son los de Fly.io.

## A tener en cuenta

- La imagen está construida y probada con Docker en este PC. En Fly.io todavía no se ha desplegado.
- Las imágenes de los Pokémon y las fuentes se cargan de GitHub (PokeAPI) y de Google. Con mucho tráfico, lo suyo sería servir las imágenes desde el propio alojamiento, pero contarían para el tope.
- La web guarda cuentas y un identificador anónimo por visitante, así que antes de abrirla al público le hace falta una página de privacidad.
