"""Templates EN+PT para lore de Hécate.

Cada entrada: (key, en, pt). O script tools/add_lore_i18n.py consome
este arquivo e injeta em pt_manifest.json + player.py.

Estilo: Tolkien/Discworld — romanceado, 1-2 frases, com metáforas e
detalhes sensoriais (som, cheiro, tato). Placeholders:
  {target_name}  — nome do alvo (PT, com artigo)
  {caster_name}  — nome do caster (PT, com artigo) — só room variants
"""

LORE_STRINGS: list[tuple[str, str, str]] = [
    # ==================== HIT 1-ELEMENT ====================
    # --- FIRE ---
    ("hecate.lore.hit.fire.target",
     "Orange flames bloom from your fingers and lick at {target_name} until the skin hisses. The air around smells of burning hair and old regret.",
     "Chamas alaranjadas brotam dos seus dedos e lambem {target_name} até a pele chiar. O ar em volta cheira a cabelo queimado e remorso antigo."),
    ("hecate.lore.hit.fire.self",
     "Fire wraps around you like living armor. The heat is an embrace — the pain is part of it. You do not flinch.",
     "O fogo te envolve como uma armadura viva. O calor é um abraço — a dor é parte dele. Você não recua."),

    # --- WIND ---
    ("hecate.lore.hit.wind.target",
     "An invisible blade of air cuts at {target_name}. The sound it makes is fabric tearing in silence.",
     "Uma lâmina invisível de ar corta {target_name}. O som que faz é tecido rasgando em silêncio."),
    ("hecate.lore.hit.wind.self",
     "The wind lifts you. You do not fly — you float, and the next step is lighter than it should be.",
     "O vento te ergue. Você não voa — flutua, e o próximo passo é mais leve do que deveria."),

    # --- EARTH ---
    ("hecate.lore.hit.earth.target",
     "The ground beneath {target_name} splits into two hands of mud and closes with the strength of a root. There is no escape — earth does not forgive.",
     "O chão sob {target_name} se abre em duas mãos de lama e fecha com a força de uma raiz. Não há fuga — a terra não perdoa."),
    ("hecate.lore.hit.earth.self",
     "Your feet sink an inch into the ground — and return firm. The earth knows you, and holds you upright.",
     "Seus pés afundam um palmo no chão — e voltam firmes. A terra te conhece, e te segura de pé."),

    # --- WATER ---
    ("hecate.lore.hit.water.target",
     "The water that was in the air condenses around {target_name} like a fist of liquid ice. Pressure. Then partial drowning.",
     "A água que estava no ar se condensa ao redor de {target_name} como um punho de gelo líquido. Pressão. Depois afogamento parcial."),
    ("hecate.lore.hit.water.self",
     "The water from the nearest stream seeks you out. You feel moisture enter through the pores — clean, dense, restorative.",
     "A água do riacho mais próximo te procura. Você sente a umidade entrar pelos poros — limpa, densa, restauradora."),

    # --- ICE ---
    ("hecate.lore.hit.ice.target",
     "Ice crystals bloom from nothing around {target_name}, covering it in a crust that creaks when it moves.",
     "Cristais de gelo brotam do nada ao redor de {target_name}, cobrindo-o numa crosta que range quando se move."),
    ("hecate.lore.hit.ice.self",
     "An ancient cold climbs up your feet. Your skin goes pale for an instant — then steady. You do not feel the wind.",
     "Um frio antigo sobe pelos seus pés. Sua pele fica pálida por um instante — depois firme. Você não sente o vento."),

    # --- LIGHTNING ---
    ("hecate.lore.hit.lightning.target",
     "A snap. {target_name} did not even have time to blink — the lightning came from above and passed through the shadow. The smell is ozone and metal.",
     "Um estalo. {target_name} nem teve tempo de piscar — o raio veio de cima e atravessou a sombra. O cheiro é de ozônio e metal."),
    ("hecate.lore.hit.lightning.self",
     "Your fingers spark. It does not hurt, but the light coming from them is too white to be looked at directly.",
     "Seus dedos faiscam. Não dói, mas a luz que sai deles é branca demais pra ser olhada diretamente."),

    # ==================== HIT 2-ELEMENT (15 pairs) ====================
    # --- FIRE + WIND ---
    ("hecate.lore.hit.fire_wind.target",
     "You summon a whirlwind of embers that advances on {target_name}. The flames spin, gain speed, and cut like lit razors.",
     "Você invoca um redemoinho de brasas que avança sobre {target_name}. As chamas giram, ganham velocidade e cortam como navalhas acesas."),
    ("hecate.lore.hit.fire_wind.self",
     "You dance among your own flames. Each step raises embers that circle you — no enemy comes close, and you pass through unharmed.",
     "Você dança entre as próprias chamas. Cada passo teu levanta brasas que te cercam — nenhum inimigo chega perto, e você sai ileso."),

    # --- FIRE + EARTH ---
    ("hecate.lore.hit.fire_earth.target",
     "The ground beneath {target_name} cracks and spits lava. The magma does not fall in a cascade — it rises, slowly, embracing the ankles like something alive.",
     "A terra sob {target_name} racha e cospe lava. O magma não cai em cascata — sobe, devagar, abraçando os tornozelos como coisa viva."),
    ("hecate.lore.hit.fire_earth.self",
     "Your feet fuse with the stone. You are stone for a moment — and stone does not feel cold, or fear.",
     "Seus pés se fundem com a pedra. Você é pedra por um instante — e a pedra não sente o frio, nem o medo."),

    # --- FIRE + WATER ---
    ("hecate.lore.hit.fire_water.target",
     "The water that existed inside {target_name}'s body begins to boil. From the inside out. Steam comes from the pores. The scream that comes is not just pain.",
     "A água que existia no corpo de {target_name} começa a ferver. De dentro pra fora. Vapor sai dos poros. O grito que vem não é só de dor."),
    ("hecate.lore.hit.fire_water.self",
     "You bathe in steam. The skin burns and cools at the same time — you come out clean. And cleansed.",
     "Você se banha em vapor. A pele queima e refresca ao mesmo tempo — você sai limpo. E purificado."),

    # --- FIRE + ICE ---
    ("hecate.lore.hit.fire_ice.target",
     "Cold and heat meet inside {target_name}'s body. The flesh cracks like ice in a frying pan. The sound is porcelain breaking.",
     "Frio e calor se encontram no corpo de {target_name}. A carne trinca como gelo numa frigideira. O som é de porcelana quebrando."),
    ("hecate.lore.hit.fire_ice.self",
     "You feel both extremes. They fight inside, and the result is balance. You are more alive than a second ago.",
     "Você sente os dois extremos. Eles brigam por dentro, e o resultado é equilíbrio. Você está mais vivo do que há um segundo."),

    # --- FIRE + LIGHTNING ---
    ("hecate.lore.hit.fire_lightning.target",
     "A ray of fire — not flame, not lightning, what exists between the two — strikes {target_name}. The air ionizes. The smell is iron and sulfur.",
     "Um raio de fogo — não chama, não relâmpago, o que existe entre os dois — atinge {target_name}. O ar se ioniza. O cheiro é de ferro e enxofre."),
    ("hecate.lore.hit.fire_lightning.self",
     "Your fists flame and spark at the same time. You did not burn yourself. The fire chose you, or you chose it.",
     "Seus punhos se inflamam e faiscam ao mesmo tempo. Você não se queimou. O fogo te escolheu, ou você escolheu ele."),

    # --- WIND + EARTH ---
    ("hecate.lore.hit.wind_earth.target",
     "Sand and air mix into a cyclone that engulfs {target_name}. There is nowhere to run — visibility is zero, breathing is sand.",
     "Areia e ar se misturam num ciclone que envolve {target_name}. Não há pra onde correr — visibilidade é zero, a respiração é areia."),
    ("hecate.lore.hit.wind_earth.self",
     "You raise a cloud of dust around you. It hides you. You breathe sand, but no one sees you.",
     "Você ergue uma nuvem de poeira ao seu redor. Ela te esconde. Você respira areia, mas ninguém te vê."),

    # --- WIND + WATER ---
    ("hecate.lore.hit.wind_water.target",
     "Dense fog covers {target_name}. Inside it, shards of solid water cut in every direction. It is not an attack — it is statistics.",
     "Névoa densa cobre {target_name}. Dentro dela, cacos de água sólida cortam em todas as direções. Não é ataque — é estatística."),
    ("hecate.lore.hit.wind_water.self",
     "A moist mist covers you. You become invisible. Whoever comes close will cut their own finger before touching you.",
     "Uma bruma úmida te cobre. Você fica invisível. Quem chegar perto vai cortar o próprio dedo antes de te tocar."),

    # --- WIND + ICE ---
    ("hecate.lore.hit.wind_ice.target",
     "Snow and wind intertwine. {target_name} is pushed back while ice crystals cut the face. Visibility: zero. Warmth: zero.",
     "Neve e vento se entrelaçam. {target_name} é empurrado pra trás enquanto cristais de gelo cortam o rosto. Visibilidade zero, calor zero."),
    ("hecate.lore.hit.wind_ice.self",
     "The cold dresses you like a cloak. You go white for a second. The snow falls around you as if it knew you.",
     "O frio te veste como um manto. Você fica branco por um segundo. A neve cai ao seu redor como se te conhecesse."),

    # --- WIND + LIGHTNING ---
    ("hecate.lore.hit.wind_lightning.target",
     "The cloud above {target_name} discharges in sequence — not one lightning bolt, several, and between them the wind pushes the sound of the discharge.",
     "A nuvem sobre {target_name} descarrega em sequência — não um raio, vários, e entre eles o vento empurra o som da descarga."),
    ("hecate.lore.hit.wind_lightning.self",
     "Your hair stands up. You are the highest point on the plain. The lightning seeks you, and finds you.",
     "Seus cabelos se erguem. Você é o ponto mais alto da planície. O raio te procura, e encontra."),

    # --- EARTH + WATER ---
    ("hecate.lore.hit.earth_water.target",
     "The ground beneath {target_name} turns to sinking mud. It sinks an inch. Another. Another. The mud does not let go.",
     "O chão sob {target_name} vira lama movediça. Ele afunda um palmo. Mais um. Mais. A lama não larga."),
    ("hecate.lore.hit.earth_water.self",
     "Your feet sink. The mud holds you, but does not hurt you. You stand still for a moment — and the mud returns you whole.",
     "Seus pés afundam. A lama te segura, mas não te machuca. Você fica parado por um momento — e a lama te devolve inteiro."),

    # --- EARTH + ICE ---
    ("hecate.lore.hit.earth_ice.target",
     "The ground beneath {target_name} hardens instantly. The feet are caught in permafrost. There is no pulling free. There is no waiting.",
     "A terra sob {target_name} endurece instantaneamente. Os pés estão presos em permafrost. Não dá pra puxar. Não dá pra esperar."),
    ("hecate.lore.hit.earth_ice.self",
     "You feel the ground harden. Your feet are firm. No wind knocks you down, no charge makes you lose a step.",
     "Você sente o chão ficar duro. Seus pés estão firmes. Nenhum vento te derruba, nenhuma investida te faz perder o passo."),

    # --- EARTH + LIGHTNING ---
    ("hecate.lore.hit.earth_lightning.target",
     "The ground around {target_name} becomes a net of electric arcs. Each step is a discharge. Each breath is static.",
     "O chão ao redor de {target_name} vira uma rede de arcos elétricos. Cada passo é uma descarga. Cada respiração é estática."),
    ("hecate.lore.hit.earth_lightning.self",
     "You place your hand on the ground. The electricity climbs up your arm — but it does not hurt you. It recognizes you.",
     "Você coloca a mão no chão. A eletricidade sobe pelo braço — mas não te machuca. Ela te reconhece."),

    # --- WATER + ICE ---
    ("hecate.lore.hit.water_ice.target",
     "All the water in {target_name}'s body — sweat, tears, saliva — turns to ice. The skin cracks. The mouth cannot open.",
     "Toda a água do corpo de {target_name} — suor, lágrima, saliva — vira gelo. A pele racha. A boca não consegue abrir."),
    ("hecate.lore.hit.water_ice.self",
     "You feel the water in your body crystallize. Then melt. You come out colder, but whole. The water knows you.",
     "Você sente a água do seu corpo se cristalizar. Depois derreter. Você sai mais frio, mas inteiro. A água te conhece."),

    # --- WATER + LIGHTNING ---
    ("hecate.lore.hit.water_lightning.target",
     "{target_name} is wet — every creature is, at the core. The lightning crosses the surface water and runs down through the nerves.",
     "{target_name} está molhado — toda criatura está, no fundo. O raio atravessa a água superficial e desce pelos nervos."),
    ("hecate.lore.hit.water_lightning.self",
     "The rainwater seeks you. It carries you — and with it, the discharge. You come out whole. The hair stands up.",
     "A água da chuva te procura. Ela te carrega — e com ela, a descarga. Você sai inteiro. O cabelo está em pé."),

    # --- ICE + LIGHTNING ---
    ("hecate.lore.hit.ice_lightning.target",
     "Ice crystals cover {target_name}, and between them the current runs. The ice cracks at each spark. The pain is rhythmic.",
     "Cristais de gelo cobrem {target_name}, e entre eles a corrente corre. O gelo trinca a cada faísca. A dor é rítmica."),
    ("hecate.lore.hit.ice_lightning.self",
     "Your body goes white. Then blue. Then white. You are covered in ice that vibrates with current. The wind does not touch you.",
     "Seu corpo fica branco. Depois azul. Depois branco. Você está coberto de gelo que vibra com corrente. O vento não te toca."),

    # ==================== HIT 3-ELEMENT SPECIAL COMBOS ====================
    # --- FIREBALL (ignis + aer + terra) ---
    ("hecate.lore.hit.fireball.target",
     "You gather air, fire, and earth into a single point. The point explodes on {target_name}. It is not a fireball — it is what a fireball wanted to be.",
     "Você reúne ar, fogo e terra num único ponto. O ponto explode em {target_name}. Não é bola de fogo — é o que a bola de fogo queria ser."),
    ("hecate.lore.hit.fireball.self",
     "You gather the three elements around you. They do not attack you. They intertwine into armor — and the armor is hot, is mobile, is heavy.",
     "Você junta os três elementos ao seu redor. Eles não te atacam. Se entrelaçam em armadura — e a armadura é quente, é móvel, é pesada."),

    # --- BLIZZARD (aqua + aer + glacies) ---
    ("hecate.lore.hit.blizzard.target",
     "A blizzard is born from nothing around {target_name}. Cutting wind, closed ice, water that enters the pores. Visibility: zero. Temperature: -40.",
     "Um nevasco nasce do nada ao redor de {target_name}. Vento cortante, gelo cerrado, água que entra nos poros. Visibilidade: zero. Temperatura: -40."),
    ("hecate.lore.hit.blizzard.self",
     "The blizzard covers you. You do not feel cold — you ARE the cold. The three dress you, protect you, isolate you.",
     "O nevasco te cobre. Você não sente frio — você É o frio. Os três te vestem, te protegem, te isolam."),

    # --- THUNDERSTORM (aer + aqua + fulmen) ---
    ("hecate.lore.hit.thunderstorm.target",
     "The cloud above {target_name} is no longer a cloud. It is lightning trapped in water. It comes down like a tongue of storm.",
     "A nuvem sobre {target_name} não é mais nuvem. É raio preso em água. Ela desce como uma língua de tempestade."),
    ("hecate.lore.hit.thunderstorm.self",
     "You summon the storm. It comes — but leaves you in the eye. From the eye, you control the discharge. The lightning obeys you.",
     "Você chama a tempestade. Ela vem — mas te deixa no olho. Do olho, você controla a descarga. Os relâmpagos te obedecem."),

    # --- STEAM_BURST (ignis + aqua + terra) ---
    ("hecate.lore.hit.steam_burst.target",
     "The groundwater beneath {target_name} meets the magma. The steam explodes. It is not an explosion — it is a cutaneous eruption.",
     "A água subterrânea sob {target_name} encontra o magma. O vapor explode. Não é explosão — é erupção cutânea."),
    ("hecate.lore.hit.steam_burst.self",
     "You gather the three into a whirlwind. Hot steam covers you. You do not breathe it — you become it.",
     "Você junta os três num redemoinho. Vapor quente te cobre. Você não respira ele — se torna ele."),

    # --- METEORIC_STRIKE (ignis + glacies + terra) ---
    ("hecate.lore.hit.meteoric_strike.target",
     "From the ground rises a pillar of earth wrapped in ice. In the center of the pillar, fire. {target_name} is inside. The pillar descends.",
     "Do chão sobe um pilar de terra envolta em gelo. No centro do pilar, fogo. {target_name} está dentro. O pilar desce."),
    ("hecate.lore.hit.meteoric_strike.self",
     "The earth lifts you. Ice and fire dance around. You are at the center of something that looks like a meteor stopped in the air.",
     "A terra te eleva. Gelo e fogo dançam ao redor. Você está no centro de algo que parece um meteoro parado no ar."),

    # --- FIRESTORM (ignis + fulmen + aer) ---
    ("hecate.lore.hit.firestorm.target",
     "A column of flame rises around {target_name}, and from the column lightning forks. The wind feeds both. The heat is not the worst part — the worst is the sound.",
     "Uma coluna de chama se ergue ao redor de {target_name}, e da coluna partem raios. O vento alimenta os dois. O calor não é a pior parte — a pior é o som."),
    ("hecate.lore.hit.firestorm.self",
     "You stand at the center of a column of flame. Lightning forks from it. The wind wraps around you. You are the storm's heart, and the storm knows it.",
     "Você está no centro de uma coluna de chama. Raios partem dela. O vento te envolve. Você é o coração da tempestade, e a tempestade sabe."),

    # --- FROZEN_WIND (aqua + glacies + aer) ---
    ("hecate.lore.hit.frozen_wind.target",
     "Wind that carries ice shards and frozen mist cuts at {target_name}. Each breath is a small death. Each step is a small collapse.",
     "Vento carregando cacos de gelo e névoa congelada corta {target_name}. Cada respiração é uma pequena morte. Cada passo é um pequeno colapso."),
    ("hecate.lore.hit.frozen_wind.self",
     "You breathe ice. The wind is yours, and it is freezing. What freezes others, refreshes you. You walk through snow as if it were home.",
     "Você respira gelo. O vento é seu, e ele é congelante. O que congela os outros, te refresca. Você anda pela neve como se fosse casa."),

    # ==================== HIT 3+ GENERIC ====================
    ("hecate.lore.hit.composite.target",
     "The elements entwine in you. They fuse into something that {target_name} should not see. Something that has no name yet.",
     "Os elementos se entrelaçam em você. Se fundem em algo que {target_name} não deveria ver. Algo que não tem nome ainda."),
    ("hecate.lore.hit.composite.self",
     "The elements cover you. You are no longer a single body. You are what happens when water, fire, earth, air, ice, and lightning decide to coexist.",
     "Os elementos te cobrem. Você não é mais um único corpo. Você é o que acontece quando água, fogo, terra, ar, gelo e raio decidem coexistir."),

    # ==================== SAVE (target resistiu) ====================
    ("hecate.lore.save.fire",
     "The flames lick {target_name}, but its skin was already ember. Nothing catches.",
     "As chamas lambem {target_name}, mas a pele dele já era de brasa. Nada pega."),
    ("hecate.lore.save.wind",
     "The wind passes through {target_name} without touching. It is more air than body.",
     "O vento passa por {target_name} sem tocar. Ele é mais ar do que corpo."),
    ("hecate.lore.save.earth",
     "The earth refuses to swallow {target_name}. It is already more stone than flesh.",
     "A terra se recusa a engolir {target_name}. Ele já é mais pedra que carne."),
    ("hecate.lore.save.water",
     "The water runs off {target_name} without entering. It is already more river than person.",
     "A água escorre por {target_name} sem entrar. Ele já é mais rio que gente."),
    ("hecate.lore.save.ice",
     "{target_name} is already cold. The ice has nothing to bite.",
     "{target_name} já é frio. O gelo não tem o que morder."),
    ("hecate.lore.save.lightning",
     "The lightning seeks {target_name}, but its shadow is a better conductor. The discharge goes elsewhere.",
     "O raio procura {target_name}, mas a sombra dele é condutora melhor. A descarga vai pra outro lugar."),

    # ==================== ROOM (3rd person — outros veem) ====================
    ("hecate.lore.room.fire",
     "{caster_name} unleashes a column of flame at {target_name}.",
     "{caster_name} desencadeia uma coluna de chamas contra {target_name}."),
    ("hecate.lore.room.wind",
     "{caster_name} calls the wind. It cuts at {target_name} with the sound of tearing cloth.",
     "{caster_name} invoca o vento. Ele corta {target_name} com o som de tecido rasgando."),
    ("hecate.lore.room.earth",
     "The ground opens beneath {target_name} by the will of {caster_name}. Two hands of mud close around the ankles.",
     "O chão se abre sob {target_name} por vontade de {caster_name}. Duas mãos de lama fecham nos tornozelos."),
    ("hecate.lore.room.water",
     "The humidity in the air condenses around {target_name} at the call of {caster_name}. Pressure. Drowning.",
     "A umidade do ar se condensa ao redor de {target_name} ao chamado de {caster_name}. Pressão. Afogamento."),
    ("hecate.lore.room.ice",
     "Ice crystals bloom around {target_name} at the gesture of {caster_name}. A creaking crust forms in an instant.",
     "Cristais de gelo brotam ao redor de {target_name} ao gesto de {caster_name}. Uma crosta que range se forma num instante."),
    ("hecate.lore.room.lightning",
     "A bolt of lightning descends from above onto {target_name}. The air smells of ozone — and of {caster_name}.",
     "Um raio desce de cima sobre {target_name}. O ar cheira a ozônio — e a {caster_name}."),
    ("hecate.lore.room.composite",
     "{caster_name} weaves several elements together. The air itself bends. {target_name} is at the center of the result.",
     "{caster_name} entrelaça vários elementos. O ar se dobra. {target_name} está no centro do resultado."),
]
