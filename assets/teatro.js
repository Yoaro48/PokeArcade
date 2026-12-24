// La sala de subastas (subasta.html), dibujada a píxeles con las mismas herramientas que el combate.
//
//   .teatro
//     canvas .fondo      pared, cuadros (assets/cuadros.js), focos, tarima y peana
//     .subastador        Meowth, detrás del atril
//     .vendido-ahora     el Pokémon que se subasta, de pie en la peana
//     canvas .frente     telón, atril con el martillo, cofre de la puja, público (assets/publico.js) y chispas
//
// Aquí solo se dibuja: qué sale, quién puja y cuánto queda lo lleva subasta.html.
const Teatro = (() => {
    const { mezcla, elipse, circulo, punto, linea } = Combate.pincel;
    const ORO = '#f5c542', ORO_CLARO = '#ffe79a', ORO_OSCURO = '#a8702a', NEGRO = '#140a14';
    const TELA = ['#5e0f1f', '#7d1428', '#a01c32', '#c22b40', '#de4a55'];
    const SUBASTADOR = 52;      // Meowth
    const PASO = 45;            // ms entre dibujos: a píxeles no hace falta más
    const calma = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
    const azar = (a, b) => a + Math.random() * (b - a);

    let caja, cFondo, cFrente, cTela, g, img, meowth, celda = 2, W = 0, H = 0, cx = 0, suelo = 0, piso = 0, borde = 0, aparte = 0;
    let raf = 0, ultimo = 0, vigia = null, telon = { de: 1, a: 1, t0: 0, ms: 1 }, pintado = -1, golpe = -1e9, jaleo = -1e9, chispas = [], palas = [];
    let cuadros = [], cofre = { oro: 0, tapa: 0, meta: 0, desde: 0, toque: -1e9 };

    // ---------- Lo que no se mueve ----------
    function pintarFondo() {
        const c = cFondo.getContext('2d');
        // Pared de damasco, más oscura hacia arriba
        for (let y = 0; y < piso; y++) { c.fillStyle = mezcla('#2b0c24', '#6b2145', y / piso); c.fillRect(0, y, W, 1); }
        for (let fila = 0; fila * 9 < piso; fila++) for (let x = (fila % 2) * 9 - 9; x < W; x += 18) {
            const y = fila * 9, tinta = mezcla(mezcla('#2b0c24', '#6b2145', y / piso), '#e07a8c', 0.13);
            c.fillStyle = tinta;
            for (let i = 0; i < 4; i++) { c.fillRect(x + 9 - i, y + i, 1, 1); c.fillRect(x + 9 + i, y + i, 1, 1); c.fillRect(x + 6 + i, y + 4 + i, 1, 1); c.fillRect(x + 12 - i, y + 4 + i, 1, 1); }
            c.fillRect(x + 8, y + 3, 3, 2);
        }
        // Dos cuadros: a la izquierda (encima de Meowth) uno apaisado, y a la derecha uno alto
        cuadros.forEach((cuadro, i) => Cuadros.colgar(c, cuadro, cx + (i ? 1 : -1) * Math.min(60, W * 0.265), 19));
        // Zócalo
        c.fillStyle = '#4a2320'; c.fillRect(0, piso - 9, W, 9);
        c.fillStyle = '#6b3428'; for (let x = 3; x < W; x += 16) c.fillRect(x, piso - 7, 12, 5);
        c.fillStyle = ORO; c.fillRect(0, piso - 10, W, 1); c.fillStyle = ORO_OSCURO; c.fillRect(0, piso - 9, W, 1);
        // Tarima: tablones que se abren hacia el público
        const filo = H - 18;
        for (let y = piso; y < filo; y++) {
            const ancho = 9 + 15 * (y - piso) / (filo - piso);
            for (let i = Math.floor(-cx / ancho) - 1; i * ancho < W - cx; i++) {
                const x = Math.round(cx + i * ancho), fin = Math.round(cx + (i + 1) * ancho);
                c.fillStyle = ['#a8623a', '#b56c40', '#9d5a35'][((i % 3) + 3) % 3]; c.fillRect(x, y, fin - x, 1);
                c.fillStyle = '#74402a'; c.fillRect(x, y, 1, 1);
            }
        }
        c.fillStyle = '#5a2f22'; c.fillRect(0, piso, W, 2);
        // Filo del escenario, con sus luces
        c.fillStyle = ORO; c.fillRect(0, filo, W, 2); c.fillStyle = ORO_OSCURO; c.fillRect(0, filo + 2, W, 1);
        for (let y = filo + 3; y < H; y++) { c.fillStyle = mezcla('#c26a4a', '#6b2145', Math.min(1, (y - filo - 3) / 9)); c.fillRect(0, y, W, 1); }   // el foso, con la luz del escenario
        // Luz de los focos sobre la peana
        c.fillStyle = '#ffe9b0';
        for (const x0 of [W * 0.2, W * 0.8]) for (let y = 0; y < suelo + 4; y++) {
            const k = y / suelo, medio = 3 + 30 * k; c.globalAlpha = 0.075;
            c.fillRect(Math.round(x0 + (cx - x0) * k - medio), y, Math.round(medio * 2), 1);
        }
        c.globalAlpha = 0.16; elipse(c, cx, suelo + 6, 50, 10, '#ffe9b0'); c.globalAlpha = 1;
        // Peana: terciopelo azul con cantos dorados
        elipse(c, cx, suelo + 12, 36, 7, '#5a2f22');
        for (let i = 10; i >= 0; i--) elipse(c, cx, suelo + i, 33, 7, i > 7 ? ORO_OSCURO : i > 5 ? ORO : mezcla('#1f3a7a', '#3f6fd1', 1 - i / 6));
        elipse(c, cx, suelo, 33, 7, ORO); elipse(c, cx, suelo, 31, 6, ORO_CLARO); elipse(c, cx, suelo, 29, 5, '#3563c4'); elipse(c, cx, suelo, 23, 3, '#4b7de0');
        // Alfombra del cofre
        elipse(c, cx + aparte, suelo + 7, 22, 5, '#74402a'); elipse(c, cx + aparte, suelo + 5, 22, 5, ORO_OSCURO); elipse(c, cx + aparte, suelo + 5, 21, 4, '#7a2ca0'); elipse(c, cx + aparte, suelo + 5, 18, 3, '#9a42c8');
    }

    // ---------- Telón: cada hoja va de la pared a su borde; al abrirse se recoge en los lados ----------
    function pintarTelon(abre) {
        const c = cTela.getContext('2d'), recogido = borde, bajo = suelo + 7, lazo = Math.round(bajo * 0.62);
        c.clearRect(0, 0, W, H);
        const hoja = cx + 2 + (recogido - cx - 2) * abre;
        for (let y = 0; y < bajo; y++) {
            const cintura = 1 - 0.5 * abre * Math.exp(-(((y - lazo) / (y < lazo ? 30 : 13)) ** 2)), ancho = Math.max(3, Math.round(hoja * cintura));
            for (let x = 0; x < ancho; x++) {
                const u = x / ancho, onda = Math.sin(u * 7 * Math.PI * 2 + 0.6) * 0.5 + 0.5, sombra = y < 22 ? 1 : 0;
                const tono = Math.max(0, Math.min(4, Math.round(onda * 4) - sombra - (y > bajo - 5 ? 1 : 0)));
                c.fillStyle = y >= bajo - 3 ? (x % 2 ? ORO : ORO_OSCURO) : TELA[tono];
                c.fillRect(x, y, 1, 1); c.fillRect(W - 1 - x, y, 1, 1);
            }
        }
        if (abre > 0.9) {        // el cordón que recoge cada hoja
            const medio = Math.round(hoja * 0.5) + 1;
            for (const x of [0, W - medio]) { c.fillStyle = ORO_OSCURO; c.fillRect(x, lazo - 1, medio, 4); c.fillStyle = ORO; c.fillRect(x, lazo - 1, medio, 2); }
            for (const x of [medio - 2, W - medio - 1]) { c.fillStyle = ORO; c.fillRect(x, lazo + 3, 3, 6); c.fillStyle = ORO_OSCURO; c.fillRect(x, lazo + 9, 1, 3); c.fillRect(x + 2, lazo + 9, 1, 3); }
        }
        // Bambalina de arriba, con ondas y flecos
        const n = Math.max(5, Math.round(W / 34)), tramo = W / n;
        for (let x = 0; x < W; x++) {
            const u = (x % tramo) / tramo, cae = Math.round(11 + 6 * Math.sin(u * Math.PI));
            c.fillStyle = TELA[Math.max(0, Math.min(4, Math.round(1.4 + 2 * Math.sin(u * Math.PI) + 0.8 * Math.sin(u * Math.PI * 6))))]; c.fillRect(x, 0, 1, cae);
            c.fillStyle = ORO; c.fillRect(x, cae, 1, 1); c.fillStyle = x % 2 ? ORO : ORO_OSCURO; c.fillRect(x, cae + 1, 1, 2);
        }
        c.fillStyle = ORO; c.fillRect(0, 0, W, 2); c.fillStyle = ORO_OSCURO; c.fillRect(0, 2, W, 1);
        pintado = abre;
    }

    // ---------- Lo que se mueve ----------
    const BUTACA = 19;          // lo que ocupa cada uno del público
    const { ANCHO, ALTO } = Publico;
    let butacas = [];
    function publico(t) {
        const animado = t - jaleo < 1300;
        for (const [i, { dibujo, reves }] of butacas.entries()) {
            const x = i * BUTACA + (i * 7) % 3 - 8, salto = animado ? Math.abs(Math.sin(t / 90 + i * 1.7)) * 3 : Math.sin(t / 700 + i * 2.1) > 0.6 ? 1 : 0;
            const y = Math.round(H - ALTO + 1 - salto), pala = palas.find(p => p.i === i && t < p.fin);
            if (pala) {              // levanta la paleta para pujar
                const px = x + ANCHO - 1;
                g.fillStyle = NEGRO; g.fillRect(px - 1, y - 6, 4, 22); g.fillStyle = '#c98a4b'; g.fillRect(px, y - 6, 2, 22);
                circulo(g, px + 1, y - 10, 7, NEGRO); circulo(g, px + 1, y - 10, 6, pala.color); circulo(g, px + 1, y - 10, 4, '#fff4e0'); g.fillStyle = pala.color; g.fillRect(px, y - 12, 2, 5);
            }
            if (reves) { g.save(); g.translate(x + ANCHO, y); g.scale(-1, 1); g.drawImage(dibujo, 0, 0); g.restore(); }
            else g.drawImage(dibujo, x, y);
        }
    }
    function atril(t) {
        const x = cx - aparte, y = suelo + 8, alto = 27, dt = t - golpe;
        g.fillStyle = NEGRO; g.fillRect(x - 13, y - alto - 1, 27, alto + 1);
        g.fillStyle = '#7a4128'; g.fillRect(x - 11, y - alto + 3, 23, alto - 3);
        g.fillStyle = '#93522f'; g.fillRect(x - 9, y - alto + 6, 19, alto - 9);
        g.fillStyle = '#b56c40'; g.fillRect(x - 13, y - alto, 27, 3); g.fillStyle = ORO; g.fillRect(x - 13, y - alto + 3, 27, 1); g.fillRect(x - 11, y - 2, 23, 1);
        circulo(g, x, y - 12, 6, ORO_OSCURO); circulo(g, x, y - 13, 6, ORO); circulo(g, x, y - 13, 4, ORO_OSCURO); circulo(g, x, y - 13, 3, ORO_CLARO);
        // Martillo: en reposo, o dando tres golpes
        const da = dt >= 0 && dt < 900, fase = (dt % 300) / 300, sube = da ? (fase < 0.55 ? fase / 0.55 : 1 - (fase - 0.55) / 0.12) : 0, a = Math.max(0, Math.min(1, sube)) * 1.1;
        const px = x + 1, py = y - alto - 3, mx = px + Math.cos(a) * 11, my = py - Math.sin(a) * 11;
        g.fillStyle = '#5a2f22'; g.fillRect(x + 7, y - alto - 2, 9, 2);
        linea(g, px, py, mx, my, 2, '#d9a066');
        const nx = Math.sin(a), ny = Math.cos(a);
        linea(g, mx - nx * 4, my - ny * 4, mx + nx * 3, my + ny * 3, 5, '#5a2f22'); linea(g, mx - nx * 3, my - ny * 3, mx + nx * 2, my + ny * 2, 3, '#a8623a');
        if (da && fase > 0.62 && fase < 0.85) for (const [i, j] of [[-7, -3], [9, -3], [-4, -8], [6, -8], [1, -10]]) linea(g, x + 11 + i * 0.6, y - alto - 3 + j * 0.6, x + 11 + i, y - alto - 3 + j, 1, ORO_CLARO);
    }
    // El cofre de la puja: se abre con la primera y el oro sube con cada una. Al venderse, se cierra.
    function pintarCofre(t) {
        const abierto = cofre.meta > 0 && t >= cofre.desde, dt = Math.min(1, PASO / 160), bote = t - cofre.toque < 170 ? 2 : 0;
        if (calma()) { cofre.tapa = abierto ? 1 : 0; cofre.oro = cofre.meta; }
        cofre.tapa += Math.sign((abierto ? 1 : 0) - cofre.tapa) * Math.min(dt, Math.abs((abierto ? 1 : 0) - cofre.tapa));
        cofre.oro += (cofre.meta - cofre.oro) * (cofre.meta > cofre.oro ? 0.22 : 0.4);
        const x = cx + aparte, y = suelo + 6 - bote, alto = 12, boca = y - alto, k = cofre.tapa;
        const rect = (i, j, w, h, tinta) => { g.fillStyle = tinta; g.fillRect(x + i, j, w, h); };
        if (k > 0.5) {           // tapa levantada: se ve por dentro
            const a = Math.round((k - 0.5) * 2 * 11);
            rect(-15, boca - a - 1, 31, a + 2, NEGRO); rect(-14, boca - a, 29, a + 1, '#4a2320'); rect(-14, boca - a, 29, 2, ORO); rect(-14, boca - a, 2, a, ORO_OSCURO); rect(13, boca - a, 2, a, ORO_OSCURO);
            g.globalAlpha = 0.16 * k; elipse(g, x, boca - 2, 24, 15, ORO_CLARO); g.globalAlpha = 0.18 * k; elipse(g, x, boca - 2, 17, 10, ORO_CLARO); g.globalAlpha = 1;
            const colmo = Math.round((2 + 9 * Math.min(1, cofre.oro / 20)) * Math.min(1, (k - 0.5) * 3));      // el oro, en un solo montón
            for (let f = 0; f <= colmo; f++) {
                const medio = Math.round(13 * Math.sqrt(1 - (f / (colmo + 1.2)) ** 2)); rect(-medio, boca - f, medio * 2 + 1, 1, f > colmo - 2 ? ORO_CLARO : ORO);
                for (let i = -medio + 1; i < medio; i++) if ((i * 5 + f * 7) % 11 === 0) rect(i, boca - f, 2, 1, f % 2 ? ORO_OSCURO : ORO_CLARO);
            }
            const brillo = Math.floor(t / 220) % 6, bx = [-8, 5, -2, 9, 1, -5][brillo], by = boca - Math.max(1, colmo - [3, 2, 1, 4, 5, 2][brillo]);
            rect(bx, by - 1, 1, 3, '#ffffff'); rect(bx - 1, by, 3, 1, '#ffffff');
        }
        rect(-16, boca - 1, 33, alto + 2, NEGRO); rect(-15, boca, 31, alto, '#7a4128'); rect(-13, boca + 2, 27, alto - 4, '#a8623a'); rect(-13, boca + 6, 27, 1, '#7a4128');
        for (const i of [-15, 13]) { rect(i, boca, 3, alto, ORO); rect(i + 2, boca, 1, alto, ORO_OSCURO); }
        rect(-15, boca, 31, 2, ORO); rect(-15, boca + 1, 31, 1, ORO_OSCURO); rect(-15, y - 1, 31, 1, ORO_OSCURO);
        if (k <= 0.5) {          // tapa cerrada, o a medio subir
            const a = Math.round(9 - k * 2 * 6);
            for (let f = 0; f < a; f++) { const mete = f > a - 3 ? 3 - (a - f) + 1 : 0; rect(-16 + mete, boca - f - 1, 33 - mete * 2, 1, NEGRO); rect(-15 + mete, boca - f - 1, 31 - mete * 2, 1, f === a - 1 ? '#c98a4b' : f === 0 ? ORO_OSCURO : '#93522f'); rect(-15 + mete, boca - f - 1, 3, 1, ORO); rect(13 - mete, boca - f - 1, 3, 1, ORO); }
        }
        rect(-3, boca - 1, 7, 6, NEGRO); rect(-2, boca, 5, 4, ORO_CLARO); rect(0, boca + 1, 1, 2, NEGRO);                             // cerradura
    }
    function pintarFrente(t) {
        g.clearRect(0, 0, W, H);
        const k = Math.min(1, Math.max(0, (t - telon.t0) / telon.ms)), suave = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
        const abre = telon.de + (telon.a - telon.de) * suave;
        for (let i = 0; i < 9; i++) {       // motas de polvo en la luz
            const y = suelo - ((t / 60 + i * 23) % (suelo - 20)); g.globalAlpha = 0.35; punto(g, cx + Math.sin(t / 1300 + i * 2) * 34 + (i - 4) * 5, y, 1, ORO_CLARO); g.globalAlpha = 1;
        }
        if (Math.abs(abre - pintado) > 0.004) pintarTelon(abre);
        atril(t); pintarCofre(t);
        g.drawImage(cTela, 0, 0);
        for (let x = 6, i = 0; x < W; x += 13, i++) { const viva = Math.floor(t / 260 + i) % 3; punto(g, x, H - 19, 2, viva ? ORO_CLARO : ORO_OSCURO); }
        chispas = chispas.filter(p => t < p.fin);
        for (const p of chispas) { const s = (t - p.nace) / 1000; if (s >= 0) punto(g, p.x + p.vx * s, p.y + p.vy * s + 95 * s * s, p.t, p.tinta); }
        publico(t);
    }
    function bucle(t) {
        if (!caja?.isConnected) return parar();
        raf = requestAnimationFrame(bucle);
        if (t - ultimo < PASO || !caja.offsetParent) return;
        ultimo = t; pintarFrente(t);
    }
    const repintar = () => { if (calma() && W) pintarFrente(performance.now()); };

    // ---------- Medidas ----------
    function medir() {
        const w = caja.clientWidth, h = caja.clientHeight;
        if (!w || !h) return;
        const cabe = Math.min(h / 128, w / 214), paso = cabe < 2.5 ? 4 : 2;
        celda = Math.max(1, Math.floor(cabe * paso) / paso);
        W = Math.ceil(w / celda); H = Math.ceil(h / celda);
        for (const c of [cFondo, cFrente, cTela]) { c.width = W; c.height = H; c.style.width = `${W * celda}px`; c.style.height = `${H * celda}px`; }
        cx = Math.round(W / 2); suelo = H - 42; piso = suelo - 12; borde = Math.round(Math.min(34, W * 0.12)); aparte = Math.round(Math.min(92, W / 2 - borde - 22));
        for (const [k, v] of Object.entries({ celda: `${celda}px`, cx, suelo, aparte })) caja.style.setProperty(`--${k}`, v);
        const faltan = Math.ceil(W / BUTACA) + 1 - butacas.length;
        if (faltan > 0) butacas = [...butacas, ...Publico.sentar(faltan, butacas)];      // al agrandar la ventana llega más gente
        pintarFondo(); pintado = -1; pintarFrente(performance.now());
        caja.dispatchEvent(new Event('medido'));       // para que los rótulos de encima se recoloquen
    }

    const chispazo = (n, nace, x, y, fuerza) => { for (let i = 0; i < n; i++) { const t0 = nace + azar(0, 120); chispas.push({ nace: t0, fin: t0 + azar(500, 1100), x: x + azar(-9, 9), y, vx: azar(-fuerza, fuerza) * 0.7, vy: azar(-fuerza, -fuerza * 0.3), t: Math.random() < 0.3 ? 3 : 2, tinta: [ORO, ORO_CLARO, '#ffffff', ORO][i % 4] }); } };
    const cambiarCuadros = () => { cuadros = [Cuadros.paisaje(), Cuadros.emblema()]; if (W) pintarFondo(); };

    return {
        montar(el) {
            if (caja === el && raf) return;
            parar();
            caja = el; W = 0; cambiarCuadros();
            [cFondo, meowth, img, cFrente] = ['.fondo', '.subastador', '.vendido-ahora', '.frente'].map(s => caja.querySelector(s));
            cTela = document.createElement('canvas'); g = cFrente.getContext('2d'); butacas = [];
            const asentar = i => { const m = Combate.medida(i); i.style.setProperty('--hueco', m ? m.hueco : 8); };
            for (const i of [img, meowth]) {
                i.onload = () => asentar(i);
                i.onerror = () => { if (i.crossOrigin) { i.removeAttribute('crossorigin'); i.src = i.src; } };
            }
            meowth.src = spriteURL(SUBASTADOR);
            medir();
            vigia = new ResizeObserver(medir); vigia.observe(caja);
            if (!calma()) raf = requestAnimationFrame(bucle);
        },
        /** Empieza otra partida: viene otro público y se cuelgan otros cuadros, que ya no cambian hasta la siguiente. */
        llenar() { if (W) { butacas = Publico.sentar(Math.ceil(W / BUTACA) + 1); cambiarCuadros(); repintar(); } },
        /** Pone un Pokémon en la peana. Con `conTelon`, el telón está cerrado y se abre. */
        sacar(id, conTelon) {
            img.crossOrigin = 'anonymous'; img.src = spriteURL(id); img.classList.remove('hidden');
            telon = conTelon && !calma() ? { de: 0, a: 1, t0: performance.now() + 700, ms: 1900 } : { de: 1, a: 1, t0: 0, ms: 1 };
            repintar();
        },
        cerrarTelon() {
            if (telon.a === 0) return;
            telon = { de: calma() ? 0 : 1, a: 0, t0: performance.now(), ms: 450 };
            repintar();
        },
        /** Fin de la subasta: el telón sigue abierto, la peana se vacía y Meowth da el último martillazo. */
        despedida() {
            const t = performance.now();
            if (img.classList.contains('hidden') && telon.a === 1) return;
            img.classList.add('hidden'); cofre.meta = 0;
            telon = { de: 1, a: 1, t0: 0, ms: 1 }; golpe = t; jaleo = t + 300;
            repintar();
        },
        /** El oro del cofre: `n` es la puja y 0 lo cierra. */
        cofre(n) {
            const t = performance.now(), sube = n > cofre.meta;
            cofre.meta = n; cofre.desde = t;
            if (sube && !calma()) { cofre.toque = t; chispazo(8 + Math.min(14, n), t + 120, cx + aparte, suelo - 8, 62); }
            repintar();
        },
        /** Vendido: tres golpes, el cofre se cierra y la gente lo celebra. */
        adjudicar() {
            const t = performance.now();
            golpe = t; jaleo = t + 300;
            for (let i = 0; i < 46; i++) { const nace = t + 620 + azar(0, 120); chispas.push({ nace, fin: nace + azar(700, 1300), x: cx + azar(-20, 20), y: suelo - 34, vx: azar(-70, 70), vy: azar(-95, -25), t: Math.random() < 0.3 ? 3 : 2, tinta: [ORO, ORO_CLARO, '#ffffff', '#ee6a5c', '#6fd0e8'][i % 5] }); }
            setTimeout(() => { cofre.meta = 0; repintar(); }, 900);
        },
        /** Alguien del público levanta la paleta con el color de quien puja. */
        paleta(color) {
            const t = performance.now(), n = Math.max(1, Math.ceil(W / BUTACA) - 2);
            jaleo = t - 700;
            palas = [...palas.filter(p => t < p.fin), { i: 1 + Math.floor(Math.random() * n), fin: t + 1500, color }];
        },
    };
    function parar() { cancelAnimationFrame(raf); vigia?.disconnect(); raf = 0; vigia = null; chispas = []; palas = []; }
})();
