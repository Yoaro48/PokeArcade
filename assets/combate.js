// El combate de stats de la Subasta (subasta.html), dibujado a píxeles.
//
//   .ring
//     .escena            lo que tiembla con los golpes
//       canvas .fondo    el estadio, del color de la stat que se juega
//       .luchador × 2    los Pokémon: imágenes que se mueven con animate()
//       canvas .efectos  rayos, chispas, escudos…
//
// Una celda del canvas mide lo mismo que un píxel de los Pokémon (96×96), para que todo encaje.
// Aquí solo se dibuja: quién gana, los números y las pausas los lleva subasta.html.
const Combate = (() => {
    // Cada stat tiene su color y su forma de atacar (ver ATAQUES)
    const STATS = {
        hp: { color: '#4fb477', icono: 'corazon' }, atk: { color: '#e8573f', icono: 'espadas' }, def: { color: '#f5c542', icono: 'escudo' },
        spa: { color: '#5b8def', icono: 'explosion' }, spd: { color: '#3fbfad', icono: 'gema' }, spe: { color: '#f06fa6', icono: 'rayo' },
    };
    const ORO = '#f5c542', AZUL = '#5b8def', ROJO = '#e8573f', BLANCO = '#ffffff';
    const LADO = 96;            // lo que mide la imagen de un Pokémon
    const azar = (a, b) => a + Math.random() * (b - a);
    const calma = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

    let ring, escena, cFondo, cFx, g, celda = 2, W = 0, H = 0, xa = 0, xb = 0, suelo = 0;
    let color = ORO, plataformas = true, efectos = [], raf = 0, vigia = null;

    // ---------- Dibujo ----------
    const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
    const mezcla = (a, b, k) => { const x = rgb(a), y = rgb(b); return `#${x.map((v, i) => Math.round(v + (y[i] - v) * k).toString(16).padStart(2, '0')).join('')}`; };
    function elipse(c, x, y, rx, ry, tinta) {
        c.fillStyle = tinta;
        for (let f = -ry; f <= ry; f++) {
            const medio = Math.round(rx * Math.sqrt(1 - (f / (ry + 0.5)) ** 2));
            c.fillRect(Math.round(x) - medio, Math.round(y) + f, medio * 2 + 1, 1);
        }
    }
    const circulo = (c, x, y, r, tinta) => { if (r >= 0.5) elipse(c, x, y, Math.round(r), Math.round(r), tinta); };
    const punto = (c, x, y, t, tinta) => { c.fillStyle = tinta; c.fillRect(Math.round(x - t / 2), Math.round(y - t / 2), t, t); };
    function linea(c, x0, y0, x1, y1, grosor, tinta) {
        c.fillStyle = tinta;
        const n = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))));
        for (let i = 0; i <= n; i++) c.fillRect(Math.round(x0 + (x1 - x0) * i / n - grosor / 2), Math.round(y0 + (y1 - y0) * i / n - grosor / 2), grosor, grosor);
    }

    // El estadio: gradas con público, valla con el color de la stat y el campo con la Poké Ball pintada
    function pintarFondo() {
        const c = cFondo.getContext('2d'), valla = Math.round(suelo * 0.56), alto = 9;
        let semilla = 7;
        const fijo = () => (semilla = semilla * 16807 % 2147483647) / 2147483647;   // siempre el mismo público
        c.fillStyle = mezcla('#0f1218', color, 0.08); c.fillRect(0, 0, W, valla);
        const ropa = ['#2d3441', '#363e4d', '#414a5c', '#2f3644', '#4c566a'].map((t, i) => mezcla(t, color, 0.12 + i * 0.07));
        const filas = Math.ceil(valla / 10) + 1;
        for (let fila = filas; fila >= 0; fila--) for (let x = (fila % 2) * 6 - 6; x < W + 12; x += 12) {   // de atrás adelante
            const y = valla - 7 - fila * 10 + Math.round(fijo() * 2), lejos = Math.min(0.8, 0.12 + fila * 0.1);
            const piel = mezcla(mezcla('#7d8698', color, 0.18), '#0f1218', Math.min(0.88, lejos + fijo() * 0.2));
            c.fillStyle = mezcla(ropa[Math.floor(fijo() * ropa.length)], '#0f1218', lejos);
            c.fillRect(x + 1, y + 2, 9, 1); c.fillRect(x, y + 3, 11, 8);         // hombros
            c.fillStyle = piel; c.fillRect(x + 3, y - 4, 5, 6); c.fillRect(x + 2, y - 3, 7, 4);   // cabeza
            c.fillStyle = mezcla(piel, '#0f1218', 0.45);
            if (fijo() < 0.6) { c.fillRect(x + 3, y - 4, 5, 2); c.fillRect(x + 2, y - 3, 1, 2); c.fillRect(x + 8, y - 3, 1, 2); }   // pelo
            else c.fillRect(x + 2, y - 3, 8, 1);                                // visera
        }
        // Focos
        c.fillStyle = mezcla(color, BLANCO, 0.5); c.globalAlpha = 0.07;
        for (const [x0, x1] of [[W * 0.06, xa], [W * 0.94, xb]]) for (let y = 0; y < suelo; y++) {
            const k = y / suelo, medio = 3 + 34 * k;
            c.fillRect(Math.round(x0 + (x1 - x0) * k - medio), y, Math.round(medio * 2), 1);
        }
        c.globalAlpha = 1;
        // Valla
        c.fillStyle = mezcla('#1a1f29', color, 0.55); c.fillRect(0, valla, W, alto);
        c.fillStyle = mezcla(color, BLANCO, 0.35); c.fillRect(0, valla, W, 1);
        c.fillStyle = mezcla('#12151b', color, 0.25); c.fillRect(0, valla + alto, W, 2);
        c.fillStyle = mezcla('#1a1f29', color, 0.8);
        for (let x = 4; x < W; x += 14) for (let i = 0; i < 5; i++) c.fillRect(x + i, valla + 2 + i, 4, 1);
        // Campo
        const campo = mezcla('#222a38', color, 0.34), y0 = valla + alto + 2;
        c.fillStyle = campo; c.fillRect(0, y0, W, H - y0);
        c.fillStyle = mezcla(campo, '#0f1218', 0.16);
        for (let y = y0, paso = 2; y < H; y += paso * 2, paso += 2) c.fillRect(0, y, W, paso);   // franjas: más anchas cuanto más cerca
        const raya = mezcla(campo, BLANCO, 0.22), cx = W / 2, cy = Math.round((y0 + H) / 2), rx = Math.min(W * 0.24, 70), ry = Math.round((H - y0) * 0.4);
        c.fillStyle = raya; c.fillRect(0, cy, W, 1);
        for (let a = 0; a < 360; a += 0.5) {
            const s = Math.sin(a * Math.PI / 180), k = Math.cos(a * Math.PI / 180);
            c.fillRect(Math.round(cx + k * rx), Math.round(cy + s * ry), 2, 1);
        }
        elipse(c, cx, cy, Math.round(rx * 0.22), Math.max(2, Math.round(ry * 0.24)), raya);
        elipse(c, cx, cy, Math.round(rx * 0.22) - 2, Math.max(1, Math.round(ry * 0.24) - 1), campo);
        // Plataformas
        if (plataformas) for (const x of [xa, xb]) {
            elipse(c, x, suelo + 4, 40, 9, mezcla('#0f1218', color, 0.12));
            elipse(c, x, suelo + 2, 40, 9, mezcla('#2f3644', color, 0.55));
            elipse(c, x, suelo, 40, 9, mezcla('#6d7890', color, 0.62));
            elipse(c, x, suelo, 33, 6, mezcla('#525d72', color, 0.55));
        }
    }

    function medir() {
        const w = ring.clientWidth, h = ring.clientHeight;
        if (!w || !h) return;
        const cabe = Math.min(h / 124, w / 190), paso = cabe < 2.5 ? 4 : 2;
        celda = Math.max(1, Math.floor(cabe * paso) / paso);
        W = Math.ceil(w / celda); H = Math.ceil(h / celda);
        for (const c of [cFondo, cFx]) { c.width = W; c.height = H; c.style.width = `${W * celda}px`; c.style.height = `${H * celda}px`; }
        const aparte = Math.max(46, Math.min(92, W * 0.25));
        xa = Math.round(W / 2 - aparte); xb = Math.round(W / 2 + aparte); suelo = Math.round(H * 0.86);
        for (const [k, v] of Object.entries({ celda: `${celda}px`, xa, xb, suelo })) ring.style.setProperty(`--${k}`, v);
        pintarFondo(); colocarEquipo();
    }

    // ---------- Efectos: cada uno es una función que se pinta mientras dura (t en ms, k de 0 a 1) ----------
    function fx(dura, pinta, espera = 0) {
        if (!calma()) efectos.push({ nace: performance.now() + espera, dura, pinta });
    }
    function bucle(ahora) {
        if (!ring?.isConnected) return parar();
        raf = requestAnimationFrame(bucle);
        if (!ring.offsetParent) return;
        g.clearRect(0, 0, W, H);
        if (Math.random() < 0.05) flash();
        efectos = efectos.filter(e => ahora < e.nace + e.dura);
        efectos.forEach(e => { const t = ahora - e.nace; if (t >= 0) e.pinta(t, t / e.dura); });
    }
    function flash() {   // alguien hace una foto en la grada
        const x = azar(4, W - 4), y = azar(3, suelo * 0.5);
        fx(130, t => { punto(g, x, y, t < 70 ? 3 : 1, BLANCO); if (t < 70) { linea(g, x - 4, y, x + 4, y, 1, '#cfd8e6'); linea(g, x, y - 4, x, y + 4, 1, '#cfd8e6'); } });
    }
    function chispas(x, y, tinta, n = 18, fuerza = 1) {
        const p = Array.from({ length: n }, () => { const a = azar(0, Math.PI * 2), v = azar(30, 110) * fuerza; return { vx: Math.cos(a) * v, vy: Math.sin(a) * v - 25, t: Math.random() < 0.35 ? 3 : 2, vida: azar(0.5, 1) }; });
        fx(620, (t, k) => p.forEach(q => {
            if (k > q.vida) return;
            const s = t / 1000, roce = (1 - Math.exp(-3 * s)) / 3;
            punto(g, x + q.vx * roce, y + q.vy * roce + 90 * s * s, q.t, k < 0.25 ? BLANCO : k < 0.6 ? mezcla(tinta, BLANCO, 0.35) : tinta);
        }));
    }
    function impacto(x, y, tinta, r = 22) {
        const puntas = Array.from({ length: 9 }, (_, i) => ({ a: i * Math.PI * 2 / 9 + azar(-0.2, 0.2), l: azar(0.8, 1.35) }));
        fx(340, (t, k) => {
            const abre = 1 - (1 - k) ** 3;
            puntas.forEach(p => linea(g, x + Math.cos(p.a) * r * abre * 0.6, y + Math.sin(p.a) * r * abre * 0.6, x + Math.cos(p.a) * r * abre * p.l, y + Math.sin(p.a) * r * abre * p.l, k < 0.5 ? 3 : 1, k < 0.4 ? BLANCO : tinta));
            if (k < 0.55) { circulo(g, x, y, r * 0.62 * (1 - k), tinta); circulo(g, x, y, r * 0.42 * (1 - k), BLANCO); }
        });
        chispas(x, y, tinta);
    }
    function polvo(x) {
        const p = Array.from({ length: 12 }, (_, i) => ({ x: x + (i - 5.5) * 5, vx: (i - 5.5) * 3.4, r: azar(2.5, 5) }));
        fx(520, (t, k) => p.forEach(q => circulo(g, q.x + q.vx * k, suelo - 7 * k, q.r * (1 - k), k < 0.5 ? '#c9cfda' : '#8791a3')));
    }
    function rayo(de, a, tinta, dura, grosor = 5) {
        const oscuro = mezcla(tinta, '#12151b', 0.35), claro = mezcla(tinta, BLANCO, 0.6), n = Math.max(1, Math.abs(a.x - de.x)), sentido = Math.sign(a.x - de.x);
        fx(dura, (t, k) => {
            const llega = Math.min(1, t / 130), gr = grosor * (k > 0.75 ? (1 - k) * 4 : 1);
            for (let i = 0; i < n * llega; i++) {
                const x = Math.round(de.x + sentido * i), y = de.y + (a.y - de.y) * i / n + Math.sin(i * 0.22 - t * 0.035) * 1.6;
                const m = Math.max(0.5, gr + Math.sin(i * 0.5 - t * 0.05));
                for (const [f, c] of [[m + 1.5, oscuro], [m, tinta], [m * 0.6, claro], [m * 0.3, BLANCO]]) { g.fillStyle = c; g.fillRect(x, Math.round(y - f), 1, Math.max(1, Math.round(f * 2))); }
            }
        });
    }
    function cargar(p, tinta, dura) {   // la energía se junta en un punto
        const q = Array.from({ length: 18 }, () => ({ a: azar(0, Math.PI * 2), d: azar(18, 34), n: azar(0, 0.6) }));
        fx(dura, (t, k) => {
            q.forEach(o => { const e = (k - o.n) / 0.4; if (e > 0 && e < 1) punto(g, p.x + Math.cos(o.a) * o.d * (1 - e), p.y + Math.sin(o.a) * o.d * (1 - e), 2, e < 0.5 ? tinta : BLANCO); });
            circulo(g, p.x, p.y, 8 * k + Math.sin(t * 0.05), tinta); circulo(g, p.x, p.y, 5 * k, BLANCO);
        });
    }
    function escudo(x, y, sentido, tinta, dura, golpe) {   // medio hexágono delante de quien defiende; brilla al recibir
        const lados = [[-7, -30], [3, -20], [7, 0], [3, 20], [-7, 30]].map(([a, b]) => [x + a * sentido, y + b]);
        fx(dura, t => {
            const sube = Math.min(1, t / 140), duro = t > golpe && t < golpe + 160;
            for (let i = 0; i < 4; i++) {
                const [p, q] = [lados[i], lados[i + 1]].map(([a, b]) => [a, y + (b - y) * sube]);
                linea(g, p[0], p[1], q[0], q[1], duro ? 6 : 4, mezcla(tinta, '#12151b', 0.3));
                linea(g, p[0], p[1], q[0], q[1], duro ? 4 : 2, duro ? BLANCO : tinta);
            }
            if (t > dura - 160 && Math.floor(t / 40) % 2) return;
            for (let i = -2; i <= 2; i++) linea(g, x - 5 * sentido, y + i * 10 * sube, x + (4 - Math.abs(i) * 2) * sentido, y + i * 10 * sube, 1, mezcla(tinta, BLANCO, 0.4));
        });
    }

    // ---------- Los Pokémon ----------
    const px = n => `${n * celda}px`;
    const X = l => l.lado === 'izq' ? xa : xb;
    const centro = l => ({ x: X(l), y: suelo - l.alto / 2 });
    const boca = l => ({ x: X(l) + Math.max(14, l.ancho / 2 - 2) * l.dir, y: suelo - l.alto * 0.58 });   // de donde salen los rayos
    const delante = l => ({ x: X(l) + Math.min(44, l.ancho / 2 + 5) * l.dir, y: suelo - 32 });           // donde pone el escudo
    const mover = (el, pasos, ms, mas = {}) => calma() ? null : el.animate(pasos, { duration: ms, easing: 'ease-out', ...mas });
    // Los Pokémon no están pegados abajo en su imagen: se mide lo que ocupan para que pisen el suelo.
    function medida(img) {
        try {
            const c = document.createElement('canvas'); c.width = c.height = LADO;
            const k = c.getContext('2d', { willReadFrequently: true }); k.drawImage(img, 0, 0, LADO, LADO);
            const d = k.getImageData(0, 0, LADO, LADO).data, tinta = (x, y) => d[(y * LADO + x) * 4 + 3] > 40;
            let arriba = LADO, abajo = 0, izq = LADO, der = 0;
            for (let y = 0; y < LADO; y++) for (let x = 0; x < LADO; x++) if (tinta(x, y)) { arriba = Math.min(arriba, y); abajo = Math.max(abajo, y); izq = Math.min(izq, x); der = Math.max(der, x); }
            return abajo < arriba ? null : { alto: abajo - arriba + 1, ancho: der - izq + 1, hueco: LADO - 1 - abajo };
        } catch (e) { return null; /* sin permiso para leer la imagen: se queda donde estaba */ }
    }
    function asentar(l) {
        const m = medida(l.img);
        if (!m) return;
        l.alto = m.alto; l.ancho = m.ancho;
        l.cuerpo.style.setProperty('--hueco', m.hueco);
    }
    function crear(lado, id) {
        const el = document.createElement('div');
        el.className = `luchador ${lado}${id ? '' : ' vacio'}`;
        el.innerHTML = `<div class="cuerpo">${id ? '<img crossorigin="anonymous" alt="">' : icono('cruz')}</div>`;
        const l = { lado, id, el, cuerpo: el.firstElementChild, img: el.querySelector('img'), dir: lado === 'izq' ? 1 : -1, alto: 56, ancho: 56 };
        if (id) {
            l.img.onload = () => asentar(l);
            l.img.onerror = () => { l.img.onerror = null; l.img.removeAttribute('crossorigin'); l.img.src = spriteURL(id); };
            l.img.src = spriteURL(id);
        }
        escena.insertBefore(el, cFx);
        return l;
    }
    function entrar(l) {   // sale de la Poké Ball: destello y silueta blanca que crece
        const { x } = centro(l), y = suelo - 28;
        fx(420, (t, k) => {
            if (k < 0.4) circulo(g, x, y, 30 * k / 0.4, BLANCO);
            else if (k < 0.65) circulo(g, x, y, 30 * (1 - (k - 0.4) / 0.25), BLANCO);
            const r = 14 + 40 * k;                                      // aro que se abre
            for (let i = 0; i < 48; i++) { if (k > 0.6 && i % 2) continue; const a = i * Math.PI / 24; punto(g, x + Math.cos(a) * r, y + Math.sin(a) * r, k < 0.6 ? 3 : 2, k < 0.5 ? BLANCO : '#ff9d92'); }
        });
        chispas(x, y, ROJO, 12, 0.8);
        mover(l.cuerpo, [{ scale: 0.1, filter: 'brightness(0) invert(1)' }, { scale: 1.1, filter: 'brightness(0) invert(1)', offset: 0.6 }, { scale: 1, filter: 'none' }], 460);
    }
    function quitar(l) {
        l.el.querySelectorAll('*').forEach(e => e.getAnimations().forEach(a => a.cancel()));
        l.el.remove();
    }
    const sacudir = (fuerza = 3) => mover(escena, [0, 1, -1, 0.6, -0.5, 0].map((k, i) => ({ transform: `translate(${px(fuerza * k)}, ${px(i % 2 ? 1 : 0)}) scale(${k ? 1.03 : 1})` })), 300);
    function herir(l, empuje = 6) {
        mover(l.cuerpo, ['none', 'brightness(0) invert(1)', 'none', 'brightness(0) invert(1)', 'none'].map(filter => ({ filter })), 420, { easing: 'steps(1)' });
        mover(l.el, [{ transform: 'none' }, { transform: `translateX(${px(-empuje * l.dir)})`, offset: 0.25 }, { transform: 'none' }], 420);
    }
    function caer(l) {   // debilitado: se hunde tras la plataforma, como en los juegos
        l.cuerpo.classList.add('debilitado');
        polvo(X(l));
        if (l.img) mover(l.img, [{ translate: '0 0' }, { translate: '0 100%' }], 380, { easing: 'ease-in' });
        l.el.classList.add('fuera');
    }
    const celebrar = l => mover(l.el, [0, -12, 0, -8, 0].map((y, i) => ({ transform: `translateY(${px(y)})`, easing: i % 2 ? 'ease-in' : 'ease-out' })), 620);

    // ---------- Un ataque por stat. `a` gana y `b` pierde ----------
    const ATAQUES = {
        // PS: le chupa la vida
        async hp(a, b, pausa) {
            const tinta = STATS.hp.color, de = centro(b), a1 = centro(a);
            mover(b.el, Array.from({ length: 9 }, (_, i) => ({ transform: `translateX(${px(i % 2 ? 1 : -1)})` })), 850);
            for (let i = 0; i < 18; i++) {
                const y0 = azar(-16, 16), arco = azar(-34, 14), r = Math.random() < 0.4 ? 3 : 2;
                fx(560, (t, k) => {
                    for (let e = 0; e < 4; e++) {
                        const q = k - e * 0.035; if (q < 0) return;
                        const s = q * q * (3 - 2 * q);
                        const x = de.x + (a1.x - de.x) * s, y = de.y + y0 * (1 - s) + (a1.y - de.y) * s + arco * Math.sin(Math.PI * s);
                        if (e) punto(g, x, y, Math.max(1, r - e), tinta); else { circulo(g, x, y, r, mezcla(tinta, BLANCO, 0.4)); punto(g, x, y, 2, BLANCO); }
                    }
                }, i * 34);
            }
            await pausa(560);
            mover(a.cuerpo, [{ filter: 'none' }, { filter: 'brightness(1.7) saturate(1.3)' }, { filter: 'none' }], 620);
            await pausa(420);
            herir(b, 2);
        },
        // Ataque: embestida y tres zarpazos
        async atk(a, b, pausa) {
            const tinta = STATS.atk.color, p = centro(b), lejos = (xb - xa - 44) * a.dir;
            mover(a.el, [{ transform: 'none' }, { transform: `translateX(${px(-10 * a.dir)})`, offset: 0.34, easing: 'ease-in' }, { transform: `translateX(${px(lejos)})`, offset: 0.52 }, { transform: `translateX(${px(lejos)})`, offset: 0.68 }, { transform: 'none' }], 820);
            await pausa(420);
            impacto(p.x, p.y, tinta, 26);
            [-9, 0, 9].forEach((d, i) => fx(230, (t, k) => {
                const x0 = p.x + d + 15 * a.dir, x1 = p.x + d - 15 * a.dir, fin = Math.min(1, k * 2.2), ini = Math.max(0, k * 2 - 1);
                linea(g, x0 + (x1 - x0) * ini, p.y - 22 + 44 * ini, x0 + (x1 - x0) * fin, p.y - 22 + 44 * fin, 4, tinta);
                linea(g, x0 + (x1 - x0) * ini, p.y - 22 + 44 * ini, x0 + (x1 - x0) * fin, p.y - 22 + 44 * fin, 2, BLANCO);
            }, i * 55));
            sacudir(4); herir(b, 12);
            await pausa(460);
        },
        // Defensa: el que pierde se estrella contra el escudo
        async def(a, b, pausa) {
            const tinta = STATS.def.color, { x, y } = delante(a), lejos = (Math.abs(X(b) - x) - Math.min(38, b.ancho / 2)) * b.dir;
            escudo(x, y, a.dir, tinta, 1000, 420);
            mover(b.el, [{ transform: 'none' }, { transform: `translateX(${px(-9 * b.dir)})`, offset: 0.28, easing: 'ease-in' }, { transform: `translateX(${px(lejos)})`, offset: 0.42 }, { transform: `translate(${px(lejos * 0.45)}, ${px(-24)}) rotate(${-150 * b.dir}deg)`, offset: 0.68, easing: 'ease-in' }, { transform: 'rotate(0deg)' }], 1000);
            await pausa(420);
            impacto(x + 5 * a.dir, y, tinta, 20);
            sacudir(3);
            mover(a.el, [{ transform: 'none' }, { transform: `translateX(${px(-4 * a.dir)})`, offset: 0.2 }, { transform: 'none' }], 300);
            await pausa(560);
            sacudir(2); herir(b, 2);
        },
        // Ataque especial: carga y rayo
        async spa(a, b, pausa) {
            const tinta = STATS.spa.color, sale = boca(a), p = centro(b);
            cargar(sale, tinta, 460);
            mover(a.el, [{ transform: 'none' }, { transform: `translateX(${px(-5 * a.dir)})` }], 440, { fill: 'forwards' })?.finished.then(m => m.cancel()).catch(() => {});
            await pausa(450);
            rayo(sale, p, tinta, 620, 6);
            await pausa(130);
            sacudir(4); herir(b, 14); impacto(p.x, p.y, tinta, 24);
            await pausa(240);
            impacto(p.x + 5, p.y - 8, tinta, 18);
            await pausa(280);
        },
        // Defensa especial: el rayo del otro rebota
        async spd(a, b, pausa) {
            const tinta = STATS.spd.color, muro = delante(a), sale = boca(b), p = centro(b);
            cargar(sale, '#a98be0', 340);
            escudo(muro.x, muro.y, a.dir, tinta, 1150, 460);
            await pausa(330);
            rayo(sale, { x: muro.x + 7 * a.dir, y: muro.y }, '#a98be0', 420, 4);
            await pausa(150);
            chispas(muro.x + 6 * a.dir, muro.y, tinta, 14);
            await pausa(270);
            rayo({ x: muro.x + 7 * a.dir, y: muro.y }, p, tinta, 460, 5);
            await pausa(130);
            sacudir(3); herir(b, 12); impacto(p.x, p.y, tinta, 24);
            await pausa(360);
        },
        // Velocidad: desaparece y lo cruza tres veces
        async spe(a, b, pausa) {
            const tinta = STATS.spe.color, p = centro(b), rayas = Array.from({ length: 26 }, () => ({ y: azar(6, suelo), v: azar(0.5, 1.1), l: azar(20, 60), x: azar(0, W) }));
            fx(900, (t, k) => rayas.forEach(r => {
                const x = (r.x + t * r.v * 0.5) % (W + r.l) - r.l, l = r.l * Math.min(1, (1 - k) * 4);
                g.fillStyle = r.v > 0.9 ? BLANCO : tinta; g.fillRect(Math.round(a.dir > 0 ? x : W - x - l), Math.round(r.y), Math.round(l), 1);
            }));
            mover(a.el, [{ opacity: 0 }, { opacity: 0 }], 830);
            for (let i = 0; i < 3; i++) {
                const s = i % 2 ? -a.dir : a.dir, y = [0, -14, -4][i];
                if (!calma()) for (let e = 0; e < 3; e++) {
                    const f = a.el.cloneNode(true);
                    f.classList.add('estela');
                    escena.insertBefore(f, cFx);
                    const d = X(b) - X(a), o = (0.95 - e * 0.32);
                    f.animate([{ transform: `translate(${px(d - 60 * s)}, ${px(y)})`, opacity: 0 }, { transform: `translate(${px(d)}, ${px(y)})`, opacity: o, offset: 0.5 }, { transform: `translate(${px(d + 60 * s)}, ${px(y)})`, opacity: 0 }],
                        { duration: 230, delay: e * 32, fill: 'both' }).finished.catch(() => {}).then(() => f.remove());
                }
                await pausa(120);
                impacto(p.x + azar(-8, 8), p.y + azar(-10, 10), tinta, 16); herir(b, 5); sacudir(2);
                await pausa(150);
            }
        },
    };
    // Empate: chocan en el centro y los dos salen rebotados
    async function choque(a, b, pausa) {
        const y = suelo - 34, mitad = (xb - xa) / 2 - 24;
        for (const l of [a, b]) mover(l.el, [{ transform: 'none' }, { transform: `translateX(${px(-10 * l.dir)})`, offset: 0.3, easing: 'ease-in' }, { transform: `translateX(${px(mitad * l.dir)})`, offset: 0.45 }, { transform: `translate(${px(mitad * 0.3 * l.dir)}, ${px(-12)})`, offset: 0.68, easing: 'ease-in' }, { transform: 'none' }], 900);
        await pausa(405);
        impacto(W / 2, y, ORO, 30);
        fx(420, (t, k) => { for (let i = 0; i < 60; i++) { const q = i * Math.PI / 30; punto(g, W / 2 + Math.cos(q) * 60 * k, y + Math.sin(q) * 30 * k, k < 0.5 ? 2 : 1, k < 0.4 ? BLANCO : ORO); } });
        sacudir(5);
        await pausa(500);
    }
    // Desempate: los dos rayos se empujan y al final uno puede más. `gana` es 'izq', 'der' o nada.
    async function pulso(a, b, gana, ms, pausa) {
        const y = suelo - 32, x0 = boca(a).x, x1 = boca(b).x, medio = W / 2, total = ms + 420;
        cargar({ x: x0, y }, ROJO, 420); cargar({ x: x1, y }, AZUL, 420);
        await pausa(420);
        const tramo = (de, a, tinta, t) => {
            const s = Math.sign(a - de) || 1;
            for (let x = de, i = 0; s > 0 ? x < a : x > a; x += s, i++) {
                const yy = y + Math.sin(i * 0.22 - t * 0.04) * 1.6, m = 6 + Math.sin(i * 0.5 - t * 0.05);
                for (const [f, c] of [[m + 1.5, mezcla(tinta, '#12151b', 0.35)], [m, tinta], [m * 0.6, mezcla(tinta, BLANCO, 0.6)], [m * 0.3, BLANCO]]) { g.fillStyle = c; g.fillRect(Math.round(x), Math.round(yy - f), 1, Math.round(f * 2)); }
            }
        };
        fx(total, t => {
            const vaiven = Math.sin(t * 0.0042) * 16 + Math.sin(t * 0.011) * 5, e = Math.max(0, (t - ms) / 420);
            const m = medio + vaiven * (1 - e) + (gana === 'izq' ? x1 + 20 - medio : gana === 'der' ? x0 - 20 - medio : 0) * e * e;
            tramo(x0, m, ROJO, t); tramo(x1, m, AZUL, t);
            const r = 13 + Math.sin(t * 0.06) * 2;
            circulo(g, m, y, r + 2, ORO); circulo(g, m, y, r, '#fff3b0'); circulo(g, m, y, r * 0.6, BLANCO);
            for (let i = 0; i < 5; i++) { const q = azar(0, Math.PI * 2), d = azar(r, r + 14); punto(g, m + Math.cos(q) * d, y + Math.sin(q) * d, 2, i % 2 ? ORO : BLANCO); }
        });
        const tiembla = l => mover(l.el, Array.from({ length: 41 }, (_, i) => ({ transform: `translateX(${px(i % 2 ? 0.7 : -0.7)})` })), ms);
        tiembla(a); tiembla(b);
        await pausa(total);
        for (const l of gana ? [gana === 'izq' ? b : a] : [a, b]) { const p = centro(l); impacto(p.x, p.y, ORO, 32); chispas(p.x, p.y, ROJO, 26, 1.4); herir(l, 14); }
        sacudir(6);
        await pausa(450);
    }
    // El equipo ganador, en fila y dando saltos
    function formar(ids) {
        plataformas = false; pintarFondo();
        ids.forEach(id => crear('campeon', id));   // no «equipo»: es la clase de los paneles de la partida y les pondría su fondo
        colocarEquipo();
    }
    function colocarEquipo() {   // también al girar el móvil
        const equipo = [...escena.querySelectorAll('.luchador.campeon')];
        const hueco = Math.min(58, (W - 58) / 5), talla = Math.max(0.42, Math.min(0.8, hueco / 62));
        equipo.forEach((el, i) => {
            el.style.cssText = `--x:${W / 2 + (i - (equipo.length - 1) / 2) * hueco}; --talla:${talla}; --fondo:${i % 2 ? -5 : 3}; --turno:${(i * 137) % 700}ms; z-index:${i % 2 ? 0 : 1}`;
        });
    }

    // ---------- Montaje ----------
    function montar(el) {
        parar();
        ring = el;
        ring.innerHTML = '<div class="escena"><canvas class="fondo"></canvas><canvas class="efectos"></canvas></div>';
        escena = ring.firstElementChild; [cFondo, cFx] = escena.children; g = cFx.getContext('2d');
        color = ORO; plataformas = true;
        medir();
        vigia = new ResizeObserver(medir); vigia.observe(ring);
        if (!calma()) raf = requestAnimationFrame(bucle);
    }
    function parar() {
        cancelAnimationFrame(raf); vigia?.disconnect();
        raf = 0; vigia = null; efectos = [];
    }
    return {
        STATS, montar, parar, crear, entrar, quitar, caer, celebrar, choque, pulso, formar,
        ambiente(tinta) { color = tinta; if (W) pintarFondo(); },
        atacar: (stat, a, b, pausa) => ATAQUES[stat](a, b, pausa),
        vaciar() { efectos = []; escena.querySelectorAll('.luchador').forEach(e => e.remove()); },
        precargar: ids => ids.forEach(id => { const i = new Image(); i.crossOrigin = 'anonymous'; i.src = spriteURL(id); }),
        ORO,
        medida, pincel: { mezcla, elipse, circulo, punto, linea },     // también los usa assets/teatro.js
    };
})();
