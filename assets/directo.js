// Lo común a los juegos con el chat de Twitch (streamer.html, rareza-chat.html y ultimo.html): leer el chat,
// pantalla limpia para OBS, ajustar el alto en el móvil y los pitidos.
// La página tiene que definir recibirMensaje(usuario, nombre, texto) y, si ofrece el chat de prueba,
// mensajeDePrueba() con lo que escribiría un espectador inventado. También los elementos #conexion y #conexion-texto.

// ---------- Chat de Twitch ----------
// Se entra como invitado (justinfan…), que solo puede leer: no hace falta cuenta ni clave.
const Chat = {
    ws: null, canal: '', cola: [], intentos: 0, cerrado: true, dentro: false, alEntrar: null, pruebaT: null,
    conectar(canal) {
        this.cerrar();
        this.canal = canal; this.cerrado = false; this.cola = []; this.intentos = 0;
        return new Promise((bien, mal) => {
            const limite = setTimeout(() => { this.alEntrar = null; this.cerrar(); mal(new Error('No encontramos ese canal en Twitch')); }, 9000);
            this.alEntrar = () => { clearTimeout(limite); this.alEntrar = null; bien(); };
            this.abrir();
        });
    },
    abrir() {
        estadoChat('', 'Conectando…');
        const ws = this.ws = new WebSocket('wss://irc-ws.chat.twitch.tv:443');
        ws.onopen = () => {
            ws.send('CAP REQ :twitch.tv/tags twitch.tv/commands');
            ws.send(`NICK justinfan${10000 + Math.floor(Math.random() * 80000)}`);
            ws.send(`JOIN #${this.canal}`);
        };
        ws.onmessage = e => e.data.split('\r\n').forEach(l => l && this.linea(l));
        ws.onclose = () => {
            if (this.ws !== ws || this.cerrado) return;
            this.dentro = false;
            estadoChat('caido', 'Chat desconectado, reconectando…');
            setTimeout(() => { if (!this.cerrado) this.abrir(); }, Math.min(15000, 1000 * 2 ** this.intentos++));
        };
    },
    linea(l) {
        if (l.startsWith('PING')) return this.ws.send(l.replace('PING', 'PONG'));
        if (/ RECONNECT\b/.test(l.split(' :')[0])) return this.ws.close();
        // ROOMSTATE solo llega si el canal existe.
        if (/ ROOMSTATE #/.test(l)) {
            this.dentro = true; this.intentos = 0;
            estadoChat('conectado', `Chat de ${this.canal}`);
            this.alEntrar?.();
            return;
        }
        const m = l.match(/^(?:@(\S+) )?:([^!\s]+)!\S+ PRIVMSG #\S+ :(.*)$/);
        if (!m || BOTS.has(m[2])) return;
        const etiquetas = Object.fromEntries((m[1] || '').split(';').map(t => t.split('=')));
        // Un «/me» llega envuelto en \x01ACTION …\x01, y algunas extensiones añaden un carácter invisible para
        // poder repetir el mismo mensaje.
        const texto = m[3].replace(/^\x01ACTION (.*)\x01$/, '$1').replace(/[\u034f\u200b-\u200f\u2060\ufeff\u{e0000}-\u{e007f}]/gu, '').trim();
        if (texto) recibirMensaje(m[2], etiquetas['display-name'] || m[2], texto);
    },
    // Chat de mentira, para probar el juego sin estar en directo.
    simular(gente = 25, cadaMs = 350) {
        this.cerrar();
        this.cerrado = false; this.dentro = true; this.cola = [];
        estadoChat('conectado', 'Chat de prueba');
        const nombres = Array.from({ length: gente }, (_, i) => `${NOMBRES_PRUEBA[i % NOMBRES_PRUEBA.length]}${i >= NOMBRES_PRUEBA.length ? i : ''}`);
        this.pruebaT = setInterval(() => {
            const n = nombres[Math.floor(Math.random() * nombres.length)], texto = mensajeDePrueba();
            if (texto) recibirMensaje(n.toLowerCase(), n, texto);
        }, cadaMs);
    },
    cerrar() {
        clearInterval(this.pruebaT);
        this.cerrado = true; this.dentro = false; this.ws?.close(); this.ws = null;
    },
};
const BOTS = new Set(['nightbot', 'streamelements', 'streamlabs', 'moobot', 'fossabot', 'wizebot', 'sery_bot', 'botrixoficial', 'soundalerts', 'kofistreambot']);
const NOMBRES_PRUEBA = ['Brock_dev', 'mistyfan', 'Gary04', 'profe_oak', 'jessieyjames', 'Meowth_ES', 'Lance99', 'cynthia_gg', 'RedMudo', 'azulinares',
    'N_armonia', 'Leon_invicto', 'SableyeTV', 'pikaluz', 'TanqueSnorlax', 'evoli8', 'Nurse_Joy_', 'agente_jenny', 'RayquazaVerde', 'gengarcito',
    'MagikarpDios', 'toto_dile', 'abra_kadabra', 'dittoOtraVez', 'psyduckface'];
function estadoChat(clase, texto) { $('conexion').className = `chip ${clase}`; $('conexion-texto').textContent = texto; }

// «https://twitch.tv/Canal?x», «@canal» o «canal» → «canal». Vacío si no puede ser un canal.
function nombreCanal(texto) {
    const c = texto.trim().toLowerCase().replace(/^(https?:\/\/)?(www\.)?twitch\.tv\//, '').replace(/^@/, '').split(/[/?]/)[0];
    return /^[a-z0-9_]{3,25}$/.test(c) ? c : '';
}
// El canal se recuerda entre los tres juegos.
function canalGuardado() {
    try { return JSON.parse(localStorage.getItem('streamer_ajustes') || '{}').canal || ''; } catch (e) { return ''; }
}
function guardarCanal(canal) {
    let a = {};
    try { a = JSON.parse(localStorage.getItem('streamer_ajustes') || '{}'); } catch (e) { /* ajustes rotos: se rehacen */ }
    localStorage.setItem('streamer_ajustes', JSON.stringify({ ...a, canal }));
}

function pantallaLimpia() {
    const si = document.body.classList.toggle('limpia');
    $('btn-limpia').textContent = si ? 'Ver menús' : 'Pantalla limpia';
}

// Con el teclado del móvil abierto se usa el alto realmente visible (en iOS tapa la página sin encogerla)
// y `bajo` esconde lo que no hace falta para jugar.
function ajustarAlto() {
    const vv = window.visualViewport, alto = vv ? vv.height : innerHeight;
    if (vv && vv.scale > 1.01) return;   // zoom con los dedos: no recolocar
    const teclado = innerHeight - alto > 120;
    if (teclado) document.body.style.setProperty('--alto-visible', `${alto}px`);
    else document.body.style.removeProperty('--alto-visible');
    document.body.classList.toggle('bajo', alto < 560);
    if (teclado && document.body.classList.contains('jugando')) scrollTo(0, 0);
}
document.addEventListener('DOMContentLoaded', () => {
    (window.visualViewport || window).addEventListener('resize', ajustarAlto);
    ajustarAlto();
});

// Pitidos cortos, sin archivos de sonido.
const Sonidos = {
    tono(notas, paso = 0.11) {
        try {
            const c = this.c ||= new AudioContext();
            notas.forEach((f, i) => {
                const o = c.createOscillator(), g = c.createGain(), t = c.currentTime + i * paso;
                o.type = 'square'; o.frequency.value = f;
                g.gain.setValueAtTime(0.05, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.16);
                o.connect(g).connect(c.destination); o.start(t); o.stop(t + 0.17);
            });
        } catch (e) { /* sin audio */ }
    },
    bien() { this.tono([660, 880, 1320]); },
    mal() { this.tono([300, 220]); },
    golpe(fuerte) { this.tono(fuerte ? [220, 160, 440] : [180], 0.05); },
    tera() { this.tono([520, 660, 780, 1040, 1560], 0.07); },
};

// ---------- Preparación ----------
// Botones de una sola opción: OPCIONES = { campo: [[valor, texto, icono?], …] } en los contenedores #op-campo.
function pintarElecciones(OPCIONES, aj, alCambiar) {
    for (const [campo, lista] of Object.entries(OPCIONES)) {
        const caja = $(`op-${campo}`);
        caja.innerHTML = lista.map(([v, t, ic]) => `<button type="button" class="opcion" aria-pressed="${aj[campo] === v}">${ic ? icono(ic) + ' ' : ''}${t}</button>`).join('');
        [...caja.children].forEach((b, i) => { b.onclick = () => { aj[campo] = lista[i][0]; pintarElecciones(OPCIONES, aj, alCambiar); alCambiar?.(); }; });
    }
}
const filasVacias = texto => `<li class="vacio">${texto}</li>`;

// ---------- Listas de la derecha ----------
/** Los del chat en esta ronda: los 3 primeros con sus puntos y el resto debajo, sin puntos.
    `detalle(x)` es lo que va junto al nombre; `total`, cuántos son si no han llegado todos. */
function filasRonda(lista, detalle, total = lista.length) {
    const filas = lista.map((x, i) => `<li class="${x.puntos ? '' : 'sin'}">${x.puntos ? puesto(i) : ''}<span class="n">${escapeHTML(x.nombre)}</span>${detalle(x)}${x.puntos ? `<span class="pts">+${x.puntos}</span>` : ''}</li>`);
    if (total > lista.length) filas.push(`<li class="sin"><span>y ${total - lista.length} más</span></li>`);
    return filas.join('');
}
const filasRanking = lista => lista.map((x, i) =>
    `<li>${puesto(i)}<span class="n">${escapeHTML(x.nombre)}</span><span class="pts">${x.puntos}</span></li>`).join('');
function pintarRanking(st) {
    $('ranking').innerHTML = filasRanking(st.ranking) || filasVacias('Aquí saldrán los que más puntos lleven.');
    $('participantes').textContent = st.participantes === 1 ? '1 persona del chat jugando' : `${st.participantes} personas del chat jugando`;
}
