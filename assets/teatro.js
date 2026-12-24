// La sala de subastas (subasta.html), dibujada a píxeles con las mismas herramientas que el combate.
//
//   .teatro
//     canvas .fondo      pared, cuadros, focos, tarima y peana
//     .subastador        Meowth, detrás del atril
//     .vendido-ahora     el Pokémon que se subasta, de pie en la peana
//     canvas .frente     telón, atril con el martillo, público y chispas
//     .monton            las monedas de la puja
//
// Aquí solo se dibuja: qué sale, quién puja y cuánto queda lo lleva subasta.html.
const Teatro = (() => {
    const { mezcla, elipse, circulo, punto, linea } = Combate.pincel;
    const ORO = '#f5c542', ORO_CLARO = '#ffe79a', ORO_OSCURO = '#a8702a', NEGRO = '#140a14';
    const TELA = ['#5e0f1f', '#7d1428', '#a01c32', '#c22b40', '#de4a55'];
    const SUBASTADOR = 52;      // Meowth
    const PASO = 45;            // ms entre dibujos: a píxeles no hace falta más
    const MONEDA = 9;          // lo que mide una moneda, en celdas
    const calma = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
    const azar = (a, b) => a + Math.random() * (b - a);

    let caja, cFondo, cFrente, cTela, g, img, meowth, monton, celda = 2, W = 0, H = 0, cx = 0, suelo = 0, piso = 0, borde = 0, aparte = 0;
    let raf = 0, ultimo = 0, vigia = null, telon = { de: 1, a: 1, t0: 0, ms: 1 }, pintado = -1, golpe = -1e9, jaleo = -1e9, chispas = [], palas = [];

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
        // Dos cuadros con marco dorado
        for (const [x, tela, dibujo] of [[cx - Math.min(58, W * 0.24), '#24506b', 0], [cx + Math.min(58, W * 0.24), '#2f5d3a', 1]]) {
            const y = Math.round(piso * 0.3), a = 13, b = 11;
            c.fillStyle = NEGRO; c.fillRect(x - a - 1, y - b + 2, a * 2 + 4, b * 2 + 2);
            c.fillStyle = ORO_OSCURO; c.fillRect(x - a - 2, y - b - 2, a * 2 + 4, b * 2 + 4);
            c.fillStyle = ORO; c.fillRect(x - a - 1, y - b - 1, a * 2 + 2, b * 2 + 1);
            c.fillStyle = tela; c.fillRect(x - a + 1, y - b + 1, a * 2 - 2, b * 2 - 2);
            if (dibujo) {        // montañas
                for (let i = 0; i < 9; i++) { c.fillStyle = '#7fb069'; c.fillRect(x - 5 - i, y + i, i * 2 + 1, 1); c.fillStyle = i < 3 ? '#fff4e0' : '#5b8f4e'; c.fillRect(x + 5 - i, y - 4 + i, i * 2 + 1, 1); }
                c.fillStyle = tela; c.fillRect(x + a - 1, y - 8, 1, 18); c.fillStyle = ORO; c.fillRect(x + a, y - b - 1, 1, b * 2 + 1);
            } else {             // una Poké Ball
                circulo(c, x, y, 7, NEGRO); circulo(c, x, y, 6, '#fff4e0');
                c.save(); c.beginPath(); c.rect(x - 7, y - 7, 15, 7); c.clip(); circulo(c, x, y, 6, '#e8573f'); c.restore();
                c.fillStyle = NEGRO; c.fillRect(x - 6, y - 1, 13, 2); circulo(c, x, y, 2, NEGRO); circulo(c, x, y, 1, '#fff4e0');
            }
        }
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
        // Alfombra del montón de monedas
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
    // El público: entrenadores de espaldas, mirando al escenario. Cada letra es un píxel de su color:
    // k contorno · a A d gorra (normal, luz, sombra) · o O pelo · s piel · j ropa · b B mochila · r detalle · w blanco
    const CABEZAS = {
        rojo: `....kkkkkkk
..kkaaaaaaakk
.kaaAAaaaaaaak
.kaAAaaaaaaaaak
kaaaaaaaaaaaaak
kaaaaawwwwaaaak
kddddwwwwwwdddkk
kkkkkkkkkkkkdddkk
.kookoooooosskkk
.kooooooooossk
..kookooooksk
....kkoookkk`,
        joven: `.....kkkkkkk
...kkaaaAaaakk
..kaaaaAAAaaaak
..kaaaaAAAaaaak
.kaaaaaaaaaaaaak
.kaaaaaaaaaaaaak
.kwwwwwwwwwwwwwk
.koddddddddddook
.kokddddddddkook
..kookkkkkkoook
...kkooooooookk
.....kksssskk`,
        misty: `............kkk
.....kkkkkkkoook
...kkoooooookOook
..koooOOooooorrok
..kooOOoooooookkk
.kooooooooooooook
.kooooooooooooook
.koooOoooooOooook
.kooooooooooooook
..koookooookoook
...kkokssssokkk
.....ksssssk`,
        brock: `...k..k..k..k
..kokkokkokkok
.kooookoookoook
.koooooooooooookk
kkoooooooooooook
.koooOOoooOOoook
.koooooooooooook
..kooooooooooook
..kkokoooookokk
..kskkoooookksk
...kkksssskkk
.....ksssssk`,
        maya: `.....kkkkkkk
...kkwwwwwwwkk
..kwwwwwrrwwwwk
..kwwwwrrrrwwwk
.kwwwwwwrrwwwwwk
.krrrrrrrrrrrrrk
.kooooooooooooook
.koooOooooOooook
.kooooooooooooook
.koooooOoooooook
.koooooooooooook
.koooOooooooOook`,
        rocket: `
....kkkkkkkkk
..kkaaaaaaaaakk
.kaaaAAAaaaaaaak
.kaaaaaaaaaaaaak
.kkaaaaaaaaaaakk
..kkkkkkkkkkkkk
..kooooooooooook
..koooOooooOook
..kkooooooooook
...kkkosssokkk
.....ksssssk`,
        cintia: `.....kkkkkkk
...kkoooooookk
..kooOOoooOoook
.kkkOOooooooookkk
.kkkooooooooookkk
.koooooOooooooook
.koooooOoooOoook
.koooooooooooook
.kooOoooooooOook
.kooOoooooooOook
.koooooOooooooook
.koooooOooooooook`,
        bichos: `......kkkkk
....kkaaaaakk
...kaaaAAaaaak
...kaaAAaaaaak
..kkdddddddddkk
kkaaaaaaaaaaaaakk
kaaAAAaaaaaaaaaak
.kkkkkkkkkkkkkkk
...kooooooooook
...koookoookook
....kkoosssokk
.....ksssssk`,
    };
    const CUERPOS = {
        liso: `...kkjjjjjjjkk
..kjjjjjjjjjjjk
.kjjjjjjjjjjjjjk
.kjjkjjjjjjjkjjk
.kjjkjjjjjjjkjjk
.kjjkjjjjjjjkjjk
.kjjkjjjjjjjkjjk`,
        mochila: `...kkjjjjjjjkk
..kjjkbbbbbkjjk
.kjjkbbbbbbbkjjk
.kjjkbBBBBBbkjjk
.kjjkbbbbbbbkjjk
.kjjkbbBBBbbkjjk
.kjjkbbbbbbbkjjk`,
        erre: `...kkjjjjjjjkk
..kjjjrrrrjjjjk
.kjjjjrjjrjjjjjk
.kjjkjrrrrjjkjjk
.kjjkjrjrjjjkjjk
.kjjkjrjjrjjkjjk
.kjjkjjjjjjjkjjk`,
        melena: `.koookoooookoook
.kookooooooookook
..kjkoooooookjjk
.kjjkoooooookjjk
.kjjjkoooookjjjk
.kjjkjkoookjkjjk
.kjjkjjkkkjjkjjk`,
    };
    const BASE = { k: '#1b0f1c', w: '#f4efe6', s: '#f0c29a', r: '#e8573f' };
    const GENTE = [
        ['rojo', 'mochila', { a: '#d9362f', A: '#f0675a', d: '#a32222', o: '#3b2a2a', j: '#d9362f', b: '#f0c33c', B: '#b98a1e' }],
        ['misty', 'liso', { o: '#ee8a3c', O: '#ffb468', r: '#5fd0e8', j: '#f5d04a' }],
        ['maya', 'melena', { o: '#33427a', O: '#5268b0', r: '#ee7fa8', j: '#e8e2ee' }],
        ['rocket', 'erre', { a: '#2f2b38', A: '#4d4759', o: '#7a4fa0', O: '#9a70c0', j: '#2f2b38' }],
        ['brock', 'liso', { o: '#5a3a28', O: '#7d543a', s: '#c98d5e', j: '#5fae5a' }],
        ['joven', 'mochila', { a: '#3f78c9', A: '#f5d04a', d: '#2b5594', o: '#6b4630', j: '#f5d04a', b: '#5fae5a', B: '#3d7a3c' }],
        ['cintia', 'melena', { o: '#f1d77a', O: '#fff0b0', j: '#2f2b38' }],
        ['bichos', 'liso', { a: '#ecd08a', A: '#fff0bd', d: '#b5523c', o: '#4a3026', j: '#f2f2ec' }],
        ['rojo', 'mochila', { a: '#f4efe6', A: '#ffffff', d: '#d9362f', w: '#d9362f', o: '#8a5a34', O: '#a8744a', j: '#5fc0d8', b: '#e8573f', B: '#a8322a' }],
        ['joven', 'liso', { a: '#4b9a5a', A: '#7dcf86', d: '#2f6b3c', o: '#d9b45a', j: '#e27a3c' }],
    ];
    const ANCHO = 17, ALTO = 19;
    let entrenadores = [];
    function vestir() {   // cada uno se dibuja una vez, un poco en penumbra, y luego solo se copia
        entrenadores = GENTE.map(([cabeza, cuerpo, ropa]) => {
            const c = document.createElement('canvas'); c.width = ANCHO; c.height = ALTO;
            const p = c.getContext('2d'), colores = { ...BASE, ...ropa };
            [...CABEZAS[cabeza].split('\n'), ...CUERPOS[cuerpo].split('\n')].forEach((fila, y) => [...fila].forEach((letra, x) => {
                if (letra === '.') return;
                p.fillStyle = mezcla(colores[letra] || colores[letra.toLowerCase()], '#3a1230', letra === 'k' ? 0 : 0.14 + 0.014 * y); p.fillRect(x, y, 1, 1);
            }));
            return c;
        });
    }
    const BUTACA = 19;          // lo que ocupa cada uno
    function publico(t) {
        const animado = t - jaleo < 1300, n = Math.ceil(W / BUTACA) + 1;
        for (let i = 0; i < n; i++) {
            const x = i * BUTACA + (i * 7) % 3 - 8, salto = animado ? Math.abs(Math.sin(t / 90 + i * 1.7)) * 3 : Math.sin(t / 700 + i * 2.1) > 0.6 ? 1 : 0;
            const y = Math.round(H - ALTO + 1 - salto), pala = palas.find(p => p.i === i && t < p.fin), quien = entrenadores[(i * 3 + 7) % entrenadores.length];
            if (pala) {              // levanta la paleta para pujar
                const px = x + ANCHO - 1;
                g.fillStyle = NEGRO; g.fillRect(px - 1, y - 6, 4, 22); g.fillStyle = '#c98a4b'; g.fillRect(px, y - 6, 2, 22);
                circulo(g, px + 1, y - 10, 7, NEGRO); circulo(g, px + 1, y - 10, 6, pala.color); circulo(g, px + 1, y - 10, 4, '#fff4e0'); g.fillStyle = pala.color; g.fillRect(px, y - 12, 2, 5);
            }
            if (i % 2) { g.save(); g.translate(x + ANCHO, y); g.scale(-1, 1); g.drawImage(quien, 0, 0); g.restore(); }   // la mitad, del revés
            else g.drawImage(quien, x, y);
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
    function pintarFrente(t) {
        g.clearRect(0, 0, W, H);
        const k = Math.min(1, Math.max(0, (t - telon.t0) / telon.ms)), suave = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
        const abre = telon.de + (telon.a - telon.de) * suave;
        for (let i = 0; i < 9; i++) {       // motas de polvo en la luz
            const y = suelo - ((t / 60 + i * 23) % (suelo - 20)); g.globalAlpha = 0.35; punto(g, cx + Math.sin(t / 1300 + i * 2) * 34 + (i - 4) * 5, y, 1, ORO_CLARO); g.globalAlpha = 1;
        }
        if (Math.abs(abre - pintado) > 0.004) pintarTelon(abre);
        atril(t);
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
        pintarFondo(); pintado = -1; pintarFrente(performance.now());
    }

    // ---------- Montón de monedas: 6 abajo, luego 5, 4… ----------
    const sitios = [];
    for (let fila = 0, n = 6; n > 0; fila++, n--) for (let i = 0; i < n; i++) sitios.push({ x: (i - (n - 1) / 2) * MONEDA * 0.68, y: fila * MONEDA * 0.42 });
    const mover = (el, pasos, ms, mas = {}) => calma() ? null : el.animate(pasos, { duration: ms, easing: 'ease-out', fill: 'backwards', ...mas });

    return {
        montar(el) {
            if (caja === el && raf) return;
            parar();
            caja = el;
            [cFondo, meowth, img, cFrente, monton] = ['.fondo', '.subastador', '.vendido-ahora', '.frente', '.monton'].map(s => caja.querySelector(s));
            cTela = document.createElement('canvas'); g = cFrente.getContext('2d'); vestir();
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
        /** Deja el montón en `n` monedas; las que faltan llegan volando desde el lado de quien puja. */
        monedas(n, lado) {
            for (let i = monton.childElementCount; i > n; i--) monton.lastElementChild.remove();
            for (let i = monton.childElementCount, orden = 0; i < Math.min(n, sitios.length); i++, orden++) {
                const s = sitios[i], e = document.createElement('i');
                e.className = 'ic ic-moneda'; e.style.cssText = `--mx:${s.x.toFixed(1)}; --my:${s.y.toFixed(1)}`;
                monton.append(e);
                if (!lado) continue;
                const lejos = (lado === 'izq' ? -1 : 1) * W * celda * 0.6, alto = H * celda * 0.5;
                mover(e, [{ transform: `translate(${lejos}px, ${-alto * 0.2}px) rotate(-540deg)`, opacity: 0 }, { opacity: 1, offset: 0.1 },
                    { transform: `translate(${lejos * 0.35}px, ${-alto}px) rotate(-200deg)`, offset: 0.55, easing: 'ease-in' }, { transform: 'none' }], 620, { delay: orden * 70 });
            }
        },
        /** Vendido: tres golpes, la gente lo celebra y las monedas se van al atril. */
        adjudicar() {
            const t = performance.now();
            golpe = t; jaleo = t + 300;
            for (let i = 0; i < 46; i++) { const nace = t + 620 + azar(0, 120); chispas.push({ nace, fin: nace + azar(700, 1300), x: cx + azar(-20, 20), y: suelo - 34, vx: azar(-70, 70), vy: azar(-95, -25), t: Math.random() < 0.3 ? 3 : 2, tinta: [ORO, ORO_CLARO, '#ffffff', '#ee6a5c', '#6fd0e8'][i % 5] }); }
            [...monton.children].forEach((e, i) => {
                const a = mover(e, [{ transform: 'none', opacity: 1 }, { transform: `translate(${-aparte * celda}px, ${-50 * celda}px) rotate(-360deg)`, offset: 0.55 }, { transform: `translate(${-2 * aparte * celda}px, ${-18 * celda}px) rotate(-720deg)`, opacity: 0 }], 800, { delay: 800 + i * 45, fill: 'both' });
                if (a) a.onfinish = () => e.remove(); else e.remove();
            });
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
