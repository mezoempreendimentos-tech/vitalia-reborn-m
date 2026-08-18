"""Reconstrói o arco público da Marca de Sarn.

O script é deliberadamente determinístico: ele preserva as áreas públicas
geradas anteriormente em ``engine/data/.archive/`` e cria as 20 zonas públicas
sob a árvore canônica ``01/01/01/<ZZ>``. Limbo (01/01/01/01) não é alterado.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORLD = ROOT / "engine" / "data" / "world"
ARCHIVE = ROOT / "engine" / "data" / ".archive" / "public-world-before-sarn"


def loc(value: str) -> dict[str, str]:
    """Português é o texto autoral do mundo; inglês recebe fallback seguro."""
    return {"pt": value, "en": value}


ZONES = [
    {
        "name": "Portão de Brasa", "biome": "urban_gate", "terrain": "cobblestone",
        "weather": "ash-dry", "light": "smoky", "level": 1,
        "entry": "A muralha de Sarn abre-se numa fenda de pedra escurecida. Carroças passam devagar para não acordar a ferrugem dos gonzos.",
        "marker": "Três marcas de mão, queimadas acima da porta, pertencem a famílias que nunca voltaram da primeira guerra do vale.",
        "resource": "Junto ao braseiro da guarda, achas de lenha seca são separadas do carvão ruim antes que a patrulha troque de turno.",
        "station": "A bancada do armeiro guarda rebites, uma lima curta e a disciplina silenciosa de quem remenda muralhas em vez de cantar vitórias.",
        "threat": "Sob a escada de ronda, um cobrador sem brasão mede estrangeiros pelo peso da bolsa e pela pressa dos passos.",
        "exit": "A rua desce para dentro da cidade, onde o som dos martelos é mais forte do que o sino do portão.",
        "lore": "Dizem que a brasa da guarita só apaga quando Sarn deixa de ter alguém para proteger.",
        "mat1": ("lenha de braseiro", "wood", {"warmth": 1}, "Madeira de poda urbana, seca pela fumaça das rondas."),
        "mat2": ("fuligem de muralha", "reagent", {"fire_resist": 1}, "Pó negro recolhido onde o primeiro incêndio não conseguiu alcançar."),
        "binder": ("óleo de dobradiça", "reagent", "O óleo espesso mantém o ferro em movimento, mesmo no inverno."),
        "product": ("kit de vigia", "provision", {"hp_bonus": 2}, "Uma bolsa de lenha tratada e unguento; feito para quem precisa continuar no posto."),
        "mob1": ("guarda de brasa", False, "Uma sentinela de Sarn que sabe a diferença entre fome e ameaça."),
        "mob2": ("cobrador sem brasão", True, "Ele chama de pedágio o que os outros chamam de extorsão."),
    },
    {
        "name": "Bairro dos Caldeireiros", "biome": "industrial", "terrain": "workshop",
        "weather": "hot-draft", "light": "forge-glow", "level": 2,
        "entry": "A rua é estreita para os carros de carvão e larga demais para os vapores que escapam das chaminés tortas.",
        "marker": "Cada porta tem uma marca de martelo; nenhuma é igual, porque ali o ofício vale mais que o sobrenome.",
        "resource": "Uma caixa de aparas de cobre espera ser classificada antes que o metal seja devolvido ao fogo.",
        "station": "A forja comunitária tem foles de couro remendado e um torno que range como se lembrasse todos os aprendizes que feriu.",
        "threat": "No beco das escórias, um saqueador de metal procura peças fáceis e testemunhas distraídas.",
        "exit": "O cheiro de carvão cede lugar ao de especiarias: a feira começa depois da última chaminé.",
        "lore": "Os caldeireiros afirmam que o cobre de Sarn canta uma nota mais grave nas noites em que o rio sobe.",
        "mat1": ("apara de cobre", "metal", {"damage": 1}, "Cobre reaproveitável, ainda marcado pelo martelo de outra vida."),
        "mat2": ("carvão de fole", "fuel", {"craft_power": 1}, "Carvão miúdo, escolhido para manter o calor sem rachar peças finas."),
        "binder": ("fluxo de estanho", "reagent", "Um pó de liga usado em pouca quantidade e sob muita vigilância."),
        "product": ("rebite de cobre", "component", {"armor_bonus": 1}, "Peça de fixação para reparos de campo e ferragens honestas."),
        "mob1": ("aprendiz de caldeireiro", False, "As luvas são grandes demais; o olhar, não."),
        "mob2": ("saqueador de escória", True, "Ele aprendeu a reconhecer metal bom pelo som que faz no saco."),
    },
    {
        "name": "Feira das Sete Amarras", "biome": "market", "terrain": "market-square",
        "weather": "canopy-breeze", "light": "lantern-lit", "level": 3,
        "entry": "Sete cordas atravessam a praça de um telhado a outro, sustentando toldos, recados e pequenos acordos que ninguém assina.",
        "marker": "A pedra central foi riscada por gerações de mercadores para registrar preços que não cabiam em palavra dada.",
        "resource": "Fardos de linho recém-lavado secam no varal de uma tecelã que conta fios como quem conta dívidas.",
        "station": "O tear de amostra aceita reparos rápidos; a lançadeira só obedece a mãos que não puxam contra a trama.",
        "threat": "Um passador de fichas ronda as bancas procurando quem troque mercadoria por promessas de ganho fácil.",
        "exit": "Além dos toldos, a rua baixa acompanha o cheiro de sal e peixe até o cais.",
        "lore": "A sétima amarra não prende tecido algum: os velhos dizem que ela segura a feira no lugar durante enchentes.",
        "mat1": ("fibra de linho", "fiber", {"craft_precision": 1}, "Fio vegetal limpo, adequado para bandagens, cordões e trama leve."),
        "mat2": ("cera de abelha", "reagent", {"water_resist": 1}, "Cera amarela que protege costura e sela embalagens de viagem."),
        "binder": ("linha de cânhamo", "fiber", "Linha comum mantida em estoque pelo tear da feira."),
        "product": ("atadura de linho", "medical", {"hp_bonus": 3}, "Faixa de linho encerada para curativos de marcha."),
        "mob1": ("tecelã de amarras", False, "Ela sabe quais mercadores mentem antes de eles abrirem a boca."),
        "mob2": ("passador de fichas", True, "Um apostador de rua que usa a multidão como escudo."),
    },
    {
        "name": "Cais de Vareta", "biome": "river_dock", "terrain": "wet-wood",
        "weather": "river-mist", "light": "overcast", "level": 4,
        "entry": "Estacas tortas sustentam o cais acima do Sarna, e cada uma traz cortes de faca marcando cheias que ninguém quer ver de novo.",
        "marker": "A vareta de medição do rio fica presa a um poste; marinheiros a consultam antes de consultar o céu.",
        "resource": "Num varal de rede, filetes de peixe de corrente recebem sal fino e paciência antes de seguir para as carroças.",
        "station": "A mesa de cura tem ganchos, faca curta e salmoura renovada a cada amanhecer por regra do sindicato.",
        "threat": "Um saqueador de margem conhece os horários das barcaças e chama a maré de cúmplice.",
        "exit": "A estrada de aterro se abre para os salgueiros baixos que acompanham a várzea.",
        "lore": "Quando a vareta some sob a água, os pescadores deixam uma moeda no rio para os nomes que ele já levou.",
        "mat1": ("peixe de corrente", "food", {"satiety": 5}, "Carne firme de peixe do Sarna, pescada antes do degelo."),
        "mat2": ("sal de barcaça", "mineral", {"preservation": 1}, "Cristais guardados em barril seco para não virar lama de porão."),
        "binder": ("salmoura de cais", "reagent", "Salmoura de trabalho que a mesa de cura repõe sem cobrar."),
        "product": ("peixe curado", "food", {"satiety": 18, "hp_bonus": 1}, "Provisão salgada que aguenta estrada, chuva e conversa longa."),
        "mob1": ("barqueira de vareta", False, "Ela mede o rio por cor e não por número."),
        "mob2": ("saqueador de margem", True, "Ele esconde a faca onde os remos não alcançam."),
    },
    {
        "name": "Várzea de Salgueiros", "biome": "floodplain", "terrain": "wet-meadow",
        "weather": "river-humid", "light": "soft-day", "level": 5,
        "entry": "A terra cede levemente sob as botas e devolve água clara entre os talos; os salgueiros inclinam-se para ouvir o rio.",
        "marker": "Pequenas comportas de madeira repartem a cheia por campos que só existem porque alguém acorda cedo para abri-las.",
        "resource": "Cevada alta balança nas partes menos encharcadas, protegida por espantalhos com sinos de concha.",
        "station": "Um moinho de pedal foi erguido sobre pedra baixa; sua roda trabalha devagar para não arrancar a margem.",
        "threat": "Um cão-lama fareja os cestos de colheita e os passos de quem se afasta da estrada seca.",
        "exit": "O terreno sobe junto a uma linha de árvores, onde a água perde espaço para raízes profundas.",
        "lore": "Os sinos dos espantalhos foram postos para assustar pássaros, mas os lavradores nunca explicam o que escutam quando eles tocam sem vento.",
        "mat1": ("cevada de várzea", "grain", {"satiety": 3}, "Grão úmido e doce, seco em lotes pequenos para não mofar."),
        "mat2": ("junco de margem", "fiber", {"craft_precision": 1}, "Junco flexível para cestos, esteiras e ataduras rústicas."),
        "binder": ("água de sarna", "reagent", "Água filtrada pela roda do moinho e mantida em jarro coberto."),
        "product": ("bolo de cevada", "food", {"satiety": 22, "hp_bonus": 2}, "Pão denso de viagem, embrulhado em junco para não esfarelar."),
        "mob1": ("lavradora de comporta", False, "Ela conhece a ordem dos canais como uma oração."),
        "mob2": ("cão-lama", True, "Um animal magro que aprendeu a caçar na água rasa."),
    },
    {
        "name": "Bosque de Tior", "biome": "temperate_forest", "terrain": "forest-floor",
        "weather": "leaf-wet", "light": "dappled", "level": 6,
        "entry": "Troncos de tior elevam-se retos demais para uma mata antiga; entre eles, o solo guarda folhas em camadas cuidadosas.",
        "marker": "Uma fita vermelha amarrada em galho alto marca o limite que os lenhadores juram não ultrapassar desde o último inverno.",
        "resource": "Galhos caídos de tior são separados por veios antes de virar viga, cabo ou apenas lenha honesta.",
        "station": "O cavalete de corte tem serra de arco e cunhas guardadas sob lona para que a umidade não lhes roube o fio.",
        "threat": "Um javali de casca ronda a clareira, atraído pelo cheiro da seiva aberta.",
        "exit": "O bosque acaba em pedra pálida, onde a encosta já começa a devolver poeira aos viajantes.",
        "lore": "Nenhum tior é cortado sem que alguém diga o nome da árvore; os velhos afirmam que a madeira escuta o silêncio depois.",
        "mat1": ("madeira de tior", "wood", {"armor_bonus": 1}, "Madeira reta, boa para cabos, escudos leves e traves."),
        "mat2": ("seiva de tior", "reagent", {"heal_power": 1}, "Seiva âmbar que endurece depressa fora da casca."),
        "binder": ("cordão de oficina", "fiber", "Cordão de tração mantido no cavalete por quem trabalha no bosque."),
        "product": ("cabo de tior", "component", {"damage": 1}, "Cabo bem talhado que estabiliza lâminas e ferramentas."),
        "mob1": ("lenhador juramentado", False, "Ele conta árvores cortadas e tempestades sobrevividas na mesma voz."),
        "mob2": ("javali de casca", True, "A lama seca no dorso parece armadura até ele avançar."),
    },
    {
        "name": "Pedreira da Lua Baixa", "biome": "quarry", "terrain": "limestone-slope",
        "weather": "stone-dust", "light": "pale", "level": 7,
        "entry": "A pedreira abre a encosta em degraus, todos pálidos sob o sol, como se a montanha tivesse sido cortada em páginas.",
        "marker": "No paredão principal, um veio em forma de lua foi deixado intacto por ordem de um mestre cuja placa já perdeu as letras.",
        "resource": "Blocos de calcário de liga esperam a marreta certa; os ruins viram piso, os bons sustentam fogo e argamassa.",
        "station": "Uma mesa de pedreiro mantém cinzéis organizados por som, não por tamanho; os aprendizes aprendem a distinguir ambos.",
        "threat": "Um ladrão de dinamite mexe em cargas antigas sem entender o que os avisos pintados na rocha significam.",
        "exit": "Uma escada de pedra conduz a passagens mais escuras, de onde sopra o ar de Rask.",
        "lore": "A lua no paredão só aparece inteira quando ninguém carrega uma lâmina desembainhada pela pedreira.",
        "mat1": ("calcário de liga", "mineral", {"armor_bonus": 1}, "Pedra calcária densa, moída para argamassa e fornos."),
        "mat2": ("pó de mica", "reagent", {"magic": 1}, "Pó brilhante que se fixa em juntas e pigmentos de proteção."),
        "binder": ("cal apagada", "reagent", "Cal preparada no abrigo da pedreira, pronta para mistura controlada."),
        "product": ("argamassa de vigia", "component", {"armor_bonus": 2}, "Mistura de reparo para muralha, abrigo e fundação de campo."),
        "mob1": ("pedreira da lua", False, "O mestre de turno conversa com a pedra antes de escolher onde bater."),
        "mob2": ("ladrão de dinamite", True, "Ele confunde coragem com não saber quando correr."),
    },
    {
        "name": "Pântano de Neral", "biome": "marsh", "terrain": "peat-marsh",
        "weather": "cold-fog", "light": "murky", "level": 8,
        "entry": "A passarela de madeira afunda em pontos conhecidos, e a névoa deixa cada passo parecer uma escolha feita tarde demais.",
        "marker": "Estacas de osso marcam a parte firme; alguém pendura fitas novas nelas sempre que a água toma uma velha.",
        "resource": "Juncos de neral crescem acima da água escura, cortados baixos para que a raiz sobreviva à próxima estação.",
        "station": "Uma prensa de turfa, coberta por lona encerada, transforma fibra e lama em briquetes que queimam sem pressa.",
        "threat": "Uma sanguessuga de lodo espera onde a passarela está mais bonita do que deveria estar.",
        "exit": "A névoa se rompe junto a um aterro de pedra que leva à antiga ponte do lodo.",
        "lore": "O povo de Neral não aponta para luzes distantes; chama-as de pessoas procurando a margem errada.",
        "mat1": ("junco de neral", "fiber", {"water_resist": 1}, "Fibra úmida e resistente, usada em cestaria, pavio e cobertura."),
        "mat2": ("turfa de neral", "fuel", {"craft_power": 1}, "Combustível escuro prensado acima da linha da água."),
        "binder": ("resina de pântano", "reagent", "Resina espessa que protege fibra contra água e apodrecimento."),
        "product": ("tocha de turfa", "utility", {"warmth": 2}, "Tocha lenta, feita para neblina e trilha encharcada."),
        "mob1": ("barqueiro de estacas", False, "Ele conhece a estrada por memória de pés que não voltaram."),
        "mob2": ("sanguessuga de lodo", True, "Grande demais para caber numa história confortável."),
    },
    {
        "name": "Ponte de Lodo", "biome": "river-village", "terrain": "mudstone", "weather": "river-wind", "light": "cloudy", "level": 9,
        "entry": "A ponte de pedra baixa não atravessa o lodo: ela o convence a passar por baixo, tijolo por tijolo.",
        "marker": "No parapeito, crianças deixam conchas rachadas para lembrar quem perdeu barco na última cheia.",
        "resource": "Peles de enguia são raspadas e lavadas em barris, até que o couro fino aceite costura sem rasgar.",
        "station": "O curtume abre suas janelas para o rio, porque a vila prefere o cheiro forte ao couro malfeito.",
        "threat": "Um pescador de anzol rouba redes e culpa os peixes quando alguém o pega.",
        "exit": "Depois da ponte, o chão endurece e os campos de avelã começam a desenhar linhas verdes.",
        "lore": "A primeira pedra da ponte veio de uma casa engolida pelo rio; por isso, ninguém atravessa assoviando.",
        "mat1": ("pele de enguia", "leather", {"water_resist": 1}, "Couro fino e elástico, curtido para sobreviver à chuva."),
        "mat2": ("osso de enguia", "component", {"craft_precision": 1}, "Osso leve, aproveitado como agulha, anzol ou trava."),
        "binder": ("tanino de margem", "reagent", "Extrato de casca usado no curtume da ponte."),
        "product": ("bolsa impermeável", "container", {"water_resist": 2}, "Bolsa de couro de enguia selada para viagem fluvial."),
        "mob1": ("curtidor de ponte", False, "Ele sabe que toda boa bolsa começa num cheiro ruim."),
        "mob2": ("pescador de anzol", True, "A culpa dos furtos muda com a direção do vento."),
    },
    {
        "name": "Campos de Avelã", "biome": "plains", "terrain": "grassland", "weather": "open-wind", "light": "golden", "level": 10,
        "entry": "A pradaria se abre em curvas baixas, pontuada por moitas de avelã e colmeias que parecem pequenas torres de palha.",
        "marker": "Uma pedra de divisa traz três nomes de famílias e um quarto nome riscado com tanta força que a letra virou cicatriz.",
        "resource": "Favos pesados são retirados sem destruir o ninho, porque as abelhas de Avelã têm memória longa para maus apicultores.",
        "station": "A mesa de extração tem peneiras, cera limpa e um pote de vidro reservado aos enxames novos.",
        "threat": "Um ladrão de colmeia usa fumaça demais e provoca as abelhas contra todo mundo.",
        "exit": "A trilha ganha altura, o capim dá lugar a pedra e o Passo de Rask aparece como uma dobra cinzenta ao longe.",
        "lore": "As avelãs mais doces crescem junto à pedra riscada, e ninguém diz em voz alta de quem era o quarto nome.",
        "mat1": ("mel de avelã", "food", {"satiety": 4, "heal_power": 1}, "Mel espesso com perfume de noz e capim aquecido."),
        "mat2": ("cera de colmeia", "reagent", {"preservation": 1}, "Cera clara para selos, ataduras e moldes de oficina."),
        "binder": ("pólen seco", "reagent", "Pólen peneirado na mesa do apiário para uso culinário."),
        "product": ("pastilha de mel", "food", {"satiety": 14, "hp_bonus": 3}, "Doce compacto que devolve fôlego em subida longa."),
        "mob1": ("apicultora de avelã", False, "Ela chama cada enxame pelo humor, nunca pelo número."),
        "mob2": ("ladrão de colmeia", True, "A fumaça esconde o rosto, mas não o cheiro de medo."),
    },
    {
        "name": "Passo de Rask", "biome": "mountain-pass", "terrain": "scree", "weather": "high-wind", "light": "clear", "level": 11,
        "entry": "O caminho de mula recorta a encosta em curvas pequenas; olhar para baixo é ver o vale inteiro fingindo ser quieto.",
        "marker": "Montes de pedra empilhada marcam os trechos onde a neve costuma esconder o chão antes de esconder os viajantes.",
        "resource": "Nódulos de cobre afloram em fendas protegidas do vento, arrancados só quando a rocha concede um veio limpo.",
        "station": "Uma bigorna de passagem serve a ferraduras e lâminas; o fole é tocado por corda para poupar os dedos frios.",
        "threat": "Um corvo de carga desce sobre provisões mal amarradas e aprende rápido a voltar por mais.",
        "exit": "A trilha perde luz ao entrar nas bocas de mina que sustentam a Veia Rubra.",
        "lore": "Rask era um guia que nunca aceitou pagamento adiantado; a última marca de pedra foi empilhada por ele de dentro da nevasca.",
        "mat1": ("minério de cobre", "metal", {"damage": 1}, "Minério bruto de veios altos, rico em cobre e pobre em pressa."),
        "mat2": ("sal de montanha", "mineral", {"stamina": 1}, "Sal seco encontrado entre fissuras onde a água já não chega."),
        "binder": ("carvão de altura", "fuel", "Carvão leve, guardado contra o vento na bigorna do passo."),
        "product": ("fivela de mula", "component", {"carry_bonus": 1}, "Fivela de cobre resistente a carga e mudança de clima."),
        "mob1": ("muleteiro de rask", False, "Ele escuta ferradura frouxa antes de qualquer outro som."),
        "mob2": ("corvo de carga", True, "O bico sabe abrir nó que marinheiro jurou seguro."),
    },
    {
        "name": "Mina da Veia Rubra", "biome": "mine", "terrain": "iron-tunnel", "weather": "underground", "light": "torchlit", "level": 12,
        "entry": "A galeria cheira a ferro molhado e lamparina; a rocha vermelha absorve o som das botas antes de devolvê-lo em ecos curtos.",
        "marker": "Uma linha branca no teto indica até onde a água chegou no desabamento que fechou a ala norte por duas décadas.",
        "resource": "Veios de ferro rubro atravessam a parede como nervos expostos, exigindo golpe paciente para não contaminar a carga.",
        "station": "O separador de minério usa calha e ímã; ninguém trabalha nele sem lavar as mãos primeiro.",
        "threat": "Um rato de mina rói sacos de minério e dentes de quem encurrala sua ninhada.",
        "exit": "Um túnel de serviço sobe à luz fina dos terraços de Alva Funda.",
        "lore": "A parte mais vermelha da veia é chamada de sangue da montanha, mas nenhum mineiro usa esse nome perto de um desabamento.",
        "mat1": ("ferro rubro", "metal", {"damage": 2}, "Minério ferruginoso de cor intensa, próprio para liga de ferramenta."),
        "mat2": ("pó de hematita", "reagent", {"armor_bonus": 1}, "Pó mineral separado do minério limpo e usado em têmpera."),
        "binder": ("água de calha", "reagent", "Água mineral filtrada pelo separador da mina."),
        "product": ("cunha de ferro", "tool-part", {"damage": 2}, "Cunha de ferro rubro para abrir pedra, madeira e passagem."),
        "mob1": ("mineira da veia", False, "Ela risca a parede e sabe se a montanha está cansada."),
        "mob2": ("rato de mina", True, "Olhos pequenos, dentes honestos e fome sem contrato."),
    },
    {
        "name": "Mosteiro de Alva Funda", "biome": "monastery", "terrain": "stone-terrace", "weather": "thin-cold", "light": "dawn", "level": 13,
        "entry": "Os terraços do mosteiro seguram ervas e neblina na mesma medida; sinos baixos contam o tempo em vez de anunciá-lo.",
        "marker": "No pátio, uma bacia sem água reflete estrelas mesmo de dia quando a porta da capela fica aberta.",
        "resource": "Sálvia de sino cresce entre lajes aquecidas pelo sol breve, colhida folha por folha para não quebrar o talo.",
        "station": "O herbário tem pilão de pedra, gaze limpa e prateleiras onde cada frasco traz data, estação e quem o fechou.",
        "threat": "Um penitente de capuz recolhe ervas proibidas e acusa os outros de blasfêmia antes que façam perguntas.",
        "exit": "A escadaria quebrada desce para as ruínas do aqueduto de Orsen.",
        "lore": "Os sinos soam uma vez a mais quando alguém deixa o mosteiro carregando algo que não entende.",
        "mat1": ("sálvia de sino", "herb", {"heal_power": 2}, "Erva aromática de altitude, secada à sombra para conservar o óleo."),
        "mat2": ("pétala de alva", "reagent", {"magic": 1}, "Pétala pálida usada em infusões que acalmam febre e pânico."),
        "binder": ("água benta de alva", "reagent", "Água preparada pelos monges para unguentos e cataplasmas."),
        "product": ("cataplasma de alva", "medical", {"hp_bonus": 5}, "Compressa de ervas que reduz dor depois de travessia ou combate."),
        "mob1": ("monja do herbário", False, "Ela pesa remédio e intenção na mesma balança."),
        "mob2": ("penitente de capuz", True, "A penitência dele começa sempre na bolsa dos outros."),
    },
    {
        "name": "Ruínas de Orsen", "biome": "ancient-ruins", "terrain": "aqueduct", "weather": "dripping", "light": "broken-sun", "level": 14,
        "entry": "Arcos quebrados atravessam a encosta como costelas; a água ainda escolhe alguns deles para continuar seu caminho.",
        "marker": "Um mosaico de peixes azuis permanece inteiro num trecho onde todo o resto caiu, embora ninguém se lembre de um mar tão perto.",
        "resource": "Tesselas antigas são retiradas da lama uma a uma, para que a imagem enterrada não seja vendida junto com o entulho.",
        "station": "A mesa de restauração tem pincéis, argila de encaixe e um caderno que registra cada pedaço deslocado.",
        "threat": "Um escavador de túmulos quebra lajes depressa demais e chama o estrondo de autorização histórica.",
        "exit": "Raízes grossas tomam a estrada onde a mata de Viga Negra começa a engolir o aqueduto.",
        "lore": "O mosaico mostra sete peixes nadando contra a corrente; só seis têm olho aberto quando chove.",
        "mat1": ("tessela de orsen", "ceramic", {"magic": 1}, "Fragmento de mosaico antigo, útil como pigmento, ficha ou amuleto."),
        "mat2": ("argila de junta", "mineral", {"craft_precision": 1}, "Argila fina retirada das bases úmidas do aqueduto."),
        "binder": ("cal de restauro", "reagent", "Pasta de cal reservada para encaixar sem apagar a história."),
        "product": ("selo de mosaico", "trinket", {"magic": 2}, "Pequeno selo de tessela e argila que carrega uma imagem incompleta."),
        "mob1": ("restauradora de orsen", False, "Ela sabe quais rachaduras são antigas e quais foram feitas por ganância."),
        "mob2": ("escavador de túmulos", True, "Ele chama saque de pesquisa quando há luz suficiente para ser visto."),
    },
    {
        "name": "Mata de Viga Negra", "biome": "dark-forest", "terrain": "rooted-wood", "weather": "resin-rain", "light": "green-dim", "level": 15,
        "entry": "A mata fecha a estrada sob troncos de casca escura; a resina pinga lenta e faz o ar cheirar a chuva presa.",
        "marker": "Vigas antigas, trazidas do aqueduto, foram fincadas entre raízes como se alguém tivesse tentado construir uma porta para fora da floresta.",
        "resource": "A resina de viga negra é recolhida em copos de barro, sem ferir o corte que a árvore já decidiu oferecer.",
        "station": "Um abrigo de coletores guarda panelas de redução e filtros de pano, todos escurecidos pelo mesmo verniz.",
        "threat": "Uma aranha de resina tece fios grossos entre os troncos e espera que a pressa faça o resto.",
        "exit": "O mato termina abruptamente no corte de pedra da Garganta de Teral.",
        "lore": "A floresta toma ferramentas deixadas à noite, mas devolve aquelas que alguém procura sem mentir sobre o motivo.",
        "mat1": ("resina de viga", "reagent", {"fire_resist": 1}, "Resina escura, boa para selar cabo, couro e madeira."),
        "mat2": ("casca de viga", "wood", {"armor_bonus": 1}, "Casca fibrosa usada em proteção leve e defumação."),
        "binder": ("óleo de noz", "reagent", "Óleo usado no abrigo para diluir resina sem enfraquecê-la."),
        "product": ("verniz de viga", "utility", {"water_resist": 2}, "Verniz espesso que protege equipamento contra água e sal."),
        "mob1": ("coletora de resina", False, "Ela escuta a mata antes de fazer qualquer corte."),
        "mob2": ("aranha de resina", True, "As patas deixam brilho no chão antes que os olhos a encontrem."),
    },
    {
        "name": "Garganta de Teral", "biome": "canyon", "terrain": "wind-carved", "weather": "gale", "light": "hard-sun", "level": 16,
        "entry": "Paredes de pedra apertam o caminho e devolvem o vento em rajadas que roubam palavras da boca.",
        "marker": "Círculos de corda abandonada pendem de grampos antigos; alguns ainda seguram peso, outros só seguram lembrança.",
        "resource": "Cânhamo de penhasco cresce em frestas estreitas, cortado por alpinistas que amarram a própria cintura antes de alcançar o talo.",
        "station": "Uma armação de cordoaria ocupa um nicho protegido, com roldanas que só giram quando o vento permite.",
        "threat": "Um saqueador de penhasco corta cordas de carga para ver quem volta buscar o que caiu.",
        "exit": "A garganta se abre em lagoas rasas e espelhos de sal cobertos por névoa.",
        "lore": "Teral era o nome de uma corda, não de uma pessoa; dizem que ela puxou sete pessoas de um abismo antes de arrebentar sozinha.",
        "mat1": ("cânhamo de penhasco", "fiber", {"carry_bonus": 1}, "Fibra longa e áspera, resistente ao vento e à tração."),
        "mat2": ("gancho de ferro gasto", "metal", {"craft_precision": 1}, "Ferragem recuperada de linhas de escalada antigas."),
        "binder": ("piche de corda", "reagent", "Piche de proteção para cordame exposto à chuva e vento."),
        "product": ("corda de teral", "utility", {"carry_bonus": 2}, "Corda de cânhamo tratada para travessias, carga e resgate."),
        "mob1": ("cordeiro de teral", False, "O artesão fala baixo, mas seus nós são respostas completas."),
        "mob2": ("saqueador de penhasco", True, "Ele sempre oferece ajuda depois de cortar a corda."),
    },
    {
        "name": "Salinas do Véu", "biome": "salt-marsh", "terrain": "salt-flat", "weather": "sea-fog", "light": "white-glare", "level": 17,
        "entry": "Lagoas rasas refletem um céu que mal se vê; a névoa transforma trabalhadores em sombras de sal.",
        "marker": "Paredes baixas dividem os tanques por idade da água, e cada uma traz um entalhe para uma maré que não chegou ainda.",
        "resource": "Cristais de sal do véu são raspados em placas finas, secos ao vento e guardados antes que a umidade os reclame.",
        "station": "A casa de evaporação tem grades de cobre e potes de vidro onde cada lote é provado antes de receber selo.",
        "threat": "Um contrabandista de sal troca rótulos para fazer produto comum parecer colheita de lua nova.",
        "exit": "O cheiro aberto do mar conduz a trilhas de pedra que descem para a Enseada da Vigia.",
        "lore": "Ninguém nas salinas assobia quando a névoa cobre os tanques; dizem que o som chama a maré antes da hora.",
        "mat1": ("sal de véu", "mineral", {"preservation": 2}, "Sal branco de lagoa, valorizado por pureza e secagem lenta."),
        "mat2": ("alga de névoa", "reagent", {"water_resist": 1}, "Alga clara recolhida nas paredes dos tanques ao amanhecer."),
        "binder": ("água-mãe", "reagent", "Salmoura concentrada mantida na casa de evaporação."),
        "product": ("mistura de conservação", "utility", {"preservation": 3}, "Sal e alga preparados para conservar alimento e curativo."),
        "mob1": ("salineira do véu", False, "Ela prova um cristal e sabe qual tanque mentiu."),
        "mob2": ("contrabandista de sal", True, "A bolsa dele é leve demais para o preço que cobra."),
    },
    {
        "name": "Enseada da Vigia", "biome": "rocky-coast", "terrain": "sea-cliff", "weather": "salt-wind", "light": "stormy", "level": 18,
        "entry": "A enseada se esconde entre falésias baixas, cheia de madeira de naufrágio e ondas que não batem duas vezes no mesmo lugar.",
        "marker": "A torre de vigia perdeu o telhado, mas a escada ainda aponta para um horizonte onde ninguém gosta de ficar sozinho.",
        "resource": "Conchas de pérola cinzenta são abertas na maré baixa, quando a espuma recua e revela bolsões de areia dura.",
        "station": "Uma bancada de lapidação usa pedra úmida e pano de vela para polir pérolas sem matar seu brilho frio.",
        "threat": "Um saqueador de naufrágio procura caixotes fechados e trata os mortos do mar como atraso de trabalho.",
        "exit": "O caminho sobe por degraus estreitos até a trilha seca do Observatório de Dhor.",
        "lore": "A vigia toca sino em dia limpo apenas quando um navio que não deveria existir cruza a linha das falésias.",
        "mat1": ("pérola cinzenta", "gem", {"magic": 2}, "Pérola de mar frio com brilho de nuvem antes de tempestade."),
        "mat2": ("madeira de naufrágio", "wood", {"water_resist": 1}, "Madeira salgada e resistente, recuperada sem arrancar placa de sepultura."),
        "binder": ("pó de concha", "reagent", "Pó fino usado na bancada para polir sem riscar a pérola."),
        "product": ("pingente da vigia", "trinket", {"magic": 3}, "Pingente simples que guarda uma pérola cinzenta em madeira de mar."),
        "mob1": ("vigia sem telhado", False, "Ela registra navios que ninguém no porto admite ter visto."),
        "mob2": ("saqueador de naufrágio", True, "Ele sabe o valor de um caixote, mas não o peso de um nome."),
    },
    {
        "name": "Observatório de Dhor", "biome": "observatory", "terrain": "high-stone", "weather": "dry-cold", "light": "starlit", "level": 19,
        "entry": "O observatório ocupa um platô onde o ar é fino e as estrelas parecem perto o bastante para exigir explicação.",
        "marker": "Discos de bronze gravados no piso apontam para constelações antigas, inclusive uma que não aparece mais em noite alguma.",
        "resource": "Cacos de vidro-estelar são recolhidos das lentes quebradas, separados por cor e pelo modo como seguram a luz.",
        "station": "A bancada ótica conserva pinças, pó abrasivo e uma lâmpada cuja chama não se inclina com o vento.",
        "threat": "Um colecionador de órbitas tenta arrancar placas inteiras para vendê-las a quem chama conhecimento de decoração.",
        "exit": "A escada de serviço desce por cinza escura até a borda quente da Cratera de Khar.",
        "lore": "Dhor calculou a queda de uma estrela e apagou o resultado; desde então, os astrônomos discutem se ele salvou a região ou apenas adiou a pergunta.",
        "mat1": ("vidro-estelar", "crystal", {"magic": 3}, "Fragmento de lente antiga que refrata luz em linhas muito nítidas."),
        "mat2": ("pó de meteorito", "reagent", {"fire_resist": 1, "magic": 1}, "Pó escuro guardado em frasco de vidro grosso."),
        "binder": ("resina ótica", "reagent", "Resina transparente usada para fixar lente e aro sem turvar o foco."),
        "product": ("lente de dhor", "trinket", {"magic": 4}, "Lente polida que revela linhas de luz onde outros veem apenas noite."),
        "mob1": ("astrônoma de dhor", False, "Ela prefere uma pergunta medida a uma resposta vendida."),
        "mob2": ("colecionador de órbitas", True, "Ele confunde raridade com direito de possuir."),
    },
    {
        "name": "Cratera de Khar", "biome": "volcanic", "terrain": "volcanic-ash", "weather": "sulfur-wind", "light": "ember-glow", "level": 20,
        "entry": "A cratera respira por fendas de cinza; cada expiração aquece a pedra e torna o horizonte mais vermelho por um instante.",
        "marker": "Uma coluna de basalto traz nomes riscados por expedições diferentes, e todos param antes de escrever o último espaço vazio.",
        "resource": "Obsidiana de khar é recolhida onde a lava antiga esfriou em lâminas; o brilho negro devolve rostos que não parecem exatamente certos.",
        "station": "A mesa de lapidação fica atrás de escudo de pedra, com tenazes, areia seca e um balde que nunca deve receber água demais.",
        "threat": "Um devoto de cinza carrega queimaduras antigas como títulos e tenta oferecer aos viajantes uma parte da cratera.",
        "exit": "A borda de Khar não leva adiante: ela obriga cada viajante a escolher entre retornar transformado ou não retornar.",
        "lore": "A cratera não é chamada de ferida porque arde; é chamada assim porque, em certas noites, parece lembrar quem a abriu.",
        "mat1": ("obsidiana de khar", "crystal", {"damage": 3, "magic": 1}, "Vidro vulcânico de aresta viva, instável junto a fontes de calor intenso."),
        "mat2": ("cinza de khar", "reagent", {"fire_resist": 2}, "Cinza mineral recolhida em frasco selado para não contaminar provisões."),
        "binder": ("areia vulcânica", "reagent", "Areia de lapidação mantida seca sob a proteção de pedra."),
        "product": ("lâmina de obsidiana", "weapon-part", {"damage": 5}, "Lâmina curta e precisa, que exige cuidado de quem a carrega."),
        "angra_corruption": {"amount": 12, "duration_seconds": 300, "source": "obsidiana_de_khar"},
        "mob1": ("geóloga de khar", False, "Ela anota tremores sem prometer que saberá o que eles significam."),
        "mob2": ("devoto de cinza", True, "Ele oferece revelação com uma mão e brasa com a outra."),
    },
]


def vnum(kind: str, zone: int, entity: int) -> str:
    return f"{kind}010101{zone:02d}{entity:04d}"


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def archive_legacy_world() -> None:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    for continent in ("02", "03"):
        source = WORLD / "01" / continent
        target = ARCHIVE / continent
        if source.exists() and not target.exists():
            shutil.move(str(source), str(target))


def room(zone: int, index: int, name: str, description: str, exits: dict[str, str], cfg: dict) -> dict:
    return {
        "vnum": vnum("R", zone, index),
        "name": loc(name),
        "description": loc(description),
        "lore": loc(cfg["lore"]),
        "exits": exits,
        "components": {
            "Environment": {"light": cfg["light"], "weather": cfg["weather"], "terrain": cfg["terrain"]},
            "Lore": {"hint": cfg["lore"], "region": "Marca de Sarn", "continent": "Thariel"},
        },
    }


def make_zone(zone: int, cfg: dict) -> dict:
    path = f"01/01/01/{zone:02d}"
    prev_exit = vnum("R", zone - 1, 6) if zone > 2 else None
    next_entry = vnum("R", zone + 1, 1) if zone < 21 else None
    r = lambda n: vnum("R", zone, n)
    entry_exits = {"east": r(2)}
    if prev_exit:
        entry_exits["south"] = prev_exit
    rooms = {
        r(1): room(zone, 1, f"Acesso a {cfg['name']}", cfg["entry"], entry_exits, cfg),
        r(2): room(zone, 2, f"Memória de {cfg['name']}", cfg["marker"], {"west": r(1), "north": r(3), "east": r(4)}, cfg),
        r(3): room(zone, 3, f"Trabalho de {cfg['name']}", cfg["resource"], {"south": r(2), "east": r(5), "north": r(7)}, cfg),
        r(4): room(zone, 4, f"Ofício de {cfg['name']}", cfg["station"], {"west": r(2), "north": r(6)}, cfg),
        r(5): room(zone, 5, f"Margem de {cfg['name']}", cfg["threat"], {"west": r(3)}, cfg),
        r(6): room(zone, 6, f"Estrada de {cfg['name']}", cfg["exit"], ({"south": r(4), "north": next_entry, "west": r(8)} if next_entry else {"south": r(4), "west": r(8)}), cfg),
        r(7): room(zone, 7, f"Vestígio de {cfg['name']}", cfg["lore"], {"south": r(3), "east": r(8)}, cfg),
        r(8): room(zone, 8, f"Travessa de {cfg['name']}", f"Uma passagem menor liga o trabalho de {cfg['name']} à estrada principal. As marcas nas pedras e na madeira não são indicação de atalho: são registro de quem aprendeu, a custo, onde a região cobra atenção.", {"west": r(7), "east": r(6)}, cfg),
    }
    a1, a2, bind = vnum("A", zone, 1), vnum("A", zone, 2), vnum("A", zone, 3)
    n1, n2, station = vnum("N", zone, 1), vnum("N", zone, 2), vnum("N", zone, 3)
    m1, m2 = vnum("M", zone, 1), vnum("M", zone, 2)
    output, scroll = vnum("O", zone, 1), vnum("O", zone, 2)
    legacy_recipe_id, recipe_vnum = f"sarn_{zone:02d}_oficio", vnum("E", zone, 1)
    def mat(data: tuple, num: int, quality: int) -> dict:
        effects = data[2] if len(data) > 3 else {}
        flavor = data[3] if len(data) > 3 else data[2]
        return {
        "vnum": vnum("A", zone, num), "name": loc(data[0]), "name_plural": loc(data[0]),
        "category": data[1], "effects": effects, "weight": 1,
        "value": 4 + zone * 2, "is_stackable": True, "quality": quality,
        "origin": {"world": "Aetherion", "continent": "Thariel", "region": "Marca de Sarn", "zone": zone},
        "tags": [f"sarn.zone.{zone:02d}", f"resource.{data[1]}"], "flavor": loc(flavor),
        }
    materials = {a1: mat(cfg["mat1"], 1, 1), a2: mat(cfg["mat2"], 2, 1), bind: mat(cfg["binder"], 3, 0)}
    station_tag = f"sarn-station-{zone:02d}"
    nodes = {
        n1: {
            "vnum": n1, "name": loc(f"fonte de {cfg['mat1'][0]}"), "description": loc(cfg["resource"]),
            "flavor": loc(cfg["lore"]), "kind": "gatherable", "resource": cfg["mat1"][0],
            "room": r(3),
            "gather": {"enabled": True, "material_vnum": a1, "material_qty_per_use": 1, "skill_required": "gather", "skill_min": 0, "level_min": max(1, zone - 1), "difficulty": min(10, 1 + zone // 2), "tool_required": None, "cooldown_ticks": 2},
            "regen_ticks": 8 + zone, "current_resource": 12, "current_resource_cap": 12,
            "aliases": [cfg["mat1"][0], "recurso", "fonte"],
        },
        n2: {
            "vnum": n2, "name": loc(f"depósito de {cfg['mat2'][0]}"), "description": loc(cfg["threat"]),
            "flavor": loc(f"Todo recurso de {cfg['name']} cobra atenção antes de render trabalho."), "kind": "gatherable", "resource": cfg["mat2"][0],
            "room": r(5),
            "gather": {"enabled": True, "material_vnum": a2, "material_qty_per_use": 1, "skill_required": "gather", "skill_min": 0, "level_min": max(1, zone - 1), "difficulty": min(10, 2 + zone // 2), "tool_required": None, "cooldown_ticks": 3},
            "regen_ticks": 10 + zone, "current_resource": 8, "current_resource_cap": 8,
            "aliases": [cfg["mat2"][0], "depósito", "material"],
        },
        station: {
            "vnum": station, "name": loc(f"estação de ofício — {cfg['name']}"), "description": loc(cfg["station"]),
            "flavor": loc("A estação não ensina o ofício; ela apenas não tolera atalho."), "kind": "station",
            "room": r(4),
            "tags": [station_tag, "sarn-craft"], "tools_provided": ["workknife"], "infinite_materials": {bind: 999},
            "aliases": ["estação", "estacao", "oficina", "bancada", cfg["name"].lower()], "current_resource": 100,
        },
    }
    if cfg.get("angra_corruption"):
        nodes[n1]["angra_corruption"] = cfg["angra_corruption"]
    mobs = {
        m1: {"vnum": m1, "name": loc(cfg["mob1"][0]), "description": loc(cfg["mob1"][2]), "aliases": cfg["mob1"][0].split(), "level": max(1, zone), "health": 35 + zone * 8, "xp": 6 + zone * 4, "aggressive": False, "is_hostile": False, "is_npc": True, "tags": ["sarn", "civilian", f"zone.{zone:02d}"]},
        m2: {"vnum": m2, "name": loc(cfg["mob2"][0]), "description": loc(cfg["mob2"][2]), "aliases": cfg["mob2"][0].split(), "level": max(1, zone + 1), "health": 40 + zone * 10, "xp": 9 + zone * 5, "aggressive": True, "is_hostile": True, "is_npc": False, "tags": ["sarn", "hostile", f"zone.{zone:02d}"]},
    }
    standard_style = {
        "id": "sarn_standard",
        "name": loc("Tradição de Sarn"),
        "aliases": ["sarn", "padrão", "padrao"],
        "effect_multipliers": {},
        "effects": {},
        "description_append": loc("A peça segue a disciplina prática das oficinas da Marca de Sarn."),
    }
    objects = {
        output: {"vnum": output, "name": loc(cfg["product"][0]), "description": loc(cfg["product"][3]), "category": cfg["product"][1], "effects": cfg["product"][2], "weight": 1, "value": 12 + zone * 5, "is_stackable": True, "tags": ["crafted", f"sarn.zone.{zone:02d}"]},
        scroll: {"vnum": scroll, "name": loc(f"caderno de ofício — {cfg['name']}"), "description": loc(f"Anotações de {cfg['name']} descrevem como transformar recursos locais em {cfg['product'][0]} sem desperdiçar material."), "category": "recipe", "is_recipe": True, "recipe_vnum": recipe_vnum, "legacy_recipe_id": legacy_recipe_id, "weight": 1, "value": 18 + zone * 4, "is_stackable": False, "tags": ["recipe", f"sarn.zone.{zone:02d}"]},
    }
    recipes = {
        recipe_vnum: {
            "id": recipe_vnum, "vnum": recipe_vnum, "legacy_ids": [legacy_recipe_id], "name": loc(cfg["product"][0]), "description_template": loc(cfg["product"][3]),
            "skill_required": "craft", "skill_min": 0, "level_min": max(1, zone - 1), "difficulty": min(10, 1 + zone // 2),
            "station_required": station_tag, "tool_required": "workknife", "effects": cfg["product"][2],
            "default_style": "sarn_standard", "styles": {"sarn_standard": standard_style},
            "ingredient_policy": {"scope": "worldwide", "matching": "category", "provenance": "metadata_only"},
            "inputs": [
                {"slot": "recurso_principal", "role": "primary", "category": cfg["mat1"][1], "qty": 1, "label_pt": f"{cfg['mat1'][1]} primário", "weight": 1.0},
                {"slot": "recurso_secundario", "role": "secondary", "category": cfg["mat2"][1], "qty": 1, "label_pt": f"{cfg['mat2'][1]} secundário", "weight": 0.5},
                {"slot": "ligante", "role": "binder", "category": cfg["binder"][1], "qty": 1, "label_pt": f"{cfg['binder'][1]} ligante", "weight": 0.25},
            ], "primary_slot": "recurso_principal", "output": {"vnum": output, "qty": 1},
            "lore": cfg["lore"],
        }
    }
    spawn_entries = [
        {"vnum": m1, "type": "mob", "rooms": [r(2)], "qty": 1, "respawn_ticks": 55},
        {"vnum": m2, "type": "mob", "rooms": [r(5)], "qty": 1, "respawn_ticks": 70},
        {"vnum": n1, "type": "node", "rooms": [r(3)], "qty": 1},
        {"vnum": station, "type": "node", "rooms": [r(4)], "qty": 1},
        {"vnum": n2, "type": "node", "rooms": [r(5)], "qty": 1},
    ]
    # Receita-modelo de arma: permanece no mesmo catálogo zonal e demonstra o
    # contrato de quantidade, categorias globais e estilos conhecidos.
    if zone == 2:
        sword, sword_scroll, elfic_style_scroll = vnum("O", zone, 3), vnum("O", zone, 4), vnum("O", zone, 5)
        sword_recipe_vnum = vnum("E", zone, 2)
        nodes[station]["tools_provided"].append("forge_hammer")
        objects[sword] = {
            "vnum": sword, "name": loc("Espada Longa de Sarn"),
            "description": loc("Uma lâmina longa feita para a guarda de estrada. A forma muda com as matérias e a escola escolhida por quem a forja."),
            "category": "weapon", "effects": {"damage": 3, "armor_penetration": 0.5},
            "weapon": {"damage_dice": "1d8", "damage_type": "slash", "speed": 5},
            "weight": 4, "value": 120, "is_stackable": False,
            "tags": ["crafted", "weapon", "sarn.zone.02", "recipe-capable"],
        }
        objects[sword_scroll] = {
            "vnum": sword_scroll, "name": loc("caderno de ferraria — espada longa"),
            "description": loc("Um caderno de ferraria descreve como equilibrar cinco barras, madeira, couro e uma gema sem transformar a lâmina em adorno."),
            "category": "recipe", "is_recipe": True, "recipe_vnum": sword_recipe_vnum,
            "legacy_recipe_id": "sarn_long_sword", "weight": 1, "value": 80,
            "is_stackable": False, "tags": ["recipe", "weapon", "sarn.zone.02"],
        }
        objects[elfic_style_scroll] = {
            "vnum": elfic_style_scroll, "name": loc("caderno de estilo — lâmina élfica"),
            "description": loc("Traços precisos revelam um estilo que alonga a intenção da lâmina em vez de apenas o seu fio."),
            "category": "craft_style", "is_craft_style": True, "craft_style_id": "elfic_longblade",
            "weight": 1, "value": 140, "is_stackable": False,
            "tags": ["craft-style", "elfic", "weapon", "sarn.zone.02"],
        }
        recipes[sword_recipe_vnum] = {
            "id": sword_recipe_vnum, "vnum": sword_recipe_vnum, "legacy_ids": ["sarn_long_sword"],
            "name": loc("Espada Longa de Sarn"),
            "name_template": loc("Espada Longa de {metal}"),
            "description_template": loc("Uma espada longa composta de cinco barras de {metal}, empunhadura de {madeira}, couro de {couro} e uma gema de {gema}."),
            "skill_required": "forge", "skill_min": 0, "level_min": 3, "difficulty": 4,
            "station_required": station_tag, "tool_required": "forge_hammer",
            "effects": {"damage": 3, "armor_penetration": 0.5},
            "ingredient_policy": {"scope": "worldwide", "matching": "category", "provenance": "metadata_only"},
            "inputs": [
                {"slot": "metal", "role": "blade", "category": "metal", "qty": 5, "label_pt": "barras de metal", "weight": 1.0},
                {"slot": "madeira", "role": "core", "category": "wood", "qty": 1, "label_pt": "madeira de empunhadura", "weight": 0.25},
                {"slot": "couro", "role": "grip", "category": "leather", "qty": 1, "label_pt": "couro de empunhadura", "weight": 0.25},
                {"slot": "gema", "role": "focus", "category": "gem", "qty": 1, "label_pt": "gema de foco", "weight": 0.5},
            ],
            "primary_slot": "metal", "output": {"vnum": sword, "qty": 1},
            "default_style": "sarn_standard",
            "styles": {
                "sarn_standard": standard_style,
                "elfic_longblade": {
                    "id": "elfic_longblade", "name": loc("Lâmina longa élfica"),
                    "aliases": ["elfica", "élfica", "elfico", "élfico", "elfic"],
                    "effect_multipliers": {"damage": 1.2, "armor_penetration": 1.15, "magic": 1.3},
                    "effects": {"accuracy": 2, "magic": 1}, "name_suffix": "élfica",
                    "description_append": loc("A escola élfica estreita a lâmina e privilegia alcance, precisão e ressonância da gema."),
                },
            },
            "lore": "A espada longa de Sarn não é uma relíquia pronta: é uma técnica aberta aos materiais de todo o mundo e às escolas que o ferreiro aprendeu a respeitar.",
        }
        city_rooms = [
            ("Portão do Dique", "Torres de pedra guardam a chegada, mas escribas oferecem água antes de pedirem nomes. É o primeiro abrigo de quem escolhe Valedouro como casa."),
            ("Praça das Convergências", "Mercadores, crianças, veteranos e mensageiros repartem a praça onde as estradas do vale parecem convergir. Avisos de contratos, funerais e preços disputam as colunas."),
            ("Câmara do Dique", "Lanternas de vidro iluminam os bancos onde a prefeitura de Valedouro responde por celeiros, patrulhas e obras diante das guildas."),
            ("Mercado das Sete Medidas", "Balanças aferidas em público recebem cargas do rio. Cada mercador sabe o preço de uma estrada segura."),
            ("Rua dos Ofícios", "Couro, madeira e metal chegam em carros estreitos. Ferramentas abertas à rua fazem da produção uma conversa diária."),
            ("Estrada Norte de Valedouro", "A estrada deixa a cidade entre torres de vigia; traz grãos, boatos e ameaças das demais zonas."),
            ("Armazéns do Rio", "Selos de cera registram origem, peso e destino. Valedouro não finge produzir tudo o que consome."),
            ("Celeiros Comuns", "Sacarias ordenadas aguardam o próximo cálculo de ração. Aqui se decide se famílias e patrulhas terão provisões."),
            ("Casa das Guildas", "Mestres de ofício debatem encomendas sob estandartes gastos; trabalho organizado vale tanto quanto uma lâmina."),
            ("Casa dos Juramentos", "Guardas, mercadores e expedicionários selam promessas diante de testemunhas. Nenhum juramento é pequeno numa cidade viva."),
            ("Caserna da Muralha", "Escudos se empilham por coorte, não por vaidade. A guarda treina para as ruas e para a horda."),
            ("Muralha Norte", "Vigias contam caravanas, clima e tropas antes que elas escolham o portão. Guerra costuma anunciar-se cedo."),
            ("Pátio dos Carroceiros", "Eixos rangem e carroceiros trocam rotas por favores. Comércio é logística antes de ser moeda."),
            ("Estalagem do Retorno", "Mapas manchados e mesas longas esperam os que voltam de zonas distantes; toda viagem precisa de um retorno."),
            ("Pouso dos Recém-chegados", "Camas simples, sopa quente e instruções claras dão aos aventureiros o primeiro teto sob as cores de Valedouro."),
            ("Santuário das Três Chamas", "Uma brasa arde pelos mortos, outra pelos viajantes e outra pelos que ainda buscam um propósito."),
            ("Bairro das Famílias", "Varais e janelas iluminadas lembram que os números do censo são pessoas. Patrulhas passam devagar."),
            ("Jardins de Água Baixa", "Canais alimentam hortas e pomares. O jardim não sustenta a cidade sozinho, mas ensina cuidado contínuo."),
            ("Doca das Amarras", "Barcos fluviais descarregam caixas marcadas por zona. Alianças têm cheiro de peixe, alcatrão e madeira."),
            ("Passagem dos Embaixadores", "Portas laterais levam às estradas regionais. Hospitalidade aqui sempre caminha ao lado de guarda visível."),
            ("Segunda Forja Comunal", "O terreno aguarda metal, madeira e reagentes. Hoje é um projeto; amanhã pode ser a resposta a uma cidade em crescimento."),
            ("Anexo dos Celeiros", "A fundação espera vigas e ferragens. Esta obra reduz o medo que transforma vizinhos em concorrentes."),
            ("Torre da Vigília Norte", "Andaimes aguardam a decisão coletiva de reforçar a defesa; a torre existe primeiro como trabalho."),
            ("Arquivo das Rotas", "Mapas, registros de carga e relatórios de patrulha contam por onde a região respira."),
            ("Rua do Cobre", "Lojas estreitas exibem dobradiças, fivelas e ferramentas de segunda vida. Toda peça aqui carrega a marca de um reparo anterior."),
            ("Beco das Penas", "Penas de escriba, sinetes quebrados e bilhetes sem remetente trocam de mão quando a multidão olha para os toldos."),
            ("Padaria das Comportas", "Carna retira pães escuros de um forno de barro. O cheiro de cevada e casca tostada atrai quem tem cobres e quem tem fome."),
            ("Pátio dos Fornos", "Carrinhos de lenha passam entre fornos comunitários; a fila se organiza por necessidade, não por sobrenome."),
            ("Taberna do Junco Seco", "Canecas marcadas por expedições esquecidas se acumulam sob vigas baixas. Notícias chegam aqui antes de alcançarem a Câmara."),
            ("Botica da Nascente", "Frascos âmbar e raízes secas ocupam prateleiras altas. Ilyon anota cada mistura como se toda cura cobrasse testemunha."),
            ("Rua dos Tingidores", "Tecidos pendem de varais sobre canaletas coloridas; o bairro sabe qual tinta denuncia uma caravana antes que ela anuncie a origem."),
            ("Casa dos Mapas", "Cartógrafos atualizam estradas com tinta, pregos e relatos de quem voltou. Mapas incompletos ficam presos à parede dos avisos."),
            ("Estação dos Mensageiros", "Cavalos descansam atrás de divisórias de madeira, enquanto mensageiros aprendem que uma carta nunca viaja sem escolher um lado."),
            ("Pórtico da Baixada", "O arco baixo conduz aos campos e bairros de margem. Um dique antigo sustenta a rua e uma multidão de apostas."),
            ("Beco das Pontas", "A rua dobra depressa entre paredes próximas. Pedras de cantos diferentes trazem as mesmas marcas de cinzel, como se compartilhassem uma frase."),
            ("Capela dos Passos Perdidos", "Viajantes deixam botas gastas e fitas de luto diante de uma imagem sem rosto. O silêncio aqui não parece vazio."),
            ("Banhos de Vapor", "Água quente corre sob lajes rachadas, e as conversas têm a cautela de quem sabe que vapor atravessa frestas."),
            ("Mercado das Ervas", "Cestos de folhas, fungos e sementes disputam sombra. Uma boa cura é vendida junto com três histórias duvidosas."),
            ("Posto da Vigília Baixa", "Uma guarita voltada para o dique observa trabalhadores, barcaças e o ponto em que a água costuma mentir."),
            ("Pátio dos Ferreiros", "Bigornas coletivas recebem martelos em turnos. A oficina pública não é bonita, mas nada nela é desperdiçado."),
            ("Escada da Vala Antiga", "Degraus úmidos descem abaixo do nível da rua. A cidade construiu uma grade aqui; alguém a abre com frequência demais."),
            ("Galeria da Vala", "Água escura passa por um canal de pedra anterior a qualquer mapa de Valedouro. O eco devolve palavras pela metade."),
            ("Câmara das Comportas Mortas", "Rodízios de bronze prendem portas seladas. Nas juntas, a água deixou depósitos que brilham quando a luz vacila."),
            ("Corredor dos Nomes Riscados", "Placas de pedra exibem nomes apagados com tanta violência que ainda parecem gritar. Uma porta sem maçaneta aguarda ao fundo."),
            ("Porta sem Fecho", "A porta é uma única laje lisa. Não possui dobradiça, chave ou trinco; apenas uma depressão onde cabe uma mão aberta."),
            ("Câmara da Água Guardada", "Noite adentro, a água sob a cidade revela um reservatório impossível. Símbolos de rotas esquecidas flutuam no teto úmido."),
            ("Mirante do Dique", "Uma escada externa alcança o alto do dique. No crepúsculo, a luz mostra quais campos receberam água demais e quais receberam promessas de menos."),
            ("Jardim da Lua Baixa", "Flores pálidas abrem entre pedras do dique apenas quando a luz é pouca. Quem colhe sem permissão costuma se perder na descida."),
        ]
        city_exits = {index: {} for index in range(1, 49)}
        def link(a: int, direction: str, b: int) -> None:
            reverse = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}[direction]
            city_exits[a][direction] = r(b)
            city_exits[b][reverse] = r(a)
        link(1, "east", 2)
        link(2, "north", 3)
        link(2, "east", 4)
        link(2, "south", 13)
        link(3, "east", 9)
        link(3, "west", 7)
        link(4, "east", 5)
        link(4, "south", 14)
        link(5, "north", 6)
        link(5, "east", 14)
        link(5, "south", 9)
        link(6, "east", 12)
        link(7, "north", 8)
        link(7, "south", 19)
        link(8, "east", 17)
        link(8, "north", 22)
        link(9, "south", 10)
        link(9, "east", 21)
        link(10, "east", 11)
        link(10, "south", 16)
        link(11, "north", 12)
        link(11, "east", 23)
        link(14, "east", 15)
        link(15, "north", 16)
        link(15, "south", 17)
        link(16, "east", 18)
        link(17, "south", 18)
        link(19, "east", 20)
        link(20, "east", 24)
        link(4, "north", 25)
        link(25, "east", 26)
        link(26, "south", 27)
        link(27, "east", 28)
        link(28, "south", 29)
        link(15, "east", 30)
        link(30, "east", 31)
        link(31, "south", 32)
        link(32, "east", 33)
        link(33, "north", 34)
        link(34, "west", 13)
        link(7, "down", 35)
        link(35, "north", 36)
        link(35, "south", 37)
        link(37, "east", 38)
        link(38, "east", 40)
        link(40, "north", 39)
        link(39, "west", 12)
        link(18, "east", 41)
        link(41, "east", 42)
        link(42, "north", 43)
        link(43, "east", 44)
        link(35, "east", 45)
        link(45, "north", 46)
        link(46, "west", 42)
        link(12, "north", 47)
        link(47, "north", 48)
        city_exits[6]["north"] = next_entry
        rooms = {r(index): room(zone, index, name, description, city_exits[index], cfg) for index, (name, description) in enumerate(city_rooms, start=1)}
        for index, project in {21: "second_forge", 22: "granary_annex", 23: "north_watch", 24: "route_archive"}.items():
            rooms[r(index)]["requires_project"] = project
        rooms[r(45)]["access"] = {"kind": "passphrase", "passphrase": "o vale devolve", "hint": "As pedras do Beco das Pontas repetem: ‘o vale...’"}
        rooms[r(46)]["access"] = {"time_phases": ["night"], "faction": "dawnwardens", "reputation_min": 10, "hint": "A água guardada só se revela a vigias juramentados sob a noite."}
        rooms[r(47)]["access"] = {"time_phases": ["dusk"], "hint": "A escada do dique só é visível no crepúsculo."}
        rooms[r(48)]["access"] = {"time_phases": ["night", "dawn"], "civic_policy": "granary_annex", "hint": "As flores pálidas aceitam lua ou primeira luz quando a Câmara escolhe proteger as reservas."}
        nodes[n1].update({"name": loc("registro de entregas da Cidadela"), "description": loc("Escribas registram recursos entregues, incluindo a zona de origem."), "room": r(7), "kind": "gatherable", "gather": {"enabled": False}, "aliases": ["entregas", "registro", "armazem"]})
        nodes[n2].update({"name": loc("quadro de obras públicas"), "description": loc("A prefeitura publica projetos, insumos exigidos e progresso para que os cidadãos acompanhem o que a cidade constrói."), "room": r(3), "kind": "civic_board", "gather": {"enabled": False}, "aliases": ["obras", "projetos", "quadro"]})
        nodes[station].update({"name": loc("forja da guarda"), "description": loc("Martelos partilhados atendem guarda e cidadãos; defesa também é infraestrutura."), "room": r(5), "tools_provided": ["workknife", "forge_hammer"], "tags": [station_tag, "sarn-craft", "citadel-forge"]})
        bakery, alchemy, tavern, temple = vnum("N", zone, 4), vnum("N", zone, 5), vnum("N", zone, 6), vnum("N", zone, 7)
        nodes.update({
            bakery: {"vnum": bakery, "name": loc("forno das comportas"), "description": loc("O pão de cevada é assado em lotes públicos; a lista de espera revela a saúde do vale."), "room": r(27), "kind": "station", "tags": ["valedouro-bakery", "food-service"], "tools_provided": ["workknife"], "aliases": ["padeiro", "padaria", "forno"]},
            alchemy: {"vnum": alchemy, "name": loc("bancada da nascente"), "description": loc("A bancada de Ilyon mede cada gota contra uma página de observações."), "room": r(30), "kind": "station", "tags": ["valedouro-alchemy", "alchemy-service"], "tools_provided": ["workknife"], "aliases": ["alquimista", "botica", "bancada"]},
            tavern: {"vnum": tavern, "name": loc("quadro de rumores"), "description": loc("Rumores confiáveis custam uma caneca; os perigosos, uma pergunta bem feita."), "room": r(29), "kind": "civic_board", "gather": {"enabled": False}, "aliases": ["rumores", "taberna", "quadro"]},
            temple: {"vnum": temple, "name": loc("braseiro dos retornos"), "description": loc("Três chamas recebem os nomes de mortos, viajantes e pessoas que ainda procuram caminho."), "room": r(16), "kind": "civic_board", "gather": {"enabled": False}, "aliases": ["templo", "braseiro", "chamas"]},
        })
        civic_npcs = [
            (3, "Livia Marro, prefeita de Valedouro", "A prefeita escuta como quem soma dívidas: com atenção, mas sem prometer que todas cabem no mesmo orçamento.", 3, ["alpha", "mayor", "civic"]),
            (4, "Orsino das Balanças", "O mestre do mercado sabe quando uma caravana atrasada é acidente e quando é recado político.", 4, ["alpha", "market", "merchant"]),
            (5, "Maela Ferralta", "A líder das guildas traz cicatrizes de forja e a paciência de quem já viu uma obra morrer por falta de um prego.", 9, ["alpha", "guild", "artisan"]),
            (6, "Capitão Varo", "O capitão conhece cada guarda e quantas coortes podem marchar sem deixar a muralha vazia.", 11, ["alpha", "guard", "commander"]),
            (7, "Iria, escriba dos celeiros", "Ela confere selo, peso e origem antes de deixar qualquer saco cruzar os armazéns.", 7, ["civilian", "logistics"]),
            (8, "Tomas do Retorno", "O estalajadeiro repete apenas as notícias que ajudam alguém a chegar vivo em casa.", 14, ["civilian", "innkeeper"]),
            (9, "Nessa das Amarras", "A barqueira calcula correnteza, escolta e preço com o mesmo olhar desconfiado.", 19, ["civilian", "trader"]),
            (10, "Patrulheira Sera", "Sera prefere perguntas a prisões e memória a boatos.", 17, ["guard", "patrol"]),
            (11, "Irmão Cael", "O guardião não oferece absolvição barata, mas sempre oferece uma chama aos que retornam.", 16, ["civilian", "faith"]),
            (12, "Davo, mestre carroceiro", "Ele distingue uma roda ruim de uma rota ruim; diz que ambas custam vidas se ignoradas.", 13, ["civilian", "caravan"]),
            (13, "Carna Varela, padeira", "Carna assa primeiro para quem trabalha no dique e depois para quem sabe pedir sem mentir.", 27, ["civilian", "baker", "food"]),
            (14, "Ilyon Merê, alquimista", "Ilyon não chama uma mistura de milagre até que ela sobreviva a três pacientes e uma enchente.", 30, ["civilian", "alchemist", "healer"]),
            (15, "Sálvia do Junco, taberneira", "Ela guarda nomes em copos vazios e só os devolve quando alguém precisa reconhecer uma voz.", 29, ["civilian", "innkeeper", "trader"]),
            (16, "Lopo, arquivista da Baixada", "Lopo trata mapas como testemunhas: todos omitem alguma coisa, mas nenhum mente sozinho.", 32, ["civilian", "scholar", "logistics"]),
            (17, "Eça Risco, mensageira", "Eça leva cartas depressa, mas nunca sem uma cópia escondida em outra rota.", 33, ["civilian", "messenger"]),
            (18, "Breno da Vigília", "Breno conta água, gente e flechas antes de declarar que um turno está tranquilo.", 39, ["guard", "patrol"]),
        ]
        for number, name, description, home_index, roles in civic_npcs:
            mob_vnum = vnum("M", zone, number)
            mobs[mob_vnum] = {"vnum": mob_vnum, "name": loc(name), "description": loc(description), "aliases": name.lower().replace(",", "").split(), "level": 3 if "alpha" in roles else 2, "health": 74 if "alpha" in roles else 46, "xp": 0, "aggressive": False, "is_hostile": False, "is_npc": True, "home_room": r(home_index), "civic_role": roles, "agenda": {"day": [r(home_index), r(2), r(4) if "market" in roles else r(3)], "night": [r(home_index), r(14) if "civilian" in roles else r(11)]}, "tags": ["sarn", "citadel", f"zone.{zone:02d}", *roles]}
        spawn_entries = [{"vnum": mob_vnum, "type": "mob", "rooms": [mob["home_room"]], "qty": 1, "respawn_ticks": 40} for mob_vnum, mob in mobs.items() if "citadel" in mob.get("tags", [])] + [{"vnum": n1, "type": "node", "rooms": [r(7)], "qty": 1}, {"vnum": n2, "type": "node", "rooms": [r(3)], "qty": 1}, {"vnum": station, "type": "node", "rooms": [r(5)], "qty": 1}, {"vnum": bakery, "type": "node", "rooms": [r(27)], "qty": 1}, {"vnum": alchemy, "type": "node", "rooms": [r(30)], "qty": 1}, {"vnum": tavern, "type": "node", "rooms": [r(29)], "qty": 1}, {"vnum": temple, "type": "node", "rooms": [r(16)], "qty": 1}]
    root = WORLD / "01" / "01" / "01" / f"{zone:02d}"
    zone_name = "Valedouro" if zone == 2 else cfg["name"]
    write_json(root / "zone.json", {"zone_path": path, "zone_name": loc(zone_name), "zone_description": loc(cfg["lore"]), "region": "Marca de Sarn", "microclimate": cfg["biome"], "spawn_rules": {"respawn_check_interval_seconds": 60, "max_entities_per_room": 10}, "spawn": spawn_entries})
    write_json(root / "rooms.json", {"zone_path": path, "zone_name": loc(zone_name), "rooms": rooms})
    write_json(root / "materials.json", {"zone_path": path, "zone_name": loc(zone_name), "materials": materials})
    write_json(root / "nodes.json", {"zone_path": path, "zone_name": loc(zone_name), "nodes": nodes})
    write_json(root / "mobs.json", {"zone_path": path, "zone_name": loc(zone_name), "mobs": mobs})
    write_json(root / "objects.json", {"zone_path": path, "zone_name": loc(zone_name), "objects": objects})
    write_json(root / "recipes.json", {"zone_path": path, "zone_name": loc(zone_name), "recipes": recipes})
    return {"id": zone - 1, "path": path, "vnum_base": f"010101{zone:02d}", "name": zone_name, "biome": cfg["biome"], "entry": r(1), "exit": r(6), "region": "Marca de Sarn", "continent": "Thariel"}


def main() -> None:
    if len(ZONES) != 20:
        raise ValueError("O arco inaugural deve conter exatamente vinte zonas públicas.")
    archive_legacy_world()
    manifests = [make_zone(index + 2, cfg) for index, cfg in enumerate(ZONES)]
    write_json(WORLD / "world_manifest.json", {"version": 2, "world": {"id": "01", "name": "Aetherion", "systems": ["time", "seasons"]}, "continents": [{"id": "01", "name": "Thariel", "season_profile": "coast-to-highland"}], "regions": [{"id": "01", "continent": "01", "name": "Marca de Sarn", "macroclimate": "river-valley-coast-highland"}], "limbo": "01/01/01/01", "zones": manifests})
    print(f"Reconstruídas {len(manifests)} zonas em {WORLD / '01' / '01' / '01'}")


if __name__ == "__main__":
    main()
