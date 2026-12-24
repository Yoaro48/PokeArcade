/* Lo común de los juegos con sala: PokeBomb, Rareza, ¡Mentiroso!, Subasta y Tres en raya. Es la pareja de comun/salas.py.
 *
 * Pone la conexión, tu perfil de la portada, la sala de espera (la misma para todos, con el selector de modo) y los
 * botones del final. Cada página llama una vez a montarSala() y aporta solo lo suyo:
 *
 *     montarSala({
 *         ruta: 'mentiroso',            // crea en /mentiroso/salas y conecta con /ws/mentiroso/XXXX
 *         juego: () => 'mentiroso',     // cuál de JUEGOS_SALA se está jugando
 *         alEstado() {},                // ha llegado el estado de la sala (ya está en `sala`)
 *         alMensaje(m) {},              // los demás mensajes del juego
 *         alSalir() {},                 // ya no estás en ninguna sala: enseña la portada
 *         // opcionales
 *         ajustes() {},                 // pone al día los ajustes propios (#ajustes-juego, dentro de #sala)
 *         rotulo: () => ({ titulo, lema }),   // si cambian según los ajustes
 *         cambiarAqui: clave => false,  // true si ese modo se juega en esta misma página
 *         datosSala: () => ({}),        // lo que se manda al crear la sala
 *         consulta: () => '',           // lo que lleva la dirección de la portada
 *     });
 *
 * En el HTML: #perfil (portada), #sala (sala de espera), #auth-section y #btn-salir-sala (barra de arriba).
 */
const JUEGOS_SALA = {
    bomb: { nombre: 'Bomba', titulo: 'PokeBomb', icono: 'bomba', color: '#e2574c', min: 1, max: 10, lema: 'Escribe un Pokémon con esas letras antes de que explote.' },
    rareza: { nombre: 'Rareza', titulo: 'Rareza', icono: 'lupa', color: '#8f86e6', min: 1, max: 10, lema: 'Cuanto más rara sea tu respuesta, más puntos.' },
    mentiroso: { nombre: 'Mentiroso', titulo: '¡Mentiroso!', icono: 'bocadillo', color: '#f0839f', min: 2, max: 8, lema: 'Di cuántos sabes nombrar o llama mentiroso al anterior.' },
    subasta: { nombre: 'Subasta', titulo: 'La Subasta', icono: 'martillo', color: '#f5c542', min: 2, max: 2, lema: 'Puja por los Pokémon y gana el combate de stats.' },
    raya: { nombre: 'Tres en raya', titulo: 'Tres en raya', icono: 'raya', color: '#a4cf4a', min: 2, max: 2, lema: 'Nombra un Pokémon que cumpla las dos condiciones y quédate la casilla.' },
};

let pid = null;              // quién eres en esta sala: lo dice el servidor al conectar

let paginaSala = null;       // lo que la página le pasó a montarSala()
let ws = null, sala = null;  // la conexión y el último estado recibido
let codigoSala = null, reintentos = 0, cerrandoAdrede = false;

const yo = () => sala?.jugadores.find(j => j.id === pid);
const soyAnfitrion = () => sala?.anfitrion === pid;

function montarSala(pagina) {
    paginaSala = pagina;
    document.body.insertAdjacentHTML('beforeend', '<div class="conexion chip hidden" id="conexion"><i class="ic ic-enchufe"></i> Reconectando…</div>');
    pintarAuth($('auth-section'));
    montarPerfil();
    montarEspera();
}

// ---------- Portada: tu Pokémon y tu nombre ----------
function montarPerfil() {
    $('perfil').innerHTML = `
        <div class="avatar-wrap">
            <button class="avatar-btn marco-retrato" onclick="abrirSelectorAvatar()" title="Elegir tu Pokémon"><span id="avatar-retrato"></span></button>
            <button class="reroll" onclick="Avatar.set(1 + Math.floor(Math.random() * MAX_POKEMON))" title="Pokémon al azar" aria-label="Pokémon al azar"><i class="ic ic-dado"></i></button>
        </div>
        <div id="avatar-nombre" data-notr></div>
        <div class="field">
            <label for="nombre">Tu nombre</label>
            <input class="input" id="nombre" maxlength="16" placeholder="Entrenador" autocomplete="nickname">
        </div>
        <div class="muted ayuda-perfil">Toca el retrato para elegir tu Pokémon, o <i class="ic ic-dado"></i> para uno al azar.</div>`;
    $('nombre').value = localStorage.getItem('pb_nombre') || Auth.user || '';
    Auth.onChange(() => { if (!$('nombre').value) $('nombre').value = Auth.user || ''; });
    const pintar = () => {
        $('avatar-retrato').innerHTML = retratoHTML(Avatar.id, 'Happy');
        $('avatar-nombre').textContent = listaPokedex?.find(p => p.id === Avatar.id)?.name || '';
    };
    pintar();
    api('/pokebomb/pokedex').then(l => { listaPokedex = l; pintar(); }).catch(() => {});
    Avatar.onChange(id => {
        pintar();
        if (['lobby', 'fin'].includes(sala?.estado)) enviar({ t: 'avatar', avatar: id });   // en partida no se cambia de cara
    });
}
function nombreJugador() {
    const n = $('nombre').value.trim() || Auth.user || 'Entrenador';
    localStorage.setItem('pb_nombre', n);
    return n;
}

// ---------- Entrar y salir ----------
async function abrirSala() {
    try {
        const r = await api(`/${paginaSala.ruta}/salas`, { method: 'POST', body: JSON.stringify(paginaSala.datosSala?.() ?? {}) });
        conectar(r.codigo);
    } catch (e) {
        // Si el servidor ha contestado, el motivo lo dice él (demasiadas salas, tope del mes…).
        toast(e.status ? e.message : 'No se pudo crear la sala. ¿Está el servidor encendido?', 'error');
    }
}
function unirse(codigo) {
    codigo = (codigo || '').trim().toUpperCase();
    if (!/^[A-Z]{4}$/.test(codigo)) return toast('El código tiene 4 letras', 'error');
    conectar(codigo);
}
/** Con ?sala=XXXX en la dirección (invitación, recarga o cambio de juego) se entra directamente si ya hay nombre. */
function entrarPorEnlace() {
    const codigo = new URLSearchParams(location.search).get('sala')?.toUpperCase();
    if (!codigo) return;
    $('codigo-input').value = codigo;
    if (localStorage.getItem('pb_nombre') || Auth.user || !/^[A-Z]{4}$/.test(codigo)) return unirse(codigo);
    document.querySelector('#perfil .field').insertAdjacentHTML('afterend',
        `<button class="btn primary big" id="invitacion" onclick="unirse('${codigo}')">Entrar en la sala ${codigo}</button>`);
    $('nombre').onkeydown = e => { if (e.key === 'Enter' && $('invitacion')) unirse(codigo); };
    $('nombre').focus();
}
function salirSala() {
    cerrandoAdrede = true;
    ws?.close();
    volverAlInicio();
}
function volverAlInicio() {
    codigoSala = null; sala = null; ws = null;
    $('invitacion')?.remove();
    history.replaceState(null, '', location.pathname + (paginaSala.consulta?.() ?? ''));
    $('conexion').classList.add('hidden');
    $('btn-salir-sala').classList.add('hidden');
    document.body.classList.remove('en-sala');
    paginaSala.alSalir();
}

// ---------- Conexión ----------
function conectar(codigo) {
    codigoSala = codigo;
    cerrandoAdrede = false;
    const datos = new URLSearchParams({ pid: ID_JUGADOR, nombre: nombreJugador(), avatar: Avatar.id });
    const conexion = ws = new WebSocket(`${WS_URL}/ws/${paginaSala.ruta}/${codigo}?${datos}`);
    ws.onopen = () => {
        reintentos = 0;
        $('conexion').classList.add('hidden');
        history.replaceState(null, '', `?sala=${codigo}`);
        if (Auth.token && paginaSala.ruta === 'pokebomb') enviar({ t: 'sesion', token: Auth.token });   // para los récords
    };
    ws.onmessage = e => recibir(JSON.parse(e.data));
    ws.onclose = () => {
        if (cerrandoAdrede || !codigoSala || conexion !== ws) return;
        if (reintentos++ < 8) {
            $('conexion').classList.remove('hidden');
            setTimeout(() => { if (codigoSala === codigo && conexion === ws) conectar(codigo); }, 1500);
        } else {
            toast('Se ha perdido la conexión con la sala', 'error');
            volverAlInicio();
        }
    };
}
function enviar(msg) {
    if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
}
function recibir(m) {
    if (m.t === 'tu') pid = m.id;
    else if (m.t === 'estado') {
        sala = m.sala;
        $('btn-salir-sala').classList.remove('hidden');
        document.body.classList.add('en-sala');
        paginaSala.alEstado();
        if (sessionStorage.getItem('cambio_modo')) {
            sessionStorage.removeItem('cambio_modo');
            toast(`Cambio de modo: ${JUEGOS_SALA[paginaSala.juego()].titulo}`);
        }
    } else if (m.t === 'ir') {   // el anfitrión ha cambiado de juego: todos a su página
        cerrandoAdrede = true;
        ws?.close();
        try { sessionStorage.setItem('cambio_modo', '1'); } catch (e) { /* sin almacenamiento */ }
        location.href = m.url;
    } else if (m.t === 'error') {
        if (m.fatal) return expulsado(m.msg);
        toast(m.msg, 'error');
    } else paginaSala.alMensaje(m);
}
/** El servidor no te deja en esta sala. Si es que el código es de otro juego, se va a su página. */
async function expulsado(motivo) {
    cerrandoAdrede = true;
    try {
        const { url } = await api(`/salas/${codigoSala}`);
        if (new URL(url, location).pathname !== location.pathname) return location.replace(url);
    } catch (e) { /* no existe en ningún juego */ }
    toast(motivo, 'error');
    volverAlInicio();
}

async function copiarEnlace() {
    try {
        await navigator.clipboard.writeText(`${location.origin}${location.pathname}?sala=${sala.codigo}`);
        toast('Enlace copiado. ¡Pásaselo a tus amigos!');
    } catch (e) { toast(`Código de la sala: ${sala.codigo}`); }
}

// ---------- Sala de espera ----------
function montarEspera() {
    const caja = $('sala'), propios = $('ajustes-juego');   // los ajustes del juego vienen en el HTML de la página
    caja.classList.add('panel', 'sala');
    caja.innerHTML = `
        <div class="sala-cabecera">
            <span class="sala-icono" id="sala-icono"></span>
            <div class="sala-rotulo">
                <h2 id="sala-titulo"></h2>
                <p class="muted"><span id="sala-lema"></span> <button class="enlace" onclick="openModal('ayudaModal')">Cómo se juega</button></p>
            </div>
            <div class="sala-codigo">
                <div class="rotulo">CÓDIGO DE SALA</div>
                <div class="codigo" id="sala-codigo" data-notr>----</div>
            </div>
            <button class="btn" onclick="copiarEnlace()"><i class="ic ic-enlace"></i> Copiar enlace de invitación</button>
        </div>
        <div class="rotulo">MODO DE JUEGO</div>
        <div class="sala-modos" id="sala-modos">${Object.entries(JUEGOS_SALA).map(([clave, j]) => `
            <button class="sala-modo" data-modo="${clave}" style="--c:${j.color}" onclick="cambiarModo('${clave}')">
                <span class="sala-icono">${icono(j.icono)}</span>
                <span><b>${j.nombre}</b><small data-notr><i class="ic ic-persona"></i> ${j.min === j.max ? j.max : `${j.min}–${j.max}`}</small></span>
            </button>`).join('')}
        </div>
        <div class="muted sala-nota" id="sala-nota"></div>
        <div class="rotulo" id="sala-gente"><span>ENTRENADORES</span> <span id="sala-cuantos"></span></div>
        <div class="sala-fichas" id="sala-jugadores"></div>
        <div id="sala-ajustes"></div>
        <div class="sala-empezar">
            <button class="btn primary big" id="btn-empezar" onclick="enviar({t:'empezar'})">¡Empezar!</button>
            <div class="muted" id="sala-espera"></div>
        </div>`;
    if (propios) $('sala-ajustes').append(propios);
}

function cambiarModo(clave) {
    if (clave === paginaSala.juego() || paginaSala.cambiarAqui?.(clave)) return;
    enviar({ t: 'cambiar_juego', juego: clave });
}

function pintarSala() {
    const clave = paginaSala.juego(), juego = JUEGOS_SALA[clave], host = soyAnfitrion();
    const { titulo, lema } = { ...juego, ...paginaSala.rotulo?.() };
    const dentro = sala.jugadores.filter(j => j.conectado), n = dentro.length, personas = dentro.filter(j => !j.cpu).length;

    $('sala').style.setProperty('--c', juego.color);
    $('sala-icono').innerHTML = icono(juego.icono);
    $('sala-titulo').textContent = titulo;
    $('sala-lema').textContent = lema;
    $('sala-codigo').textContent = sala.codigo;

    // Modos: el anfitrión lleva a todos a otro sin salir de la sala; los demás solo ven cuál es.
    const pequenos = [];
    document.querySelectorAll('.sala-modo').forEach(b => {
        const j = JUEGOS_SALA[b.dataset.modo], cabe = personas <= j.max;
        if (!cabe) pequenos.push(`${j.titulo} es para ${j.max} jugadores y aquí sois ${personas}`);
        b.classList.toggle('activo', b.dataset.modo === clave);
        b.setAttribute('aria-pressed', b.dataset.modo === clave);
        b.disabled = !cabe || (!host && b.dataset.modo !== clave);
    });
    $('sala-nota').innerHTML = !host ? 'El modo lo elige el anfitrión.'
        : pequenos.length ? pequenos.map(p => `<span>${p}</span>`).join('') : 'Al cambiar de modo venís todos y el código sigue siendo el mismo.';

    $('sala-cuantos').textContent = `${n}/${juego.max}`;
    const fichas = $('sala-jugadores'), dos = juego.max === 2;
    $('sala-gente').classList.toggle('hidden', dos);        // siendo dos, ya se ve quién está y quién falta
    const gente = [...sala.jugadores].sort((a, b) => (b.id === sala.anfitrion) - (a.id === sala.anfitrion));   // el anfitrión, primero
    fichas.classList.toggle('a-dos', dos);
    fichas.style.setProperty('--n', Math.min(juego.max, sala.jugadores.length + 1));
    fichas.innerHTML = dos
        ? `${fichaJugador(gente[0])}<span class="versus" data-notr>VS</span>${gente[1] ? fichaJugador(gente[1]) : fichaRival(host)}`
        : gente.map(fichaJugador).join('') + (n < juego.max ? fichaLibre() : '');

    paginaSala.ajustes?.();
    $('sala-ajustes').inert = !host;
    $('sala').classList.toggle('invitado', !host);

    $('btn-empezar').classList.toggle('hidden', !host);
    $('btn-empezar').disabled = n < juego.min || n > juego.max;
    $('sala-espera').textContent = !host ? 'Esperando a que el anfitrión empiece la partida…'
        : n < juego.min ? (dos ? 'Pásale el código a tu rival o juega contra la CPU.' : 'Hace falta al menos otro jugador: pásale el código.')
        : n === 1 ? 'Estás solo: puedes jugar en solitario o esperar a que entren tus amigos.' : `${n} entrenadores listos.`;
}
function fichaJugador(j) {
    if (!j) return '';
    const host = j.id === sala.anfitrion;
    return `<div class="sala-ficha ${j.conectado ? '' : 'off'} ${j.id === pid ? 'yo' : ''}">
        <div class="marco-retrato">${retratoHTML(j.avatar, host ? 'Happy' : 'Normal')}</div>
        <span class="n">${escapeHTML(j.nombre)}${j.id === pid ? ' (tú)' : ''}</span>
        <span class="tag">${host ? '<i class="ic ic-corona"></i> Anfitrión' : j.cpu ? '<i class="ic ic-engranes"></i> CPU' : ''}</span>
        ${j.cpu && soyAnfitrion() ? `<button class="btn" onclick="enviar({t:'cpu',activar:false})">Quitar CPU</button>` : ''}
    </div>`;
}
const fichaLibre = () => `<button class="sala-ficha libre" onclick="copiarEnlace()" title="Copiar enlace de invitación">
        <span class="hueco-retrato"><i class="ic ic-enlace"></i></span><span class="n rot">Invitar</span></button>`;
const fichaRival = host => `<div class="sala-ficha libre">
        <span class="hueco-retrato"><i class="ic ic-persona"></i></span><span class="n rot">Esperando rival…</span>
        ${host ? `<button class="btn" onclick="enviar({t:'cpu',activar:true})"><i class="ic ic-engranes"></i> Jugar contra la CPU</button>` : ''}</div>`;

// ---------- Final de la partida ----------
/** Los mismos botones en todos los juegos: otra, cambiar de modo (vuelve a la sala), salir y menú. */
function accionesFin(otra = 'Otra partida') {
    const n = sala.jugadores.filter(j => j.conectado).length, { min, max } = JUEGOS_SALA[paginaSala.juego()];
    return `<div class="acciones-fin">${soyAnfitrion()
        ? `<button class="btn primary big" ${n < min || n > max ? 'disabled' : ''} onclick="enviar({t:'empezar'})"><i class="ic ic-repetir"></i> ${otra}</button>
           <button class="btn" onclick="enviar({t:'sala'})"><i class="ic ic-ajustes"></i> Cambiar de modo</button>`
        : '<span class="muted">Esperando a que el anfitrión empiece otra…</span>'}
        <button class="btn" onclick="salirSala()">Salir de la sala</button>
        <a class="btn" href="./"><i class="ic ic-mando"></i> Volver al menú</a></div>`;
}
const ganadorHTML = j => `<div class="ganador marco-retrato">${retratoHTML(j.avatar, 'Joyous')}</div>
    <h2><i class="ic ic-trofeo"></i> ${j.id === pid ? '¡Has ganado!' : `¡${escapeHTML(j.nombre)} gana!`}</h2>`;
/** Clasificación de los juegos de 2 o más. `detalle(j)` es lo que se dice de cada uno. */
const podioHTML = (jugadores, detalle) => `<ol class="podio">${jugadores.map((j, i) => `
    <li>${puesto(i)}<div class="marco-retrato">${retratoHTML(j.avatar, i === 0 ? 'Happy' : 'Normal')}</div>
        <div class="quien"><span class="n">${escapeHTML(j.nombre)}${j.id === pid ? ' (tú)' : ''}</span><span class="muted">${detalle(j)}</span></div></li>`).join('')}</ol>`;
