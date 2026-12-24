// La explosión del Voltorb (bomb.html), dibujada píxel a píxel en un canvas por encima de la partida.
//
//   0 ms     el Voltorb se hincha y tiembla (CSS: .bomba.explota en bomb.html)
//   180 ms   revienta: onda expansiva, rayos, bola de fuego y el propio Voltorb hecho trozos;
//            una llamarada sale hacia quien tenía la bomba
//   ~1200 ms queda el humo y cae un Voltorb nuevo (el servidor espera 2 s antes del turno siguiente)
//
// Cada píxel del canvas mide lo mismo que un píxel del dibujo del Voltorb (32×32), para que todo encaje.
const Explosion = (() => {
    const CARGA = 180, DURA = 1500, VUELO = 260;      // ms
    const FUEGO = ['#ffffff', '#fff3b0', '#ffcb05', '#ff8a1f', '#e2382a', '#7d1f22', '#3b3037', '#2a2c36'];
    const azar = (a, b) => a + Math.random() * (b - a);
    let actual = null;

    // Círculo sin suavizar, a base de filas de píxeles
    function circulo(g, x, y, r, color) {
        if (r < 0.5) return;
        g.fillStyle = color;
        const R = Math.round(r);
        for (let f = -R; f <= R; f++) {
            const medio = Math.round(Math.sqrt(R * R - f * f));
            g.fillRect(Math.round(x) - medio, Math.round(y) + f, medio * 2 + 1, 1);
        }
    }
    function linea(g, x0, y0, x1, y1, grosor) {
        const n = Math.max(1, Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))));
        for (let i = 0; i <= n; i++) g.fillRect(Math.round(x0 + (x1 - x0) * i / n), Math.round(y0 + (y1 - y0) * i / n), grosor, grosor);
    }

    // El Voltorb cortado en bloques de 4×4 que salen despedidos desde su sitio
    function trozosDe(img) {
        const c = document.createElement('canvas'); c.width = c.height = 32;
        const trozos = [];
        try { c.getContext('2d').drawImage(img, 0, 0, 32, 32); } catch (e) { return { c, trozos }; }
        for (let y = 0; y < 32; y += 4) for (let x = 0; x < 32; x += 4) {
            const dx = x + 2 - 16, dy = y + 2 - 16, d = Math.hypot(dx, dy) || 1;
            if (d > 16) continue;
            const v = azar(45, 115);
            trozos.push({ x, y, vx: dx / d * v + azar(-14, 14), vy: dy / d * v - azar(15, 60), vida: azar(620, 1150) });
        }
        return { c, trozos };
    }

    function lanzar(bomba, asiento) {
        parar();
        const rb = bomba.getBoundingClientRect();
        const celda = bomba.offsetWidth / 32;
        if (!celda) return;
        // El canvas ocupa la pantalla, desplazado para que su cuadrícula coincida con la del Voltorb
        const cx0 = Math.ceil(rb.left / celda), cy0 = Math.ceil(rb.top / celda);
        const lienzo = document.createElement('canvas');
        lienzo.className = 'explosion';
        lienzo.width = Math.ceil(innerWidth / celda) + 2;
        lienzo.height = Math.ceil(innerHeight / celda) + 2;
        Object.assign(lienzo.style, {
            left: `${rb.left - cx0 * celda}px`, top: `${rb.top - cy0 * celda}px`,
            width: `${lienzo.width * celda}px`, height: `${lienzo.height * celda}px`,
        });
        const g = lienzo.getContext('2d');
        const cx = cx0 + 16, cy = cy0 + 16;
        const { c: dibujo, trozos } = trozosDe(bomba.querySelector('.voltorb'));

        // Bola de fuego: bocanadas que nacen casi a la vez, se enfrían (blanco → rojo → humo) y se deshacen subiendo
        const bocanadas = Array.from({ length: 34 }, (_, i) => {
            const a = azar(0, Math.PI * 2), lejos = i < 8 ? azar(0, 5) : azar(5, 17);
            return { a, lejos, nace: lejos * 3.5 + azar(0, 40), vida: azar(720, 1180), r: i < 8 ? azar(10, 14) : azar(5.5, 10) };
        });
        const ascuas = Array.from({ length: 42 }, () => {
            const a = azar(0, Math.PI * 2), v = azar(50, 170);
            return { vx: Math.cos(a) * v, vy: Math.sin(a) * v - 35, vida: azar(350, 1100), t: Math.random() < 0.3 ? 2 : 1 };
        });
        const rayos = Array.from({ length: 7 }, (_, i) => i * Math.PI * 2 / 7 + azar(-0.3, 0.3));

        // Llamarada hacia quien ha perdido la vida
        let hx = 0, hy = 0;
        if (asiento) {
            const r = asiento.getBoundingClientRect();
            hx = (r.left + r.width / 2 - rb.left - rb.width / 2) / celda;
            hy = (r.top + r.height / 2 - rb.top - rb.height / 2) / celda;
        }
        const chispasGolpe = Array.from({ length: 14 }, () => ({ a: azar(0, Math.PI * 2), v: azar(20, 60) }));

        const inicio = performance.now() + CARGA;
        function cuadro(ahora) {
            const t = ahora - inicio;
            if (t > DURA - CARGA) return parar();
            actual.raf = requestAnimationFrame(cuadro);
            if (t < 0) return;
            const s = t / 1000;
            g.clearRect(0, 0, lienzo.width, lienzo.height);

            // Onda expansiva
            if (t < 380) {
                const p = t / 380, r = 12 + 34 * (1 - (1 - p) ** 2);
                g.fillStyle = p < 0.5 ? '#fff6df' : '#ffcb05';
                const n = Math.ceil(r * 7), grosor = p < 0.45 ? 2 : 1;
                for (let i = 0; i < n; i++) {
                    if (p > 0.6 && i % 3 === 0) continue;             // se va rompiendo
                    const a = i * Math.PI * 2 / n;
                    g.fillRect(Math.round(cx + Math.cos(a) * r), Math.round(cy + Math.sin(a) * r), grosor, grosor);
                }
            }

            // Primero el humo y encima lo más caliente
            bocanadas.map(b => ({ b, e: (t - b.nace) / b.vida })).filter(x => x.e > 0 && x.e < 1).sort((x, y) => y.e - x.e)
                .forEach(({ b, e }) => {
                    const crece = Math.min(1, e / 0.1), mengua = e > 0.55 ? 1 - (e - 0.55) / 0.45 : 1;
                    const d = b.lejos * (0.5 + 0.5 * Math.min(1, e * 4)), sube = e * e * 13;
                    const x = cx + Math.cos(b.a) * d, y = cy + Math.sin(b.a) * d - sube, r = b.r * crece * mengua;
                    const i = Math.min(FUEGO.length - 1, Math.floor(e * FUEGO.length));
                    circulo(g, x, y, r, FUEGO[i]);
                    if (i > 0 && i < 6) circulo(g, x - r * 0.2, y - r * 0.25, r * 0.55, FUEGO[i - 1]);
                });

            // Rayos: es de tipo Eléctrico
            if (t < 240) rayos.forEach((a, i) => {
                if ((Math.floor(t / 60) + i) % 3 === 0) return;
                g.fillStyle = i % 2 ? '#ffffff' : '#ffe14d';
                let x = cx + Math.cos(a) * 9, y = cy + Math.sin(a) * 9;
                for (let k = 1; k <= 4; k++) {
                    const r = 9 + k * 6, torcido = a + (k % 2 ? 0.22 : -0.22);
                    const nx = cx + Math.cos(torcido) * r, ny = cy + Math.sin(torcido) * r;
                    linea(g, x, y, nx, ny, k < 3 ? 2 : 1); x = nx; y = ny;
                }
            });

            trozos.forEach(p => {
                if (t > p.vida || (t > p.vida - 180 && Math.floor(t / 45) % 2)) return;   // parpadean antes de irse
                const roce = (1 - Math.exp(-2.2 * s)) / 2.2;
                g.drawImage(dibujo, p.x, p.y, 4, 4, Math.round(cx0 + p.x + p.vx * roce), Math.round(cy0 + p.y + p.vy * roce + 75 * s * s), 4, 4);
            });
            ascuas.forEach(p => {
                if (t > p.vida) return;
                const roce = (1 - Math.exp(-3 * s)) / 3;
                g.fillStyle = FUEGO[1 + Math.floor(t / p.vida * 4)];
                g.fillRect(Math.round(cx + p.vx * roce), Math.round(cy + p.vy * roce + 45 * s * s), p.t, p.t);
            });

            if (asiento) {
                if (t < VUELO + 120) for (let k = 7; k >= 0; k--) {    // la cabeza va delante y la cola se enfría
                    const p = (t - k * 17) / VUELO;
                    if (p > 0 && p < 1) circulo(g, cx + hx * p, cy + hy * p, 4 - k * 0.45, FUEGO[Math.min(4, 1 + (k >> 1))]);
                }
                const u = t - VUELO;
                if (u > 0 && u < 320) chispasGolpe.forEach((c, i) => {
                    const r = 4 + c.v * u / 1000;
                    g.fillStyle = FUEGO[1 + Math.min(3, Math.floor(u / 80))];
                    g.fillRect(Math.round(cx + hx + Math.cos(c.a) * r), Math.round(cy + hy + Math.sin(c.a) * r), i % 3 ? 1 : 2, i % 3 ? 1 : 2);
                });
            }
        }
        document.body.appendChild(lienzo);
        actual = { lienzo, raf: requestAnimationFrame(cuadro) };
    }

    function parar() {
        if (!actual) return;
        cancelAnimationFrame(actual.raf);
        actual.lienzo.remove();
        actual = null;
    }
    return { lanzar, parar, CARGA, DURA, VUELO };
})();
