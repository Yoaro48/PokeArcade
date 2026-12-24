// Los cuadros de la sala de subastas (assets/teatro.js), dibujados a píxeles: paisajes de viaje y emblemas de los
// elementos. Son dibujos propios. Para añadir uno basta con otra función en PAISAJES o en EMBLEMAS.
const Cuadros = (() => {
    const { mezcla, elipse, circulo, linea } = Combate.pincel;
    const ORO = '#f5c542', ORO_CLARO = '#ffe79a', ORO_OSCURO = '#a8702a', NEGRO = '#140a14';

    // ---------- Piezas ----------
    const caja = (c, x, y, w, h, tinta) => { c.fillStyle = tinta; c.fillRect(x, y, w, h); };
    const cielo = (c, w, h, arriba, abajo) => { for (let y = 0; y < h; y++) caja(c, 0, y, w, 1, mezcla(arriba, abajo, Math.round(y / h * 7) / 7)); };
    function motas(c, w, h, n, tinta, semilla = 7) {     // siempre en el mismo sitio
        const r = () => (semilla = semilla * 16807 % 2147483647) / 2147483647;
        for (let i = 0; i < n; i++) caja(c, Math.floor(r() * w), Math.floor(r() * h), 1, 1, tinta);
    }
    function olas(c, w, y, h, oscuro, claro) {
        for (let x = 0; x < w; x++) { const s = Math.round(Math.sin(x * 0.55) * 1.4); caja(c, x, y + s, 1, h, oscuro); caja(c, x, y + s, 1, 1, claro); if ((x + y) % 9 < 4) caja(c, x, y + 4 + s, 1, 1, claro); }
    }
    function monte(c, x, y, alto, tinta, luz, nieve) {
        for (let i = 0; i < alto; i++) { caja(c, x - i, y + i, i * 2 + 1, 1, tinta); caja(c, x - i, y + i, Math.ceil(i * 0.7), 1, luz); if (nieve && i < alto * 0.32) caja(c, x - i, y + i, i * 2 + 1 - (i % 2), 1, nieve); }
    }
    function colina(c, w, h, alto, tinta, luz) { for (let x = 0; x < w; x++) { const a = Math.round(alto + 2 * Math.sin(x / 8 + 1)); caja(c, x, h - a, 1, a, tinta); caja(c, x, h - a, 1, 1, luz); } }
    function nube(c, x, y, tinta) { elipse(c, x, y, 6, 1, tinta); elipse(c, x - 1, y - 2, 3, 1, tinta); }
    function pino(c, x, y, tinta, luz) { for (let i = 0; i < 9; i++) { const a = 1 + (i % 3) + Math.floor(i / 3); caja(c, x - a, y + i, a * 2 + 1, 1, tinta); caja(c, x - a, y + i, 1, 1, luz); } caja(c, x, y + 9, 1, 3, '#5a3a28'); }
    function dibujo(c, filas, x, y, colores) { filas.split('\n').forEach((fila, j) => [...fila].forEach((letra, i) => { if (letra !== '.') caja(c, x + i, y + j, 1, 1, colores[letra]); })); }

    // Quien viaja por los cuadros: capa verde, bufanda naranja y un farol
    const VIAJERO = `...kkkk....
..kcccck...
.kccCccck..
.kccccccck.
.kbbbbbbk..
.kbBbbbbbbb
kccccccck.b
kcCcccccko.
kcCcccccklk
kccccccckLk
kccccccckkk
.kccccck...
..kmkmk....
..kmkmk....`;
    const TELAS = { k: '#1b1018', c: '#3a8f6e', C: '#5fbf96', b: '#ee8a3c', B: '#ffc07a', m: '#6b4630', o: '#c98a4b', l: '#ffd84a', L: '#fff3b8' };

    // ---------- Paisajes: 42 × 30 ----------
    const PAISAJES = [
        (c, w, h) => {       // El volcán
            cielo(c, w, h, '#2a0f2a', '#f0783a'); monte(c, 24, 9, 22, '#4a2030', '#6b2f3a'); caja(c, 21, 9, 7, 3, '#ffd86a');
            for (const [x, y, l] of [[23, 11, 7], [25, 12, 11], [22, 14, 5], [27, 15, 9]]) { caja(c, x, y, 1, l, '#ffb03a'); caja(c, x, y + l, 1, 2, '#e8483a'); }
            for (const [x, y, r] of [[24, 5, 3], [28, 3, 3], [33, 2, 2]]) circulo(c, x, y, r, '#5a3a4a');
            motas(c, w, 14, 14, '#ffd86a', 5); colina(c, w, h, 4, '#2a1420', '#7a3038');
        },
        (c, w, h) => {       // El faro en la tormenta
            cielo(c, w, h, '#101a34', '#4f6f98'); for (let i = -8; i < w; i += 5) linea(c, i + 7, 0, i, 20, 1, '#6f8fb8');
            for (let i = 0; i < 24; i++) caja(c, 9 + i, 7 - Math.round(i / 7), 1, 3 + Math.round(i / 4), '#ffe9a0');
            monte(c, 7, 20, 10, '#2a2f3f', '#424a60'); caja(c, 5, 9, 5, 14, '#f4efe6'); for (const y of [12, 17]) caja(c, 5, y, 5, 3, '#d9483a'); caja(c, 4, 5, 7, 4, '#ffd84a'); caja(c, 4, 4, 7, 1, '#1b1018'); caja(c, 5, 3, 5, 1, '#1b1018');
            olas(c, w, 23, 8, '#1f3f70', '#bfe0f5');
        },
        (c, w, h) => {       // La luna sobre la torre
            cielo(c, w, h, '#0d1030', '#4f3f8a'); motas(c, w, 22, 20, '#e4ecff', 3); circulo(c, 27, 12, 9, '#fff3b8'); circulo(c, 24, 9, 2, '#e8d68a'); circulo(c, 30, 15, 1, '#e8d68a');
            caja(c, 9, 12, 7, 18, '#1a1538'); caja(c, 7, 10, 11, 2, '#2f285c'); for (const x of [7, 11, 15]) caja(c, x, 8, 3, 2, '#2f285c'); caja(c, 12, 15, 1, 3, '#ffd84a'); caja(c, 12, 22, 1, 2, '#ffd84a');
            colina(c, w, h, 5, '#1a1538', '#3a3070');
        },
        (c, w, h) => {       // Rumbo a la montaña
            cielo(c, w, h, '#4a9ae0', '#e4f7ff'); nube(c, 9, 6, '#ffffff'); monte(c, 28, 5, 22, '#6f86a8', '#9fb6d0', '#ffffff'); monte(c, 38, 13, 15, '#5a7094', '#8098ba');
            colina(c, w, h, 7, '#5fae5a', '#a9d86e'); for (let y = 23; y < h; y++) caja(c, 20 - (y - 23), y, 4 + (y - 23), 1, '#e0c48a'); dibujo(c, VIAJERO, 5, 14, TELAS);
        },
        (c, w, h) => {       // Atardecer en el lago
            cielo(c, w, h, '#7a2f6a', '#ffb45a'); circulo(c, 22, 17, 9, '#ffd86a'); circulo(c, 22, 17, 7, '#fff0b0');
            for (let y = 18; y < h; y++) { caja(c, 0, y, w, 1, mezcla('#c25a5a', '#4a2350', (y - 18) / 12)); if (y % 2) caja(c, 22 - (y - 15), y, (y - 15) * 2, 1, '#ffd08a'); }
            caja(c, 10, 22, 13, 1, '#1f1028'); caja(c, 11, 23, 11, 1, '#1f1028'); caja(c, 16, 11, 1, 11, '#1f1028'); for (let i = 0; i < 9; i++) caja(c, 17, 12 + i, i, 1, '#f4efe6');
            pino(c, 37, 14, '#2f1838', '#5a2f50'); pino(c, 3, 16, '#2f1838', '#5a2f50');
        },
        (c, w, h) => {       // Aurora en la nieve
            cielo(c, w, h, '#0c1838', '#2f5a88'); motas(c, w, 16, 16, '#ffffff', 13);
            for (let x = 0; x < w; x++) { const y = Math.round(7 + 3 * Math.sin(x / 6)); c.globalAlpha = 0.75; caja(c, x, y, 1, 6, '#5fe0a8'); c.globalAlpha = 0.4; caja(c, x, y + 6, 1, 5, '#8a7af0'); } c.globalAlpha = 1;
            monte(c, 9, 15, 13, '#8fb0d4', '#c4dcf0', '#ffffff'); colina(c, w, h, 6, '#e4f0fa', '#ffffff'); pino(c, 27, 13, '#2f6b5a', '#8fd0b8'); pino(c, 34, 16, '#2f6b5a', '#8fd0b8');
            caja(c, 16, 21, 8, 5, '#7a4a30'); caja(c, 18, 23, 2, 2, '#ffd84a'); for (let i = 0; i < 4; i++) caja(c, 18 - i, 17 + i, 4 + i * 2, 1, '#ffffff');
        },
        (c, w, h) => {       // En globo
            cielo(c, w, h, '#3f86d8', '#d8f2ff'); nube(c, 7, 9, '#ffffff'); nube(c, 36, 20, '#ffffff'); nube(c, 8, 25, '#e4f5ff');
            circulo(c, 23, 10, 9, '#1b1018'); circulo(c, 23, 10, 8, '#e8573f'); elipse(c, 23, 10, 5, 8, '#f5c542'); elipse(c, 23, 10, 2, 8, '#5fbf96'); caja(c, 19, 7, 1, 3, '#f7a39b');
            linea(c, 18, 18, 21, 23, 1, '#1b1018'); linea(c, 28, 18, 25, 23, 1, '#1b1018'); caja(c, 20, 23, 7, 5, '#1b1018'); caja(c, 21, 24, 5, 3, '#c98a4b'); caja(c, 21, 25, 5, 1, '#8a5a34');
        },
        (c, w, h) => {       // La cueva de cristal
            caja(c, 0, 0, w, h, '#1a1030'); circulo(c, 22, 18, 13, '#2f1f58'); circulo(c, 22, 18, 9, '#4a2f88');
            const punta = (x, y, a, l, t, u) => { for (let i = 0; i < l; i++) { const m = Math.min(a, Math.ceil(i / 2)); caja(c, x - m, y + i, m * 2 + 1, 1, t); caja(c, x - m, y + i, m, 1, u); } };
            punta(14, 13, 3, 17, '#4fc0d8', '#b8f2ff'); punta(22, 7, 4, 23, '#a86ae0', '#e4c0ff'); punta(30, 15, 3, 15, '#f06fa6', '#ffc4dc'); punta(8, 21, 2, 9, '#5fbf96', '#c0f5dc'); punta(36, 22, 2, 8, '#f5c542', '#fff0b0');
            motas(c, w, h, 14, '#ffffff', 17);
        },
    ].map(pintar => ({ medidas: [42, 30], pintar }));

    // ---------- Emblemas de los elementos: 30 × 40 ----------
    const gema = (c, x, y, tinta) => { caja(c, x, y - 1, 1, 3, tinta); caja(c, x - 1, y, 3, 1, tinta); };
    const EMBLEMAS = [
        ['#5a1410', '#e8573f', c => {      // fuego
            for (const [r, t, s] of [[9, '#c2342a', 0], [7, '#f0893a', 2], [4, '#ffe07a', 5]]) { circulo(c, 15, 23, r, t); for (let i = 0; i < r + 7; i++) caja(c, Math.round(15 - (r * (1 - i / (r + 7))) + Math.sin(i / 3) * 1.5), 23 - i + s, Math.round(r * 2 * (1 - i / (r + 7))) + 1, 1, t); }
        }],
        ['#123a70', '#4f94d8', c => {      // agua
            for (let i = 0; i < 14; i++) { const a = Math.round(i * 0.62); caja(c, 15 - a, 9 + i, a * 2 + 1, 1, '#5fb4f0'); } circulo(c, 15, 24, 9, '#5fb4f0'); circulo(c, 16, 25, 7, '#3f86d8'); caja(c, 9, 21, 2, 6, '#e4f7ff'); caja(c, 10, 27, 2, 2, '#e4f7ff');
        }],
        ['#1c4a30', '#6fb553', c => {      // planta
            for (let i = 0; i < 20; i++) { const a = Math.round(8 * Math.sin((i + 1) / 21 * Math.PI)); caja(c, 15 - a, 10 + i, a, 1, '#a9d86e'); caja(c, 15, 10 + i, a + 1, 1, '#5fae5a'); }
            linea(c, 15, 12, 15, 33, 1, '#2f6b3c'); for (const y of [17, 21, 25]) { linea(c, 15, y + 2, 11, y - 1, 1, '#2f6b3c'); linea(c, 15, y + 2, 19, y - 1, 1, '#2f6b3c'); }
        }],
        ['#4a3a10', '#f5c542', c => {      // rayo
            for (const [d, t] of [[1, '#8a5a1a'], [0, '#ffe45a']]) for (let i = 0; i < 12; i++) { caja(c, 17 - Math.round(i * 0.6) + d, 8 + i + d, 6, 1, t); caja(c, 15 - Math.round(i * 0.6) + d, 19 + i + d, Math.max(1, 6 - Math.round(i / 2)), 1, t); }
            caja(c, 10, 18, 11, 2, '#ffe45a');
        }],
        ['#1a1440', '#7a6ad8', c => {      // luna
            circulo(c, 14, 20, 9, '#fff3b8'); circulo(c, 18, 17, 8, '#1f1a4a'); for (const [x, y] of [[21, 14], [18, 21], [23, 24]]) gema(c, x, y, '#ffffff');
        }],
        ['#2a1840', '#b26ae0', c => {      // cristal
            for (let i = 0; i < 6; i++) { caja(c, 9 - i + 2, 11 + i, 9 + i * 2, 1, '#e4c0ff'); } for (let i = 0; i < 15; i++) { const a = Math.round(9 * (1 - i / 15)); caja(c, 15 - a, 17 + i, a, 1, '#c88af0'); caja(c, 15, 17 + i, a + 1, 1, '#9a4fd0'); } caja(c, 12, 12, 3, 4, '#ffffff');
        }],
        ['#123c44', '#5fd0e0', c => {      // hielo
            for (let i = 0; i < 3; i++) { const a = i * Math.PI / 3, x = Math.sin(a) * 11, y = Math.cos(a) * 11; linea(c, 15 - x, 21 - y, 15 + x, 21 + y, 2, '#d8f7ff'); for (const s of [-1, 1]) circulo(c, 15 + x * s * 0.95, 21 + y * s * 0.95, 1, '#ffffff'); } circulo(c, 15, 21, 3, '#8fe4f5'); gema(c, 15, 21, '#ffffff');
        }],
        ['#3a2418', '#c98a4b', c => {      // montaña
            monte(c, 19, 14, 17, '#7a5236', '#a8764a', '#fff4e0'); monte(c, 10, 19, 12, '#5f3f2a', '#8a5f3c'); caja(c, 2, 31, 26, 2, '#4a2f20'); circulo(c, 8, 12, 3, '#ffd86a');
        }],
    ].map(([fondo, luz, emblema]) => ({ medidas: [30, 40], pintar(c, w, h) {
        cielo(c, w, h, fondo, mezcla(fondo, luz, 0.5));
        for (let i = 0; i < 16; i++) { const a = i / 16 * Math.PI * 2; c.globalAlpha = 0.16; linea(c, 15 + Math.cos(a) * 12, 21 + Math.sin(a) * 12, 15 + Math.cos(a) * 32, 21 + Math.sin(a) * 32, 1, luz); } c.globalAlpha = 1;
        emblema(c);
        // Orla de dentro, con una gema en cada esquina
        for (const [x, y, a, b] of [[2, 2, w - 4, 1], [2, h - 3, w - 4, 1], [2, 2, 1, h - 4], [w - 3, 2, 1, h - 4]]) caja(c, x, y, a, b, luz);
        for (const [x, y] of [[3, 3], [w - 4, 3], [3, h - 4], [w - 4, h - 4]]) gema(c, x, y, ORO_CLARO);
    } }));

    // ---------- Enmarcar ----------
    /** Cuelga un cuadro con su marco: `x` es el centro e `y`, donde empieza el marco. */
    function colgar(c, cuadro, x, y) {
        const [w, h] = cuadro.medidas, x0 = Math.round(x - w / 2), y0 = y + 3;
        if (!cuadro.lienzo) {
            cuadro.lienzo = document.createElement('canvas'); cuadro.lienzo.width = w; cuadro.lienzo.height = h;
            cuadro.pintar(cuadro.lienzo.getContext('2d'), w, h);
        }
        c.save(); c.globalAlpha = 0.45; caja(c, x0 - 1, y0 + 1, w + 5, h + 4, NEGRO); c.restore();     // sombra en la pared
        caja(c, x0 - 3, y0 - 3, w + 6, h + 6, NEGRO);
        caja(c, x0 - 2, y0 - 2, w + 4, h + 4, ORO); caja(c, x0 - 2, y0 - 2, w + 4, 1, ORO_CLARO); caja(c, x0 - 2, y0 - 2, 1, h + 4, ORO_CLARO);
        caja(c, x0 - 2, y0 + h + 1, w + 4, 1, ORO_OSCURO); caja(c, x0 + w + 1, y0 - 2, 1, h + 4, ORO_OSCURO); caja(c, x0 - 1, y0 - 1, w + 2, h + 2, ORO_OSCURO);
        for (const [i, j] of [[x0 - 3, y0 - 3], [x0 + w, y0 - 3], [x0 - 3, y0 + h], [x0 + w, y0 + h]]) { caja(c, i, j, 3, 3, ORO_OSCURO); caja(c, i, j, 2, 2, ORO_CLARO); }
        c.drawImage(cuadro.lienzo, x0, y0);
        c.save(); c.globalAlpha = 0.12; caja(c, x0, y0, w, h, '#3a1230'); c.restore();                 // la penumbra de la sala
    }
    /** Saca los cuadros en orden al azar y no repite ninguno hasta haberlos sacado todos. */
    function mazo(lista) {
        let quedan = [], ultimo = null;
        return () => {
            if (!quedan.length) quedan = lista.filter(x => x !== ultimo).sort(() => Math.random() - 0.5);
            return ultimo = quedan.pop();
        };
    }
    return { PAISAJES, EMBLEMAS, colgar, paisaje: mazo(PAISAJES), emblema: mazo(EMBLEMAS) };
})();
