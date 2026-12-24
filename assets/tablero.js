/* El tablero 3×3 con una condición en cada fila y columna, y la ventana para responder una casilla.
 * Lo usan Cuadrícula y Tres en raya. Necesita `listaPokedex` cargada y un #tablero dentro de .hueco-tablero.
 *
 *     montarCasillas({
 *         elegir(texto) {},      // han elegido o escrito un Pokémon
 *         ocultos: () => [],     // nombres que ya no se sugieren
 *         usados: () => [],      // ids que salen apagados
 *         arriba: '', abajo: '', // HTML propio dentro de la ventana
 *     });
 *     dibujarTablero(reto, icono)     // reto: { filas, columnas }. Las casillas son #c0…#c8 y al tocarlas llaman a abrir(i)
 *     abrirCasilla(reto, i)           // enseña la ventana con sus dos condiciones
 */
let buscadorCasilla = null;            // lo que la página le pasó a montarCasillas()
let opciones = [], sugActiva = 0;      // las sugerencias que se ven y cuál está marcada

/** El rótulo de una condición. Un tipo va relleno de su color; «Débil a Fuego» y «Resiste Fuego», con el borde. */
function condicion(c) {
    const color = TIPO_COLORES[c.tipo ? c.texto : c.texto.match(/^(?:Débil a|Resiste) (.+)$/)?.[1]];
    const letras = Math.max(...tr(c.texto).split(/[\s-]/).map(p => p.length)) * (c.tipo ? 1.25 : 1);      // los tipos van en mayúsculas
    return `<span class="condicion ${c.tipo ? 'tipo' : color ? 'con-tipo' : ''}" style="--letras:${letras};${color ? `--tc:${color}` : ''}"><span>${escapeHTML(c.texto)}</span></span>`;
}
const condicionesDe = (reto, i) => [reto.filas[Math.floor(i / 3)], reto.columnas[i % 3]];
const dibujoPokemon = p => `<img src="${artURL(p.id)}" alt=""><span class="n">${escapeHTML(p.name)}</span>`;

function dibujarTablero(reto, dibujo) {
    $('tablero').innerHTML = `<span class="esquina">${icono(dibujo)}</span>${reto.columnas.map(condicion).join('')}`
        + reto.filas.map((f, i) => condicion(f) + [0, 1, 2].map(j => `<button class="casilla" id="c${i * 3 + j}" onclick="abrir(${i * 3 + j})"></button>`).join('')).join('');
}
/** Lo que oye quien usa un lector de pantalla: «Fuego + Color azul: Charizard». */
function rotularCasilla(reto, i, contenido) {
    const donde = condicionesDe(reto, i).map(c => tr(c.texto)).join(' + ');
    $(`c${i}`).setAttribute('aria-label', contenido ? `${donde}: ${contenido}` : donde);
}

function montarCasillas(pagina) {
    buscadorCasilla = pagina;
    document.body.insertAdjacentHTML('beforeend', `
    <div class="modal" id="casillaModal" role="dialog" aria-modal="true" aria-label="Elige un Pokémon">
        <div class="modal-card">
            <button class="btn icon ghost modal-close" onclick="closeModal('casillaModal')" aria-label="Cerrar"><i class="ic ic-cruz"></i></button>
            <div class="pide" id="pide"></div>
            ${pagina.arriba || ''}
            <form class="buscador" id="buscador" onsubmit="event.preventDefault(); enviarSeleccion()">
                <input class="input" id="buscar" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="30" placeholder="Escribe un Pokémon" aria-label="Escribe un Pokémon">
                <button class="btn primary" type="submit">Probar</button>
            </form>
            <p class="avisos" id="avisos" aria-live="assertive"></p>
            <div class="fallidos" id="fallidos" data-notr></div>
            <ul class="sugerencias" id="sugerencias" role="listbox" data-notr></ul>
            ${pagina.abajo || ''}
        </div>
    </div>`);
    $('buscar').addEventListener('input', () => { sugActiva = 0; $('avisos').textContent = ''; filtrar(); pintarSugerencias(); });
    $('buscar').addEventListener('keydown', e => {
        if (!opciones.length || !['ArrowDown', 'ArrowUp'].includes(e.key)) return;
        sugActiva = (sugActiva + (e.key === 'ArrowDown' ? 1 : -1) + opciones.length) % opciones.length;
        pintarSugerencias(); e.preventDefault();
    });
    // Con el teclado del móvil abierto, la ventana usa solo el alto que se ve.
    window.visualViewport?.addEventListener('resize', () => {
        const vv = window.visualViewport;
        if (vv.scale > 1.01) return;
        if (innerHeight - vv.height > 120) document.body.style.setProperty('--alto-visible', `${vv.height * 0.91}px`);
        else document.body.style.removeProperty('--alto-visible');
    });
}
function abrirCasilla(reto, i) {
    $('pide').innerHTML = condicionesDe(reto, i).map(condicion).join(' + ');
    $('avisos').textContent = '';
    limpiarBuscador();
    openModal('casillaModal');
    if (!$('buscador').classList.contains('hidden')) $('buscar').focus();     // aquí mismo: en iOS el teclado solo sale si es al tocar
}
function limpiarBuscador() {
    $('buscar').value = '';
    opciones = []; sugActiva = 0;
    pintarSugerencias();
}

function filtrar() {
    const q = normalizarTexto($('buscar').value);
    if (!q) { opciones = []; return; }
    const no = new Set(buscadorCasilla.ocultos?.());
    const empieza = [], contiene = [];
    for (const p of listaPokedex || []) {
        if (no.has(p.name)) continue;
        const n = normalizarTexto(p.name);
        if (n.startsWith(q)) empieza.push(p); else if (n.includes(q)) contiene.push(p);
    }
    const usados = new Set(buscadorCasilla.usados?.());
    opciones = [...empieza, ...contiene].slice(0, 8).map(p => ({ ...p, usado: usados.has(p.id) }));
}
function pintarSugerencias() {
    $('sugerencias').innerHTML = opciones.map((p, i) => `
        <li role="option" class="${i === sugActiva ? 'activa' : ''} ${p.usado ? 'usado' : ''}" onmousedown="event.preventDefault()" onclick="buscadorCasilla.elegir(opciones[${i}].name)">
            <img src="${spriteURL(p.id)}" alt="">${escapeHTML(p.name)}</li>`).join('');
    $('sugerencias').children[sugActiva]?.scrollIntoView({ block: 'nearest' });
}
function enviarSeleccion() {
    const t = opciones.length ? opciones[sugActiva].name : $('buscar').value.trim();
    if (t) buscadorCasilla.elegir(t);
}
