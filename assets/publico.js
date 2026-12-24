// El público de la sala de subastas (assets/teatro.js): entrenadores de espaldas, mirando al escenario.
// Cada uno es una cabeza, un cuerpo y sus colores. Para añadir a alguien basta con una línea en GENTE.
const Publico = (() => {
    const { mezcla } = Combate.pincel;
    const ANCHO = 17, ALTO = 19;      // 12 filas de cabeza y 7 de cuerpo

    // Cada letra es un píxel de su color: k contorno · a A d gorra (normal, luz, sombra) · o O q pelo (normal, luz, sombra) · s S piel ·
    // j j ropa · b B mochila o segundo pelo · r detalle · w blanco. Las filas de 9 son media figura: la otra mitad es su espejo.
    const CABEZAS = {
        gorra: `....kkkkkkk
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
        visera: `.....kkkkkkk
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
        coletaLado: `............kkk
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
        puntas: `...k..k..k..k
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
        gorro: `.....kkkkkkk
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
        boinaRocket: `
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
        melenaLarga: `.....kkkkkkk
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
        sombreroPaja: `......kkkkk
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
        pinchos: `.....k..k
..k.kokko
..kokoooo
.kooooOoo
kkoooOOoo
.koooOooo
kooooooOo
kkooooOoo
.kkoooooo
..kkokooo
....kkoko
.....ksss`,
        cepillo: `
....k.k.k
...kokoko
..kOoOoOo
..koooooo
..koooooo
..koooooo
.skoooooo
.skkooooo
..kksssss
...kkssss
.....ksss`,
        corto: `
....k.kkk
...kokooo
..koooOOo
.koooOooo
.kooooooo
.kooooooo
.skoooooo
.skoooooo
..kkooooo
...kkokss
.....ksss`,
        engominado: `
.....kkkk
...kkoooo
..kooOOOo
..kooOooo
..koooooo
..koooooo
.skoooooo
.skoooooo
..kkooooo
...kkssss
.....ksss`,
        raya: `
....kkkkk
..kkooook
.kooOOook
.kooOoooo
.kooooooo
.kooooooo
.kooooooo
.koooOooo
.kokoooko
..kkkokko
.....ksss`,
        calva: `.....kkkk
...kkssss
..kssSSss
..kssSsss
.kkssssss
kooksssss
koookssss
koooookss
kkooooooo
.kkoooooo
...kkokss
.....ksss`,
        diadema: `.....kkkk
...kkoooo
..kooOOoo
.krrrrrrr
.krrrrrrr
.kooooooo
.kooOoooo
.kooOoooo
.kooooooo
.kooooooo
..koooooo
...kkkkkk`,
        lacio: `.....kkkk
...kkoooo
..koooOOo
.koooOooo
.kooooooo
.kooooooo
.koooOooo
.koooOooo
.kooooooo
.koOooooO
.koOooooO
.kooooooo`,
        lazo: `...kkk.kk
..krrrkrr
..krrrrrr
..krrrkrr
.kokkkokk
.koooqooq
.kooooOoo
.kooooOoo
.koOooooo
.koOooooo
.koooooOo
.koooooOo`,
        coletas: `.....kkkk
.kkkkoooo
kookooOOo
krrkooOoo
kookooooo
kookooooo
kOokooooo
kOokooooo
kookkoooo
kook.kkoo
kok..kkss
.k...ksss`,
        colaAlta: `......kkk
.....kooo
...kkkrrr
..koooqoO
.kooooqoO
.koOooqoO
.koOooqOo
.kooooqoo
.kooooqoO
..kkooqoO
...kkkqoo
....kskoo`,
        llama: `....k....kk.k
...kok.kkOkok
...kookoOookk
....koooOook
...kkkorrokkk
..kooookkooook
.koooooooooooook
.kooOoooooooOook
.kooOoooooooOook
..koookoookoook
...kkokssskokk
.....ksssssk`,
        melenon: `..kkkkkkk
.kooooooo
kooOOoooo
kooOooooo
koooooooo
koooooooo
koOoooqoo
koOoooqoo
kooooOooo
kooqoOooo
kkoqoOooq
kooooqooq`,
        peinadoAtras: `...kkkkkk
..koooooo
.kooOOooo
.kooOoooo
kooOooooo
kooOooooo
koooooooo
koooooooo
.kooooooo
.kooOoooo
.kooOoooo
..koOoooo`,
        cinta: `....k..kk
...kokkoo
..koooooo
.koooOOoo
.kooooooo
.krrrrrrr
.krrrrrrr
.koooooqr
..koooqrr
..kkoqrqo
...kkkrks
.....ksss`,
        boina: `
...kkkkkk
..kaaaaaa
.kaaAAaaa
kaaaAaaaa
kaaaaaaaa
.kddddddd
..kkooooo
..koooOoo
..koooooo
...kkokss
.....ksss`,
        cofia: `.....kkkk
....kwwwr
....kwwrr
..kkkwwwr
.koookkkk
koooooooo
koOokoooo
kooOkoooo
kooOkoooo
koOokoooo
.kookkkoo
..kk.ksss`,
        policia: `.....kkkk
..kkkaaaa
.kaaaAAaa
.kaaaaaaa
.kkaaaaaa
..kdddddd
..kkkkkkk
.kooooooo
kooooOooo
kkoookooo
kookkokoo
.kk..ksss`,
        gorraMelena: `....kkkkk
..kkaaaaa
.kaaaAAaa
.kaaaaaaa
.kwwwwwww
.kkkkkkkk
.kooooooo
kooooOooo
koooOoooo
koooooooo
.kooOoooo
.kooooOoo`,
        panuelo: `.....kkkk
...kkaaaa
..kaaAAaa
.kaaAaaaa
.kaaaaaaa
.kaaaaaaa
.kddddddd
kooqqqqdd
kooooooqd
kOokooooo
kookkkoss
kok..ksss`,
        capucha: `...k.kkkk
..kakaaaa
..kaaaaaa
.kaaaAAaa
.kaaaAaaa
.kaaaaaaa
.kaaaaaaa
.kaaaaaaa
.kaaaaaaa
.kaaaaaaa
..kdaaaaa
..kkaaaaa`,
        sombrero: `
.....kkkk
....kaaaa
...kaaAAa
...kaaaaa
..kdddddd
.kaaaaaaa
kaaaaaaaa
kkkkkkkkk
...kooooo
...kkokss
.....ksss`,
        nadador: `.....kkkk
...kkaaaa
..kaaAAaa
.kaaAaaaa
.kaaaaaaa
.krrrrrrr
.kaaaaaaa
.skaaaaaa
.skaaaaaa
..kkddddd
...kkksss
.....ksss`,
        dosColores: `.....kkkkkkk
...kkooobbbbkk
.kkoooooobbbbbkk
kwwkOOooobbBBkwwk
krwkOoooobbbBkwrk
kwwkooooobbbbkwwk
.kkoooooobbbbbkk
.koooOooobbbBbbk
.kooooooobbbbbbk
.koooOooobbbBbbk
.kooooooobbbbbbk
.kookooookbbkbbk`,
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
        traje: `...kkwwww
..kjjjjjj
.kjjjjjjj
.kjjkjjjj
.kjjkjjjj
.kjjkjjjk
.kjjkjjjk`,
        bata: `...kkjjjj
..kjjjjjj
.kjjjjjjj
.kjjkjjjj
.kjjkrrrr
.kjjkjjjj
.kjjkjjjr`,
        kimono: `...kkjjjj
..kjjjjjj
.kjjjjjjj
.kjjkjjjj
.kjjkrrrr
.kjjkjjrr
.kjjkjjrk`,
        bufanda: `..krrrrrr
..krrrrrr
.kjkkrrrk
.kjjkjkrr
.kjjkjkrr
.kjjkjjkk
.kjjkjjjj`,
        capa: `..kkkjjjj
.kjjjjjjj
kjjjjjjjj
kjjjrjjjj
kjjjrjjjj
kjjjrjjrj
kjjjrjjrj`,
        delantal: `...kkjjjj
..kjwjjjj
.kjjjwjjj
.kjjkjwjj
.kjjkwwww
.kjjkwwwk
.kjjkwwkw`,
        cola: `...kkjkoo
..kjjjkoo
.kjjjjjko
.kjjjjjjk
.kjjjjjjj
.kjjjjjjj
.kjjjjjjj`,
        rizo: `..kooOooo
..kjkoooO
.kjjjkooo
.kjjkjkoo
.kjjkjjko
.kjjkjjjk
.kjjkjjjj`,
        rayas: `...kkjjjj
..krrrrrr
.kjjjjjjj
.krrkrrrr
.kjjkjjjj
.krrkrrrr
.kjjkjjjj`,
    };
    const BASE = { k: '#1b0f1c', w: '#f4efe6', s: '#f0c29a', S: '#ffdcb8', r: '#e8573f' };
    const MORENA = '#a8694a', OSCURO = '#2f2b38';
    const GENTE = {
        // Líderes de gimnasio
        brock:     ['puntas', 'liso', { o: '#5a3a28', O: '#7d543a', s: '#c98d5e', j: '#5fae5a' }],
        misty:     ['coletaLado', 'liso', { o: '#ee8a3c', O: '#ffb468', r: '#5fd0e8', j: '#f5d04a' }],
        surge:     ['cepillo', 'liso', { o: '#f3d95c', O: '#fff2a6', j: '#6f8f4a' }],
        erika:     ['diadema', 'kimono', { o: '#33304e', O: '#524d78', r: '#e0483e', j: '#f0c04a' }],
        koga:      ['pinchos', 'bufanda', { o: '#3a3550', O: '#5a5478', r: '#d8453c', j: '#5d4a8c' }],
        sabrina:   ['lacio', 'melena', { o: '#3c3358', O: '#5e5284', j: '#e0567a' }],
        blaine:    ['calva', 'bata', { o: '#f2f0f4', r: '#c9c4d2', j: '#f4f1f6' }],
        giovanni:  ['engominado', 'traje', { o: '#3a2d2c', O: '#5c4845', j: '#e0762e' }],
        pegaso:    ['raya', 'kimono', { o: '#3f66b8', O: '#6d92dc', r: '#f0ede6', j: '#5d8fd6' }],
        blanca:    ['coletas', 'liso', { o: '#f28cb4', O: '#ffbcd6', r: '#5fc0d8', j: '#f4efe6' }],
        morti:     ['cinta', 'bufanda', { o: '#ecd273', O: '#fff0ae', r: '#7a4fa8', j: '#3a4068' }],
        yasmina:   ['coletas', 'delantal', { o: '#b98352', O: '#dba878', r: '#f08a3c', j: '#7fd0c4' }],
        debora:    ['colaAlta', 'cola', { o: '#62bfe0', O: '#a4e4f6', r: '#2f4d9a', j: '#2f4d9a' }],
        petra:     ['lazo', 'melena', { o: '#6b4636', O: '#926450', r: '#f07a94', j: '#5a6a9c' }],
        candela:   ['llama', 'liso', { o: '#e8452e', O: '#ff8250', r: '#3a2d38', j: OSCURO }],
        plubio:    ['boina', 'capa', { a: '#f6f3f8', A: '#ffffff', d: '#c8c2d4', o: '#3fb8b0', O: '#7fe0d4', r: '#b9d6ec', j: '#e6eef6' }],
        lectro:    ['pinchos', 'liso', { o: '#f5d95a', O: '#fff4a8', j: '#3563c4' }],
        iris:      ['melenon', 'melena', { o: '#6b4a9c', O: '#9672cc', s: MORENA, j: '#f6d5e2' }],
        cathy:     ['melenon', 'melena', { o: '#28335c', O: '#48b4e4', s: MORENA, j: '#f2f4f8' }],
        roy:       ['cinta', 'liso', { o: '#2f2a30', O: '#4c444e', s: MORENA, r: '#ee8230', j: '#34405e' }],
        roxy:      ['coletas', 'liso', { o: '#2a2733', O: '#4a4558', r: '#e23c4e', j: '#4a3a52' }],
        enigma:    ['dosColores', 'liso', { o: '#f29cc4', O: '#ffc8e0', b: '#5fb4ec', B: '#a4dcff', w: '#d7dde6', j: '#f2cf3c' }],
        // Campeones y Alto Mando
        cintia:    ['melenaLarga', 'melena', { o: '#f1d77a', O: '#fff0b0', j: OSCURO }],
        lance:     ['pinchos', 'capa', { o: '#e0503a', O: '#ff8a68', r: '#7c1f2a', j: '#2c2a3e' }],
        maximo:    ['corto', 'traje', { o: '#b4c8dc', O: '#e2eef8', j: '#3a3550' }],
        lionel:    ['gorraMelena', 'capa', { a: OSCURO, A: '#4f4a62', w: '#f0c33c', o: '#6a4aa8', O: '#9474d4', s: MORENA, r: '#8a1f30', j: '#c93048' }],
        // Protagonistas y rivales
        rojo:      ['gorra', 'mochila', { a: '#d9362f', A: '#f0675a', d: '#a32222', o: '#3b2a2a', j: '#d9362f', b: '#f0c33c', B: '#b98a1e' }],
        hoja:      ['gorra', 'mochila', { a: '#f4efe6', A: '#ffffff', d: '#d9362f', w: '#d9362f', o: '#8a5a34', O: '#a8744a', j: '#5fc0d8', b: '#e8573f', B: '#a8322a' }],
        azul:      ['pinchos', 'liso', { o: '#a8703c', O: '#d69c5e', j: '#4f3f86' }],
        oro:       ['visera', 'mochila', { a: '#f0c33c', A: OSCURO, d: '#4a4759', w: OSCURO, o: '#6a4a3c', j: '#d9403a', b: '#4a4759', B: '#2f2b38' }],
        plata:     ['lacio', 'liso', { o: '#c93a3e', O: '#ee6a62', j: '#3c3a5c' }],
        bruno:     ['cinta', 'mochila', { o: '#f2f0ea', O: '#ffffff', r: '#4fa85a', j: '#e0483e', b: '#5fae5a', B: '#3d7a3c' }],
        aura:      ['panuelo', 'liso', { a: '#e0402f', A: '#ff7862', d: '#a82a22', o: '#8a5434', O: '#b57850', j: '#e0402f' }],
        maya:      ['gorro', 'melena', { o: '#33427a', O: '#5268b0', r: '#ee7fa8', j: '#e8e2ee' }],
        ene:       ['gorraMelena', 'melena', { a: OSCURO, A: '#4f4a62', o: '#6fbf62', O: '#a6e08e', j: '#f2f2ec' }],
        // Los malos
        rocket:    ['boinaRocket', 'erre', { a: OSCURO, A: '#4d4759', o: '#7a4fa0', O: '#9a70c0', j: OSCURO }],
        rocketa:   ['boinaRocket', 'erre', { a: OSCURO, A: '#4d4759', o: '#e2743a', O: '#ffa468', j: OSCURO }],
        jessie:    ['peinadoAtras', 'rizo', { o: '#d23a72', O: '#f47aa4', j: '#f0eef4' }],
        james:     ['raya', 'liso', { o: '#7a90dc', O: '#acbefa', j: '#f0eef4' }],
        magma:     ['capucha', 'liso', { a: '#d63a30', A: '#f4705c', d: '#8e1f22', j: '#d63a30' }],
        aqua:      ['panuelo', 'rayas', { a: '#3a78c8', A: '#7fb2ee', d: '#26508e', o: '#4a3a34', O: '#6c564c', j: '#f0f2f6', r: '#3a78c8' }],
        // Personajes de siempre
        joy:       ['cofia', 'delantal', { o: '#f490b0', O: '#ffbfd2', j: '#f6a9bf' }],
        mara:      ['policia', 'liso', { a: '#3a62b8', A: '#6f94e0', d: '#24407e', o: '#3fa8a0', O: '#74d4c8', j: '#3a62b8' }],
        oak:       ['corto', 'bata', { o: '#a89c90', O: '#d0c6ba', r: '#c9c4d2', j: '#f4f1f6' }],
        joven:     ['visera', 'mochila', { a: '#3f78c9', A: '#f5d04a', d: '#2b5594', o: '#6b4630', j: '#f5d04a', b: '#5fae5a', B: '#3d7a3c' }],
        guia:      ['visera', 'liso', { a: '#4b9a5a', A: '#7dcf86', d: '#2f6b3c', o: '#d9b45a', j: '#e27a3c' }],
        bichos:    ['sombreroPaja', 'liso', { a: '#ecd08a', A: '#fff0bd', d: '#b5523c', o: '#4a3026', j: '#f2f2ec' }],
        montanero: ['sombrero', 'mochila', { a: '#9a7448', A: '#c49c6a', d: '#5e4228', o: '#5a3a28', j: '#c04a34', b: '#7c8a4c', B: '#56622e' }],
        pescador:  ['sombrero', 'liso', { a: '#e6dcc0', A: '#fff8e2', d: '#4f8fc0', o: '#6b5240', j: '#4f8a78' }],
        karateka:  ['cinta', 'kimono', { o: '#2a2529', O: '#48414a', r: '#c8342e', j: '#f4f1ea' }],
        nadador:   ['nadador', 'liso', { a: '#3c8fe0', A: '#8cc6ff', d: '#25609e', r: '#f0c33c', j: '#eab88e' }],
    };

    // Cada uno se dibuja una vez, un poco en penumbra, y luego solo se copia.
    const hechos = {};
    function vestir(nombre) {
        if (hechos[nombre]) return hechos[nombre];
        const [cabeza, cuerpo, ropa] = GENTE[nombre], colores = { ...BASE, q: mezcla(ropa.o || '#1b0f1c', '#1b0f1c', 0.4), ...ropa };
        const c = document.createElement('canvas'), p = c.getContext('2d'); c.width = ANCHO; c.height = ALTO;
        [...CABEZAS[cabeza].split('\n'), ...CUERPOS[cuerpo].split('\n')].forEach((media, y) => {
            const fila = media.length === 9 ? media + [...media.slice(0, 8)].reverse().join('') : media;
            [...fila].forEach((letra, x) => {
                if (letra === '.') return;
                p.fillStyle = mezcla(colores[letra] || colores[letra.toLowerCase()], '#3a1230', letra === 'k' ? 0 : 0.14 + 0.014 * y); p.fillRect(x, y, 1, 1);
            });
        });
        return (hechos[nombre] = c);
    }

    return {
        ANCHO, ALTO, NOMBRES: Object.keys(GENTE),
        /** `n` entrenadores al azar, sin repetir (ni a los que `ya` están) mientras quede alguien. La mitad mira hacia el otro lado (menos quien lleva una letra). */
        sentar(n, ya = []) {
            const fila = [], sentados = ya.map(b => b.nombre);
            while (fila.length < n) {
                const cola = Object.keys(GENTE).filter(x => fila.length || sentados.length >= Publico.NOMBRES.length || !sentados.includes(x));
                for (let i = cola.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cola[i], cola[j]] = [cola[j], cola[i]]; }
                fila.push(...cola);
            }
            return fila.slice(0, n).map(nombre => ({ nombre, dibujo: vestir(nombre), reves: GENTE[nombre][1] !== 'erre' && Math.random() < 0.5 }));
        },
    };
})();
