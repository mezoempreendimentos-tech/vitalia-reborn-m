# Omphália — contrato de cidade viva

> **Omphália**, o Umbigo do Mundo, é a primeira cidade depois do Limbo e a casa inicial dos personagens. Ela não é um cenário estático: habitantes, recursos, obras e decisões evoluem enquanto o servidor local está em execução. O identificador técnico histórico `citadel` permanece no motor e no caminho de estado para preservar compatibilidade.

## Identidade territorial

Omphália ocupa a zona `01/01/01/02`, antes nomeada apenas **Portão de Brasa**. Seu ponto de retorno é o **Portão do Eixo**; a escala territorial permanece canônica: `01` mundo, `01` continente, `01` região e `02` zona.

| Elemento | Identificador | Papel |
| --- | --- | --- |
| Zona urbana | `01/01/01/02` | Omphália, base dos personagens e centro regional da Marca de Sarn. |
| Ponto de retorno | `R010101020001` | Portão do Eixo; reaparecimento e chegada de caravanas. |
| Estado vivo | `engine/live/citadel/sarn.json` | Estoques, população, lideranças, obras, instalações, relações, rotinas e relógio cívico. |
| Motor | `citadel` | Decisões cívicas, mercado, obras, defesa, diplomacia, respostas a evento e recuperação offline. |

## Ritmo e recuperação local

O mundo usa ticks de três segundos. O motor `citadel` processa consumo, rotas, preços, obras, defesa e eleições em pulsos leves. A simulação é deliberadamente **agregada**: uma horda representa coortes, e trabalhadores em trânsito representam capacidade, não milhares de entidades individuais no event loop.

O estado persiste `last_processed_at` e `last_world_tick`. Ao iniciar, o motor calcula ciclos integrais transcorridos, reaplica-os com limite de segurança e registra a recuperação. Assim, desligar o notebook pausa o processo sem apagar fome, estoque, obras ou mandatos; quando o núcleo é reiniciado, a cidade alcança o período offline de forma determinística.

## Cidadãos, Alphas e auditoria de contratos reutilizados

Os doze NPCs cívicos preservam papel, agenda e liderança por VNUM. O motor Citadel cria prioridades sociais e estado agregado; os motores já existentes continuam donos dos seus domínios. A tabela é a auditoria de fronteiras e reaproveitamento verificada nesta release.

| Contrato reutilizado | Responsabilidade em Omphália | Limite explícito |
| --- | --- | --- |
| Athena | Patrulha e intenção individual de guardas; caçadores e combate de NPCs. | Citadel não move tropas individuais nem resolve combate pessoal. |
| Interactions | Nós da forja, quadro de obras e registro de entregas nas salas urbanas. | A elegibilidade de obra vem do estado cívico, não do nó. |
| Midas | Cotações locais orientadas pela escassez calculada pela cidade. | Citadel não cria moeda nem substitui a carteira do jogador. |
| Týr | Juramentos, reputação e legitimidade de instituições. | Eleição Alpha não reescreve a reputação individual. |
| Moiras | Contratos e progresso que jogadores podem concluir na cidade ou nas rotas. | Citadel não completa quests automaticamente. |

Eleições não são sorteio puro. O Fórum calcula candidatos por moral, escassez, comércio, estoque e prontidão. A prefeita decide a prioridade de obra; Orsino regula o mercado; Maela organiza os ofícios; Capitão Varo responde a incidentes urbanos. A cada ciclo online, suas agendas públicas renovam patrulha, revisão de rotas e distribuição de encomendas; eventos `resource_delivered`, `attack`, `death` e `quest_completed` geram resposta cívica persistida e telemetria.

## Logística e economia urbana

Recursos são categorizados para não prender a cidade a uma única zona. Cada entrega conserva origem, mas o estoque municipal agrupa o necessário para consumo e construção.

| Necessidade | Categorias aceitas | Uso |
| --- | --- | --- |
| Alimentação | `food`, `grain`, `fruit` | Consumo do povo, moral e reservas de cerco. |
| Construção | `wood`, `mineral`, `metal`, `fiber` | Muralhas, oficinas, pontes e moradias. |
| Defesa | `metal`, `leather`, `wood`, `gem` | Armas, armaduras, sinalização e estandartes. |
| Ofício | Qualquer slot da receita | Mercado, produção de itens e contratos de guilda. |

Cada amanhecer urbano consome alimento proporcional à população, registra remessas aliadas e recalcula escassez. A economia não cria materiais do nada: caravanas e contribuições usam origem explícita. O comando `cidade entregar <VNUM> [qtd]` é a entrada textual do jogador para esse fluxo.

## Obras, salas e serviços

Cada sala física possui VNUM canônico desde a geração do mapa. Uma obra não inventa uma sala em runtime: ela muda a disponibilidade de uma fundação previamente declarada. O `RoomLoader` consulta o estado vivo e filtra saídas para salas com `requires_project`; o comando de movimento bloqueia o acesso até a conclusão. A transição é, portanto, jogável, testável e compatível com cartografia, quests e conexões bidirecionais.

| Projeto | Sala / serviço liberado | Resultado cívico |
| --- | --- | --- |
| Segunda forja comunal | `R010101020021` / `forja_comunal` | Amplia a infraestrutura de produção. |
| Anexo dos celeiros | `R010101020022` / `reserva_de_graos` | Aumenta a capacidade de reserva alimentar. |
| Torre da Vigília Norte | `R010101020023` / `vigia_norte` | Formaliza a resposta defensiva regional. |
| Arquivo das Rotas | `R010101020024` / `mapas_de_caravana` | Consolida inteligência de rotas e caravanas. |

## Diplomacia, comércio e guerra

Relações regionais registram confiança, comércio e tensão. Tratados criam remessas categorizadas e moderam a escassez; uma relação hostil pode mobilizar uma **horda agregada**. Apenas encontros próximos a jogadores se materializam como combate; o restante é resolvido por força, terreno, logística e decisões dos Alphas.

## Interface, eventos e invariantes

O terminal expõe `cidade [status|recursos|lideres|obras|governo|rotas|entregar <VNUM> [qtd]]`. O frame OSC `AET_STATUS` inclui `systems.citadel`, e a aba **Cidadela** do cliente apresenta população, governo, estoques, obras, fronteiras e campanha. O smoke multiplayer confirma tanto o comando quanto a telemetria; a regressão Python confirma resposta a eventos, rotinas, recuperação offline e bloqueio/desbloqueio real de salas.

1. O motor nunca cria materiais, moeda, salas ou tropas sem registrar fonte, custo ou capacidade.
2. Toda alteração de estado usa escrita atômica em `engine/live/citadel/sarn.json`.
3. A recuperação offline é limitada e registra resumo, evitando uma cascata interminável após meses sem execução.
4. Athena continua dono de movimento e combate individual; Citadel decide prioridades sociais e agrega populações grandes.
5. Os dados são determinísticos para o mesmo estado, tick e decisões; aleatoriedade futura deve partir de semente persistida.
