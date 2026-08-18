# Omphália — contrato de cidade viva

> **Valedouro**, a cidade do dique, é a primeira cidade depois do Limbo e a casa inicial dos personagens. Ela não é um cenário estático: habitantes, recursos, obras e decisões evoluem enquanto o servidor local está em execução. O identificador técnico histórico `citadel` permanece no motor e no caminho de estado para preservar compatibilidade.

## Identidade territorial

Valedouro ocupa a zona `01/01/01/02`, antes nomeada apenas **Portão de Brasa**. Seu ponto de retorno é o **Portão do Dique**; a escala territorial permanece canônica: `01` mundo, `01` continente, `01` região e `02` zona.

| Elemento | Identificador | Papel |
| --- | --- | --- |
| Zona urbana | `01/01/01/02` | Valedouro, base dos personagens e centro regional da Marca de Sarn. |
| Ponto de retorno | `R010101020001` | Portão do Dique; reaparecimento e chegada de caravanas. |
| Estado vivo | `engine/live/citadel/sarn.json` | Estoques, população, lideranças, obras, instalações, relações, rotinas e relógio cívico. |
| Motor | `citadel` | Decisões cívicas, mercado, obras, defesa, diplomacia, respostas a evento e recuperação offline. |

## Ritmo e recuperação local

O mundo usa ticks de três segundos. O motor `citadel` processa consumo, rotas, preços, obras, defesa e eleições em pulsos leves. A simulação é deliberadamente **agregada**: uma horda representa coortes, e trabalhadores em trânsito representam capacidade, não milhares de entidades individuais no event loop.

O estado persiste `last_processed_at` e `last_world_tick`. Ao iniciar, o motor calcula ciclos integrais transcorridos, reaplica-os com limite de segurança e registra a recuperação. Assim, desligar o notebook pausa o processo sem apagar fome, estoque, obras ou mandatos; quando o núcleo é reiniciado, a cidade alcança o período offline de forma determinística.

## Cidadãos, Alphas e auditoria de contratos reutilizados

Os doze NPCs cívicos preservam papel, agenda e liderança por VNUM. O motor Citadel cria prioridades sociais e estado agregado; os motores já existentes continuam donos dos seus domínios. A tabela é a auditoria de fronteiras e reaproveitamento verificada nesta release.

| Contrato reutilizado | Responsabilidade em Valedouro | Limite explícito |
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

## Distritos, serviços e segredos

Valedouro possui 48 salas declaradas e conectadas de forma bidirecional. O núcleo público atravessa Portão do Dique, Praça das Convergências, Câmara do Dique, Mercado das Medidas, Rua dos Ofícios, Casa das Guildas, Casa dos Juramentos, Caserna, muralha, celeiros, docas, hospedaria, templo e bairro baixo. A expansão acrescenta pátio de ferreiros, botica, padaria, feira de ervas, alfaiataria, tribunal, biblioteca de mapas, banhos, scriptorium, casa de penhores e os caminhos da Vala Antiga.

| Rota ou sala | Condição declarativa | Descoberta e uso |
| --- | --- | --- |
| Porta sem Fecho / `R010101020045` | Frase `a água recorda o nome` via `sussurrar`. | O acesso abre a trilha subterrânea depois da Câmara das Comportas Mortas. |
| Câmara da Água Guardada / `R010101020046` | Fase `night` de Kairós e reputação `10` com os Guardiões da Aurora. | Revela mapas afogados e eventos de rota sob a cidade a quem serviu a vigília. |
| Mirante do Dique / `R010101020047` | Fase `dusk`. | Exibe presságios e oportunidades nas regiões ligadas por caravana. |
| Jardim da Lua Baixa / `R010101020048` | Fase `dawn` ou `night` e política cívica `granary_annex`. | Permite coleta futura de flora rara e encontros de culto quando a Câmara protege as reservas. |

O `RoomLoader` é a única autoridade de disponibilidade. Ele combina obras concluídas, o conjunto de senhas desbloqueadas na sessão, reputação persistida por Týr, política persistida por Citadel e a fase fornecida por Kairós. Os comandos `olhar`, movimento e fuga consultam o mesmo contrato; assim, nenhum caminho de navegação contorna uma condição ou revela uma senha em claro.

## Diplomacia, comércio e guerra

Relações regionais registram confiança, comércio e tensão. Tratados criam remessas categorizadas e moderam a escassez; uma relação hostil pode mobilizar uma **horda agregada**. Apenas encontros próximos a jogadores se materializam como combate; o restante é resolvido por força, terreno, logística e decisões dos Alphas.

## Interface, eventos e invariantes

O terminal expõe `cidade [status|recursos|lideres|obras|governo|rotas|entregar <VNUM> [qtd]]` e `sussurrar <frase>` para segredos locais. O frame OSC `AET_STATUS` inclui `systems.citadel`, e a aba **Cidadela** do cliente apresenta população, governo, estoques, obras, fronteiras e campanha. O smoke multiplayer confirma tanto o comando quanto a telemetria; as 30 regressões Python confirmam resposta a eventos, rotinas, recuperação offline, bloqueio/desbloqueio real de salas, senha e horário.

1. O motor nunca cria materiais, moeda, salas ou tropas sem registrar fonte, custo ou capacidade.
2. Toda alteração de estado usa escrita atômica em `engine/live/citadel/sarn.json`.
3. A recuperação offline é limitada e registra resumo, evitando uma cascata interminável após meses sem execução.
4. Athena continua dono de movimento e combate individual; Citadel decide prioridades sociais e agrega populações grandes.
5. Os dados são determinísticos para o mesmo estado, tick e decisões; aleatoriedade futura deve partir de semente persistida.
