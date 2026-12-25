// Top de los retos diarios: las mejores marcas de hoy y, donde hay, las mejores rachas (servidor: comun/tops.py).
// La página llama a Top.montar(juego) al empezar y a Top.cargar() al acabar el reto. Se pinta en todos los
// elementos con `data-top` que haya en ese momento, y además en la ventana que abre el botón de la copa.

function formatearTiempo(seg) {
    if (seg < 60) return `${seg.toFixed(1)}s`;
    return `${Math.floor(seg / 60)}:${(seg % 60).toFixed(1).padStart(4, '0')}`;
}

const Top = {
    juego: null,
    racha: null,     // la racha a la que suma, si tiene
    lista: 'hoy',
    datos: null,

    montar(juego, { boton = true } = {}) {
        this.juego = juego; this.racha = RETOS_DIARIOS[juego].racha;
        if (boton) {
            document.querySelector('.topbar-actions .btn[onclick*="ayudaModal"]').insertAdjacentHTML('beforebegin',
                `<button class="btn icon" onclick="Top.abrir()" aria-label="Top de hoy" title="Top de hoy">${icono('trofeo')}</button>`);
            document.body.insertAdjacentHTML('beforeend', `
                <div id="topModal" class="modal" role="dialog" aria-modal="true" aria-labelledby="top-titulo">
                    <div class="modal-card">
                        <button class="btn icon ghost modal-close" onclick="closeModal('topModal')" aria-label="Cerrar">${icono('cruz')}</button>
                        <h2 id="top-titulo">${icono(RETOS_DIARIOS[juego].icono)} <span>${RETOS_DIARIOS[juego].nombre}</span></h2>
                        <div data-top></div>
                    </div>
                </div>`);
        }
        if (this.racha) {         // tu llama, en la barra de arriba
            document.querySelector('.topbar-actions').insertAdjacentHTML('afterbegin', `<span data-fuego="${this.racha}"></span>`);
            pintarFuegos();
        }
        Auth.onChange(() => this.cargar());      // al entrar, lo jugado sin cuenta pasa a tener nombre
        this.cargar();
    },
    abrir() { this.cargar(); openModal('topModal'); },
    async cargar() {
        this.pintar();
        try { this.datos = await api(`/top/${this.juego}`); }
        catch (e) { this.datos ??= { error: true }; }
        this.pintar();
    },
    ver(lista) { this.lista = lista; this.pintar(); },

    valor(n) {
        if (this.lista === 'rachas') return fuego(n);
        if (this.juego === 'torre') return formatearTiempo(n);
        if (this.juego === 'rastreo' || this.juego === 'maestro') return n === 1 ? '1 intento' : `${n} intentos`;
        if (this.juego === 'cuadricula') return n === 1 ? '1 punto' : `${n} puntos`;
        return `${n}/${this.juego === 'impostor' ? 10 : 30}`;
    },
    fila(f) {
        const cara = f.cpu ? retratoHTML(f.cpu) : f.yo ? retratoHTML(Avatar.id) : icono('persona');
        const nombre = f.nombre ? `<span data-notr>${escapeHTML(f.nombre)}</span>` : tr('Tú, sin guardar');
        return `<li class="${f.yo ? 'me' : ''}">
            <span class="pos">${puesto(f.puesto - 1)}</span>
            <span class="cara">${cara}</span>
            <span class="who">${nombre}${f.cpu ? ' <span class="cpu" title="Rival de la casa, no es una persona">CPU</span>' : ''}</span>
            <span class="val">${this.valor(f.valor)}</span>
        </li>`;
    },
    pie() {
        const d = this.datos;
        if (d.sin_guardar) return `<p>Tu marca de hoy se pierde si no la guardas.</p>
            <button class="btn primary" onclick="${$('topModal') ? "closeModal('topModal'); " : ''}openAuth('reg')">${icono('trofeo')} Guardarla con una cuenta</button>`;
        if (!Auth.user) return '<p>Acaba el reto y verás en qué puesto quedas.</p>';
        const jugado = d.hoy.some(f => f.yo), racha = Auth.rachas[this.racha];
        if (!d.rachas) return jugado ? '' : '<p>Acaba el reto y verás en qué puesto quedas.</p>';
        if (racha) return `<p class="mi-racha"><span>Tu racha:</span> ${fuego(racha)}</p>`;
        return jugado ? '<p>Vuelve mañana y empieza tu racha.</p>' : '<p>Complétalo dos días seguidos y empieza tu racha.</p>';
    },
    pintar() {
        const d = this.datos;
        const cuerpo = !d ? '<li class="empty">Cargando…</li>' : d.error ? '<li class="empty">No se pudo cargar el top</li>'
            : d[this.lista].map(f => this.fila(f)).join('');
        const listas = this.racha ? `
            <div class="tabs" role="tablist">${[['hoy', 'reloj', 'Hoy'], ['rachas', 'llama', 'Rachas']].map(([k, i, t]) =>
                `<button class="tab ${this.lista === k ? 'active' : ''}" role="tab" aria-selected="${this.lista === k}" onclick="Top.ver('${k}')">${icono(i)} ${t}</button>`).join('')}</div>`
            : `<h3 class="top-rotulo">${icono('trofeo')} Top de hoy</h3>`;
        const html = `${listas}
            <ol class="board">${cuerpo}</ol>
            <div class="top-pie">${d && !d.error ? this.pie() : ''}</div>`;
        document.querySelectorAll('[data-top]').forEach(e => { e.innerHTML = html; });
    },
};
