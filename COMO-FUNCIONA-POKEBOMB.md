# Cómo funciona PokeBomb

Explicado partiendo de que ya entiendes la Subasta. Solo cubre el modo bomba, no Rareza.

Los números de línea son los de hoy (23/12/2026). Si el código cambia, busca por el nombre de la función.

## 1. Lo que ya sabes de la Subasta y aquí es igual

- Cada navegador abre un **WebSocket**: una conexión que se queda abierta, por la que los dos lados pueden hablar cuando quieran.
- **El servidor manda.** Guarda la sala, lleva el tiempo y decide qué vale. El navegador solo envía lo que haces y dibuja lo que le dicen.
- Cuando cambia algo, el servidor envía a todos un mensaje `estado`: una foto de la sala entera. El navegador la guarda y redibuja.
- La partida es una función con un bucle que corre en segundo plano en el servidor (`lanzar_partida`).

Todo eso está en `comun/salas.py` (servidor) y `assets/sala.js` (navegador), y lo comparten todos los juegos con salas.

Lo que cambia es el ritmo:

| | Subasta | PokeBomb |
|---|---|---|
| Quién puede actuar | Los dos jugadores a la vez | Solo quien tiene la bomba |
| El tiempo que queda | Se ve | Es secreto |
| Qué se envía mientras juegas | Pujas sueltas | También **cada cambio en lo que escribes** |

## 2. Cómo ves lo que escribe tu rival

Es más simple de lo que parece. **No se envía una letra: se envía todo lo que hay escrito en la caja, una y otra vez.**

Ana tiene la bomba, la sílaba es «us» y escribe «Dustox». Estos son los mensajes que recibió Luis en una partida de prueba:

```text
{"t": "escribiendo", "jugador": "ANA", "texto": "D"}
{"t": "escribiendo", "jugador": "ANA", "texto": "Du"}
{"t": "escribiendo", "jugador": "ANA", "texto": "Dus"}
{"t": "escribiendo", "jugador": "ANA", "texto": "Dust"}
{"t": "escribiendo", "jugador": "ANA", "texto": "Dusto"}
{"t": "escribiendo", "jugador": "ANA", "texto": "Dustox"}
```

El navegador de Luis borra lo que había sobre Ana y pone el texto nuevo. Como pasa varias veces por segundo, parece que las letras aparecen una a una. Es como un vídeo: imágenes completas muy seguidas.

### El viaje de una tecla

```text
  NAVEGADOR DE ANA              SERVIDOR                 NAVEGADOR DE LUIS

  1. pulsa una tecla
     └ lo pinta ya
       en su pantalla
  2. envía el texto  ───────►  3. ¿tiene Ana la bomba?
                                  no → lo ignora
                                  sí → lo reenvía  ───►  4. busca el asiento de Ana
                                       a los demás          y cambia su texto
```

**Pasos 1 y 2. Ana escribe** ([bomb.html:952](bomb.html:952))

```js
$('palabra').addEventListener('input', e => {
    pintarEscribiendo(pid, e.target.value);              // 1. lo pinta en su propia pantalla
    if (escribiendoPendiente) return;                    // ya hay un envío apuntado
    const falta = Math.max(0, enviarEscribiendoT + 70 - Date.now());
    if (falta) escribiendoPendiente = setTimeout(enviarEscribiendo, falta);   // aún no toca: luego
    else enviarEscribiendo();                            // 2. lo envía ya
});

function enviarEscribiendo() {
    olvidarPendiente();
    enviarEscribiendoT = Date.now();
    enviar({ t: 'escribiendo', texto: $('palabra').value });   // lo que haya ahora en la caja
}
```

- El evento `input` salta cada vez que cambia la caja: al escribir, al borrar o al pegar.
- `$('palabra').value` es el **texto completo** de la caja, no la última tecla.
- Ana se ve a sí misma al instante, porque su navegador no espera al servidor.
- Hay un **freno**: como mucho un envío cada 70 ms, para no mandar demasiados mensajes si alguien teclea muy rápido (ver más abajo).

**Paso 3. El servidor lo reenvía** ([juegos/pokebomb.py:556](juegos/pokebomb.py:556))

```python
elif t == "escribiendo" and sala.portador == j.id:
    j.escribiendo = str(msg.get("texto", ""))[:30]
    await sala.difundir({"t": "escribiendo", "jugador": j.id, "texto": j.escribiendo}, excepto=j.id)
```

- `sala.portador == j.id`: solo cuenta si tienes la bomba. En la prueba, Luis envió un texto sin ser su turno y a Ana no le llegó nada.
- `[:30]`: corta a 30 letras, para que nadie mande un texto enorme.
- `difundir` es «envíaselo a todos». `excepto=j.id` se salta a Ana, que ya lo ha pintado.
- Aquí **no se comprueba si el Pokémon existe**. El servidor solo hace de cartero.

**Paso 4. Luis lo dibuja** ([bomb.html:790](bomb.html:790) y [bomb.html:947](bomb.html:947))

```js
case 'escribiendo': return pintarEscribiendo(m.jugador, m.texto);

function pintarEscribiendo(id, texto) {
    const a = $('arena').querySelector(`.asiento[data-id="${CSS.escape(id)}"] .escribe`);
    if (a) a.innerHTML = resaltar(texto, sala?.silaba);
}
```

- Cada jugador de la mesa es un `.asiento` con su `data-id`. Dentro hay un hueco vacío, `.escribe`, para el texto.
- Se busca el asiento de Ana y se **sustituye** todo su texto.
- `resaltar()` lo pasa a mayúsculas y marca la sílaba si ya aparece: D**US**TOX.

### Por qué se envía el texto entero

Si se enviaran teclas sueltas, habría que tratar aparte borrar, pegar o escribir en medio de la palabra. Y si se saltara una, el rival vería mal todo lo siguiente. Con el texto entero, cada mensaje corrige al anterior.

### Por qué no se usa `estado`

`estado` lleva la sala entera y hace redibujar toda la mesa. Para cambiar una palabra varias veces por segundo es mejor un mensaje pequeño que solo toca un hueco.

### El freno de 70 ms

Si Ana teclea muy rápido, no se envía cada tecla. La que llega demasiado pronto deja **apuntado un envío** para cuando se cumplan los 70 ms, y ese envío manda lo que haya en la caja en ese momento. En una prueba, tecleando cada 40 ms, al rival le llegó:

```text
P  →  Pi  →  Pika  →  Pikac  →  Pikachu
```

Se salta algún paso, que casi no se nota, pero **el texto final siempre llega**. Al pulsar Enter o cambiar el turno, `olvidarPendiente()` cancela el envío apuntado, para que no llegue tarde.

## 3. Escribir y responder son cosas distintas

Al pulsar Enter salen dos mensajes ([bomb.html:968](bomb.html:968)):

```js
enviar({ t: 'escribiendo', texto });   // para que los demás vean la palabra completa
enviar({ t: 'palabra', texto });       // «esta es mi respuesta»
```

Solo `palabra` cuenta como respuesta. La revisa `intentar_palabra()` ([juegos/pokebomb.py:255](juegos/pokebomb.py:255)) en este orden:

1. ¿Tienes la bomba y no ha explotado todavía? Si no, se ignora.
2. ¿Existe ese Pokémon? Se perdona una letra mal si está claro cuál querías.
3. ¿Contiene la sílaba?
4. ¿Se ha usado ya en esta partida?

Si algo falla, todos reciben `fallo` con el motivo y **puedes volver a intentarlo**. La bomba sigue corriendo.

Si vale, el servidor apunta el Pokémon como usado y suma sus letras a las tuyas. Si con esas completas todas las del panel, ganas una vida (máximo 3) y empiezas de nuevo a reunirlas. Después envía `acierto` y avisa al bucle de que el turno está resuelto.

## 4. El corazón del juego: esperar una respuesta o una explosión

Esta es la otra parte difícil. Está en `bucle_bomba()` ([juegos/pokebomb.py:200](juegos/pokebomb.py:200)) y, simplificada, es así:

```python
while not sala.partida_acabada():
    sala.turno_resuelto = asyncio.Event()       # un timbre nuevo, sin tocar
    await sala.difundir_estado()                # todos ven quién tiene la bomba y la sílaba
    try:
        await asyncio.wait_for(sala.turno_resuelto.wait(), timeout=lo_que_queda_de_mecha)
        # han tocado el timbre: respuesta correcta
        # → la bomba pasa al siguiente, con otra sílaba
    except asyncio.TimeoutError:
        # nadie lo tocó a tiempo: ¡BUM!
        # → quien tenía la bomba pierde una vida
```

Piensa en `asyncio.Event()` como un **timbre**, y en `wait_for` como «espera a que suene, pero solo hasta esta hora».

- El bucle se queda parado en esa línea, sin bloquear el servidor: los mensajes siguen entrando.
- Quien toca el timbre es `intentar_palabra()`, con `sala.turno_resuelto.set()`, cuando la respuesta vale.

Es la misma idea que `esperar()` en la Subasta. Allí el timbre suena al pujar, pasar o colocar.

### La mecha

- Cada bomba nueva dura entre 10 y 28 segundos, al azar.
- **Al acertar, la mecha no se reinicia.** La misma bomba pasa al siguiente con el tiempo que quede.
- Para que sea justo, cada turno tiene un mínimo de 5 segundos aunque quede menos.
- Cada acierto acorta un 3 % las bombas siguientes, hasta quedarse en el 40 %. El mínimo por turno también baja, hasta 2,5 segundos.
- El servidor **no envía** cuándo va a explotar. No se puede mirar con las herramientas del navegador.

### Cuando explota

1. Se cierra el turno, para que una respuesta tardía no cuente.
2. Quien tenía la bomba pierde una vida. Sin vidas, queda fuera.
3. Todos reciben `explosion` (sonido y destello) y un `estado` nuevo.
4. Hay 2 segundos de pausa.
5. Empieza una bomba nueva con el siguiente jugador. Si quedan Pokémon posibles, le toca **la misma sílaba**; si también le explota, cambia.

La partida acaba cuando queda uno vivo. A solas, la bomba vuelve siempre a ti y juegas hasta quedarte sin vidas.

## 5. Un turno completo

Así fue la partida de prueba, desde el lado de Luis (los `estado`, resumidos):

```text
escribiendo  ANA  "D" … "Dustox"            ve cómo escribe Ana
acierto      ANA  Dustox                    vale: contiene «us»
estado       bomba: LUIS   sílaba: ha       ahora le toca a él

  … Luis no contesta …

explosion    LUIS                           ¡BUM!
estado       bomba: LUIS   explotada: sí    pierde una vida
  (2 segundos)
estado       bomba: ANA    sílaba: ha       misma sílaba para Ana
```

## 6. Los mensajes

| Mensaje | Dirección | Para qué |
|---|---|---|
| `empezar` | navegador → servidor | El anfitrión arranca la partida |
| `escribiendo` | en los dos sentidos | Enseñar lo que se teclea |
| `palabra` | navegador → servidor | Responder |
| `estado` | servidor → todos | La foto completa de la sala |
| `acierto` / `fallo` | servidor → todos | Resultado de una respuesta |
| `explosion` | servidor → todos | Lanzar el sonido y la animación |

En el navegador entran todos por `recibir(m)` ([assets/sala.js:146](assets/sala.js:146)), que se ocupa de los que comparten todas las salas (`estado`, `ir`, `error`…) y pasa el resto a `alMensaje(m)` ([bomb.html:790](bomb.html:790)).

## 7. Míralo tú

1. Abre PokeBomb, crea una sala y entra en ella desde **una ventana de incógnito**, para ser otro jugador.
2. En una de las ventanas pulsa F12, ve a **Red** (Network) y filtra por **WS**. Si no sale nada, recarga la página.
3. Haz clic en la conexión que contiene `/ws/pokebomb/` y abre **Mensajes** (Messages).
4. Empieza la partida y escribe en la ventana que tenga la bomba. Verás llegar los `escribiendo` a la otra.

Para leer el código, sigue este orden: `alMensaje` y `pintarEscribiendo` en `bomb.html`; después `ws_sala`, `intentar_palabra` y `bucle_bomba` en `juegos/pokebomb.py`.
