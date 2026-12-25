// Código compartido por todos los juegos de PokeArcade: API, sesión, toasts y confeti.

// La web la sirve el propio servidor FastAPI, así que la API está en la misma dirección.
// Eso vale tanto en http://127.0.0.1:8000 como para amigos en tu wifi (http://TU-IP:8000).
// Si se abre el .html con doble clic (file://), se usa el servidor local por defecto.
const API_URL = location.protocol.startsWith('http') ? location.origin : 'http://127.0.0.1:8000';
const WS_URL = API_URL.replace(/^http/, 'ws');

const $ = id => document.getElementById(id);

function escapeHTML(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// ---------- Iconos (assets/iconos.css) y marcas ----------
const icono = nombre => `<i class="ic ic-${nombre}"></i>`;
// Puesto en una clasificación: los tres primeros llevan medalla de color.
const puesto = i => `<span class="puesto p${i + 1}">${i + 1}</span>`;
// Cuadrícula de resultado: el texto que se comparte usa cuadrados de colores y en la página se pintan con CSS.
const CUADROS = { '🟩': 'ok', '🟨': 'casi', '🟧': 'justo', '🟥': 'mal' };
const cuadros = texto => [...texto].map(c => CUADROS[c] ? `<i class="cuadro ${CUADROS[c]}"></i>` : c === '\n' ? '<br>' : c === ' ' ? '<i class="cuadro hueco"></i>' : '').join('');

function toast(texto, tipo = '') {
    let cont = $('toasts');
    if (!cont) {
        cont = document.createElement('div');
        cont.id = 'toasts';
        cont.className = 'toasts';
        cont.setAttribute('aria-live', 'polite');
        document.body.appendChild(cont);
    }
    const el = document.createElement('div');
    el.className = `toast ${tipo}`;
    el.textContent = texto;
    cont.appendChild(el);
    setTimeout(() => el.remove(), 3200);
}

const spriteURL = id => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${id}.png`;
const artURL = id => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${id}.png`;

// ---------- Retratos estilo Mundo Misterioso ----------
// Retratos de PMDCollab SpriteCollab (licencia CC BY-NC 4.0: uso no comercial y con crédito).
// Emociones disponibles en muchos Pokémon: Normal, Happy, Sad, Pain, Determined, Angry, Surprised...
const retratoURL = (id, emocion = 'Normal') =>
    `https://raw.githubusercontent.com/PMDCollab/SpriteCollab/master/portrait/${String(id).padStart(4, '0')}/${emocion}.png`;

// Si falta la emoción se usa el retrato Normal, y si tampoco hay retrato, el sprite normal.
function fallbackRetrato(img) {
    const id = img.dataset.pid;
    if (img.dataset.paso !== '1' && !img.src.endsWith('/Normal.png')) {
        img.dataset.paso = '1';
        img.src = retratoURL(id);
    } else {
        img.onerror = null;
        img.src = spriteURL(id);
    }
}

function retratoHTML(id, emocion = 'Normal', clase = 'retrato') {
    return `<img class="${clase}" data-pid="${id}" src="${retratoURL(id, emocion)}" alt="" onerror="fallbackRetrato(this)">`;
}

// Cambia la emoción de un retrato ya pintado (sin parpadeo si no cambia).
function emocionRetrato(img, emocion) {
    if (!img) return;
    const url = retratoURL(img.dataset.pid, emocion);
    if (img.src === url) return;
    img.dataset.paso = '';
    img.onerror = () => fallbackRetrato(img);
    img.src = url;
}

// ---------- Tu Pokémon (avatar compartido por todos los juegos) ----------
const MAX_POKEMON = 1025;
const Avatar = {
    get id() {
        let id = parseInt(localStorage.getItem('pb_avatar'));
        if (!id) { id = 1 + Math.floor(Math.random() * MAX_POKEMON); localStorage.setItem('pb_avatar', id); }
        return id;
    },
    oyentes: [],
    onChange(fn) { this.oyentes.push(fn); },
    set(id) {
        localStorage.setItem('pb_avatar', id);
        this.oyentes.forEach(fn => fn(id));
    },
};

let listaPokedex = null;

async function abrirSelectorAvatar() {
    if (!$('avatarModal')) {
        const div = document.createElement('div');
        div.innerHTML = `
        <div id="avatarModal" class="modal" role="dialog" aria-modal="true" aria-labelledby="avatar-title">
            <div class="modal-card wide">
                <button class="btn icon ghost modal-close" onclick="closeModal('avatarModal')" aria-label="Cerrar"><i class="ic ic-cruz"></i></button>
                <h2 id="avatar-title">Elige tu Pokémon</h2>
                <div style="display:flex; gap:8px; margin-bottom:12px;">
                    <input class="input" id="avatar-buscar" placeholder="Busca: Entei, Pikachu…" autocomplete="off">
                    <button class="btn" type="button" onclick="elegirAvatar(1 + Math.floor(Math.random() * MAX_POKEMON))" title="Al azar"><i class="ic ic-dado"></i></button>
                </div>
                <div class="avatar-grid" id="avatar-grid"></div>
                <p class="modal-note">Retratos estilo Mundo Misterioso de <a href="https://sprites.pmdcollab.org" target="_blank" rel="noopener">PMDCollab</a>.</p>
            </div>
        </div>`;
        document.body.appendChild(div.firstElementChild);
        $('avatar-buscar').addEventListener('input', pintarGridAvatar);
    }
    openModal('avatarModal');
    if (!listaPokedex) {
        $('avatar-grid').innerHTML = '<span class="modal-note">Cargando…</span>';
        try { listaPokedex = await api('/pokebomb/pokedex'); }
        catch (e) { $('avatar-grid').innerHTML = '<span class="modal-note">No se pudo cargar la lista.</span>'; return; }
    }
    pintarGridAvatar();
}

function normalizarTexto(s) {
    return s.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');
}

function pintarGridAvatar() {
    const q = normalizarTexto($('avatar-buscar').value || '');
    const actual = Avatar.id;
    let lista = listaPokedex.filter(p => !q || normalizarTexto(p.name).includes(q) || String(p.id) === q);
    if (!q) lista = [listaPokedex.find(p => p.id === actual), ...lista.filter(p => p.id !== actual)].filter(Boolean);
    $('avatar-grid').innerHTML = lista.slice(0, 60).map(p => `
        <button type="button" class="avatar-opcion ${p.id === actual ? 'sel' : ''}" onclick="elegirAvatar(${p.id})" title="${escapeHTML(p.name)}">
            ${retratoHTML(p.id)}<span>${escapeHTML(p.name)}</span>
        </button>`).join('') || '<span class="modal-note">Ningún Pokémon se llama así.</span>';
}

function elegirAvatar(id) {
    Avatar.set(id);
    closeModal('avatarModal');
}

// ---------- Aviso si el servidor está apagado ----------
async function comprobarServidor() {
    try {
        const r = await fetch(`${API_URL}/salud`, { cache: 'no-store' });
        if (r.ok) { $('aviso-servidor')?.remove(); return true; }
    } catch (e) { /* apagado */ }
    if (!$('aviso-servidor')) {
        const div = document.createElement('div');
        div.id = 'aviso-servidor';
        div.className = 'aviso-servidor';
        div.innerHTML = `<i class="ic ic-aviso"></i> El servidor de PokeArcade no está encendido. Abre <b>iniciar.bat</b> en la carpeta del proyecto y recarga.
            <button class="btn" onclick="comprobarServidor().then(ok => ok && location.reload())">Reintentar</button>`;
        document.body.prepend(div);
    }
    return false;
}
window.addEventListener('load', () => comprobarServidor());

// Letra de la web: normal (la de por defecto) o pixelada. Se aplica al cargar este archivo, antes de pintar la página.
// Las fuentes de cada una están en assets/common.css (--font-…).
const Letra = {
    actual: 'normal',
    poner(cual) {
        this.actual = cual === 'pixel' ? 'pixel' : 'normal';
        if (this.actual === 'pixel') this.cargar();
        document.documentElement.dataset.letra = this.actual;
        this.logos();
    },
    // El logo tiene un dibujo para cada una, también en la pestaña del navegador
    logos() {
        document.querySelectorAll('img[src*="assets/logo"], link[rel="icon"][href*="assets/logo"]').forEach(e => {
            const donde = e.tagName === 'IMG' ? 'src' : 'href', antes = e.getAttribute(donde);
            const ahora = antes.replace(/logo(-pixel)?\.svg/, this.actual === 'pixel' ? 'logo-pixel.svg' : 'logo.svg');
            if (ahora !== antes) e.setAttribute(donde, ahora);
        });
    },
    // Las fuentes de la pixelada solo se descargan si hacen falta
    cargar() {
        if ($('fuentes-pixel')) return;
        const l = document.createElement('link');
        l.id = 'fuentes-pixel'; l.rel = 'stylesheet';
        l.href = 'https://fonts.googleapis.com/css2?family=Pixelify+Sans:wght@500;600;700&family=Jersey+15&family=Rubik:wght@400;500;600;700;800&display=swap';
        document.head.appendChild(l);
    },
};
try { Letra.poner(localStorage.getItem('letra')); } catch (e) { /* sin almacenamiento */ }
document.addEventListener('DOMContentLoaded', () => Letra.logos());

// Idioma y letra: desplegable en la barra de arriba. El idioma se guarda y recarga (ver assets/i18n.js); la letra cambia al momento.
function montarIdioma() {
    const barra = document.querySelector('.topbar-actions');
    if (!barra || barra.querySelector('.selector-idioma')) return;
    const caja = document.createElement('div');
    caja.className = 'selector-idioma';
    // data-notr: ni el código ni los nombres de los idiomas se traducen.
    caja.innerHTML = `
        <button type="button" class="btn btn-idioma" title="Idioma y letra" aria-label="Idioma y letra" aria-haspopup="true" aria-expanded="false">
            ${icono('idioma')} <span data-notr>${IDIOMA.toUpperCase()}</span><span class="chevron" aria-hidden="true"></span>
        </button>
        <div class="menu-idioma" hidden>
        <div class="grupo" aria-hidden="true">Idioma</div>
        <ul role="listbox" aria-label="Idioma" data-notr>
            ${Object.entries(IDIOMAS).map(([codigo, nombre]) =>
                `<li role="option" tabindex="-1" lang="${codigo}" data-idioma="${codigo}" aria-selected="${codigo === IDIOMA}">${nombre}</li>`).join('')}
        </ul>
        <div class="grupo" aria-hidden="true">Letra</div>
        <ul role="listbox" aria-label="Letra">
            ${[['normal', 'Letra normal'], ['pixel', 'Pixelada']].map(([cual, nombre]) =>
                `<li role="option" tabindex="-1" data-letra="${cual}" aria-selected="${cual === Letra.actual}">${nombre}</li>`).join('')}
        </ul>
        </div>`;
    const boton = caja.querySelector('button');
    const menu = caja.querySelector('.menu-idioma');
    const opciones = [...menu.querySelectorAll('[role="option"]')];

    const abrir = () => {
        Letra.cargar();   // para que cada opción se vea con su letra
        menu.hidden = false;
        boton.setAttribute('aria-expanded', 'true');
        opciones.find(o => o.dataset.idioma === IDIOMA).focus();
    };
    const cerrar = () => {
        menu.hidden = true;
        boton.setAttribute('aria-expanded', 'false');
    };
    const elegir = opcion => {
        cerrar();
        if (opcion.dataset.letra) {
            Letra.poner(opcion.dataset.letra);
            try { localStorage.setItem('letra', Letra.actual); } catch (e) { /* sin almacenamiento */ }
            opciones.filter(o => o.dataset.letra).forEach(o => o.setAttribute('aria-selected', o === opcion));
            return boton.focus();
        }
        const codigo = opcion.dataset.idioma;
        if (codigo === IDIOMA) return boton.focus();
        try { localStorage.setItem('idioma', codigo); } catch (e) { /* sin almacenamiento */ }
        location.reload();
    };

    boton.onclick = () => menu.hidden ? abrir() : cerrar();
    menu.onclick = e => { const o = e.target.closest('[role="option"]'); if (o) elegir(o); };
    caja.onkeydown = e => {
        if (menu.hidden) {
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); abrir(); }
            return;
        }
        // Con Tab se cierra y el foco sigue su camino desde el botón.
        if (e.key === 'Tab') { boton.focus(); cerrar(); return; }
        const i = opciones.indexOf(document.activeElement);
        const n = opciones.length;
        const destino = { ArrowDown: (i + 1) % n, ArrowUp: (i < 0 ? n - 1 : (i - 1 + n) % n), Home: 0, End: n - 1 }[e.key];
        if (destino !== undefined) opciones[destino].focus();
        else if (e.key === 'Escape') { cerrar(); boton.focus(); }
        else if ((e.key === 'Enter' || e.key === ' ') && i >= 0) elegir(opciones[i]);
        else return;
        // Que no llegue a los atajos de la página (Escape cierra ventanas).
        e.preventDefault();
        e.stopPropagation();
    };
    document.addEventListener('click', e => { if (!caja.contains(e.target)) cerrar(); }, true);
    // Los juegos llevan el foco a su casilla al empezar o al tocarte: sin foco el menú no recibe teclas, así que se cierra.
    menu.addEventListener('focusout', e => { if (e.relatedTarget && !caja.contains(e.relatedTarget)) cerrar(); });
    barra.insertBefore(caja, barra.querySelector('.auth-section'));
}
document.addEventListener('DOMContentLoaded', montarIdioma);

// Botón de "Invítame a una pizza" en la barra de arriba de todas las páginas.
const PIZZA_URL = 'https://buymeacoffee.com/poketower';
function montarPizza() {
    const barra = document.querySelector('.topbar-actions');
    if (!barra || barra.querySelector('.btn.pizza')) return;
    const a = document.createElement('a');
    a.href = PIZZA_URL; a.target = '_blank'; a.rel = 'noopener';
    a.className = 'btn pizza'; a.title = '¡Invítame a una pizza!';
    a.innerHTML = '<span class="pz"><i class="ic ic-pizza"></i></span> <span class="pizza-text">Invítame a una pizza</span>';
    barra.insertBefore(a, barra.querySelector('.auth-section'));
}
document.addEventListener('DOMContentLoaded', montarPizza);

// ---------- Retos diarios (los que tienen top; mismas claves que RETOS en comun/marcas.py) ----------
// `racha` es a cuál suma, igual que RACHA_DE en comun/rachas.py: los dos modos de Rastreo comparten la suya.
const RETOS_DIARIOS = {
    torre: { nombre: 'La Pirámide', icono: 'piramide', pagina: 'tower.html', racha: 'torre' },
    rastreo: { nombre: 'Rastreo', icono: 'huella', pagina: 'rastreo.html', racha: 'rastreo' },
    maestro: { nombre: 'Rastreo Maestro', icono: 'corona', pagina: 'rastreo.html?modo=maestro', racha: 'rastreo' },
    pixel: { nombre: 'Pixelado', icono: 'pixeles', pagina: 'pixel.html' },
    emoji: { nombre: 'Emojis', icono: 'cara', pagina: 'emojis.html' },
    pokedex: { nombre: 'Entrada Pokédex', icono: 'libro', pagina: 'pokedex.html' },
    impostor: { nombre: 'Impostor', icono: 'mascara', pagina: 'impostor.html' },
    sonido: { nombre: '¿Quién suena?', icono: 'altavoz', pagina: 'sonido.html' },
    cuadricula: { nombre: 'Cuadrícula', icono: 'cuadricula', pagina: 'cuadricula.html', racha: 'cuadricula' },
};

// ---------- Sesión ----------
const Auth = {
    rachas: {},      // {juego: días}, solo las que siguen vivas: las trae `comprobar`
    get user() { return localStorage.getItem('username'); },
    get token() { return localStorage.getItem('token'); },
    oyentes: [],
    onChange(fn) { this.oyentes.push(fn); },
    guardar(data) {
        localStorage.setItem('username', data.username);
        localStorage.setItem('token', data.token);
        this.avisar();
        this.comprobar();
    },
    avisar() { this.oyentes.forEach(fn => fn()); },
    olvidar() {
        ['username', 'token'].forEach(k => localStorage.removeItem(k));
        this.rachas = {};
        this.avisar();
    },
    async salir() {
        try { await api('/logout', { method: 'POST' }); } catch (e) { /* da igual */ }
        this.olvidar();
        toast('Sesión cerrada');
    },
    // Al cargar cada página y al acabar un reto: ¿sigue valiendo la sesión? De paso trae tus rachas.
    // Sin esto, con una sesión caducada seguía poniendo «Hola, Ana» pero nada se guardaba en la cuenta.
    async comprobar() {
        const token = this.token;
        if (!token) return;
        let d;
        try { d = await api('/sesion'); } catch (e) { return; }      // sin conexión se queda como estaba
        if (token !== this.token) return;                            // ha salido o ha cambiado de cuenta mientras llegaba
        if (!d.usuario) { this.olvidar(); toast('Tu sesión ha caducado: vuelve a entrar', 'error'); return; }
        this.rachas = d.rachas;
        this.avisar();
    },
};
// ---------- Rachas: una llama con los días dentro. Con un solo día todavía no hay racha ----------
const fuego = n => n >= 2 ? `<span class="fuego ${n > 99 ? 'tres' : ''}" role="img" title="${n} días seguidos" aria-label="${n} días seguidos">${n}</span>` : '';
/** Pinta tu racha de cada juego en los elementos `data-fuego="juego"` (los pone el menú y, en cada juego, Top.montar). */
function pintarFuegos() {
    document.querySelectorAll('[data-fuego]').forEach(e => { e.innerHTML = fuego(Auth.rachas[e.dataset.fuego]); });
}
Auth.onChange(pintarFuegos);

// Entrar o salir en una pestaña vale para las demás.
window.addEventListener('storage', e => { if (e.key === 'token') Auth.avisar(); });

// Las sesiones de la versión anterior no tenían token: hay que volver a entrar.
if (Auth.user && !Auth.token) localStorage.removeItem('username');

// Id anónimo de este navegador: con él entras en las salas, se guarda lo que juegas hoy sin cuenta y el servidor
// cuenta cuánta gente juega a cada cosa. No dice quién eres, y se cambia por otro a los 13 meses (ver legal.html).
const ID_JUGADOR = (() => {
    let id = localStorage.getItem('pb_pid'), desde = localStorage.getItem('pb_pid_desde');
    if (!id || (desde && Date.now() - Date.parse(desde) > 395 * 864e5)) {
        id = crypto.randomUUID?.() || String(Math.random()).slice(2) + String(Math.random()).slice(2);
        localStorage.setItem('pb_pid', id);
        desde = null;
    }
    if (!desde) localStorage.setItem('pb_pid_desde', new Date().toISOString().slice(0, 10));
    return id;
})();

async function api(path, options = {}) {
    const headers = { 'X-Jugador': ID_JUGADOR, 'X-Idioma': IDIOMA, ...(options.headers || {}) };
    if (options.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
    if (Auth.token) headers.Authorization = `Bearer ${Auth.token}`;
    const res = await fetch(`${API_URL}${path}`, { ...options, headers }).catch(() => { throw new Error('No se ha podido conectar con el servidor. Inténtalo de nuevo.'); });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
        const err = new Error(data.detail || `HTTP ${res.status}`);
        err.status = res.status;
        throw err;
    }
    return data;
}

// ---------- Modales ----------
let ultimoFoco = null;
function openModal(id) {
    ultimoFoco = document.activeElement;
    $(id).classList.add('open');
    const foco = $(id).querySelector('input, .btn.primary');
    if (foco) setTimeout(() => foco.focus(), 50);
}
function closeModal(id) {
    $(id).classList.remove('open');
    $(id).dispatchEvent(new Event('cerrada'));
    if (ultimoFoco) ultimoFoco.focus?.();
}
document.addEventListener('keydown', e => {
    if (e.key === 'Escape') document.querySelectorAll('.modal.open').forEach(m => closeModal(m.id));
});
document.addEventListener('click', e => {
    if (e.target.classList?.contains('modal')) closeModal(e.target.id);
});

// ---------- Login / registro (se inyecta en cada página) ----------
let authMode = 'login';

function montarAuth() {
    if ($('authModal')) return;
    const div = document.createElement('div');
    div.innerHTML = `
    <div id="authModal" class="modal" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <div class="modal-card">
            <button class="btn icon ghost modal-close" onclick="closeModal('authModal')" aria-label="Cerrar"><i class="ic ic-cruz"></i></button>
            <h2 id="auth-title">Tu cuenta</h2>
            <div class="tabs" role="tablist">
                <button class="tab active" id="tabLogin" type="button" onclick="switchAuthTab('login')">Entrar</button>
                <button class="tab" id="tabReg" type="button" onclick="switchAuthTab('reg')">Crear cuenta</button>
            </div>
            <form id="auth-form" novalidate>
                <div class="field">
                    <label for="auth-user">Usuario</label>
                    <input type="text" id="auth-user" autocomplete="username" maxlength="20" required>
                </div>
                <div class="field">
                    <label for="auth-pass">Contraseña</label>
                    <input type="password" id="auth-pass" autocomplete="current-password" required>
                </div>
                <div class="form-error" id="auth-error" role="alert"></div>
                <button class="btn primary" type="submit" id="auth-submit" style="width:100%; padding:12px;">Entrar</button>
            </form>
            <p class="modal-note hidden" id="auth-legal"><span>Apunta la contraseña: no pedimos correo, así que no se puede recuperar.</span><br>
                <span>Al crear la cuenta aceptas las <a href="./legal.html#condiciones" target="_blank">condiciones</a> y la <a href="./legal.html#privacidad" target="_blank">privacidad</a>, y dices que tienes 14 años o más, o permiso de tus padres.</span></p>
            <p class="modal-note">Una sola cuenta para todos los juegos: ranking, rachas y tu nombre en las salas.</p>
        </div>
    </div>`;
    document.body.appendChild(div.firstElementChild);
    $('auth-form').addEventListener('submit', procesarAuth);
}

function openAuth(modo = authMode) {
    montarAuth();
    switchAuthTab(modo);
    openModal('authModal');
}

function switchAuthTab(m) {
    authMode = m;
    $('tabLogin').classList.toggle('active', m === 'login');
    $('tabReg').classList.toggle('active', m === 'reg');
    $('auth-submit').textContent = m === 'login' ? 'Entrar' : 'Crear cuenta';
    $('auth-pass').autocomplete = m === 'login' ? 'current-password' : 'new-password';
    $('auth-legal').classList.toggle('hidden', m === 'login');
    $('auth-error').textContent = '';
}

async function procesarAuth(e) {
    e.preventDefault();
    const u = $('auth-user').value.trim();
    const p = $('auth-pass').value;
    const err = $('auth-error');
    err.textContent = '';
    if (!u || !p) { err.textContent = 'Rellena usuario y contraseña.'; return; }
    if (authMode === 'reg') {
        if (!/^[A-Za-z0-9_]{3,20}$/.test(u)) { err.textContent = 'El usuario debe tener 3-20 letras, números o _.'; return; }
        if (p.length < 6) { err.textContent = 'La contraseña debe tener al menos 6 caracteres.'; return; }
    }
    const btn = $('auth-submit');
    btn.disabled = true;
    try {
        const data = await api(authMode === 'login' ? '/login' : '/register', {
            method: 'POST',
            body: JSON.stringify({ username: u, password: p }),
        });
        if (data.status === 'success') {
            closeModal('authModal');
            $('auth-form').reset();
            Auth.guardar(data);
            toast(authMode === 'login' ? `¡Hola de nuevo, ${data.username}!` : `Cuenta creada. ¡Bienvenido, ${data.username}!`);
            if (data.recuperado.length) toast('Lo que has jugado hoy ya está en tu cuenta');
        } else {
            err.textContent = data.message || 'No se pudo completar.';
        }
    } catch (e2) {
        err.textContent = 'Error de conexión con el servidor.';
    } finally {
        btn.disabled = false;
    }
}

// Pinta «Entrar» o «Hola, X» (abre tu cuenta) en el contenedor indicado y lo mantiene al día.
function pintarAuth(contenedor) {
    const pintar = () => {
        const avatar = `<button class="avatar-mini" onclick="abrirSelectorAvatar()" title="Cambiar tu Pokémon" aria-label="Cambiar tu Pokémon">${retratoHTML(Avatar.id)}</button>`;
        if (!Auth.user) {
            contenedor.innerHTML = `${avatar}<button class="btn primary" onclick="openAuth()">Entrar</button>`;
        } else {
            contenedor.innerHTML = `${avatar}
                <button class="btn ghost user-name" onclick="abrirCuenta()" title="Tu cuenta" aria-label="Tu cuenta"><i class="ic ic-persona"></i><span class="hola">Hola,</span> <b data-notr>${escapeHTML(Auth.user)}</b></button>`;
        }
    };
    pintar();
    Auth.onChange(pintar);
    Avatar.onChange(pintar);
    Auth.comprobar();
}

// ---------- Tu cuenta: rachas, salir y borrarla ----------
function abrirCuenta() {
    if (!$('cuentaModal')) {
        document.body.insertAdjacentHTML('beforeend', `
        <div id="cuentaModal" class="modal" role="dialog" aria-modal="true" aria-labelledby="cuenta-titulo">
            <div class="modal-card">
                <button class="btn icon ghost modal-close" onclick="closeModal('cuentaModal')" aria-label="Cerrar"><i class="ic ic-cruz"></i></button>
                <h2 id="cuenta-titulo" data-notr></h2>
                <h3>Tus rachas</h3>
                <ul class="mis-rachas" id="mis-rachas"></ul>
                <button class="btn" style="width:100%" onclick="closeModal('cuentaModal'); Auth.salir()">Cerrar sesión</button>
                <details class="borrar-cuenta" id="borrar-cuenta">
                    <summary>Borrar mi cuenta</summary>
                    <form onsubmit="event.preventDefault(); borrarCuenta()">
                        <p>Se borran tu usuario, tus rachas y tus marcas en los tops. No se puede deshacer.</p>
                        <div class="field">
                            <label for="borrar-pass">Escribe tu contraseña</label>
                            <input type="password" id="borrar-pass" autocomplete="current-password" required>
                        </div>
                        <div class="form-error" id="borrar-error" role="alert"></div>
                        <button class="btn peligro" type="submit" style="width:100%">Borrar para siempre</button>
                    </form>
                </details>
            </div>
        </div>`);
        Auth.onChange(pintarMisRachas);
    }
    $('cuenta-titulo').textContent = Auth.user;
    $('borrar-cuenta').open = false;
    $('borrar-pass').value = $('borrar-error').textContent = '';
    pintarMisRachas();
    Auth.comprobar();
    openModal('cuentaModal');
}
function pintarMisRachas() {
    $('mis-rachas').innerHTML = Object.entries(RETOS_DIARIOS).filter(([k]) => Auth.rachas[k]).map(([k, r]) =>
        `<li>${icono(r.icono)} <a href="./${r.pagina}">${r.nombre}</a> ${fuego(Auth.rachas[k])}</li>`).join('')
        || '<li class="vacia">Completa La Pirámide, Rastreo o la Cuadrícula dos días seguidos y aquí saldrá tu racha.</li>';
}
async function borrarCuenta() {
    try { await api('/cuenta/borrar', { method: 'POST', body: JSON.stringify({ password: $('borrar-pass').value }) }); }
    catch (e) { $('borrar-error').textContent = e.message; return; }
    closeModal('cuentaModal');
    Auth.olvidar();
    toast('Cuenta borrada');
}

// ---------- Contacto: botón al pie de todas las páginas ----------
const CORREO = ['alvaroddcc', 'gmail.com'].join('@');     // en dos trozos, para los robots que buscan direcciones en el código
const MOTIVOS = [
    { icono: 'bombilla', titulo: 'Tengo una idea', texto: 'Un modo nuevo, un cambio en otro…', asunto: 'Idea para PokeArcade', cuerpo: ['Mi idea:'] },
    { icono: 'aviso', titulo: 'Algo no funciona', texto: 'Cuéntame qué ha pasado y dónde.', asunto: 'Fallo en PokeArcade', cuerpo: ['Qué ha pasado:', 'Móvil u ordenador:', 'Página:'] },
    { icono: 'bocadillo', titulo: 'Otra cosa', texto: 'Dudas, sugerencias o saludar.', asunto: 'Hola, PokeArcade', cuerpo: [] },
];
function montarContacto() {
    document.querySelector('footer')?.insertAdjacentHTML('afterbegin',
        `<button class="btn contacto" onclick="abrirContacto()"><i class="ic ic-correo"></i> <span>Contacto: ideas y fallos</span></button>
        <nav class="enlaces-legales" aria-label="Textos legales"><a href="./legal.html#aviso">Aviso legal</a> <a href="./legal.html#privacidad">Privacidad</a>
            <a href="./legal.html#cookies">Cookies</a> <a href="./legal.html#condiciones">Condiciones</a></nav>`);
    document.querySelectorAll('.correo-legal').forEach(a => { a.href = `mailto:${CORREO}`; a.textContent = CORREO; });
}
function abrirContacto() {
    if (!$('contactoModal')) {
        const enlace = m => {
            const cuerpo = m.cuerpo.map(l => tr(l) + (l === 'Página:' ? ` ${location.pathname}` : ' ')).join('\n\n');
            return `mailto:${CORREO}?subject=${encodeURIComponent(tr(m.asunto))}${cuerpo ? `&body=${encodeURIComponent(cuerpo)}` : ''}`;
        };
        document.body.insertAdjacentHTML('beforeend', `
        <div id="contactoModal" class="modal" role="dialog" aria-modal="true" aria-labelledby="contacto-titulo">
            <div class="modal-card">
                <button class="btn icon ghost modal-close" onclick="closeModal('contactoModal')" aria-label="Cerrar"><i class="ic ic-cruz"></i></button>
                <h2 id="contacto-titulo">Escríbeme</h2>
                ${MOTIVOS.map(m => `<a class="motivo" href="${enlace(m)}">${icono(m.icono)}<span><b>${m.titulo}</b><small>${m.texto}</small></span></a>`).join('')}
                <p class="modal-note">¿No se abre tu correo? Escribe a esta dirección:</p>
                <div class="direccion"><span data-notr>${CORREO}</span>
                    <button class="btn" onclick="copiarCorreo()"><i class="ic ic-copiar"></i> Copiar</button></div>
            </div>
        </div>`);
    }
    openModal('contactoModal');
}
async function copiarCorreo() {
    try { await navigator.clipboard.writeText(CORREO); toast('Dirección copiada'); }
    catch (e) { getSelection().selectAllChildren(document.querySelector('#contactoModal .direccion span')); }     // sin permiso: que la copie a mano
}
document.addEventListener('DOMContentLoaded', montarContacto);

// ---------- Confeti (sin librerías) ----------
function lanzarConfeti() {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    let canvas = $('confetti');
    if (!canvas) {
        canvas = document.createElement('canvas');
        canvas.id = 'confetti';
        document.body.appendChild(canvas);
    }
    const ctx = canvas.getContext('2d');
    canvas.width = innerWidth; canvas.height = innerHeight;
    const colores = ['#e63946', '#ffcb05', '#a8dadc', '#2ecc71', '#f1faee', '#3d7dca'];
    const piezas = Array.from({ length: 160 }, () => ({
        x: innerWidth / 2 + (Math.random() - 0.5) * 200, y: innerHeight / 3,
        vx: (Math.random() - 0.5) * 14, vy: Math.random() * -14 - 4,
        r: Math.random() * 6 + 4, rot: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.3,
        c: colores[Math.floor(Math.random() * colores.length)],
    }));
    const inicio = performance.now();
    (function frame(t) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        piezas.forEach(p => {
            p.vy += 0.35; p.vx *= 0.99; p.x += p.vx; p.y += p.vy; p.rot += p.vr;
            ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.rot);
            ctx.fillStyle = p.c; ctx.fillRect(-p.r / 2, -p.r / 4, p.r, p.r / 2);
            ctx.restore();
        });
        if (t - inicio < 3500) requestAnimationFrame(frame);
        else ctx.clearRect(0, 0, canvas.width, canvas.height);
    })(inicio);
}

// ---------- Tipos: color oficial de cada uno (para chapas de tipo) ----------
const TIPO_COLORES = {
    'Normal': '#9fa19f', 'Fuego': '#e62829', 'Agua': '#2980ef', 'Planta': '#3fa129', 'Eléctrico': '#fac000',
    'Hielo': '#3dcef3', 'Lucha': '#ff8000', 'Veneno': '#9141cb', 'Tierra': '#915121', 'Volador': '#81b9ef',
    'Psíquico': '#ef4179', 'Bicho': '#91a119', 'Roca': '#afa981', 'Fantasma': '#704170', 'Dragón': '#5060e1',
    'Siniestro': '#624d4e', 'Acero': '#60a1b8', 'Hada': '#ef70ef',
};
function chapaTipo(t, extra = '') {
    return `<span class="chapa-tipo ${extra}" style="--tc:${TIPO_COLORES[t] || '#888'}">${escapeHTML(t)}</span>`;
}
