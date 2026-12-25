/* Español / inglés.
 *
 * La web está escrita en español y aquí se traduce lo que aparece en pantalla: cada texto español es la clave
 * y un observador del DOM lo cambia por su traducción antes de que se pinte, venga del HTML, del JavaScript o
 * del servidor. Para añadir un texto nuevo basta con ponerlo en TEXTOS. En las claves:
 *     {}   cualquier cosa, se deja igual (nombres, números)      {t}   se traduce también
 * y en la traducción se usan con $1, $2… Lo que esté dentro de `data-notr` no se toca.
 *
 * Los textos que no salen por el DOM (compartir, confirm…) pasan por tr().
 * En la consola, `faltan` enseña los que aún no tienen traducción.
 */
/* Si el navegador no deja guardar datos, localStorage falla con solo tocarlo y se pararía toda la web: aquí (es el
 * primer script de cada página) se cambia por uno provisional. Lo sencillo (idioma, Pokémon, nombre, id de jugador) va
 * en window.name y dura lo que la pestaña; la sesión y las partidas a medias se pierden al cambiar de página.
 * Otra web puede abrirnos con su propio window.name: de ahí no se acepta ni la sesión ni nada que pueda ser HTML. */
try { localStorage.getItem('idioma'); } catch (e) {
    const cabe = ([k, v]) => k !== 'token' && typeof v === 'string' && /^[^<>&"'`{}]{1,60}$/.test(v);
    let datos = new Map();
    try { datos = new Map(Object.entries(JSON.parse(window.name)).filter(cabe)); } catch (e) { /* pestaña nueva */ }
    const guardar = () => { window.name = JSON.stringify(Object.fromEntries([...datos].filter(cabe))); };
    Object.defineProperty(window, 'localStorage', { configurable: true, value: {
        getItem: k => datos.get(k) ?? null,
        setItem: (k, v) => { datos.set(k, String(v)); guardar(); },
        removeItem: k => { datos.delete(k); guardar(); },
    } });
}

// Idiomas disponibles (código: nombre propio). El desplegable de common.js sale de aquí.
const IDIOMAS = { es: 'Español', en: 'English' };

/* Manda lo guardado en localStorage; la primera vez se toma del navegador y se guarda. */
const IDIOMA = (() => {
    try { const g = localStorage.getItem('idioma'); if (Object.hasOwn(IDIOMAS, g)) return g; } catch (e) { /* sin almacenamiento */ }
    // Quien use el navegador en español (o en otra lengua de España) la ve en español; el resto, en inglés.
    const idioma = (navigator.languages?.length ? navigator.languages : [navigator.language || 'es'])
        .slice(0, 1).every(l => /^(es|ca|gl|eu)\b/i.test(l)) ? 'es' : 'en';
    try { localStorage.setItem('idioma', idioma); } catch (e) { /* sin almacenamiento */ }
    return idioma;
})();

const TIPOS_EN = {
    Normal: 'Normal', Fuego: 'Fire', Agua: 'Water', Planta: 'Grass', 'Eléctrico': 'Electric', Hielo: 'Ice', Lucha: 'Fighting',
    Veneno: 'Poison', Tierra: 'Ground', Volador: 'Flying', 'Psíquico': 'Psychic', Bicho: 'Bug', Roca: 'Rock', Fantasma: 'Ghost',
    'Dragón': 'Dragon', Siniestro: 'Dark', Acero: 'Steel', Hada: 'Fairy',
};
const COLORES_EN = {
    amarillo: 'yellow', azul: 'blue', blanco: 'white', gris: 'gray', 'marrón': 'brown', morado: 'purple', naranja: 'orange',
    negro: 'black', rojo: 'red', rosa: 'pink', verde: 'green',
};
const STATS_EN = { velocidad: 'Speed', ataque: 'Attack', defensa: 'Defense', 'ataque especial': 'Sp. Atk', 'defensa especial': 'Sp. Def', PS: 'HP' };

const TEXTOS = {
    // ---------- Comunes ----------
    'Volver a los juegos de PokeArcade': 'Back to all PokeArcade games',
    'Todos los juegos': 'All games', 'Juegos': 'Games', 'Juego': 'Game', 'JUEGO': 'GAME', 'Volver al menú': 'Back to menu',
    'Cómo se juega': 'How to play', 'Cómo funciona': 'How it works', 'Cerrar': 'Close', '¡A jugar!': 'Let’s play!',
    '© 2026 PokeArcade · Hecho por': '© 2026 PokeArcade · Made by', '· Datos de': '· Data from', '· Retratos de': '· Portraits from',
    'Proyecto fan no afiliado a Nintendo, Game Freak ni The Pokémon Company.': 'Fan project, not affiliated with Nintendo, Game Freak or The Pokémon Company.',
    'Proyecto fan no afiliado a Nintendo, Game Freak, The Pokémon Company ni Twitch.': 'Fan project, not affiliated with Nintendo, Game Freak, The Pokémon Company or Twitch.',
    'Proyecto fan no afiliado a Nintendo, Game Freak ni The Pokémon Company. Pokémon y sus nombres son marcas registradas de sus respectivos propietarios.':
        'Fan project, not affiliated with Nintendo, Game Freak or The Pokémon Company. Pokémon and its names are trademarks of their respective owners.',
    'Probar': 'Try it', 'Silueta': 'Silhouette', 'Compartir': 'Share', 'Resultado copiado': 'Result copied',
    'Cargando…': 'Loading…', 'Reintentar': 'Try again', 'Entrar': 'Log in', 'Salir': 'Leave', 'Siguiente': 'Next', 'Ver resultado': 'See result',
    'Siguiente ronda': 'Next round', 'Nuevo reto en': 'New challenge in', '· nuevo reto en': '· new challenge in', '(tú)': '(you)', '{} (tú)': '$1 (you)', 'tú': 'you', 'Reto diario': 'Daily challenge', 'Rondas': 'Rounds',
    'Autocorregido': 'Autocorrected', 'Autocorregido a {}': 'Autocorrected to $1', 'Entendido: {}': 'Got it: $1',
    'Ronda': 'Round', 'Ronda {}': 'Round $1', 'Ronda {} de {}': 'Round $1 of $2', '{} de {}': '$1 of $2', 'Tu respuesta': 'Your answer',
    '¡Empate!': 'It’s a tie!', '¡Has ganado!': 'You win!', 'Otra partida': 'Play again', 'Anfitrión': 'Host',
    'Tipo': 'Type', 'Tipos': 'Types', 'Altura': 'Height', 'Peso': 'Weight', 'Ataque': 'Attack', 'Defensa': 'Defense', 'Tiempo': 'Time', 'Vidas': 'Lives',
    'Ganadas': 'Won', 'Jugadas': 'Played', 'Intentos': 'Tries', 'Aciertos': 'Correct',

    // ---------- common.js ----------
    'Idioma': 'Language', 'Idioma y letra': 'Language and font', 'Letra': 'Font', 'Pixelada': 'Pixel', 'Letra normal': 'Regular',
    'Busca: Entei, Pikachu…': 'Search: Entei, Pikachu…', 'Al azar': 'Random', 'Elige tu Pokémon': 'Choose your Pokémon', 'Cambiar tu Pokémon': 'Change your Pokémon',
    'Retratos estilo Mundo Misterioso de': 'Mystery Dungeon-style portraits from', 'No se pudo cargar la lista.': 'Couldn’t load the list.', 'Ningún Pokémon se llama así.': 'No Pokémon has that name.',
    'El servidor de PokeArcade no está encendido. Abre': 'The PokeArcade server is off. Open', 'en la carpeta del proyecto y recarga.': 'in the project folder and reload.',
    'Sesión cerrada': 'Logged out', 'Cerrar sesión': 'Log out', 'Tu cuenta': 'Your account', 'Crear cuenta': 'Sign up', 'Usuario': 'Username', 'Contraseña': 'Password', 'Hola,': 'Hi,',
    'Una sola cuenta para todos los juegos: ranking, rachas y tu nombre en las salas.': 'One account for every game: leaderboards, streaks and your name in rooms.',
    'Rellena usuario y contraseña.': 'Enter a username and a password.', 'El usuario debe tener 3-20 letras, números o _.': 'Usernames need 3–20 letters, numbers or _.',
    'El usuario debe tener 3-20 letras, números o _': 'Usernames need 3–20 letters, numbers or _.', 'La contraseña debe tener al menos 6 caracteres.': 'Passwords need at least 6 characters.',
    'La contraseña debe tener al menos 6 caracteres': 'Passwords need at least 6 characters.', 'Ese nombre de usuario ya existe': 'That username is taken', 'No se pudo crear la cuenta': 'Couldn’t create the account',
    'Usuario o contraseña incorrectos': 'Wrong username or password', 'Usuario no encontrado': 'User not found',
    '¡Hola de nuevo, {}!': 'Welcome back, $1!', 'Cuenta creada. ¡Bienvenido, {}!': 'Account created. Welcome, $1!', 'No se pudo completar.': 'Something went wrong.', 'Error de conexión con el servidor.': 'Couldn’t reach the server.',
    'Solo el admin puede ver las estadísticas': 'Only the admin can see the stats',
    '¡Invítame a una pizza!': 'Buy me a pizza!', 'Invítame a una pizza': 'Buy me a pizza',

    // ---------- Portada ----------
    'PokeArcade · Minijuegos Pokémon': 'PokeArcade · Pokémon minigames', 'PokeArcade, inicio': 'PokeArcade, home', 'Minijuegos Pokémon': 'Pokémon minigames',
    'Minijuegos Pokémon para jugar cada día, solo o con amigos.': 'Pokémon minigames to play every day, alone or with friends.',
    'Adivina con el chat': 'Guess with chat', 'Tu chat de Twitch juega contigo: sale la pista y el primero que acierta se lleva el punto.': 'Your Twitch chat plays with you: a clue shows up and the first to get it scores.',
    'Jugar con mi chat': 'Play with my chat', 'Ranking': 'Leaderboard', '1 jugador': '1 player', 'La Pirámide': 'The Pyramid', 'Rastreo': 'Tracker', 'Impostor': 'Impostor', 'Rareza': 'Rarity', 'Subasta': 'Auction', 'Mentiroso': 'Liar',
    '¡Mentiroso!': 'Liar!', 'Pixelado': 'Pixelated', '¿Quién suena?': 'Whose cry?', 'Entrada Pokédex': 'Pokédex Entry', 'Emojis': 'Emojis', 'Bomba': 'Bomb',
    '10 Pokémon y una categoría al día. Ordénalos en la pirámide del mayor al menor con solo 3 vidas y compite por el mejor tiempo.': '10 Pokémon and one category a day. Sort them in the pyramid from highest to lowest with just 3 lives and race for the best time.',
    'Reto de hoy disponible': 'Today’s challenge is ready', 'Sílabas o tipos': 'Letters or types', 'Online con amigos': 'Online with friends', 'Solo': 'Solo',
    'La bomba pasa de mano en mano: escribe un Pokémon que contenga la sílaba antes de que explote. No se puede repetir ninguno y cada vez va más rápida.': 'The bomb goes from hand to hand: type a Pokémon containing the letters before it blows up. No repeats, and it keeps getting faster.',
    'Récords mundiales en solitario': 'Solo world records', 'Supervivencia': 'Survival',
    '«Pokémon de tipo Fuego de 3ª generación que pesan más de 100 kg». Responde en secreto: gana quien piense en el más raro. Los peores pierden una Poké Ball.': '“Fire-type Pokémon from Gen 3 weighing over 100 kg”. Answer in secret: the rarest pick wins. The worst ones lose a Poké Ball.',
    'Tú eliges las Poké Balls · último en pie gana': 'You choose the Poké Balls · last one standing wins', 'Una región al día': 'One region a day', 'Modo Maestro': 'Master mode',
    'Adivina el Pokémon secreto del día. Cada intento te dice si aciertas el tipo, la fase, el grupo huevo, el color, la altura…': 'Guess today’s secret Pokémon. Each try tells you whether you got the type, stage, egg group, color, height…',
    'Región de hoy: …': 'Today’s region: …', 'Nuevo': 'New', '5 rondas': '5 rounds',
    'Entre 10 Pokémon, 8 comparten un rasgo secreto. Encuentra a los 2 impostores… que se camuflan muy bien.': 'Out of 10 Pokémon, 8 share a secret trait. Find the 2 impostors… they blend in well.', '5 rondas · 10 puntos': '5 rounds · 10 points',
    '2 jugadores': '2 players', 'Online': 'Online', 'Contra la CPU': 'Vs. CPU',
    '20 monedas de oro para montar tu equipo. Si te quedas sin oro, te quedas sin Pokémon. Puja por cada Pokémon, colócalo en una estadística a ciegas y gana el combate final de stats.': '20 gold coins to build your team. No gold, no Pokémon. Bid on each one, place it in a stat blind and win the final stat battle.',
    'PS · Ataque · Defensa · Esp. · Velocidad': 'HP · Attack · Defense · Sp. · Speed', '2–8 jugadores': '2–8 players', 'Faroles': 'Bluffing',
    '«Te nombro 5 de tipo Lucha». «Yo 8». Sube la apuesta o llama mentiroso al otro… y entonces tendrá que demostrarlo contra el reloj.': '“I can name 5 Fighting types.” “I can do 8.” Raise the bet or call them a liar… and they’ll have to prove it against the clock.',
    'Pierde vidas quien falla': 'Fail and you lose a life', '5 Pokémon': '5 Pokémon',
    'El Pokémon empieza en 4×4 píxeles y se va aclarando con cada fallo. Cuanto antes lo adivines, más puntos.': 'The Pokémon starts at 4×4 pixels and sharpens with every miss. The sooner you guess, the more points.', '5 Pokémon · 30 puntos': '5 Pokémon · 30 points',
    'Escucha el grito del Pokémon y adivina quién es. Si no caes, pide pistas: generación, tipos, color, silueta…': 'Listen to the cry and guess who it is. Stuck? Ask for hints: generation, types, color, silhouette…',
    'Lee la entrada de la Pokédex (con el nombre tapado) y adivina de qué Pokémon habla.': 'Read the Pokédex entry (with the name hidden) and guess which Pokémon it’s about.',
    'Tres emojis y un Pokémon detrás: adivina cuál es. Más de 500 Pokémon conocidos.': 'Three emojis, one Pokémon behind them. Over 500 well-known Pokémon.',
    'Personas': 'People', 'Ahora en la web': 'On the site now', 'Ahora en salas': 'In rooms now', 'Máximo a la vez hoy': 'Peak at once today',
    'Día': 'Day', 'Han jugado': 'Played', 'Máximo a la vez': 'Peak at once', 'Máximo en salas': 'Peak in rooms',
    'En las salas es exacto. En los demás juegos cuenta quien haya hecho algo en los últimos 5 minutos.': 'Exact in rooms. In the other games, it counts anyone active in the last 5 minutes.',
    'Lo más jugado': 'Most played', '· solo lo ves tú (admin)': '· only you can see this (admin)',
    'Personas que han jugado a cada juego en los últimos 30 días (cada persona cuenta una vez al día).': 'People who played each game in the last 30 days (each person counts once a day).',
    '¿Te han pasado un código de sala?': 'Got a room code?', 'Completada hoy': 'Completed today', 'Hoy no pudo ser': 'Not today', 'Resuelto en {} intentos': 'Solved in $1 tries', 'Región de hoy: {}': 'Today’s region: $1', 'Una región distinta cada día': 'A different region every day',
    'Hoy: {}/10': 'Today: $1/10', 'Hoy: {}/30': 'Today: $1/30', 'Región del día': 'Daily region', 'Maestro': 'Master', 'El más jugado': 'Most played',
    'Minijuegos Pokémon en el navegador: la pirámide diaria, PokeBomb con sílabas y el modo Rareza para jugar con amigos.': 'Pokémon minigames in your browser: the daily pyramid, PokeBomb and Rarity mode to play with friends.',

    // ---------- Adivina ----------
    'Adivina el Pokémon · PokeArcade': 'Guess the Pokémon · PokeArcade', 'Rareza · PokeArcade': 'Rarity · PokeArcade', 'Pixelado · PokeArcade': 'Pixelated · PokeArcade', '¿Quién suena? · PokeArcade': 'Whose cry? · PokeArcade', 'Entrada Pokédex · PokeArcade': 'Pokédex Entry · PokeArcade',
    'Adivina el Pokémon por su imagen pixelada, su grito, su entrada de la Pokédex o tres emojis.': 'Guess the Pokémon from its pixelated picture, its cry, its Pokédex entry or three emojis.',
    'Adivina el Pokémon': 'Guess the Pokémon', 'Adivina': 'Guess', 'Otros juegos de adivinar': 'Other guessing games', '¿Qué Pokémon es?': 'Which Pokémon is it?', 'Escribe un Pokémon': 'Type a Pokémon', 'Otra pista': 'Another hint', 'Me rindo': 'I give up',
    'La imagen empieza con 4 píxeles. Cada fallo la enfoca un poco más.': 'The picture starts at 4 pixels. Every miss sharpens it a little.',
    'La ilustración del Pokémon empieza': 'The Pokémon’s artwork starts', 'pixeladísima': 'super pixelated', '(4×4 píxeles).': '(4×4 pixels).', 'Cada fallo o pista': 'Each miss or hint', 'gana resolución': 'sharpens it',
    'y te quita un punto. Tienes 6 oportunidades.': 'and costs you a point. You have 6 chances.', 'Más adelante también te dice sus tipos y la inicial de su nombre.': 'Later on it also tells you its types and the first letter of its name.',
    'Escucha su grito y di quién es. Sube el volumen.': 'Listen to the cry and name it. Turn up the volume.', 'Pulsa el altavoz para oír el': 'Press the speaker to hear the Pokémon’s', 'grito': 'cry', 'del Pokémon (todas las veces que quieras).': '(as many times as you like).',
    'Cada fallo te quita un punto y te da una pista: generación, tipos, color, silueta e inicial.': 'Each miss costs a point and gives you a hint: generation, types, color, silhouette and first letter.', 'Los gritos son los de los juegos más recientes.': 'Cries come from the most recent games.',
    'Lee su descripción de la Pokédex (con el nombre tapado) y adivina quién es.': 'Read its Pokédex description (with the name hidden) and guess who it is.', 'Te leemos una': 'You get a', 'entrada de la Pokédex': 'Pokédex entry', 'en español con el nombre tapado: ▇▇▇.': 'with the name hidden: ▇▇▇.',
    'Cada fallo te quita un punto y te da otra pista: una segunda entrada, generación, tipos, silueta e inicial.': 'Each miss costs a point and gives you another hint: a second entry, generation, types, silhouette and first letter.',
    'Tres emojis, un Pokémon. ¿Quién es?': 'Three emojis, one Pokémon. Who is it?', 'Cada Pokémon está descrito con': 'Each Pokémon is described with', 'tres emojis': 'three emojis', '. Ej.: 🔥🦎🍼 = Charmander.': '. E.g. 🔥🦎🍼 = Charmander.',
    'Cada fallo te quita un punto y te da otra pista: generación, tipos, color, silueta e inicial.': 'Each miss costs a point and gives you another hint: generation, types, color, silhouette and first letter.', 'Solo salen Pokémon conocidos.': 'Only well-known Pokémon show up.',
    'Cada día hay un': 'Every day there’s a', 'reto de 5 Pokémon': '5-Pokémon challenge', ', el mismo para todo el mundo (máximo 30 puntos). Salen Pokémon hasta la 4ª generación y los más famosos.': ', the same for everyone (30 points max). It uses Pokémon up to Gen 4 plus the most famous ones.',
    'No se pudo cargar el juego': 'Couldn’t load the game', 'vale {} punto': 'worth $1 point', 'vale {} puntos': 'worth $1 points', 'Pokémon pixelado': 'Pixelated Pokémon', 'Escuchar el grito': 'Play the cry', 'Pulsa para escucharlo otra vez': 'Press to hear it again',
    'No se pudo cargar el sonido (¿hay internet en el servidor?)': 'Couldn’t load the sound (is the server online?)', 'La partida había caducado: seguimos por donde ibas': 'The game had expired: picking up where you left off', 'No es {}': 'It’s not $1',
    '¡A la primera!': 'First try!', '¡Bien visto!': 'Nice one!', '¡Lo tienes!': 'You got it!', '¡Acertaste!': 'Correct!', 'Por los pelos': 'Close call', '¡Justo a tiempo!': 'Just in time!', 'Esta vez no': 'Not this time', 'Era': 'It was', 'Era…': 'It was…',
    '¡He adivinado los 5 Pokémon de {t} en PokeArcade!': 'I guessed all 5 Pokémon in $1 on PokeArcade!', 'Hoy {t} de PokeArcade me ha ganado': 'PokeArcade’s $1 beat me today', '¡He adivinado {} de 5 Pokémon en {t} de PokeArcade!': 'I guessed $1 of 5 Pokémon in $2 on PokeArcade!',
    '#{} · {}/30 puntos': '#$1 · $2/30 points', '¿Los sacas tú? {}': 'Can you do better? $1', 'Maestro Pokémon': 'Pokémon Master', '¡Pleno!': 'Perfect!', 'Nada mal': 'Not bad', 'Se te resistieron unos cuantos': 'A few got away', 'Hoy no era tu día': 'Not your day',
    'Retos jugados:': 'Challenges played:', '· Plenos:': '· Perfect:', '· Mejor:': '· Best:', '¿Otro reto de hoy?': 'Another daily challenge?', 'puntos': 'points', '/ 30 puntos': '/ 30 points',
    'Es de la {}ª generación': 'It’s from Gen $1', 'Su color en la Pokédex es {t}': 'Its Pokédex color is $1', 'Empieza por «{}» y tiene {} letras': 'Starts with “$1” and has $2 letters', 'Empieza por «{}» y tiene {} letras.': 'Starts with “$1” and has $2 letters.', 'Su silueta': 'Its silhouette', '(sin descripción)': '(no description)',
    'La partida ha caducado: vuelve a empezar': 'The game has expired: start again', 'Juego desconocido': 'Unknown game', 'Esta ronda ya ha terminado': 'This round is already over', 'Ese Pokémon no existe': 'That Pokémon doesn’t exist', 'Ya has probado con {}': 'You already tried $1',
    'Termina antes esta ronda': 'Finish this round first', 'El reto de hoy ya está completo': 'Today’s challenge is already complete', 'No se ha podido descargar el recurso (¿hay internet?)': 'Couldn’t download it (is there internet?)',

    // ---------- Salas (assets/sala.js) ----------
    'MODO DE JUEGO': 'GAME MODE', 'ENTRENADORES': 'TRAINERS', 'Invitar': 'Invite', 'Cambiar de modo': 'Change mode', 'Cambio de modo: {t}': 'Mode changed: $1',
    'El modo lo elige el anfitrión.': 'The host picks the mode.', 'Al cambiar de modo venís todos y el código sigue siendo el mismo.': 'Changing mode takes everyone along and keeps the same code.', 'Pásale el código a tu rival o juega contra la CPU.': 'Send your rival the code, or play against the CPU.',
    'Escribe un Pokémon con esas letras antes de que explote.': 'Type a Pokémon with those letters before it blows up.', 'Escribe un Pokémon de ese tipo antes de que explote.': 'Type a Pokémon of that type before it blows up.', 'Cuanto más rara sea tu respuesta, más puntos.': 'The rarer your answer, the more points.', 'Di cuántos sabes nombrar o llama mentiroso al anterior.': 'Say how many you can name, or call the last player a liar.', 'Puja por los Pokémon y gana el combate de stats.': 'Bid on Pokémon and win the stat battle.',
    'La bomba pide unas': 'The bomb asks for some', 'letras': 'letters', 'o un': 'or a', ': escribe un Pokémon que los tenga y pasa al siguiente.': ': type a Pokémon that has them and it moves on to the next player.', 'Nadie sabe cuándo explota, pero siempre tienes unos segundos. Y cada acierto la acelera.': 'Nobody knows when it’ll blow, but you always get a few seconds. And every correct answer speeds it up.', 'Si te explota, pierdes una de tus': 'If it blows up on you, you lose one of your', '. Usa todas las letras del abecedario que salen a un lado y ganas otra.': '. Use every letter shown on the side and you earn another.',
    'Sale una categoría, como «Pokémon de tipo Fuego», y todos escriben': 'A category comes up, like “Fire-type Pokémon”, and everyone types', 'en secreto': 'in secret', 'un Pokémon que la cumpla.': 'a Pokémon that fits.', 'Cuanta': 'The', 'menos gente': 'fewer people', 'suela decirlo, más puntos vale.': 'usually say it, the more it’s worth.', 'Si dos decís el mismo, os repartís los puntos.': 'If two of you say the same one, you split the points.', 'Los peores de cada ronda pierden una': 'The worst of each round lose a', '. Sin ninguna, estás fuera.': '. With none left, you’re out.',
    'Si no te lo crees, llámale mentiroso: tendrá que nombrarlos': 'If you don’t buy it, call them a liar: they’ll have to name them', '. Quien falle pierde una vida y el último en pie gana.': '. Whoever fails loses a life, and the last one standing wins.', '1 reto superado': '1 challenge proved', '{} retos superados': '$1 challenges proved', '1 mentiroso pillado': '1 liar caught', '{} mentirosos pillados': '$1 liars caught',
    'Quien lo compra lo coloca en una de sus': 'Whoever buys it places it in one of their', '6 estadísticas': '6 stats', '. Al final, los dos equipos se enfrentan': '. At the end, both teams face off', '2 jugadores, o tú contra la CPU': '2 players, or you against the CPU',

    // ---------- PokeBomb y Rareza ----------
    'La bomba pasa de mano en mano: escribe un Pokémon con la sílaba antes de que explote. Juega solo o con amigos.': 'The bomb goes from hand to hand: type a Pokémon with the letters before it blows up. Play alone or with friends.',
    'Sílabas con amigos': 'Word bomb with friends', 'Supervivencia con amigos': 'Survival with friends', 'Sonido': 'Sound', 'Salir de la sala': 'Leave the room', 'Reconectando…': 'Reconnecting…', 'Juega solo o crea una sala y pasa el código a tus amigos.': 'Play alone, or create a room and send your friends the code.',
    'Elegir tu Pokémon': 'Choose your Pokémon', 'Pokémon al azar': 'Random Pokémon', 'Tu nombre': 'Your name', 'Entrenador': 'Trainer', 'Toca el retrato para elegir tu Pokémon, o': 'Tap the portrait to choose your Pokémon, or', 'para uno al azar.': 'for a random one.',
    'Bomba de sílabas': 'Letter bomb', 'Bomba de tipos': 'Type bomb', 'Sílabas': 'Letters', 'SÍLABAS': 'LETTERS', 'Rareza · Supervivencia': 'Rarity · Survival', 'Categorías muy concretas. Todos responden en secreto: cuanto': 'Very specific categories. Everyone answers in secret: the', 'más rara': 'rarer',
    'tu respuesta, más puntos. Los peores de cada ronda pierden una': 'your answer, the more points. The worst of each round lose a', 'Poké Ball': 'Poké Ball',
    '; el último en pie gana. El anfitrión elige cuántas tiene cada uno (3 por defecto; el récord mundial en solitario solo cuenta con 3). Si dos decís': '; last one standing wins. The host picks how many everyone gets (3 by default; solo world records only count with 3). If two of you say', 'el mismo Pokémon': 'the same Pokémon',
    ', os repartís los puntos: la mitad para cada uno.': ', you split the points: half each.', 'Cada Pokémon empieza con una rareza estimada y las respuestas de los jugadores la van corrigiendo: cuantas más partidas, más precisa.': 'Every Pokémon starts with an estimated rarity and players’ answers keep correcting it: the more games, the more accurate.',
    'Crear sala': 'Create room', 'Jugar solo': 'Play solo', 'CÓDIGO': 'CODE', 'Código de sala': 'Room code', 'CÓDIGO DE SALA': 'ROOM CODE', 'Unirse': 'Join',
    'Preguntas (solitario y récords):': 'Questions (solo and records):', 'Fáciles': 'Easy', 'Difíciles': 'Hard', 'Sílabas (solitario y récords):': 'Letters (solo and records):', 'Tipos (solitario y récords):': 'Types (solo and records):', 'Normales': 'Normal', 'Récords mundiales · solitario': 'World records · solo',
    'Inicia sesión para salir con tu nombre de cuenta (si no, sales con el nombre que pongas).': 'Log in to appear under your account name (otherwise you’ll appear with whatever name you type).', '¿Cómo funciona el tiempo de la bomba?': 'How does the bomb timer work?',
    'Es una mezcla de las dos cosas: cada bomba nace con una': 'It’s a mix: every bomb starts with a', 'mecha aleatoria y secreta': 'random, secret fuse',
    '(entre 10 y 28 segundos) que sigue consumiéndose mientras la bomba pasa de jugador en jugador. Nadie sabe cuándo va a explotar, así que cuanto más rápido la pases, menos riesgo. Para que no sea injusto, cada jugador tiene': '(10 to 28 seconds) that keeps burning as the bomb goes from player to player. Nobody knows when it’ll blow, so the faster you pass it, the safer you are. To keep it fair, each player gets',
    'al menos 5 segundos': 'at least 5 seconds', 'en su turno aunque a la mecha le quede menos.': 'on their turn even if the fuse has less left.', 'Y se acelera:': 'And it speeds up:',
    'cada Pokémon que se coloca acorta las mechas un 3 % (hasta quedarse en el 40 %), y el mínimo por turno baja de 5 a 2,5 segundos. En solitario es lo que hace que la partida acabe.': 'every Pokémon played shortens the fuses by 3% (down to 40%), and the minimum per turn drops from 5 to 2.5 seconds. In solo, that’s what ends the game.',
    'Vale cualquier Pokémon cuyo nombre contenga la sílaba (da igual mayúsculas, tildes o guiones).': 'Any Pokémon whose name contains the letters counts (case, accents and hyphens don’t matter).', 'No se puede repetir': 'You can’t repeat', 'un Pokémon en la misma partida: los gastados ya no valen.': 'a Pokémon in the same game: used ones no longer count.',
    'Autocorrector:': 'Autocorrect:', 'se perdona una letra mal escrita (de más, de menos, cambiada o dos letras al revés) si está claro qué Pokémon querías. Solo en nombres de 4 letras o más.': 'one wrong letter is forgiven (extra, missing, changed or swapped) if it’s clear which Pokémon you meant. Only for names of 4+ letters.',
    'Copiar enlace de invitación': 'Copy invite link', 'De 2 a 8 jugadores': '2 to 8 players', 'BOMBA DE…': 'BOMB TYPE', 'TIPOS': 'TYPES', 'TIPOS (DIFÍCIL: LOS DOS EXACTOS)': 'TYPES (HARD: BOTH, EXACTLY)', 'PREGUNTAS': 'QUESTIONS',
    'Una sola condición: «Pokémon de tipo Fuego»': 'A single condition: “Fire-type Pokémon”', 'Condiciones combinadas: «de tipo Fuego y que pesan más de 100 kg»': 'Combined conditions: “Fire type and weighing over 100 kg”',
    'POKÉ BALLS POR JUGADOR': 'POKÉ BALLS PER PLAYER', 'Menos Poké Balls': 'Fewer Poké Balls', 'Más Poké Balls': 'More Poké Balls', 'TEMAS DE LAS PREGUNTAS': 'QUESTION TOPICS', '(toca para quitar o poner)': '(tap to turn on or off)', '¡Empezar!': 'Start!',
    'Pokémon ya usados: no se pueden repetir': 'Pokémon already used: no repeats', '{} usados': '$1 used', 'El Voltorb se acelera con cada acierto': 'Voltorb speeds up with every correct answer', 'Espera tu turno…': 'Wait for your turn…', 'Tus letras': 'Your letters', 'Usa todas estas letras en tus Pokémon para ganar': 'Use all these letters in your Pokémon to earn', '(máximo 3).': '(3 max).',
    'Últimos Pokémon': 'Latest Pokémon', 'Aún nada…': 'Nothing yet…', 'Escribe un Pokémon raro…': 'Type a rare Pokémon…', 'Responder en secreto': 'Answer in secret', 'Entrenadores': 'Trainers',
    'Escribe un Pokémon que contenga la sílaba antes de que explote la bomba y pásala. Empiezas con': 'Type a Pokémon containing the letters before the bomb blows up, then pass it on. You start with', '2 vidas': '2 lives', '+1 vida': '+1 life',
    'Sílabas normales': 'Normal letters', 'Sílabas difíciles': 'Hard letters', 'Tipos normales': 'Normal types', 'Tipos difíciles': 'Hard types',
    '; si usas todas las letras ganas': '; use every letter to earn', '· sílabas normales': '· normal letters', '· sílabas difíciles': '· hard letters', '· tipos normales': '· normal types', '· tipos difíciles': '· hard types',
    '· preguntas fáciles': '· easy questions', '· preguntas difíciles': '· hard questions',
    'La bomba pide un tipo (': 'The bomb asks for a type (', ') o una pareja (': ') or a pair (', 'exactamente': 'exactly', 'esos (da igual el orden).': 'those (in any order).',
    '): escribe un Pokémon que los tenga antes de que explote. En Normal vale cualquiera que los tenga; en Difícil siempre son dos y tienen que ser': '): type a Pokémon that has them before it blows up. In Normal, any Pokémon that has them counts; in Hard there are always two and they have to be', 'Bicho / Roca': 'Bug / Rock', 'sílabas': 'letters', 'tipos': 'types', 'fáciles': 'easy', 'difíciles': 'hard', 'normales': 'normal', 'rondas': 'rounds',
    'Nadie todavía. ¡El primer récord es tuyo!': 'Nobody yet. The first record is yours!', 'No se pudo cargar el marcador': 'Couldn’t load the leaderboard', 'No se pudo crear la sala. ¿Está el servidor encendido?': 'Couldn’t create the room. Is the server on?', 'El código tiene 4 letras': 'The code has 4 letters', 'Se ha perdido la conexión con la sala': 'Lost connection to the room',
   
    'Estás solo: puedes jugar en solitario o esperar a que entren tus amigos.': 'You’re alone: play solo or wait for your friends to join.', '{} entrenadores listos.': '$1 trainers ready.', 'Esperando a que el anfitrión empiece la partida…': 'Waiting for the host to start the game…', 'Deja al menos un tema': 'Leave at least one topic on',
    'Enlace copiado. ¡Pásaselo a tus amigos!': 'Link copied. Send it to your friends!', 'Código de la sala: {}': 'Room code: $1', '¡Tu turno! Un Pokémon de tipo {t}': 'Your turn! A $1-type Pokémon', '¡Tu turno! Un Pokémon con «{}»': 'Your turn! A Pokémon with “$1”', 'Estás eliminado: mira cómo acaba': 'You’re out: watch how it ends', 'Estás de espectador': 'You’re spectating',
    'el tipo {t}': 'the $1 type', '{} explotó con {t}. ¡El siguiente tiene el mismo reto!': '$1 blew up on $2. The next player gets the same one!', '{} explotó con {t}. Valía, por ejemplo, {}.': '$1 blew up on $2. For example, $3 would have worked.',
    '¡Has usado todas las letras! +1 vida': 'You used every letter! +1 life', '{} ha ganado una vida extra': '$1 earned an extra life', 'Hay {} Pokémon que cumplen esto': '$1 Pokémon match this', 'Tu respuesta: {}': 'Your answer: $1', 'Esperando al resto…': 'Waiting for the others…', 'Estás de espectador hasta la próxima partida.': 'You’re spectating until the next game.', 'Te has quedado sin Poké Balls.': 'You’re out of Poké Balls.',
    'valía {}, la mitad por repetir con {}': 'worth $1, halved for matching $2', 'valía {}, {t} por repetir con {}': 'worth $1, $2 for matching $3', 'la mitad': 'halved', 'un tercio': 'a third', 'un cuarto': 'a quarter', 'Repetida con {}: os repartís los puntos': 'Same as $1: you split the points', '−1 Poké Ball': '−1 Poké Ball', 'Siguiente ronda en unos segundos…': 'Next round in a few seconds…', 'Carrera de rareza': 'Rarity race', '· típica': '· common', '· rara': '· rare', 'típica': 'common', 'rara': 'rare',
    'Las respuestas más raras eran:': 'The rarest answers were:', 'Las más típicas:': 'The most common:', '¡Boom!': 'Boom!', 'Has colocado': 'You played', 'Pokémon antes de quedarte sin vidas.': 'Pokémon before running out of lives.', 'Sin Poké Balls': 'Out of Poké Balls', 'Has sobrevivido': 'You survived', 'rondas con': 'rounds with', 'puntos de rareza.': 'rarity points.', '¡Nuevo récord personal!': 'New personal best!',
    'Rareza · preguntas {t}': 'Rarity · $1 questions', 'Puesto mundial': 'World rank', 'Has jugado con {} Poké Balls: el récord mundial solo cuenta partidas con 3.': 'You played with $1 Poké Balls: world records only count games with 3.', '¡{} gana!': '$1 wins!', '¡Rival CPU gana!': 'CPU rival wins!', 'Partida terminada': 'Game over', '{} pts · {} rondas': '$1 pts · $2 rounds', '{} rondas': '$1 rounds', 'Esperando a que el anfitrión empiece otra…': 'Waiting for the host to start another…', 'Última ronda:': 'Last round:',
    'Entrar en la sala {}': 'Join room $1',
    'Generación': 'Generation', 'Evolución y especiales': 'Evolution and specials', 'Estadísticas (BST)': 'Stats (BST)', 'Altura y peso': 'Height and weight', 'Color': 'Color', 'Nombre': 'Name', 'Color del shiny': 'Shiny color', 'Pokémon de Ash': 'Ash’s Pokémon', 'Ganadores del Mundial': 'Worlds winners',
    'La sala está llena': 'The room is full', 'Esa sala no existe': 'That room doesn’t exist', 'Esa sala no existe o ha caducado': 'That room doesn’t exist or has expired', 'Error interno en la partida, volvéis a la sala.': 'Something broke in the game, going back to the room.', '{t} es para {} jugadores y aquí sois {}': '$1 is for $2 players and there are $3 of you', 'La Subasta': 'Auction',
    'Ya se ha usado en esta partida': 'Already used in this game', 'No contiene «{}»': 'Doesn’t contain “$1”', '{} no es de tipo {t}': '$1 isn’t $2 type', '{} es {t}: tiene que ser justo {t}': '$1 is $2: it has to be exactly $3', '{} no cumple la categoría': '$1 doesn’t fit the category', 'Modo o dificultad desconocidos': 'Unknown mode or difficulty', 'Modo desconocido': 'Unknown mode',

    // ---------- Impostor ----------
    'Entre 10 Pokémon, 8 comparten un rasgo secreto. Encuentra a los 2 impostores.': 'Out of 10 Pokémon, 8 share a secret trait. Find the 2 impostors.', '8 Pokémon comparten un rasgo secreto. 2 son impostores. ¿Quiénes?': '8 Pokémon share a secret trait. 2 are impostors. Which ones?', 'Toca a los': 'Tap the', '· toca a los': '· tap the', '2 impostores': '2 impostors',
    'y pulsa «Desenmascarar».': 'and press “Unmask”.', 'Desenmascarar': 'Unmask', 'En cada ronda salen': 'Each round shows', '10 Pokémon': '10 Pokémon', '. Ocho comparten un rasgo secreto: un tipo, la generación, el color, el peso, la fase evolutiva, ser de Ash…': '. Eight share a secret trait: a type, generation, color, weight, evolution stage, being Ash’s…',
    'Dos son impostores': 'Two are impostors', ': no tienen ese rasgo. Ojo, se camuflan: comparten otra cosa con algunos de los auténticos.': ': they don’t have that trait. Careful, they blend in: they share something else with some of the real ones.', 'Marca a tus 2 sospechosos y pulsa': 'Mark your 2 suspects and press', '. Cada impostor pillado es un punto.': '. Each impostor caught is a point.',
    'El': 'The', 'reto diario': 'daily challenge', 'son 5 rondas, iguales para todo el mundo (máximo 10 puntos).': 'has 5 rounds, the same for everyone (10 points max).', '¡A desenmascarar!': 'Let’s unmask them!', 'No se pudo cargar el reto.': 'Couldn’t load the challenge.', 'El reto ha cambiado, recargando…': 'The challenge has changed, reloading…', '¡PILLADO!': 'CAUGHT!', 'ERA AUTÉNTICO': 'IT WAS REAL',
    'Se te han colado los dos': 'Both got past you', 'Pillaste a uno': 'You caught one', '¡Los dos desenmascarados!': 'Both unmasked!', 'Los 8 auténticos eran Pokémon': 'The 8 real ones were Pokémon', 'Los impostores se camuflaban por ser Pokémon {t}, como algunos de los auténticos.': 'The impostors blended in as Pokémon $1, like some of the real ones.',
    '¡He pillado a los 10 impostores en PokeArcade! Detective legendario': 'I caught all 10 impostors on PokeArcade! Legendary detective', 'Los impostores me la han colado todos en PokeArcade': 'Every impostor fooled me on PokeArcade', '¡He desenmascarado {} de 10 impostores en PokeArcade!': 'I unmasked $1 of 10 impostors on PokeArcade!', 'Impostor #{} · {} rondas · {}/10': 'Impostor #$1 · $2 rounds · $3/10', '¿Los pillas tú? {}': 'Can you catch them? $1',
    '¡Reto de hoy completado!': 'Today’s challenge complete!', 'Detective legendario': 'Legendary detective', 'Buen olfato': 'Sharp nose', 'Algún impostor se te escapó': 'Some impostors got away', 'Te la han colado': 'They fooled you', 'Jugados:': 'Played:', '· Perfectos:': '· Perfect:', 'Sospechoso': 'Suspect',
    'Fecha no válida': 'Invalid date', 'Ese reto ya ha caducado': 'That challenge has expired', 'Ronda no válida': 'Invalid round', 'Elige exactamente {} Pokémon de la ronda': 'Pick exactly $1 Pokémon from the round',

    // ---------- Mentiroso ----------
    '¡Mentiroso! · PokeArcade': 'Liar! · PokeArcade', '«Te nombro 5 Pokémon de tipo Lucha». «Yo 10». «¡Mentiroso!». Apuesta, acusa y demuéstralo contra el reloj.': '“I can name 5 Fighting types.” “I can do 10.” “Liar!” Bet, accuse and prove it against the clock.', '«Te nombro 5 de tipo Lucha». «Yo 10». «¡Mentiroso!». Demuéstralo contra el reloj.': '“I can name 5 Fighting types.” “I can do 10.” “Liar!” Prove it against the clock.',
    'Cada ronda sale un': 'Each round has a', 'tipo': 'type', '(por ejemplo, Lucha).': '(for example, Fighting).', 'Por turnos, cada uno dice': 'Taking turns, everyone says', 'cuántos Pokémon de ese tipo es capaz de nombrar': 'how many Pokémon of that type they can name', ', siempre más que el anterior: «yo 5», «yo 8»…': ', always more than the last: “I can do 5”, “I can do 8”…',
    'Si crees que el anterior se ha flipado, pulsa': 'If you think the last player got carried away, press', '. Entonces él tiene que nombrarlos': '. Then they have to name them', 'contra el reloj': 'against the clock', '(8 s + 3 s por Pokémon). Se perdona una letra mal escrita.': '(8 s + 3 s per Pokémon). One wrong letter is forgiven.', 'Si lo consigue,': 'If they make it,', 'pierde una vida quien acusó': 'the accuser loses a life', '. Si no, la pierde él. Quien pierde empieza la siguiente ronda.': '. If not, they do. Whoever loses starts the next round.', 'El último en pie gana.': 'Last one standing wins.',
    'Tienes 15 segundos por turno: si te quedas callado, acusas al anterior (o apuestas 1 si eres el primero).': 'You have 15 seconds per turn: stay silent and you accuse the last player (or bet 1 if you go first).', '¡A mentir!': 'Let’s bluff!', 'VIDAS POR JUGADOR': 'LIVES PER PLAYER', 'Hace falta al menos otro jugador: pásale el código.': 'You need at least one more player: send them the code.',
    'Yo {}': 'I can do $1', 'Apuesta:': 'Bet:', '· de {}': '· by $1', '¿Cuántos Pokémon de tipo…': 'How many Pokémon of type…', '…eres capaz de nombrar?': '…can you name?', 'Nuevo tipo…': 'New type…', 'Menos': 'Less', 'Más': 'More', 'Te toca ·': 'Your turn ·', '¿Cuántos de tipo': 'How many of type', 'te atreves a nombrar?': 'do you dare to name?', 'Yo te nombro': 'I can name', '¿Subirá la apuesta o llamará mentiroso a {}?': 'Will they raise the bet or call $1 a liar?', 'Tiene que abrir la ronda con un número.': 'They have to open the round with a number.', 'Le toca a {} ·': '$1’s turn ·',
    '¡Te han llamado mentiroso! Nombra {t}': 'You’ve been called a liar! Name $1', '{} llama mentiroso a {}': '$1 calls $2 a liar', 'Escribe un Pokémon y pulsa Intro. Se perdona una letra.': 'Type a Pokémon and press Enter. One wrong letter is forgiven.', 'Tiene que nombrar {} de tipo {t}': 'They have to name $1 of type $2', '{} de tipo {t}': '$1 of type $2', 'Un Pokémon de tipo {t}': 'A $1-type Pokémon', '¡LO HA DEMOSTRADO!': 'PROVED IT!', '¡MENTIROSO PILLADO!': 'LIAR CAUGHT!', 'Pierdes una vida': 'You lose a life', 'pierde una vida': 'loses a life', 'y queda eliminado': 'and is out',
    'Por ejemplo, sin decir:': 'For example, not named:', '{} ha nombrado': '$1 named', 'de': 'of', 'De tipo {t} hay': 'There are', 'Pokémon. {t}': 'Pokémon of that type. $1', 'Pokémon.': 'Pokémon of that type.', 'Gana {}': '$1 wins',
    'pierde una vida y queda eliminado': 'loses a life and is out',
    'No es tu turno': 'It’s not your turn', 'Tienes que decir más de {}': 'You have to say more than $1', 'Venga ya, eso no te lo crees ni tú': 'Come on, not even you believe that', 'Todavía nadie ha apostado: di un número': 'Nobody has bet yet: say a number', '{} ya lo has dicho': 'You already said $1', 'Hacen falta al menos 2 jugadores: pásale el código a alguien': 'You need at least 2 players: send someone the code',

    // ---------- Rastreo ----------
    'Rastreo · PokeArcade': 'Tracker · PokeArcade', 'Adivina el Pokémon secreto del día por pistas: tipos, fase evolutiva, grupo huevo, color, altura y peso. Cada día, una región.': 'Guess the secret Pokémon of the day from clues: types, stage, egg group, color, height and weight. A new region every day.', 'Rastreo · reto diario': 'Tracker · daily challenge', 'Adivina el Pokémon secreto del día siguiendo las pistas.': 'Follow the clues to guess today’s secret Pokémon.', 'Región de hoy': 'Today’s region',
    'Escribe un Pokémon…': 'Type a Pokémon…', '1 intento': '1 try', '{} intentos': '$1 tries', '— posibles': '— possible', 'Silueta del Pokémon secreto': 'Silhouette of the secret Pokémon', 'Pista: inicial': 'Hint: first letter', 'Pista: silueta': 'Hint: silhouette', 'Rendirse': 'Give up', 'Prueba con cualquier Pokémon de la región para empezar a rastrear.': 'Try any Pokémon from the region to start tracking.', 'Prueba con cualquier Pokémon de cualquier generación para empezar a rastrear.': 'Try any Pokémon from any generation to start tracking.',
    'Coincide': 'Match', 'Parecido (tipo cambiado de sitio, algún grupo huevo, número cercano)': 'Close (type in the other slot, one shared egg group, nearby number)', 'No coincide': 'No match', '↑ ↓ el valor correcto es mayor o menor': '↑ ↓ the right value is higher or lower', 'Cada día toca': 'Every day has', 'una región': 'one region', '(Kanto, Johto, Hoenn… hasta Paldea, por turnos) y un': '(Kanto, Johto, Hoenn… up to Paldea, in turn) and one', 'Pokémon secreto': 'secret Pokémon', 'de esa región.': 'from that region.',
    'Escribe cualquier Pokémon de la región. Cada columna se pone': 'Type any Pokémon from the region. Each column turns', 'si coincide,': 'if it matches,', 'si se parece y': 'if it’s close and', 'roja': 'red', 'si no.': 'if not.', 'En altura, peso y stats la flecha te dice si el secreto es': 'For height, weight and stats, the arrow tells you if the secret one is', 'mayor o menor': 'higher or lower', ': otro reto diario, pero el Pokémon puede ser de': ': another daily challenge, but the Pokémon can be from', 'cualquier generación': 'any generation', '. Se añade la columna Generación (con flechas).': '. It adds a Generation column (with arrows).',
    'Se perdona': 'We forgive', 'una letra': 'one wrong letter', 'mal escrita si no hay dudas de qué Pokémon es.': 'if it’s clear which Pokémon you mean.', 'Si te atascas: a los 5 intentos puedes ver la inicial, y a los 8 la silueta.': 'Stuck? After 5 tries you can see the first letter, and after 8 the silhouette.', '¡A rastrear!': 'Start tracking!', 'Rastreo Maestro': 'Master Tracker', 'Todas las regiones': 'All regions', 'De Kanto a Paldea · {} Pokémon': 'From Kanto to Paldea · $1 Pokémon', '{}ª generación · {} Pokémon': 'Gen $1 · $2 Pokémon', 'No se pudo cargar el reto': 'Couldn’t load the challenge', 'Ya lo has probado': 'You already tried that', '{} Pokémon posibles': '$1 possible Pokémon', '{} Pokémon en {t}': '$1 Pokémon in $2',
    '¿Seguro? Se acaba el reto de hoy y verás la solución.': 'Are you sure? This ends today’s challenge and shows the answer.', 'Modo Maestro #{} · las 9 regiones': 'Master mode #$1 · all 9 regions', 'Rastreo #{} · región de {t}': 'Tracker #$1 · $2 region', '{t} #{}': '$1 #$2', 'Lo he resuelto en {} intentos': 'Solved it in $1 tries', '¡He rastreado al Pokémon secreto en PokeArcade!': 'I tracked down the secret Pokémon on PokeArcade!', 'Hoy el Pokémon secreto se me ha escapado en PokeArcade': 'Today’s secret Pokémon got away from me on PokeArcade', 'Me rendí tras {} intentos': 'I gave up after $1 tries', '¿Lo encuentras antes que yo? {}': 'Can you find it faster? $1', '¿Tú lo encuentras? {}': 'Can you find it? $1',
    '¡Rastreado! {}': 'Found it! $1', 'Era… {}': 'It was… $1', 'Lo has encontrado en': 'You found it in', 'intentos.': 'tries.', 'intento.': 'try.', 'Mañana lo pillas.': 'You’ll get it tomorrow.', 'Mañana, otro reto Maestro': 'Tomorrow, another Master challenge', 'Mañana, otro reto Maestro · nuevo reto en': 'Tomorrow, another Master challenge · new one in', 'Mañana toca': 'Tomorrow:',
    'Tipo 1': 'Type 1', 'Tipo 2': 'Type 2', 'Fase evolutiva': 'Stage', 'Grupo huevo': 'Egg group', 'Stats totales': 'Total stats', 'Ninguno': 'None', 'Básico': 'Basic', 'Fase 1': 'Stage 1', 'Fase 2': 'Stage 2', 'Teselia': 'Unova', '{}ª · {t}': 'Gen $1 · $2', '{} no es de {t}': '$1 isn’t from $2',
    'Agua 1': 'Water 1', 'Agua 2': 'Water 2', 'Agua 3': 'Water 3', 'Amorfo': 'Amorphous', 'Campo': 'Field', 'Desconocido': 'Undiscovered', 'Humanoide': 'Human-Like', 'Mineral': 'Mineral', 'Monstruo': 'Monster', 'Ditto': 'Ditto',

    // ---------- Subasta ----------
    'Subasta · PokeArcade': 'Auction · PokeArcade', 'Dos entrenadores, 20 monedas de oro cada uno. Puja por los Pokémon, colócalos en una estadística y gana el combate final.': 'Two trainers, 20 gold coins each. Bid on Pokémon, place them in a stat and win the final battle.', 'de oro para montar el mejor equipo. Puja, coloca y que hablen las stats.': 'gold to build the best team. Bid, place and let the stats do the talking.',
    'Cada entrenador empieza con': 'Each trainer starts with', '20 monedas de oro': '20 gold coins', '. Van saliendo Pokémon al azar y se subastan uno a uno.': '. Random Pokémon come out and are auctioned one by one.', 'Para pujar hay que': 'To bid you must', 'subir al menos 1 de oro': 'raise by at least 1 gold', ': no se puede igualar. Hay un': ': you can’t match. There’s an', 'temporizador de 8 segundos': '8-second timer', 'que vuelve a empezar con cada puja; cuando llega a cero, el que va ganando se lo lleva.': 'that restarts with every bid; when it hits zero, the highest bidder takes it.',
    'Por turnos': 'Taking turns', ', a uno le toca': ', one of you has to', 'abrir la puja': 'open the bidding', 'de cada Pokémon (mínimo 1 de oro). No se puede saltar ninguno: si en 6 segundos no abres, se abre solo por 1. Antes de cada puja se levanta un': 'for each Pokémon (1 gold minimum). None can be skipped: if you don’t open within 6 seconds, it opens at 1. Before each auction a', 'telón': 'curtain', 'para que veas bien quién sale.': 'rises so you get a good look at who’s next.', 'El que lo compra lo': 'Whoever buys it', 'coloca en una de sus 6 estadísticas': 'places it in one of their 6 stats', ': PS, Ataque, Defensa, At. Esp., Def. Esp. o Velocidad. Los números': ': HP, Attack, Defense, Sp. Atk, Sp. Def or Speed. The numbers', 'no se ven hasta el final': 'stay hidden until the end', ': tienes que saberte tus Pokémon.': ': you have to know your Pokémon.',
    'Puedes apostarlo todo, pero': 'You can go all in, but', 'si te quedas sin oro, te quedas sin Pokémon': 'no gold means no Pokémon', 'en las estadísticas que te falten: cuentan como': 'for your remaining stats: they count as', 'en el combate. También tienes 20 segundos para colocar cada Pokémon.': 'in the battle. You also have 20 seconds to place each Pokémon.', 'Con los dos equipos completos, se enfrentan': 'With both teams complete, they face off', 'stat contra stat': 'stat by stat', '. Gana quien gane más de las 6. Si una stat empata, nadie se lleva ese punto. Si el marcador acaba empatado, gana quien tenga más': '. Whoever wins more of the 6 wins. If a stat ties, nobody gets that point. If the score ends level, it goes to whoever has the higher', 'suma total': 'total', 'de sus 6 stats colocadas (el PS de su Pokémon de PS + el Ataque de su Pokémon de Ataque + …).': 'across their 6 placed stats (the HP of their HP Pokémon + the Attack of their Attack Pokémon + …).', '¡A pujar!': 'Let’s bid!',
    'La sala ya está llena: entras como espectador': 'The room is full: you’re joining as a spectator', '¡Tuyo por {} de oro!': 'Yours for $1 gold!', 'Vendido por {} de oro': 'Sold for $1 gold', 'Descartado': 'Discarded', 'Esperando rival…': 'Waiting for a rival…', 'CPU': 'CPU', 'Jugar contra la CPU': 'Play against the CPU', 'Quitar CPU': 'Remove CPU', 'CPU ·': 'CPU ·', 'sin oro': 'no gold', 'desconectado': 'disconnected', 'Rival CPU': 'CPU rival',
    'Colocar aquí': 'Place here', 'vacío · contará 0': 'empty · will count as 0', 'vacío': 'empty', 'Quedan {} Pokémon en la caja': '$1 Pokémon left in the box', 'Siguiente Pokémon…': 'Next Pokémon…', 'Tu equipo está completo. Mira cómo puja tu rival.': 'Your team is complete. Watch your rival bid.', 'Vas ganando la puja': 'You’re the highest bidder', 'Esperando a que {} abra la puja…': 'Waiting for $1 to open the bidding…', 'Te toca abrir la puja (no se puede saltar)': 'You open the bidding (no skipping)', 'Has pasado de este Pokémon.': 'You passed on this Pokémon.', 'No te llega para subir (te quedan {}': 'You can’t raise (you have $1', 'Pasar': 'Pass', 'Después abre la puja': 'Next to open the bidding:', '¡Adjudicado!': 'Sold!',
    'Elige en qué estadística lo colocas': 'Choose which stat to place it in', '{} está colocando a {}…': '$1 is placing $2…', '{} (tú) va ganando': '$1 (you) is winning', '{} va ganando': '$1 is winning', 'Pokémon {} · quedan {} en la caja': 'Pokémon $1 · $2 left in the box', 'Hueco vacío': 'Empty slot', '¡Combate de stats!': 'Stat battle!', 'Saltar animación': 'Skip animation', '¡EMPATE!': 'TIE!', '¡Sin rival!': 'No opponent!', 'Suma de las 6 stats:': 'Sum of the 6 stats:', 'nadie puntúa': 'nobody scores', '¡EMPATE A {}!': 'TIED AT $1!', 'Lo decide la': 'It comes down to the', 'suma de las 6 stats': 'sum of the 6 stats', 'con las que ha competido cada uno…': 'each trainer fielded…', '¡Empate total!': 'Dead heat!', 'Revancha': 'Rematch',
    'PS': 'HP', 'At. Esp.': 'Sp. Atk', 'Def. Esp.': 'Sp. Def', 'Velocidad': 'Speed', 'Le toca abrir la puja a {}': '$1 has to open the bidding', 
    'Todo': 'All in', 'Prepárate: abres tú la puja': 'Get ready: you open the bidding', 'Después abre la puja {}': 'Next to open the bidding: $1', '¡Ahora empieza el combate de estadísticas!': 'And now, the stat battle begins!', 'Fin de la subasta': 'End of the auction', '¡Atención, se levanta el telón!': 'Attention, the curtain rises!', '¿Dónde lo vas a poner?': 'Where will you place it?', 'A ver dónde lo pone…': 'Let’s see where it goes…', '¿Con cuánto abres?': 'What’s your opening bid?', '¿Con cuánto abre {}?': 'What will $1 open with?', '¡A la una…!': 'Going once…!', '¡A las dos…!': 'Going twice…!', '¡…y a las tres!': 'Last chance…!', '¡{} de oro! ¿Alguien da más?': '$1 gold! Any more bids?',
    'Ahora no se puede pujar': 'You can’t bid right now', 'Ya tienes el equipo completo': 'Your team is already complete', 'Ya vas ganando la puja': 'You’re already the highest bidder', 'Tienes que pujar al menos {} de oro': 'You have to bid at least $1 gold', 'Solo te quedan {} de oro': 'You only have $1 gold left', 'Te toca abrir la puja: no se puede saltar ningún Pokémon': 'You open the bidding: no Pokémon can be skipped', 'Hacen falta 2 jugadores (o activa la CPU)': 'You need 2 players (or turn on the CPU)',

    // ---------- La Pirámide ----------
    'La Pirámide · PokeArcade': 'The Pyramid · PokeArcade', 'Cada día, 10 Pokémon y una categoría. Ordénalos en la pirámide con solo 3 vidas y compite en el ranking diario.': 'Every day, 10 Pokémon and one category. Sort them in the pyramid with just 3 lives and climb the daily leaderboard.', 'La Pirámide · reto diario': 'The Pyramid · daily challenge', 'Clasificación': 'Leaderboard', 'Hoy': 'Today', 'Rachas': 'Streaks', 'Anuncio': 'Ad', 'Ordena por': 'Sort by', 'Cargando reto…': 'Loading challenge…', 'COMPROBAR ORDEN': 'CHECK ORDER', 'Comprobar orden': 'Check order',
    'Arrastra una carta sobre otra, o toca dos cartas, para intercambiarlas.': 'Drag one card onto another, or tap two cards, to swap them.', 'Cada día hay': 'Every day there are', 'y una': 'and a', 'categoría': 'category', 'mayor': 'highest', 'va arriba del todo (#1).': 'goes at the very top (#1).', 'Intercambia cartas y pulsa': 'Swap cards and press', 'Comprobar': 'Check', 'Las que acierten se quedan': 'Correct ones stay', 'fijas en verde': 'locked in green', 'Tienes': 'You have', '3 vidas': '3 lives', '. ¡Sé rápido para el ranking!': '. Be quick for the leaderboard!', 'Un reto al día.': 'One challenge a day.', 'Todos juegan los mismos 10 Pokémon con la misma categoría: peso, altura, ataque o defensa.': 'Everyone plays the same 10 Pokémon with the same category: weight, height, attack or defense.', 'Ordena la pirámide.': 'Sort the pyramid.', 'El Pokémon con el valor más alto va en la cima (#1) y el más bajo abajo a la derecha (#10).': 'The Pokémon with the highest value goes at the top (#1) and the lowest at the bottom right (#10).', 'Intercambia cartas.': 'Swap cards.', 'Arrastra una sobre otra, o toca dos cartas seguidas.': 'Drag one onto another, or tap two cards in a row.', '3 vidas.': '3 lives.', 'Cada comprobación fallida resta una. Las cartas bien colocadas se quedan fijas en verde.': 'Each failed check costs one. Correctly placed cards stay locked in green.', 'Ranking.': 'Leaderboard.', 'Inicia sesión para que tu tiempo cuente y para mantener tu racha.': 'Log in so your time counts and to keep your streak.',
    'El más pesado arriba': 'Heaviest on top', 'El más alto arriba': 'Tallest on top', 'El de mayor ataque base arriba': 'Highest base Attack on top', 'El de mayor defensa base arriba': 'Highest base Defense on top', 'El mayor arriba': 'Highest on top', 'La Pirámide · reto #{}': 'The Pyramid · challenge #$1', 'Servidor no disponible': 'Server unavailable', 'No hemos podido cargar el reto de hoy. Puede que el servidor esté despertando.': 'We couldn’t load today’s challenge. The server may be waking up.', '{} de {} vidas': '$1 of $2 lives', '{}/10 en su sitio. Te queda 1 vida.': '$1/10 in place. 1 life left.', '{}/10 en su sitio. Te quedan {} vidas.': '$1/10 in place. $2 lives left.', 'Esa partida ya no está activa. Recargando…': 'That game is no longer active. Reloading…', 'No se ha podido conectar con el servidor. Inténtalo de nuevo.': 'Couldn’t reach the server. Try again.', 'Esta era la solución correcta. Las rojas estaban mal colocadas.': 'This was the correct order. The red ones were misplaced.',
    '¡He completado La Pirámide #{} en PokeArcade!': 'I completed The Pyramid #$1 on PokeArcade!', 'Categoría: {t}': 'Category: $1', 'En {} · {}/{} vidas': 'In $1 · $2/$3 lives', 'En {} · {}/{} vidas · ¡a la primera!': 'In $1 · $2/$3 lives · first try!', 'La Pirámide #{} de PokeArcade me ha ganado hoy': 'PokeArcade’s Pyramid #$1 beat me today', 'Me quedé en {}/10 aciertos': 'I got $1/10 right', '¿Me superas? {}': 'Can you beat me? $1', '¿Lo haces mejor? {}': 'Can you do better? $1', 'Resultado copiado. ¡Pégalo donde quieras!': 'Result copied. Paste it anywhere!', 'No se pudo copiar el resultado.': 'Couldn’t copy the result.', '¡Pirámide completada!': 'Pyramid complete!', 'Sin vidas': 'Out of lives', 'Tu tiempo ya está en el ranking de hoy.': 'Your time is on today’s leaderboard.', 'Inicia sesión mañana para entrar en el ranking.': 'Log in tomorrow to join the leaderboard.', '¡Mañana tienes otra oportunidad!': 'You get another chance tomorrow!', 'Compartir resultado': 'Share result', 'Jugar a Rastreo': 'Play Tracker', 'Siguiente pirámide en': 'Next pyramid in', 'Ya has jugado el reto de hoy. ¡Vuelve mañana!': 'You’ve already played today’s challenge. Come back tomorrow!', '¡Vuelve mañana!': 'Come back tomorrow!', 'Tu cuenta ya ha jugado la pirámide de hoy.': 'Your account has already played today’s pyramid.', 'Mientras, juega a Rastreo': 'Meanwhile, play Tracker', 'Nadie ha completado la pirámide hoy. ¡Sé el primero!': 'Nobody has completed today’s pyramid. Be the first!', 'Aún no hay rachas.': 'No streaks yet.', 'Ranking no disponible': 'Leaderboard unavailable',
    'Partida no encontrada': 'Game not found', 'Esta partida ya ha terminado': 'This game is already over', 'El reto de esa partida ya ha caducado': 'That game’s challenge has expired', 'El orden no corresponde a la torre de hoy': 'That order doesn’t match today’s pyramid', 'DEBUG: borrar partida local de hoy': 'DEBUG: delete today’s local game',

    // ---------- Adivina con el chat ----------
    'Preguntas': 'Questions', 'Adivina con el chat · PokeArcade': 'Guess with chat · PokeArcade', 'Juega a adivinar Pokémon con tu chat de Twitch: sale la pista y el primero que acierta se lleva el punto.': 'Guess Pokémon with your Twitch chat: a clue shows up and the first to get it scores.', 'Tú contra tu chat de Twitch. Sale una pista y gana quien diga antes el Pokémon.': 'You against your Twitch chat. A clue shows up and whoever names the Pokémon first wins.', 'Tu canal de Twitch': 'Your Twitch channel', 'Qué pistas salen': 'Which clues show up', 'Tiempo por ronda': 'Time per round', 'Conectar y empezar': 'Connect and start', 'Escribe tu canal.': 'Enter your channel.', 'No hace falta iniciar sesión en Twitch': 'No Twitch login needed', ': solo se lee el chat, que es público, y nunca se escribe en él.': ': we only read the chat, which is public, and never write in it.', 'Comparte esta ventana en tu directo. Con': 'Share this window on stream.', 'Pantalla limpia': 'Clean screen', 'se esconden los menús.': 'hides the menus.', 'El chat responde escribiendo el nombre del Pokémon. Se perdona una letra mal escrita.': 'Chat answers by typing the Pokémon’s name. One wrong letter is forgiven.', 'Tú juegas en la misma ronda. Si aciertas antes, el chat tiene': 'You play the same round. If you get it first, chat has', '10 segundos': '10 seconds', 'para empatar, porque te ve con retraso.': 'to tie, because they see you with a delay.', 'Las pistas mejoran solas según pasa el tiempo.': 'Clues get better on their own as time passes.',
    'Conectando…': 'Connecting…', 'Terminar': 'End game', 'Saltar ronda': 'Skip round', 'Pausar': 'Pause', 'Seguir solo': 'Resume', 'Los mejores del chat': 'Top chatters', 'Tres emojis, un Pokémon': 'Three emojis, one Pokémon', 'Gritos': 'Cries', '¿De quién es este grito?': 'Whose cry is this?', '¿A quién describe la Pokédex?': 'Who is the Pokédex describing?', 'Sin límite': 'No limit', 'No encontramos ese canal en Twitch': 'We couldn’t find that channel on Twitch', 'Chat desconectado, reconectando…': 'Chat disconnected, reconnecting…', 'Chat de {}': '$1’s chat', 'Escribe el nombre de tu canal, tal y como sale en la dirección de Twitch.': 'Enter your channel name exactly as it appears in the Twitch URL.', '¡Correcto! El chat aún puede empatar.': 'Correct! Chat can still tie.', 'No es ese': 'Not that one', 'El streamer ya lo sabe. ¡Rápido, chat!': 'The streamer got it. Hurry up, chat!', 'Nadie lo ha adivinado': 'Nobody got it', '¡Punto para el chat!': 'Point for chat!', '¡Punto para el streamer!': 'Point for the streamer!', 'Han acertado': 'Got it right', 'Puntúan los 3 primeros: 3, 2 y 1.': 'The first 3 score: 3, 2 and 1.', 'Solo puntúan': 'Only', 'los 3 primeros del chat': 'the first 3 in chat', ': 3, 2 y 1. Los demás que acierten salen a la derecha, sin puntos.': ' score: 3, 2 and 1. Everyone else who gets it is listed on the right, without points.', 'Aquí saldrán los que más puntos lleven.': 'The top scorers will show up here.', '1 persona del chat jugando': '1 chatter playing', '{} personas del chat jugando': '$1 chatters playing', '¡Gana el chat!': 'Chat wins!', '¡Gana el streamer!': 'The streamer wins!', 'Cambiar ajustes': 'Change settings', 'Ver menús': 'Show menus', 'Siguiente ronda ({})': 'Next round ($1)', 'Ver resultado ({})': 'See result ($1)', 'Elige al menos un juego': 'Choose at least one game', 'Ajustes no válidos': 'Invalid settings', 'Hay demasiadas partidas a la vez, prueba en un rato': 'Too many games right now, try again later', 'La partida ya ha terminado': 'The game is already over',

    // ---------- Portada: juegos de chat ----------
    'Tipos de juego': 'Game types', 'Retos de hoy': 'Today’s challenges', 'Con amigos': 'With friends', 'Con Twitch': 'With Twitch', 'Con el chat de Twitch': 'With Twitch chat',
    'Los mismos para todo el mundo, cada uno con su clasificación.': 'The same for everyone, each with its own leaderboard.', 'Crea una sala, pasa el código y a jugar.': 'Create a room, share the code and play.',
    'Sin iniciar sesión en Twitch: escribe tu canal y listo.': 'No Twitch login: type your channel and go.',
    '{} retos nuevos cada día': '$1 new challenges every day', 'Hoy llevas {} de {}': '$1 of $2 done today', '¡Todos los retos de hoy hechos!': 'All of today’s challenges done!',
    'Tú contra el chat': 'You vs. chat', 'Todo el chat juega': 'The whole chat plays', 'Chat de Twitch': 'Twitch chat',
    'Puntúan los 3 más rápidos': 'The 3 fastest score', 'Puntúan los 3 más raros': 'The 3 rarest score', 'Gana el último que quede': 'Last one left wins',
    'Último en pie': 'Last One Standing',
    '¿Cuál pesa más? El chat vota 1 o 2 y quien falla pierde una vida. Gana quien quede.': 'Which one is heavier? Chat votes 1 or 2, and a wrong vote costs a life. Whoever is left wins.',
    'Tú contra el chat: sale una pista y puntúan los 3 primeros que acierten el Pokémon.': 'You against chat: a clue shows up and the first 3 to name the Pokémon score.',
    'Rareza con el chat': 'Rarity with chat', '«Pokémon de tipo Fuego»: cada uno escribe el suyo y puntúan los 3 más raros.': '“Fire-type Pokémon”: everyone types their own and the 3 rarest score.',

    // ---------- Común a los juegos de chat ----------
    'Quién juega': 'Who’s playing', 'Con mi chat de Twitch': 'With my Twitch chat', 'Yo solo': 'Just me', 'Con un chat de prueba': 'With a test chat',
    'Chat de prueba': 'Test chat', 'Empezar': 'Start', 'Empezando…': 'Starting…', 'Tu récord: {t}': 'Your best: $1', 'Tu récord': 'Your best',
    '¡Nuevo récord!': 'New best!', 'Streamer': 'Streamer', 'Tú': 'You', 'Dificultad': 'Difficulty', 'Fácil': 'Easy', 'Difícil': 'Hard',

    // ---------- Rareza con el chat ----------
    'Rareza con el chat · PokeArcade': 'Rarity with chat · PokeArcade',
    'Rareza con tu chat de Twitch: sale una pregunta y puntúan los tres que piensen en el Pokémon más raro.': 'Rarity with your Twitch chat: a question comes up and the three who think of the rarest Pokémon score.',
    'Sale una pregunta y todo el chat piensa a la vez. Puntúan los tres que digan el Pokémon más raro.': 'A question comes up and the whole chat thinks at once. The three who name the rarest Pokémon score.',
    'Sale una pregunta, por ejemplo': 'A question comes up, such as', 'Pokémon de tipo Fuego': 'Fire-type Pokémon', ', y cada uno escribe en el chat uno que valga. Se puede cambiar: cuenta el último.': ', and everyone types one that fits in chat. You can change it: the last one counts.',
    ', más vale, de 1 a 100. Si lo decís varios,': ', the more it’s worth, from 1 to 100. If several of you say it,', 'os repartís los puntos': 'you split the points', ': copiar sale mal.': ': copying backfires.',
    'los 3 mejores del chat': 'the best 3 in chat', ': 3, 2 y 1. Los demás salen a la derecha, sin puntos.': ' score: 3, 2 and 1. Everyone else is listed on the right, without points.',
    'Tú también respondes, y lo que escribes no se ve en pantalla. Ganas la ronda si el tuyo es más raro que': 'You answer too, and what you type stays hidden on screen. You win the round if yours is rarer than', 'la media del chat': 'the chat’s average',
    'La rareza': 'Rarity', 'se corrige con lo que responde la gente': 'adjusts to what people answer', ': si todos dicen el mismo, deja de ser raro.': ': if everyone says the same one, it stops being rare.',
    'Responder': 'Answer', 'Cerrar ronda': 'Close round', 'Enseñar lo que escribo': 'Show what I type', 'Han respondido': 'Have answered', 'Respuestas del chat': 'Chat’s answers',
    'Escribe en el chat el más raro que se te ocurra': 'Type the rarest one you can think of in chat', 'respuesta': 'answer', 'respuestas': 'answers', 'Tu respuesta está guardada': 'Your answer is saved', 'Tu respuesta está guardada. Puedes cambiarla.': 'Your answer is saved. You can change it.',
    'Si lo decís varios, os repartís los puntos.': 'If several of you say the same one, you split the points.', 'Puntúan los 3 más raros: 3, 2 y 1.': 'The 3 rarest score: 3, 2 and 1.', 'El chat no ha dicho ninguno que valga.': 'Chat didn’t name any that fit.',
    'Nadie ha respondido': 'Nobody answered', '{} entre {}': '$1 split by $2', 'Media del chat': 'Chat’s average', 'Lo más típico:': 'Most common:', 'Lo más raro:': 'Rarest:', 'La ronda ya se ha cerrado': 'The round is already closed',

    // ---------- Último en pie ----------
    'Último en pie · PokeArcade': 'Last One Standing · PokeArcade',
    'Dos Pokémon y una pregunta. El chat vota, quien falla pierde una vida y gana quien aguante más.': 'Two Pokémon and one question. Chat votes, a wrong answer costs a life, and whoever lasts longest wins.',
    '1 vida': '1 life', 'Tiempo para votar': 'Time to vote', 'Salen dos Pokémon y una pregunta, por ejemplo': 'Two Pokémon and a question show up, for example',
    'El chat escribe 1 o 2.': 'Chat types 1 or 2.', 'Se puede cambiar de idea: vale el último voto.': 'You can change your mind: the last vote counts.', 'Escribe 1 o 2 en el chat': 'Type 1 or 2 in chat',
    'Quien falla o no vota': 'Whoever is wrong or doesn’t vote', '. Sin vidas, a mirar.': '. No lives left? You just watch.',
    'Se puede entrar en las': 'You can join in the', 'dos primeras rondas': 'first two rounds',
    ', con votar basta. Tú juegas como uno más, con el ratón o las teclas 1 y 2, y tu voto no se ve hasta el final.': ', just by voting. You play too, with the mouse or the 1 and 2 keys, and your vote stays hidden until the end.',
    'Las parejas son cada vez más parecidas. Si fallan todos, no cae nadie.': 'The pairs get closer and closer. If everyone is wrong, nobody is out.',
    'Entrada abierta': 'Open to join', ': vota y juegas': ': vote and you’re in', 'Cerrar votación': 'Close voting', 'Tu voto': 'Your vote', '1 acierto': '1 correct',
    '{} aciertos': '$1 correct', 'acierto': 'correct', 'aciertos': 'correct', '1 voto': '1 vote', '{} votos': '$1 votes', 'en pie de {}': 'left out of $1',
    'dentro': 'in', 'Escribe 1 o 2 en el chat para entrar.': 'Type 1 or 2 in chat to join.', 'Caen en esta ronda:': 'Out this round:', 'y {} más': 'and $1 more',
    'Pulsa un Pokémon, o las teclas 1 y 2': 'Click a Pokémon, or press 1 or 2', 'Tu voto está guardado': 'Your vote is saved',
    '¡Correcto!': 'Correct!', 'Fallaste: pierdes una vida': 'Wrong: you lose a life', 'Han fallado todos: no cae nadie': 'Everyone was wrong: nobody is out',
    '1 acierta': '1 got it right', '{} aciertan': '$1 got it right', '1 falla': '1 got it wrong', '{} fallan': '$1 got it wrong', '1 se queda fuera': '1 is out',
    '{} se quedan fuera': '$1 are out', '¡Gana': 'Winner:', '1 ronda': '1 round', '1 persona': '1 person', '{} personas': '$1 people',
    '¿Cuál pesa más?': 'Which one is heavier?', '¿Cuál es más alto?': 'Which one is taller?', '¿Cuál es más rápido?': 'Which one is faster?',
    '¿Cuál tiene más ataque?': 'Which one has more Attack?', '¿Cuál tiene más defensa?': 'Which one has more Defense?', '¿Cuál tiene más PS?': 'Which one has more HP?',
    '¿Cuál tiene mejores estadísticas en total?': 'Which one has better total stats?', '¿Cuál es más difícil de capturar?': 'Which one is harder to catch?',
    '¿Cuál salió antes?': 'Which one came out first?', '{} de velocidad': '$1 Speed', '{} de ataque': '$1 Attack', '{} de defensa': '$1 Defense', '{} PS': '$1 HP',
    '{} en total': '$1 total', 'ratio de captura {}': 'catch rate $1', '{}ª generación': 'Gen $1', '{} kg': '$1 kg', 'Voto no válido': 'Invalid vote',
    'La votación ya se ha cerrado': 'Voting is already closed', 'Ya estás fuera de esta partida': 'You’re already out of this game',
    'Solo se puede entrar en las dos primeras rondas': 'You can only join in the first two rounds',

    // ---------- Página no encontrada, cuentas y títulos ----------
    'Página no encontrada · PokeArcade': 'Page not found · PokeArcade', '¡La página ha huido!': 'The page fled!', 'Aquí no hay nada. Puede que el enlace esté mal escrito.': 'There’s nothing here. The link may be mistyped.',
    'PokeArcade ha llegado al tope de este mes y vuelve el día 1': 'PokeArcade has reached this month’s limit and will be back on the 1st',
    'Ir a los juegos': 'Go to the games', 'Era {}': 'It was $1', 'Demasiados intentos seguidos: espera unos minutos': 'Too many attempts in a row: wait a few minutes',

    // ---------- Tops, tu cuenta y textos legales ----------
    'Comprobando…': 'Checking…', 'Cuenta borrada': 'Account deleted', 'Guarda tu tiempo con una cuenta y entrará en el ranking.': 'Save your time with an account to enter the leaderboard.', 'Contraseña incorrecta': 'Wrong password', 'Tu sesión ha caducado: vuelve a entrar': 'Your session has expired: log in again',
    '{} días seguidos': '$1 days in a row', 'Vuelve mañana y empieza tu racha.': 'Come back tomorrow to start your streak.', 'Complétalo dos días seguidos y empieza tu racha.': 'Complete it two days in a row to start your streak.',
    'Completa La Pirámide, Rastreo o la Cuadrícula dos días seguidos y aquí saldrá tu racha.': 'Complete The Pyramid, Tracker or Grid two days in a row and your streak will show up here.',
    'Top de hoy': 'Today’s top', 'Tú, sin guardar': 'You, not saved', 'No se pudo cargar el top': 'Couldn’t load the leaderboard',
    'Rival de la casa, no es una persona': 'House rival, not a person', '1 punto': '1 point', '{} puntos': '$1 points',
    'Tu marca de hoy se pierde si no la guardas.': 'Today’s score is lost unless you save it.', 'Guardarla con una cuenta': 'Save it with an account',
    'Acaba el reto y verás en qué puesto quedas.': 'Finish the challenge to see where you rank.', 'Tu racha:': 'Your streak:',
    'Lo que has jugado hoy ya está en tu cuenta': 'What you played today is now in your account', 'Tus rachas': 'Your streaks', 'Borrar mi cuenta': 'Delete my account',
    'Se borran tu usuario, tus rachas y tus marcas en los tops. No se puede deshacer.': 'Your username, your streaks and your leaderboard scores will be deleted. This can’t be undone.',
    'Escribe tu contraseña': 'Type your password', 'Borrar para siempre': 'Delete forever',
    'Apunta la contraseña: no pedimos correo, así que no se puede recuperar.': 'Write your password down: we don’t ask for an email, so it can’t be recovered.',
    'Al crear la cuenta aceptas las': 'By signing up you accept the', 'condiciones': 'terms', 'y la': 'and the', 'privacidad': 'privacy policy',
    ', y dices que tienes 14 años o más, o permiso de tus padres.': ', and confirm you’re 14 or older, or have your parents’ permission.',
    'Aviso legal y privacidad · PokeArcade': 'Legal notice and privacy · PokeArcade', 'Textos legales': 'Legal', 'Aviso legal': 'Legal notice', 'Privacidad': 'Privacy', 'Cookies': 'Cookies', 'Condiciones': 'Terms',

    // ---------- Contacto ----------
    'Contacto: ideas y fallos': 'Contact: ideas & bugs', 'Escríbeme': 'Get in touch',
    'Tengo una idea': 'I have an idea', 'Un modo nuevo, un cambio en otro…': 'A new mode, a change to another one…',
    'Algo no funciona': 'Something’s broken', 'Cuéntame qué ha pasado y dónde.': 'Tell me what happened and where.',
    'Otra cosa': 'Something else', 'Dudas, sugerencias o saludar.': 'Questions, suggestions or just to say hi.',
    'Idea para PokeArcade': 'Idea for PokeArcade', 'Fallo en PokeArcade': 'Bug in PokeArcade', 'Hola, PokeArcade': 'Hi, PokeArcade',
    'Mi idea:': 'My idea:', 'Qué ha pasado:': 'What happened:', 'Móvil u ordenador:': 'Phone or computer:', 'Página:': 'Page:',
    '¿No se abre tu correo? Escribe a esta dirección:': 'Email app not opening? Write to this address:', 'Copiar': 'Copy', 'Dirección copiada': 'Address copied',

    // ---------- Tres en raya ----------
    'Tres en raya · PokeArcade': 'Tic-tac-toe · PokeArcade', 'Tres en raya': 'Tic-tac-toe', 'tres en raya': 'three in a row',
    'Tres en raya con Pokémon: elige una casilla y di uno que cumpla las dos condiciones. Contra un amigo o contra la CPU.': 'Pokémon tic-tac-toe: pick a square and name one that matches both conditions. Against a friend or the CPU.',
    'Cada casilla pide dos cosas: di un Pokémon que las cumpla y es tuya. Haz tres en raya antes que tu rival… que también puede robártelas.': 'Every square asks for two things: name a Pokémon that matches both and it’s yours. Get three in a row before your rival… who can also steal them.',
    '2 robos por jugador': '2 steals per player', 'Cambio de modo: Tres en raya': 'New mode: Tic-tac-toe',
    'El de siempre, pero cada casilla se gana nombrando un Pokémon.': 'The classic game, but you win each square by naming a Pokémon.',
    'Nombra un Pokémon que cumpla las dos condiciones y quédate la casilla.': 'Name a Pokémon that matches both conditions and take the square.',
    'Cada fila y cada columna pide algo: «Fuego», «Débil a Hielo», «Tiene forma Mega»… En tu turno eliges casilla y dices': 'Every row and column asks for something: “Fire”, “Weak to Ice”, “Can Mega Evolve”… On your turn, pick a square and name',
    'un Pokémon que cumpla las dos': 'a Pokémon that matches both', 'Si aciertas, es tuya. Si fallas, pierdes el turno. Y puedes': 'Get it right and it’s yours. Get it wrong and you lose your turn. And you can',
    'robar': 'steal', 'casillas al rival.': 'your rival’s squares.',
    'TIEMPO POR TURNO': 'TIME PER TURN', 'ROBAR CASILLAS': 'STEALING SQUARES', '2 robos': '2 steals', 'Sin robos': 'No steals',
    'En tu turno, toca una casilla y escribe un Pokémon que cumpla': 'On your turn, tap a square and type a Pokémon that matches',
    'Si aciertas,': 'If you’re right,', 'la casilla es tuya': 'the square is yours', '. Si fallas o se acaba el tiempo, le toca al rival.': '. If you’re wrong or run out of time, it’s your rival’s turn.',
    ': toca una casilla del rival y di otro Pokémon que valga para quedártela.': ': tap one of your rival’s squares and name another Pokémon that fits to take it.',
    'No se puede repetir Pokémon en toda la partida. Un nombre que no existe o que ya ha salido no te cuesta el turno.': 'No Pokémon can be used twice in a game. A name that doesn’t exist or has already come up won’t cost you your turn.',
    'Gana quien haga': 'The winner is whoever gets', ': en fila, en columna o en diagonal. Si se llena el tablero y no quedan robos, es empate.': ': across, down or diagonally. If the board fills up and there are no steals left, it’s a tie.',
    'Te toca': 'Your turn', 'Le toca a': 'Next up:', 'Elige una casilla': 'Pick a square', 'Solo puedes robar una casilla': 'You can only steal a square',
    '¡Tres en raya! Has ganado': 'Three in a row! You win', '¡Tres en raya! Gana': 'Three in a row! The winner is',
    'El tablero se ha llenado y no quedan robos.': 'The board is full and there are no steals left.', 'Nadie acierta: lo dejamos aquí.': 'Nobody’s getting any: let’s call it here.',
    'robo': 'steal', 'robos': 'steals', 'ganada': 'win', 'ganadas': 'wins', 'Robos': 'Steals', 'Robar': 'Steal', 'Desconectado': 'Disconnected', 'Pasa': 'Passed', 'Sin tiempo': 'Out of time',
    'vale: casilla para': 'works: square goes to', 'ti': 'you', 'robas la casilla con': 'steal the square with', 'roba la casilla con': 'steals the square with', 'no cumple:': 'doesn’t match:',
    'pasas el turno': 'pass', 'pasa el turno': 'passes', 'te has quedado sin tiempo': 'ran out of time', 'se ha quedado sin tiempo': 'ran out of time',
    'Empiezan las X.': 'X goes first.', 'Pasar turno': 'Pass', 'No te quedan robos': 'You have no steals left',
    'Robas la casilla de': 'Steal the square with', ': di otro que valga.': ': name another one that fits.',
    'Ese ya ha salido en esta partida': 'That one has already come up in this game', 'Ahora no te toca': 'It’s not your turn', 'Esa casilla no la puedes elegir': 'You can’t pick that square',

    // Categorías propias del tablero (Cuadrícula y Tres en raya)
    'Dos tipos': 'Two types', 'Bebé': 'Baby', 'Fase intermedia': 'Middle stage', 'Sin familia evolutiva': 'No evolution family',
    'Más de 200 kg': 'Over 200 kg', 'Menos de 1 kg': 'Under 1 kg', 'Más de 3 m': 'Over 3 m',
    'At. especial 110 o más': 'Sp. Atk 110 or more', 'Def. especial 110 o más': 'Sp. Def 110 or more', 'PS 110 o más': 'HP 110 or more',
    'Velocidad 40 o menos': 'Speed 40 or less', 'Stats totales 600+': 'Total stats 600+',
    'Tiene forma Mega': 'Can Mega Evolve', 'Tiene Gigamax': 'Can Gigantamax', 'Tiene forma regional': 'Has regional form',
    'Evolucionó con piedra': 'Evolved by stone', 'Evolucionó por intercambio': 'Evolved by trading', 'Evolucionó por amistad': 'Evolved by friendship',
    'Fósil': 'Fossil', 'Línea pseudo-legendaria': 'Pseudo-legendary', 'Team Rocket (anime)': 'Team Rocket (anime)',
    'Débil a {t}': 'Weak to $1', 'Resiste {t}': 'Resists $1', 'Con una debilidad ×4': 'Has a ×4 weakness',
    'Acaba en {}': 'Ends in $1', 'Lleva una {}': 'Contains a $1', 'Letra doble (ll, ee…)': 'Double letter (ll, ee…)',
    'Las debilidades y resistencias van solo por los tipos: las habilidades no cuentan.': 'Weaknesses and resistances go by type only: abilities don’t count.',

    // ---------- Cuadrícula ----------
    'Cuadrícula · PokeArcade': 'Grid · PokeArcade', 'Cuadrícula': 'Grid', 'Cuadrícula #{}': 'Grid #$1',
    'Rellena el 3×3 con Pokémon que cumplan su fila y su columna. Cuanto más raros, más puntos.': 'Fill the 3×3 with Pokémon that match their row and column. The rarer, the more points.',
    'Un Pokémon en cada casilla que cumpla lo de su fila y lo de su columna.': 'One Pokémon per square, matching both its row and its column.',
    'Un 3×3 con una condición en cada fila y columna. Pon en cada casilla un Pokémon que cumpla las dos: cuanto más raro, más puntos.': 'A 3×3 with a condition on every row and column. Put a Pokémon that meets both in each square: the rarer, the more points.',
    '9 casillas': '9 squares', '9 casillas · 9 intentos': '9 squares · 9 tries', 'Hoy: {}/9 · {} puntos': 'Today: $1/9 · $2 points', 'Terminar aquí': 'Finish here', 'Elige un Pokémon': 'Pick a Pokémon',
    'Toca una casilla y escribe un Pokémon que cumpla': 'Tap a square and type a Pokémon that meets', 'las dos condiciones': 'both conditions', ': la de su fila y la de su columna.': ': the one on its row and the one on its column.',
    '9 intentos': '9 tries', 'para las 9 casillas: cada fallo es una casilla que se queda vacía.': 'for the 9 squares: every miss leaves a square empty.', 'Cuanto': 'The', 'más raro': 'rarer',
    'sea tu Pokémon, más puntos: de 1 a 100 por casilla. No se puede repetir ninguno.': 'your Pokémon, the more points: from 1 to 100 per square. You can’t repeat any.',
    'Cada día hay una cuadrícula nueva, la misma para todo el mundo.': 'There’s a new grid every day, the same for everyone.', 'Valían {} Pokémon.': '$1 Pokémon were valid.', 'El más típico': 'Most common', 'El más raro': 'Rarest',
    'Ya lo has puesto en otra casilla': 'You already used it in another square', 'Ese ya lo has probado aquí': 'You already tried that one here', '¡{} vale! +{}': '$1 works! +$2', '{} no cumple:': '$1 doesn’t match:',
    '¿Seguro? Se acaba el reto de hoy y verás las soluciones.': 'Are you sure? Today’s challenge will end and you’ll see the solutions.', '¡He completado la Cuadrícula de PokeArcade!': 'I completed the PokeArcade Grid!',
    'He rellenado {} de 9 casillas en PokeArcade': 'I filled $1 of 9 squares on PokeArcade', 'Cuadrícula #{} · {} puntos': 'Grid #$1 · $2 points', '¿Encuentras Pokémon más raros? {}': 'Can you find rarer Pokémon? $1',
    '¡Cuadrícula completa!': 'Grid complete!', 'Muy buena cuadrícula': 'Great grid', 'Mañana la completas': 'You’ll complete it tomorrow', 'Jugadas:': 'Played:', '· Completas:': '· Completed:',
    'Toca una casilla para ver qué valía.': 'Tap a square to see what was valid.', 'Un solo tipo': 'Single type', 'Legendario o singular': 'Legendary or Mythical', 'Línea de inicial': 'Starter line', 'Primera fase de 2 o 3': 'First stage of 2 or 3',
    'Última fase de 3': 'Final stage of 3', 'Más de 100 kg': 'Over 100 kg', 'Menos de 5 kg': 'Under 5 kg', 'Más de 2 m': 'Over 2 m', 'Menos de 40 cm': 'Under 40 cm', 'Velocidad 110 o más': 'Speed 110 or more',
    'Ataque 110 o más': 'Attack 110 or more', 'Defensa 110 o más': 'Defense 110 or more', 'Lo ha tenido Ash': 'Ash has had it', 'Ha ganado un Mundial': 'Won a Worlds', '5 letras o menos': '5 letters or fewer', '10 letras o más': '10 letters or more',
    'Empieza por {}': 'Starts with $1', 'Color {t}': 'Color: $1',

    // ---------- Pistas (Adivina) ----------
    'Pistas': 'Hints',
};

// Condiciones de las categorías de Rareza e Impostor (comun/pokedata.py): se encadenan con comas e «y».
const CONDICIONES = [
    ['de tipo ({T})', m => `of the ${TIPOS_EN[m[1]]} type`], ['con un solo tipo', 'with a single type'], ['con dos tipos', 'with two types'],
    ['de la (\\d)ª generación', 'from Gen $1'], ['de color ({C})', m => `colored ${COLORES_EN[m[1]]}`], ['legendarios o singulares', 'that are Legendary or Mythical'], ['bebé', 'that are babies'],
    ['de la línea de un inicial \\(o Pikachu/Eevee\\)', 'from a starter line (or Pikachu/Eevee)'], ['que ni evolucionan ni vienen de otro', 'that don’t evolve to or from anything'],
    ['en su primera fase que sí evolucionan', 'in their first stage that do evolve'], ['que son la evolución final de una línea de 3', 'that are the final evolution of a 3-stage line'], ['en fase intermedia \\(evolucionan y vienen de otro\\)', 'in a middle stage (evolve to and from another)'],
    ['que pesan más de (\\d+) kg', 'weighing over $1 kg'], ['que pesan menos de (\\d+) kg', 'weighing under $1 kg'], ['que miden más de (\\d+) m', 'over $1 m tall'], ['que miden menos de (\\d+) cm', 'under $1 cm tall'],
    ['con ({S}) base de (\\d+) o más', m => `with base ${STATS_EN[m[1]]} of ${m[2]} or more`], ['con ({S}) base de (\\d+) o menos', m => `with base ${STATS_EN[m[1]]} of ${m[2]} or less`],
    ['con (\\d+) o más de estadísticas totales', 'with total stats of $1 or more'], ['con menos de (\\d+) de estadísticas totales', 'with total stats under $1'], ['casi imposibles de capturar \\(ratio 3\\)', 'that are almost impossible to catch (rate 3)'],
    ['cuyo nombre empieza por (\\w)', 'whose name starts with $1'], ['cuyo nombre termina en (\\w)', 'whose name ends in $1'], ['con un nombre de (\\d+) letras o menos', 'with a name of $1 letters or fewer'], ['con un nombre de (\\d+) letras o más', 'with a name of $1 letters or more'],
    ['cuyo shiny es ({C})', m => `whose shiny is ${COLORES_EN[m[1]]}`], ['que ha tenido Ash', 'that Ash has had'], ['que han ganado un Mundial de VGC', 'that have won a VGC World Championship'],
];

const Traductor = (() => {
    const largo = o => Object.keys(o).sort((a, b) => b.length - a.length).join('|');
    const condiciones = CONDICIONES.map(([es, en]) => [
        new RegExp('^' + es.replace('{T}', largo(TIPOS_EN)).replace('{C}', largo(COLORES_EN)).replace('{S}', largo(STATS_EN)) + '(?=$|, | y )'), en]);
    const sustituir = (en, m) => typeof en === 'function' ? en(m) : en.replace(/\$(\d)/g, (_, i) => m[i]);

    const exactos = new Map(Object.entries({ ...TIPOS_EN, ...COLORES_EN }));
    for (const [es, en] of Object.entries(COLORES_EN)) exactos.set(es[0].toUpperCase() + es.slice(1), en[0].toUpperCase() + en.slice(1));
    const patrones = [];
    for (const [es, en] of Object.entries(TEXTOS)) {
        if (!/\{t?\}/.test(es)) { exactos.set(es, en); continue; }
        const huecos = [...es.matchAll(/\{(t?)\}/g)].map(m => m[1] === 't');
        let n = 0;
        patrones.push({
            re: new RegExp('^' + es.split(/\{t?\}/).map(x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('(.+?)') + '$'),
            en: en.replace(/\{\}/g, () => `$${++n}`), huecos, peso: es.replace(/\{t?\}/g, '').length,
        });
    }
    patrones.sort((a, b) => b.peso - a.peso);      // primero, los más concretos

    function categoria(t) {
        const conPokemon = t.startsWith('Pokémon ');
        let resto = conPokemon ? t.slice(8) : t;
        const partes = [];
        while (resto) {
            const c = condiciones.find(([re]) => re.test(resto));
            if (!c) return null;
            const m = resto.match(c[0]);
            partes.push(sustituir(c[1], m));
            resto = resto.slice(m[0].length).replace(/^(, | y )/, '');
        }
        const frase = partes.length > 1 ? `${partes.slice(0, -1).join(', ')} and ${partes.at(-1)}` : partes[0];
        return (conPokemon ? 'Pokémon ' : '') + frase;
    }
    // «Fuego / Volador», «Bicho/Roca», «Fuego y Agua», «Agua 1 · Campo»
    function lista(t) {
        const m = t.match(/ \/ |\/| y | · /);
        if (!m) return null;
        const partes = t.split(m[0]);
        return partes.every(p => exactos.has(p)) ? partes.map(p => exactos.get(p)).join(m[0] === ' y ' ? ' and ' : m[0]) : null;
    }

    const cache = new Map(), hechos = new Set(), faltan = new Set();
    function buscar(t) {
        const exacto = exactos.get(t);
        if (exacto !== undefined) return exacto;
        const conocido = lista(t) ?? categoria(t);
        if (conocido !== null) return conocido;
        for (const p of patrones) {
            const m = t.match(p.re);
            if (m) return p.en.replace(/\$(\d)/g, (_, i) => p.huecos[i - 1] ? (buscar(m[i]) ?? m[i]) : m[i]);
        }
        return null;
    }
    /** Traduce un texto conservando los espacios de los lados; si no lo conoce, lo deja igual. */
    function traducir(texto) {
        const limpio = texto.replace(/\s+/g, ' ').trim();
        if (!limpio || hechos.has(limpio) || !/\p{L}{2}|^y$/u.test(limpio)) return texto;
        let en = cache.get(limpio);
        if (en === undefined) {
            en = buscar(limpio);
            if (cache.size > 3000) { cache.clear(); hechos.clear(); }
            cache.set(limpio, en);
            if (en === null) { if (faltan.size < 500) faltan.add(limpio); } else hechos.add(en);
        }
        return en === null ? texto : texto.match(/^\s*/)[0] + en + texto.match(/\s*$/)[0];
    }

    // Nombres de personas: no se traducen, salvo el «(tú)» de al lado (`.n.rot` es un rótulo, no un nombre).
    const NOMBRES = '[data-notr], .n:not(.rot), .who, .nombre, .user-name b';
    const ATRIBUTOS = ['title', 'placeholder', 'aria-label', 'alt'];
    const nodo = n => {
        const p = n.parentElement;
        if (!p || p.tagName === 'SCRIPT' || p.tagName === 'STYLE') return;
        const antes = n.nodeValue;
        const despues = p.closest(NOMBRES) ? antes.replace(/\(tú\)\s*$/, '(you)').replace('Rival CPU', 'CPU rival') : traducir(antes);
        if (despues !== antes) n.nodeValue = despues;
    };
    const atributos = el => ATRIBUTOS.forEach(a => {
        const antes = el.getAttribute(a);
        if (antes) { const despues = traducir(antes); if (despues !== antes) el.setAttribute(a, despues); }
    });
    function arbol(raiz) {
        if (raiz.nodeType === Node.TEXT_NODE) return nodo(raiz);
        if (raiz.nodeType !== Node.ELEMENT_NODE) return;
        atributos(raiz);
        const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
        while (w.nextNode()) w.currentNode.nodeType === Node.TEXT_NODE ? nodo(w.currentNode) : atributos(w.currentNode);
    }
    function vigilar() {
        document.documentElement.lang = 'en';
        arbol(document.documentElement);
        new MutationObserver(cambios => {
            for (const c of cambios) {
                if (c.type === 'childList') c.addedNodes.forEach(arbol);
                else if (c.type === 'characterData') nodo(c.target);
                else atributos(c.target);
            }
        }).observe(document, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATRIBUTOS });
    }
    return { traducir, vigilar, faltan };
})();

/** Para textos que no salen por el DOM (compartir, confirm…). Traduce línea a línea. */
const tr = texto => IDIOMA === 'en' ? texto.split('\n').map(Traductor.traducir).join('\n') : texto;
const faltan = Traductor.faltan;
if (IDIOMA === 'en') Traductor.vigilar();
