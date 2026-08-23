# Changelog de releases

> **Escopo.** Este registro consolida os checkpoints arquiteturais recentes do Aethernus. Os rótulos abaixo são aliases documentais de release, não substituem as versões declaradas em `package.json` ou `engine/pyproject.toml`. Cada seção aponta para o commit de checkpoint que preserva o estado correspondente.

## Visão cronológica

| Release documental | Data | Checkpoint | Marco |
| --- | --- | --- | --- |
| `0.1.0-web-bridge` | 2026-08-15 | `814a1b5` | Cliente web jogável e bridge autenticada. |
| `0.2.0-world-runtime` | 2026-08-15 | `e35b9e2` | Mundo público, seis motores adicionais e estado multiplayer. |
| `0.3.0-identity-progression` | 2026-08-17 | `41a5f79` | Heranças, vocações, XP, treino e caçadores. |
| `0.4.0-character-bounties` | 2026-08-17 | `c90cf03` | Criação guiada, árvore persistente e recompensas. |
| `0.5.0-cooperative-parties` | 2026-08-17 | `1f6971d` | Círculos cooperativos e contratos compartilhados. |
| `0.5.1-documentation-structure` | 2026-08-17 | `b48d817` | Reorganização dos domínios documentais. |
| `0.5.2-core-docs-sync` | 2026-08-17 | `21e48fb` | Sincronização histórica do núcleo Python. |
| `0.6.0-combat-engines` | 2026-08-17 | `7648ac2` | Mitigação unificada, magia com contrajogo e corrupção ambiental persistente. |
| `0.7.0-sarn-world-reconstruction` | 2026-08-17 | `862ffdbb` | Cartografia VNUM, vinte zonas, economia regional e smoke reconstruídos. |
| `0.7.1-global-crafting` | 2026-08-17 | `6c240635` | Ingredientes interzonais por categoria e efeitos compostos persistidos. |
| `0.7.2-recipe-vnums-styles` | 2026-08-17 | `27f14305` | Receitas por VNUM, cobertura de objetos fabricáveis e estilos de forja. |
| `0.8.0-omphalia` | 2026-08-17 | `2ce95076` | Cidade-base viva inicial com logística, Alphas, obras e estado regional persistente. |
| `0.9.0-valedouro` | 2026-08-17 | `b7e8d830` | Rebatismo público, 48 salas, serviços urbanos e segredos por senha e Kairós. |
| `1.0.0-aetherion-regency` | 2026-08-17 | `a registrar` | Calendário cósmico, qualidade de Angra e painel administrativo de regência. |
| `1.1.0-world-ecology-afterlife` | 2026-08-18 | `a registrar` | Microclima por sala, ecologia das sete estações e pós-vida jogável. |
| `1.2.0-spiritual-legacies` | 2026-08-18 | `a registrar` | Rito declarativo de ressurreição, almas errantes persistentes e legados aplicados. |
| `1.2.1-session-position-reconciliation` | 2026-08-18 | `a registrar` | Saneamento de posição persistida e retorno seguro ao ponto inicial. |
| `1.3.0-valedouro-population-and-identity` | 2026-08-18 | `a registrar` | População recorrente, espécies e classes canônicas, e interface de jogo sem rolagem global. |
| `1.4.0-declarative-speech-commerce` | 2026-08-19 | `a registrar` | Falas por VNUM S, conversas contextuais e comércio básico declarado nos moradores de Valedouro. |
| `1.5.0-crafted-specialist-services` | 2026-08-19 | `a registrar` | Ferreiro e boticário com balcões declarativos e estoque fabricado a partir de reservas urbanas. |
| `1.6.0-artisan-logistics-orders` | 2026-08-19 | `a registrar` | Reposição rastreável por compra e caravana, produção contínua e encomendas persistentes de ofício. |
| `1.7.0-combat-corpse-dev-observability` | 2026-08-19 | `a registrar` | Dano mágico em entidades runtime, cadáveres saqueáveis, Limbo de desenvolvimento e qualidade visível de Angra. |
| `1.8.0-movement-items-limbo-trade` | 2026-08-19 | `a registrar` | Stamina, travessias declarativas, itens físicos, seleção ordinal, rota econômica do Limbo e caravana zonal. |
| `1.8.1-reciprocal-combat-corpse-limbo` | 2026-08-19 | `a registrar` | Magia hostil inicia combate bilateral, mobs deixam cadáveres consistentes e o Limbo passa a expor itens de teste no chão. |
| `1.8.2-limbo-runtime-reconciliation` | 2026-08-20 | `a registrar` | Migração de devkit persistido, respawn de mobs mortos e reinício operacional validado no Limbo. |
| `1.8.3-ground-items-corpse-examination` | 2026-08-20 | `a registrar` | Coleta e largada físicas, exame de cadáver por nome ou ID e posição de morte preservada. |
| `1.8.4-natural-corpse-loot` | 2026-08-20 | `a registrar` | Saque de cadáveres por palavras-chave naturais, sem expor identificadores internos. |
| `1.8.5-corpse-cycle-evolving-weather` | 2026-08-20 | `a registrar` | Saque integral, inspeção de conteúdo, decomposição contextual e clima de transição gradual. |
| `1.8.6-engines-reactive-and-isolated` | 2026-08-20 | `a registrar` | Týr reativo por evento com cap anti-farm; Kali orgânico com snapshot, stacking e telemetria; Moiras de ciclo completo (expira, falha, reentrada, pré-requisitos); Midas de mercado (cotação periódica, transfer com taxa, ofertas P2P, reação a Citadel); Izanami v0.2 com ritos de ressurgimento, morte permanente e recuperação de cadáver; Hermes com anti-spam por janela deslizante e ignore list. Suites dedicadas para Týr, Kali, Moiras, Midas, Interactions, Izanami, Hermes, Ares e Hécate (250+ testes, antes 60). Bug fix em `craft.py:117` (`round().is_integer()` em int). |

## `1.8.5-corpse-cycle-evolving-weather` — corpos finitos e tempo progressivo

**Saque e inspeção deixam claro o que existe no corpo.** `saquear tudo` transfere todos os itens elegíveis do cadáver escolhido, respeitando a capacidade disponível e preservando o que não couber. A forma também pode selecionar corpos repetidos, como em `saquear tudo 2.espectro`. Ao usar `examinar`, a personagem vê somente os nomes e as quantidades restantes; não há VNUM, ID runtime ou outro identificador técnico na resposta.

**Cadáveres retornam ao ciclo do mundo.** Izanami agora declara explicitamente a duração padrão de `30` ticks no manifesto. Ao vencer esse prazo, o corpo e os componentes associados são limpos, enquanto o evento `corpse_decayed` preserva apenas o contexto narrativo necessário. Jogadores presentes na mesma sala recebem a mensagem de decomposição, sem notificações remotas ou vazamento de estado interno.

**Tláloc passa a recordar o próprio tempo.** O motor persiste o estado por sala e percorre uma cadeia de adjacência climática: `clear → heat_haze → rain → fog → wind → storm → blizzard`, com ramificações para geada, neve e floração. A previsão sazonal pode mudar, mas uma sala dá somente um passo natural a cada seis ticks; céu limpo não salta diretamente para tempestade. A exceção exige um evento climático explicitamente mágico, que pode forçar o estado declarado de uma ou mais salas.

**Validação.** A suíte do núcleo aprovou **60 regressões Python**, incluindo evolução gradual, ruptura mágica declarada, decomposição com metadados de sala e o fluxo integral de examinar e saquear. O smoke multiplayer confirmou duas identidades web no mesmo mundo assíncrono. A camada web aprovou **18 testes Vitest**, a checagem TypeScript e o build de produção.

## `1.8.4-natural-corpse-loot` — saque natural de cadáveres

**O identificador interno deixa de ser parte da interface do jogador.** `olhar` passa a orientar o saque com o nome da criatura: `saquear espectro de sombra`. O comando também aceita `saquear cadáver` ou `saquear cadaver`, além das palavras-chave declaradas no blueprint do mob morto. Quando houver ocorrências repetidas, o seletor ordinal permanece disponível, como em `saquear 2.espectro`.

**Inspeção e saque compartilham a mesma gramática.** `exa cadáver` e `exa espectro` apresentam a instrução natural que pode ser usada no próprio `saquear`; o cabeçalho não expõe mais o VNUM runtime `CR...`. A identificação técnica continua exclusivamente interna à entidade de cadáver, preservando a unicidade necessária para inventário e persistência.

**Validação.** A cobertura do núcleo confirmou resolução por `cadáver` e `espectro`, ausência do identificador técnico no feedback e compatibilidade com o seletor ordinal. A suíte aprovou **58 regressões Python**, o smoke multiplayer, os **18 testes Vitest**, a checagem TypeScript e o build de produção.

## `1.8.3-ground-items-corpse-examination` — objetos manipuláveis e mortos examináveis

**O chão passa a ser uma origem de itens jogável.** `pegar` e `get` transferem uma ocorrência física do contêiner da sala ao inventário, respeitando capacidade, aliases e o seletor `2.item`. `largar` e `drop` fazem a transferência inversa. O alias de coleta foi reservado para os recursos de nós; assim, `pegar` não volta a acionar a extração de materiais por engano.

**Cadáveres são alvos de observação.** `examinar`, `exa` e os demais aliases agora reconhecem `cadáver`, `cadaver`, o nome da criatura morta — por exemplo, `exa espectro` — e o identificador apresentado em `olhar`. A resposta informa a identidade, o estado de saque e o comando exato de `saquear` aplicável ao corpo.

**A sala da morte é carregada até o pós-vida.** Ares inclui a posição da vítima no evento de morte; Izanami a prioriza ao materializar o cadáver. A busca espacial usa a posição física atual como fonte canônica, com compatibilidade para corpos legados. Desse modo, um corpo não é exibido na sala anterior ou em um metadado divergente.

**Validação.** A suíte aprovou **58 regressões Python**, incluindo o ciclo de pegar, largar e examinar cadáveres por apelido e identificador, além da posição canônica. O smoke multiplayer, os **18 testes Vitest**, a checagem TypeScript e o build de produção também foram aprovados.

## `1.8.2-limbo-runtime-reconciliation` — sessão persistida reconciliada e população restaurada

**O incidente era de estado persistido, não de geração do Limbo.** A identidade web reutilizava o arquivo vivo da personagem, que ainda continha o devkit concedido por versões anteriores. O bootstrap de sessão agora detecta esse legado uma única vez, remove somente os itens marcados como kit de desenvolvimento e grava a migração; objetos conquistados normalmente não são atingidos. O aviso de entrada também foi corrigido: ele informa apenas que faca e pergaminho estão no chão, sem anunciar um kit automático inexistente.

**A população volta depois de uma morte.** A reconciliação idempotente de sala libera a identidade do mob recém-despawnado antes de avaliar o manifesto novamente. Assim, criaturas mortas podem reaparecer no intervalo declarado sem criar duplicatas, preservando a população viva do Limbo em processos reiniciados e novas sessões.

**Estado de sessão fica fora da release.** Perfis individuais sob `engine/live/players/` e almas vivas transitórias deixam de integrar o versionamento. Isso conserva a personagem que está em execução no notebook, mas impede que uma sessão local seja embutida em checkpoints ou publicações posteriores.

**Validação operacional.** Uma sessão isolada do mesmo perfil persistido confirmou inventário vazio, faca e pergaminho no chão do Vazio e uma coletora viva na sala seguinte. O bootstrap registrou 140 mobs e dois objetos soltos. A entrega também aprovou **57 regressões Python**, smoke multiplayer, **18 testes Vitest**, checagem TypeScript e build de produção.

## `1.8.1-reciprocal-combat-corpse-limbo` — reação recíproca, corpos visíveis e Limbo limpo

**Conjurar contra uma criatura hostil passa a iniciar uma luta de verdade.** Ao receber dano mágico, Ares vincula atacante e defensor ao estado de combate bilateral. O pulso de combate passa, portanto, a dar ao alvo hostil uma oportunidade regular de retaliar, em vez de permitir dano mágico seguro sem resposta.

**Mobs mortos deixam cadáveres físicos na sala.** Izanami classifica entidades com componente `Mob` como criaturas, mesmo quando carregam componentes de personagem por outros sistemas. O cadáver conserva o inventário runtime, recebe posição na sala da morte e pode ser encontrado por `olhar` e saqueado pelos comandos já existentes. O inventário inicial de criaturas não artesãs deixou de ser reinicializado durante o spawn, preservando também o loot declarado.

**O Limbo deixa de entregar um kit automático.** Em desenvolvimento, a personagem continua surgindo no Limbo, mas pergaminho e faca agora são objetos soltos e idempotentes na primeira sala. A sala inicial mantém somente o poço; o forno pertence ao ambiente do padeiro. O espectro de sombra carrega material de sombra no cadáver e declara uma ação `skin`: com uma faca e a perícia correspondente, `esfolar espectro` transfere o yield configurado ao inventário do jogador.

**Validação.** A suíte do núcleo aprovou **55 regressões Python**, incluindo combate mágico bilateral, cadáveres de mob, itens soltos do Limbo e esfolamento funcional. O smoke multiplayer aprovou com duas identidades concorrentes. A aplicação web aprovou **18 testes Vitest**, checagem TypeScript e build de produção.

## `1.8.0-movement-items-limbo-trade` — deslocamento contido, objetos físicos e comércio do Limbo

**Deslocamento deixa de ser ilimitado.** O módulo canônico de movimento passa a consumir stamina configurável para cada saída e a recuperar esse recurso durante os pulsos de repouso. Salas podem declarar custo próprio e requisitos de travessia; os comandos `fly`, `land`, `swim`, `dive`, `surface`, `board` e `disembark` alteram o modo da personagem, enquanto a passagem em si fornece uma mensagem de bloqueio quando o requisito não está satisfeito. A fuga obedece ao mesmo custo de stamina, evitando contornar o limite por combate.

**Cidadãos ficam disponíveis onde trabalham.** Agendas de Athena agora registram intenção cívica, mas só causam deslocamento físico quando o blueprint declara explicitamente `allow_roam`. Comerciantes, artesãos e demais cidadãos permanecem nos postos por padrão, preservando os balcões de Beren e Ilyon durante uma sessão. A resposta a ataques e os caçadores continuam sendo comportamentos móveis separados. Ao entrar numa sala, o manifesto pode materializar a população ausente, porém uma entidade única já viva, morta ou deslocada nunca recebe uma cópia sufixada; cadáveres e inventários continuam preservados.

**Itens e alvos são concretos.** `drop` move uma entrada exata do inventário para o contêiner virtual `GROUND::<sala>`; `junk` a remove definitivamente. `olhar` apresenta os itens do chão e o seletor `2.alvo` passa a escolher ocorrências repetidas em criaturas, inventário e resolução de alvo de Hécate. Isso permite, por exemplo, inspecionar ou interagir com a segunda criatura de mesmo nome sem depender de nomes artificiais.

**O Limbo ganha uma pequena economia observável.** O coletor obtém frutas, vende-as fisicamente ao padeiro por cobres, e depois compra pão produzido a partir desses insumos. O ciclo é processado em quatro fases pelo novo motor `limbo_trade`, sem geração direta de mercadoria no inventário do jogador. A caravana de contrabando é uma entidade materializada com permanência configurável; Hermes encaminha a chegada e a partida como mensagens `[MUNDO]` a todas as sessões vivas da zona.

**Validação.** A entrega aprovou **52 regressões Python**, entre elas os novos casos de stamina, travessia, rota de comércio, caravana, cidadão estacionário e unicidade de spawn. O smoke multiplayer voltou a concluir o diálogo dos dois balcões com duas identidades concorrentes. A camada web aprovou **18 testes Vitest**, a checagem TypeScript e o build de produção.

## `1.7.0-combat-corpse-dev-observability` — dano verificável, corpos saqueáveis e proveniência visível

**Magia passa a atingir quem está na sala.** Hécate agora resolve o blueprint textual do alvo até a entidade viva materializada no runtime antes de emitir o evento de dano. Isso evita que Ares receba um VNUM de catálogo sem componente de vida — situação que fazia a narrativa da conjuração aparecer, mas não reduzia HP nem emitia morte. Em desenvolvimento, o terminal acrescenta linhas `[DEPURAÇÃO/HÉCATE]` para a conjuração resolvida, incluindo alvo runtime, alvos, custo e escopo; para dano aplicado, incluindo dano e vida restante; e para falhas, incluindo motivo e alvo.

**Mortes deixam algo real no chão.** Izanami extrai o inventário de qualquer criatura derrotada antes de criar seu cadáver, preservando no cadáver localizado na sala os materiais e itens declarados no blueprint de spawn. `olhar` passou a listar os cadáveres e o fluxo de itens transfere o saque ao inventário sem criar cópias. Jogadores continuam com o tratamento próprio de ressurreição; os móveis de mobs permanecem disponíveis até a decomposição normal do corpo.

**Limbo é a oficina de testes.** A bridge envia `YGGDRASIL_DEV=1` ao núcleo em desenvolvimento. Nessa condição, toda nova sessão ignora posição persistida e parte do Limbo; a regra pública de reconciliação espacial permanece inalterada. A personagem legada Kasper e seus dados vivos foram removidos novamente; a sessão autenticada retorna ao rito de criação, como verificado visualmente.

**Qualidade que pode ser lida.** O painel de inventário recebe metadados de Angra e mostra uma etiqueta cromática com qualidade, multiplicador e autoria da peça fabricada. Comum, Incomum, Raro, Épico, Lendário, Obra-prima e Divino têm tratamentos visuais distintos, enquanto a ausência de metadado continua compatível com itens antigos.

**Validação.** A suíte do núcleo passou a **48 regressões Python**, incluindo resolução de alvo runtime e saque preservado em cadáver de mob. O smoke multiplayer, **18 testes Vitest**, checagem TypeScript, build e a inspeção visual do fluxo de criação foram aprovados.

## `1.6.0-artisan-logistics-orders` — materiais em trânsito, oficinas em trabalho

**Nada surge nas prateleiras.** As rotas urbanas agora despacham compras de guilda ou caravanas contratadas apenas quando o armazém atinge seu limiar de reposição. Cada carga persistida traz origem, categoria, quantidade, custo, modo, ciclo de despacho e ciclo previsto de chegada. O tesouro paga no despacho; o estoque só aumenta ao receber a carga. Enquanto faltarem cobres ou a caravana estiver em trânsito, a cidade e seus artesãos aguardam — não há reposição espontânea.

**Oficinas contínuas, dados declarativos.** O bootstrap do mundo descobre Beren e Ilyon no manifesto e associa cada oficina à sua fala `S` e ao serviço declarado. A cada ciclo cívico, a Forja de Beren e a Botica da Nascente priorizam suas encomendas pendentes e, em seguida, recompõem o balcão até a meta configurada. Toda tentativa consome reservas pela mesma chamada de Angra usada pelos jogadores; uma falha conserva a encomenda em espera de insumos e a próxima caravana pode destravá-la.

**Encomendas recuperáveis.** Depois de abrir o balcão com `falar`, o jogador usa `encomendar <oferta>`, consulta `encomendas`, retira a peça com `retirar encomenda <EC...>` ou cancela apenas antes do início do trabalho. O preço sai da carteira e fica reservado, nunca creditado à cidade antes da retirada. A encomenda pronta referencia uma instância fabricada concreta e a entrega preserva autoria, qualidade e ingredientes. Caso o inventário esteja cheio, a peça continua guardada e pode ser retirada depois.

**Validação.** A suíte do núcleo passou a ter **46 regressões Python**, incluindo despacho, chegada material, cadência de oficina, encomenda, cancelamento, conclusão e retirada. O smoke multiplayer cobre compra nos dois balcões, encomenda temporal de forja e transferência posterior da peça reservada. A camada web continua com **18 testes Vitest**, checagem TypeScript e build de produção aprovados.

## `1.5.0-crafted-specialist-services` — oficinas que realmente trabalham

**Profissionais declarados.** Beren, o ferreiro, e Ilyon, o boticário, são moradores recorrentes vinculados às salas de ofício de Valedouro. Seus blueprints referenciam falas `S` próprias, enquanto `speeches.json` declara a oferta, o serviço, o preço e a receita a ser produzida. A Forja de Beren oferece **grampos de muralha** e a Botica da Nascente prepara **bálsamo da nascente**; comandos não contêm texto ou produto específico desses profissionais.

**Estoque não é geração.** Uma oferta marcada como artesanal não é adicionada ao jogador por VNUM. Antes de exibir o balcão, o serviço localiza a instância concreta do artesão, retira materiais das reservas persistentes de Valedouro, coloca os insumos em seu inventário e invoca o pipeline canônico de Angra com a receita e a estação apropriadas. Só a instância fabricada, com receita, ingredientes, qualidade e autoria do NPC preservados, pode ser transferida ao comprador. Falhas de fabricação devolvem materiais e reservas; sem insumos, a oferta deixa de existir.

**Validação.** A suíte passou a comprovar vínculos de Beren e Ilyon, receitas, insumos físicos, produção rastreável e transferência de instâncias fabricadas. O smoke multiplayer percorre os dois balcões, compra as duas ofertas e confirma o inventário resultante. A entrega aprovou **45 regressões Python**, smoke multiplayer, **18 testes Vitest**, checagem TypeScript e build de produção.

## `1.4.0-declarative-speech-commerce` — moradores que respondem e negociam

**Falas como conteúdo, não código.** O prefixo `S` passa a identificar *speech records* canônicos no formato `S010101<ZZ><NNNN>`. Cada entrada de `speeches.json` declara abertura, opções, aliases, respostas e, quando necessário, uma referência a serviço. Os blueprints de mob carregam somente a chave `speech`; o carregador resolve o registro pela zona em que a criatura foi definida. Assim, diálogo, texto e escolhas podem ser expandidos em dados sem inserir narrativa nos handlers de comando.

**Interação contextual.** `falar <morador> [opção]` resolve a instância presente na sala, carrega a fala indicada por seu blueprint e expõe as escolhas declaradas. Aliases e respostas de múltiplas palavras pertencem ao catálogo; o terminal não precisa conhecer previamente nomes de distritos, assuntos ou comerciantes. Guardas, moradores, artesãos, peregrinos e o mercador recorrente de Valedouro receberam falas próprias.

**Comércio local.** Um serviço `shop` declara título, ofertas, preços, estoque opcional, recompra e multiplicador de venda. Após escolher uma oferta na conversa, `loja`, `comprar` e `vender` operam apenas no contexto comercial ativo. Midas persiste saldo e estoque finito por serviço, enquanto o inventário mantém adição, remoção e reversão atômicas. A carroça de provisões disponibiliza pão, água e lamparinas sem exigir regras específicas por mercadoria no código.

**Validação.** A suíte do núcleo agora cobre o formato dos VNUMs `S`, vínculos mob→fala, ausência de texto de diálogo nos mobs e a compra pela conversa declarativa. O smoke multiplayer conduz uma personagem até o mercador, abre o balcão e compra provisões; **45 regressões Python**, smoke, **18 testes Vitest**, TypeScript e build aprovam a entrega.

## `1.3.0-valedouro-population-and-identity` — uma cidade habitada e escolhas claras

**População que pode se repetir.** Valedouro deixa de depender apenas de figuras únicas. O manifesto da zona passa a declarar quantidades e salas para guardas, moradores, comerciantes, artesãos, peregrinos, recrutas, ratos e cães de rua. O runtime materializa cada aparição como uma entidade própria, com vida, combate, cadáver e posição independentes. Assim, duas sentinelas no portão não compartilham estado, e uma cidade pode parecer habitada mesmo entre as agendas dos NPCs cívicos nomeados.

**Hostilidade situada.** Moradores, comércio, ofícios, peregrinos, guardas e recrutas são neutros. Ratos cinzentos permanecem em celeiros, ratos de esgoto nas galerias, e batedores ou arqueiros goblins apenas nas bordas e rotas externas. A oposição passa a ser um encontro local a ser lido pelo lugar, não uma característica arbitrária de cada presença urbana.

**Espécie e classe, não protótipos.** O catálogo público é composto por Humano, Elfo, Anão, Orc, Halfling, Troll e Draconiano; as classes iniciais são Mago, Clérigo, Ladrão, Guerreiro, Druida, Bardo e Ranger. Cada entrada aponta exclusivamente para perícias existentes e uma árvore de progressão concreta. Perfis legados são convertidos para alternativas válidas no carregamento, sem manter opções removidas expostas na criação, API ou filtros.

**Sessão utilizável.** Em tela larga, a sessão de jogo ocupa o viewport: terminal e barra lateral passam a ter rolagem interna independente, sem obrigar a página inteira a descer durante o jogo. A criação também foi convertida em um rito breve de três etapas — nome, espécie e classe — para que cada escolha caiba inteira no viewport. A personagem Kasper e seu estado vivo vinculado foram removidos mediante solicitação.

**Validação.** A regressão do núcleo cobre população recorrente, neutralidade civil e ameaças localizadas; o smoke multiplayer valida o novo catálogo e o contexto espacial; os testes Vitest, a checagem TypeScript e o build de produção continuam aprovados.

## `1.2.1-session-position-reconciliation` — sessão sempre em uma sala real

**Reconexão defensiva.** Ao concluir o handshake web, a sessão agora valida a sala salva contra o `RoomLoader`. Uma posição legada, removida ou inválida não é mais copiada cegamente para `current_room`: a personagem retorna ao Portão do Dique de Valedouro (`R010101020001`) e o componente `Position` recebe a mesma sala reconciliada. Isso preserva o estado da personagem sem permitir que o terminal fique sem referência espacial.

**Validação.** A regressão cobre explicitamente o VNUM legado inválido observado em sessão real e confirma a reparação simultânea de `current_room` e `component.Position.room`. A suíte do núcleo e o smoke multiplayer continuam aprovados.

## `1.2.0-spiritual-legacies` — ritos, errantes e legados ativos

**Ressurreição por catálogo.** O comando `ressuscitar` deixou de definir qualquer regra de magia. Ele procura no catálogo de efeitos de Hécate o rito com `spiritual_effect: resurrection` e encaminha a conjuração regular. Custo, alcance, sala ritualística, conhecimento, alvo e resultado continuam governados pelas mesmas entradas declarativas que definem as demais magias. Depois do `spell_cast` válido, Izanami restitui a personagem no Santuário das Três Chamas.

**Zona que continua viva.** As almas errantes possuem contratos de spawn com salas de origem, cadência de retorno e intenções distintas. Izanami processa esse retorno no próprio tick assíncrono do mundo, sem serviços paralelos, e repõe apenas as entidades espirituais vencidas. Assim, as câmaras continuam oferecendo caça sem inflar o conjunto de zonas públicas nem reusar os spawns ordinários.

**Legados que importam.** As esferas agora são consumidores reais, centralizados em uma leitura canônica: Força altera dano físico; Cura, Velocidade e Coragem alcançam cura, recarga e corrupção; Coleta, Sorte e Forja modulam coleta, raridade e qualidade; Sabedoria amplia experiência de personagem e perícia. Resistência e Éter entram na reconstrução da próxima vida, preservando a separação entre corpo morto e legado espiritual.

**Validação.** A entrega aprovou **40 regressões Python**, incluindo rito declarativo, retorno de almas e consumidores das esferas; o smoke multiplayer de duas identidades; **18 testes Vitest**; checagem TypeScript; e build de produção.

## `1.1.0-world-ecology-afterlife` — microclima, colheita e retorno

**Clima que pertence ao lugar.** Tláloc deixou de tratar Valedouro como uma única massa atmosférica. O motor classifica as salas pelos setores urbanos e escreve `Environment.weather` individualmente, preservando o clima que cabe ao dique, mercado, ofícios, muralha, docas e baixo distrito. Também publica `tlaloc.zone_weather`, mapa que Jörð consome para propagar os microclimas aos nós de Interactions.

**Ecologia sazonal real.** Interactions passou a associar cada nó à sua sala e zona, aplicando o modificador climático local e a pressão sazonal de Aetherion sem acumular modificadores entre pulsos. Fogo Verde favorece ervas, Longa Noite restringe plantas e Queda das Cinzas pressiona madeira; as sete estações continuam moduladas pelo `harvest_multiplier` canônico de Jörð.

**Pós-vida explorável.** Izanami agora leva o corpo ao Santuário das Três Chamas (`R010101020016`) e a alma ao Portal das Almas (`R010101000001`). A zona especial `01/01/01/00` inclui sete câmaras de caça e um limiar de retorno. A alma não acessa itens corporais; caçar almas errantes concede esferas persistentes, com três slots e até três graus de evolução. Os dez legados equilibrados cobrem dano, vida, éter, recarga, coleta, forja, raridade, cura, corrupção e experiência.

**Retorno e experiência web.** O retorno ocorre automaticamente no término do estado fantasma ou por `ressuscitar <nome-ou-id>` ancorado no templo. Os comandos `alma` e `esferas` expõem o legado no terminal. O frame OSC recebeu `systems.soul`; a aba **Alma** do cliente só aparece em ghost state e exibe ciclos restantes, slots, graus e bônus. A bridge continua transparente, encaminhando o novo payload JSON sem lógica adicional.

**Validação.** A entrega aprovou **37 regressões Python**, incluindo microclima, ecologia por estação, corpo, alma, esferas e retorno; o smoke multiplayer voltou a aprovar com duas identidades. A camada web aprovou **18 testes Vitest**, checagem TypeScript e build de produção.

## `1.0.0-aetherion-regency` — tempo, forja e regência

**Calendário influente.** Aetherion ganhou 13 meses de 28 dias, sete estações de 52 dias e duas luas com ciclos distintos: Vael, de 28 dias, e Dusca, de 35. Queda das Cinzas, Sol Alto, Folha Cadente, Geada Pálida, Longa Noite, Maré do Degelo e Fogo Verde compõem o ano. Jörð persiste e recupera o relógio local, publica uma fotografia canônica e evita que outros motores recalcularem o tempo por conta própria.

**Efeitos reais.** Tlaloc lê o viés climático sazonal e lunar; Hécate consome o multiplicador mágico; Angra aplica a pressão de corrupção; e Valedouro usa os modificadores de colheita e consumo. Vael cheia amplia magia; Dusca nova favorece rebrote; Dusca cheia agrava corrupção e névoa. O status OSC, o terminal e o painel de jogo mostram data, estação e duas luas.

**Qualidade e autoria.** Angra atribui Comum, Incomum, Raro, Épico e Lendário com 50%, 35%, 10%, 4,6% e 0,4%, respectivamente. Cada qualidade amplia os atributos-base da receita; Lendário aplica 2×. Obra-prima é exclusiva da forja, acontece uma única vez por receita e guarda autor mesmo quando o criador é NPC. Divino não é rolável e só nasce de concessão administrativa de evento.

**Regência protegida.** A rota `/regencia` fornece uma interface administrativa autenticada para observar e pausar motores, controlar qualidade e enfileirar premiações Divinas. O host consulta o estado persistido antes de cada tick, e a API rejeita operações sem privilégio administrativo.

**Validação.** A entrega aprovou **34 regressões Python**, incluindo calendário, recuperação, efeitos cósmicos, distribuição e aplicação de qualidade, Obra-prima, Divino e controles do host. O smoke multiplayer voltou a aprovar após validar a corrupção variável por lua; os **16 testes Vitest**, a checagem TypeScript e o build de produção também foram aprovados.

## `0.9.0-valedouro` — a cidade do dique

**Identidade e mapa.** A antiga cidade-base recebeu sua identidade pública definitiva: **Valedouro**, uma comunidade erguida sobre um dique e a Vala Antiga. A zona `01/01/01/02` cresceu de 24 para **48 salas** sem abandonar a hierarquia VNUM. Praça, câmara, guildas, templo, estalagem, padaria, botica, forja, alfaiataria, feira, tribunal, docas, banhos e vias de bairro formam uma malha jogável; o Portão do Dique permanece como retorno público.

**Segredos jogáveis.** A expansão não usa atalhos de conteúdo em runtime. Salas secretas declaram requisitos: a Porta sem Fecho exige a frase `o vale devolve`; a Câmara da Água Guardada exige noite e reputação mínima `10` com os Guardiões da Aurora; o Mirante do Dique abre ao crepúsculo; e o Jardim da Lua Baixa requer madrugada ou noite, além da política cívica de ampliar os celeiros. `RoomLoader`, movimento, fuga e `olhar` aplicam o mesmo contrato, filtrando saída, recusando acesso e preservando a descoberta no estado da sessão.

**Validação.** A bateria aprovou **30 regressões Python**, incluindo a malha de 48 salas e acessos por obra, senha, horário, reputação e decisão cívica, além do smoke multiplayer de duas identidades. A aplicação web aprovou checagem TypeScript, **16 testes Vitest** e build de produção.

## `0.8.0-omphalia` — o Umbigo do Mundo

**Cidade e simulação.** A zona pública `01/01/01/02` foi reconstruída como a cidade-base da Marca de Sarn. Sua primeira versão conectava Portão do Eixo, Praça, Fórum, Mercado, Rua dos Ofícios, instituições cívicas, bairros, docas e passagens regionais. Doze NPCs cívicos ocupam papéis de guarda, comércio, guildas, transporte, culto e governo; a prefeita Livia Marro, o mercador Orsino e a mestra Maela são candidatos e lideranças reais do estado urbano, não decoração estática.

**Estado cívico e mundo vivo.** O novo motor técnico `citadel` processa consumo de alimentos, remessas de caravanas, escassez e preço, seleção de obras, eleição de Alphas, relações regionais e mobilização de hordas agregadas. O estado da cidade reside em `engine/live/citadel/sarn.json`, com escrita atômica, relógio cívico e recuperação determinística por `last_processed_at`: o mundo evolui enquanto o servidor local está ligado e recompõe os pulsos transcorridos quando o notebook volta a executar o núcleo. Essa estratégia não exige hospedagem externa nem simula milhares de entidades individuais para representar uma campanha regional.

**Interface e operação.** O terminal recebe `cidade [status|recursos|lideres|obras|governo|rotas|entregar <VNUM> [qtd]]`; o frame `AET_STATUS` ganhou `systems.citadel`; e a aba **Cidadela** do cliente mostra população, governo, estoques, obras, fronteiras e campanha. A estação `sarn-station-02` permanece na Rua dos Ofícios (`R010101020005`), de modo que receitas do kit de vigia e da espada longa continuam fabricáveis no percurso inicial.

**Integração posterior ao núcleo urbano.** O carregador de salas agora transforma obras concluídas em acessos realmente jogáveis: as fundações de quatro serviços possuem `requires_project`, não aparecem como saída antes da conclusão e são liberadas sem criar VNUMs em runtime. Citadel também registra rotinas públicas de guarda, mercado e guildas, além de responder a entrega, ataque, morte e conclusão de quest na cidade. A documentação explicita a divisão com Athena, Interactions, Midas, Týr e Moiras.

**Validação.** A entrega aprovou **29 regressões Python**, incluindo logística, obras, eleição Alpha, horda, recuperação offline, resposta a eventos, bloqueio/desbloqueio de movimento e deslocamento/resposta de NPC cívico real; o smoke de duas identidades consulta `cidade`, confirma `systems.citadel`, fabrica na Rua dos Ofícios e preserva a concorrência do mundo `asyncio`. A camada web também aprovou **16 testes Vitest**, checagem TypeScript e build de produção.

## `0.7.2-recipe-vnums-styles` — receitas canônicas e estilos de forja

**Identidade e cobertura.** A chave canônica de uma receita agora é seu VNUM `E010101<ZZ><NNNN>`; aliases textuais permanecem apenas como compatibilidade para conteúdo existente. O carregador, o conhecimento de receitas, os pergaminhos, o comando de ofício, os eventos e a telemetria usam a identidade canônica. A regressão exige uma receita de saída para todo objeto explicitamente marcado como fabricável.

**Contrato de fabricação.** Receitas declararam slots de categoria, quantidade, peso e efeitos-base. Estilos conhecidos são selecionados depois dos materiais e podem aplicar efeitos próprios, multiplicadores por atributo, sufixo de nome e texto adicional de descrição, sem descartar as origens dos componentes. A espada longa de Sarn é o modelo replicável: pede cinco unidades de metal, madeira, couro e gema, e aceita o estilo desbloqueável `elfic_longblade`.

**Confiabilidade.** O smoke de duas identidades atravessa a coleta de Angra, a reconexão, a fabricação interzonal e a espada estilizada. O processo do núcleo não usa mais um `PIPE` sem leitor durante o smoke, evitando bloqueio do loop assíncrono pela telemetria periódica.

## `0.7.1-global-crafting` — fabricação interzonal por categoria

**Contrato econômico.** A origem de um material não bloqueia mais a fabricação. Cada receita declara categorias, quantidade e papel de seus slots — por exemplo, recurso primário, ingrediente secundário e ligante — e aceita qualquer material do mundo que satisfaça esses requisitos. A proveniência continua preservada como metadado para lore, coleta, disponibilidade e rastreio do item composto.

**Composição.** O resultado combina os efeitos-base da técnica com os efeitos dos materiais escolhidos, ponderados pelo papel de cada slot. Valores fracionários são preservados em vez de arredondados para zero, de modo que ingredientes secundários e ligantes contribuam efetivamente ao item final.

**Validação.** A regressão de Angra cobre ingredientes da mesma categoria provenientes de zonas distintas, proveniência persistida e efeitos compostos. O smoke multiplayer fabrica o kit de vigia do Portão de Brasa com recursos de outras zonas e confirma o item salvo na sessão.

## `0.7.0-sarn-world-reconstruction` — reconstrução da Marca de Sarn

**Cartografia e VNUM.** O mundo público passou a obedecer ao contrato `Mundo → Continente → Região → Zona`: as vinte zonas habitáveis ocupam `01/01/01/02` a `01/01/01/21`, sob o mundo `01`, o continente Thariel e a região Marca de Sarn. O Limbo permanece isolado em `01/01/01/01` para testes. As salas, materiais, objetos, nós, mobs, receitas e spawns receberam VNUMs correspondentes, e a sessão nasce no Portão de Brasa.

**Conteúdo e economia.** Cada zona possui oito salas ligadas de forma bidirecional, uma ecologia local, recursos, estação de ofício e uma receita regional. As descrições contêm campos `lore` curtos e contextuais em vez de explicação expositiva. Materiais têm origem rastreável, categoria econômica, tags e funções concretas; receitas usam essas categorias para aceitar ingredientes de qualquer zona, preservando a origem apenas como informação de mundo. A Cratera de Khar voltou a expor obsidiana coletável com corrupção ambiental declarativa.

**Integração e validação.** O smoke multiplayer foi refeito para a nova topologia, incluindo travessia inicial, coleta na Cratera de Khar, corrupção e reconexão. Há cobertura explícita para os carregadores de salas, nós, materiais, objetos e receitas na árvore `01/01/01/<ZZ>`. A bateria final aprovou 24 testes Python, smoke multiplayer, 15 Vitest, checagem TypeScript e build de produção.

## `0.6.0-combat-engines` — Angra, Ares e Hécate aprofundados

**Mudanças arquiteturais.** Ares passou a concentrar a resolução de dano em uma trilha auditável: armadura para dano físico, resistência elemental limitada a 80%, escudos declarativos por `absorb_dice` e lifesteal. A penalidade de corrupção de Angra reduz a resistência de forma limitada e previsível. Hécate agora bloqueia conjuração sob silêncio, aplica saves que reduzem dano e persiste efeitos que declaram modificadores, armadura, resistência e absorção.

**Gameplay e protocolo.** Angra normaliza eventos de coleta, esfolamento e forja; o veio da Coroa de Khar tornou-se coletável e aplica corrupção ambiental persistente. A sessão serializa `systems.combat` em `AET_STATUS`, incluindo estados, efeitos e a corrupção ativa, com o contrato TypeScript correspondente no servidor web.

**Validação.** As regressões cobrem mitigação, escudo, silêncio, telemetria, expiração e persistência. O smoke de duas identidades percorre as zonas públicas até a Coroa de Khar, coleta o veio, confirma a corrupção no cliente e a verifica novamente após reconectar. A entrega passou por 22 testes Python, 15 Vitest, checagem de tipos e build de produção.

## `0.5.2-core-docs-sync` — documentação do núcleo sincronizada

**Mudanças arquiteturais.** A documentação passou a descrever a topologia vigente do runtime: quatorze motores carregados por `engines.toml`, vinte zonas públicas de quatro salas e Limbo exclusivamente destinado a testes. O registro também formaliza o live state em JSON atômico, a emissão de `AET_STATUS` pela sessão Python e a divisão de responsabilidades entre o mundo `asyncio`, a bridge Node.js e a interface web.

**Operação e qualidade.** O guia de desenvolvimento agora separa a execução Telnet isolada na porta `4000` da topologia integrada, cuja bridge usa a porta interna `4010`. Os comandos de validação incluem testes web, checagem de tipos, build, regressões Python e smoke de duas identidades. O README e os índices passaram a apontar para esses documentos e para as regras cooperativas.

**Compatibilidade.** Os blocos de escopo v0.1 permanecem no histórico como contexto; seu status não deve ser lido como retrato do runtime atual. A matriz de motores e o guia de mundo são as referências operacionais para manutenção do núcleo.

## `0.5.1-documentation-structure` — domínios documentais reorganizados

**Mudanças arquiteturais.** A documentação foi dividida entre `docs/`, que cobre produto web, gameplay e validação, e `engine/docs/`, que cobre runtime Python, planejamento de mundo, qualidade e pesquisa. Índices em ambos os domínios fornecem os pontos de entrada e as referências internas usam caminhos relativos validados.

**Impacto de manutenção.** Relatórios visuais foram agrupados em `docs/validation/`; regras de produto, em `docs/gameplay/`; e decisões do núcleo permanecem junto ao código em `engine/docs/`. Essa separação reduz a mistura entre contratos web e detalhes do Yggdrasil.

## `0.5.0-cooperative-parties` — círculos cooperativos e contratos compartilhados

**Mudanças arquiteturais.** Foram adicionadas tabelas de grupos, membros e vínculos de contrato, com capacidade máxima de quatro personagens, código de ingresso, autoria de líder e sucessão de liderança quando o líder sai. A presença do grupo deriva das sessões conectadas e é exposta por procedimentos protegidos.

**Gameplay e integridade.** Um líder pode atrelar um contrato já aceito ao grupo. O resgate usa uma transição de estado protegida contra dupla conclusão e distribui o crédito aos membros elegíveis no instante da conclusão. A prova emitida por Athena continua obrigatória; a interface não pode fabricar resgates.

**Interface e validação.** A aba de grupo apresenta presença, código, integrantes, operações de entrada/saída e contratos vinculados sem interromper o terminal. Testes de rotas, persistência e concorrência cobrem duas identidades; a interface foi inspecionada em desktop e mobile. As regras completas estão em [Círculos cooperativos](gameplay/cooperative-parties.md).

## `0.4.0-character-bounties` — identidade, vocação e recompensas

**Mudanças arquiteturais.** Perfis persistentes receberam `heritage`, `vocation`, `creationComplete`, pontos e contadores de caçada. A árvore de vocação deixou de ser apenas visual: seus nós têm pré-requisitos por proficiência, são recalculados pelo comando de treino e persistem no estado vivo após reconexão.

**Gameplay.** A primeira sessão é bloqueada por uma criação guiada que escolhe nome, herança e vocação. Athena seleciona caçadores, rastreia alvos entre salas e registra provas de derrota; contratos exigem aceite prévio e prova válida antes de atualizar cobre, pontos e placar.

**Interface e validação.** Foram incorporados painéis de criação, vocação, contratos e placar. O placar filtra período, herança e vocação no servidor e no cliente. A entrega incluiu integração de banco para criação/aceite/resgate, validação concorrente de duas identidades, smoke multiplayer e inspeções responsivas.

## `0.3.0-identity-progression` — adaptação de progressão e caçadores

**Mudanças arquiteturais.** O repertório de Vitalia Reborn foi adaptado como heranças, vocações, curva de XP e treino com recarga, preservando o modelo ECS do Yggdrasil. Hécate passou a resolver alvos hostis, aplicar dano a Ares e respeitar `save_negates`.

**Gameplay.** Athena passou a usar busca em largura entre salas para que caçadores procurem alvos, evoluam após vitórias e registrem suas provas. Os comandos de personagem ganharam leitura de identidade, habilidades, pontuação e treino.

**Qualidade.** A matriz de proveniência e a cobertura de regressão foram ampliadas para mundo, motores, Hécate, herança, XP e treino.

## `0.2.0-world-runtime` — mundo público e motores ampliados

**Mudanças arquiteturais.** A malha do mundo foi expandida para vinte zonas públicas com VNUMs canônicos, biomas, recursos, mobs e ligações bidirecionais. O Limbo foi explicitamente isolado do loop principal. Kairós, Midas, Moiras, Athena, Týr e Kali foram adicionados ao catálogo de motores junto aos oito já existentes.

**Integração.** O status WebSocket passou a transportar dados de sistemas, e a execução multiplayer assíncrona foi validada com duas sessões concorrentes que compartilham um único mundo `asyncio`.

## `0.1.0-web-bridge` — base web jogável

**Mudanças arquiteturais.** A aplicação ganhou perfil de personagem por character_key e uma bridge Node.js que supervisiona o processo Python. O navegador passou a usar WebSocket autenticado para o terminal ANSI/MUDCOLOR; frames OSC atualizam status e painéis sem polling do mundo. (A integração Manus OAuth original foi removida em 2026-08-23 — Aethernus é Manus-free.)

**Experiência de jogo.** A entrega introduziu histórico, autocompletar, painel de inventário, mapa, combate, sistemas e landing page. Correções no núcleo Jordh acompanharam a integração inicial.

## Navegação e manutenção

Para arquitetura do núcleo, consulte [Documentação do núcleo](../engine/docs/README.md); para a topologia web, consulte [Experiência web](architecture/web-experience.md). Ao criar um novo marco, adicione primeiro uma linha à tabela cronológica e depois uma seção com **mudanças arquiteturais**, **impacto de gameplay/operação** e **validação**. Não use números de testes ou versões de pacote sem confirmar no commit da release.

## 1.8.6-engines-reactive-and-isolated — autonomia dos motores

**Motores deixam de ser stubs.** O pente fino autonomo de 2026-08-19/20 transformou cinco motores declarativos em sistemas completos, cada um com suíte de testes dedicada.

- **Týr reativo:** reputação vira consequência de ações. `REPUTATION_RULES` mapeia 6 tipos de evento (`attack`, `death`, `room_entered`, `gather_success`, `citadel_project_completed`, `quest_completed`) em deltas por facção. Caps diários (50 por facção, 200 global) impedem farm; penalidades não consomem cap positivo. Emite `reputation_changed`.
- **Kali orgânico:** mutações co-existem via snapshot JSON no componente `Mutation`. Catálogo `MUTATION_SOURCES` declara 5 fontes: `spell_cast`, `gather_success` em bioma contaminado, `item_used` (cursed/blessed), `death` (resíduo espiritual), `citadel_project_completed` (bênção). Stacking configurável (replace/stack/refresh). Cap de 16 simultâneas. Telemetria `mutation_applied` / `mutation_expired`.
- **Moiras de ciclo completo:** cada quest agora tem `expires_after_ticks`, `fail_on` (evento que invalida), `prerequisites`, `repeatable` e `cooldown_ticks`. `on_tick` expira quests e emite `quest_expired`; `on_event` detecta `fail_on` e marca como falha.
- **Midas de mercado:** `on_tick` recalcula cotação a cada `quote_interval_ticks` (drift determinístico via `quote_seed`, faixa 0.5–2.0); transferências com `tax_rate` configurável; ofertas P2P com TTL. Reage a `citadel_horde_mobilized` e `resource_delivered`.
- **Izanami v0.2:** catálogo declarativo `RESURRECTION_RITUALS` (4 ritos canônicos: templo, mágico, item fênix, auto). `resurrect_by_ritual` valida pré-requisitos e cooldown, cobra custo em Midas via `set_midas`, e respeita `hp_ratio` próprio. `mark_permanent_death` sela a alma; nenhum rito pode ressuscitar alvo permanente. `recover_corpse` para retorno sem magia.
- **Hermes confiabilidade social:** rate limit anti-spam por `(sender, channel)` com janela deslizante (`rate_limit_window_ticks`, `rate_limit_max_messages`). Ignore list por entidade. Emite `message_blocked` estruturado quando rate limit bloqueia. i18n: nova chave `comms.rate_limited` (PT-BR).
- **Bug fix:** `craft.py:117` chamava `rounded.is_integer()` em `int` (Python não expõe `is_integer` em int). Solução: `float(round(value, 4))` antes do teste, preservando a serialização como `int` quando o valor é exato.
- **Suites dedicadas:** `test_tyr`, `test_kali`, `test_moiras`, `test_midas`, `test_interactions`, `test_izanami`, `test_hermes`, `test_ares`, `test_hecate` quebram o monolito `test_world_expansion.py`. Conftest padroniza `sys.path` e isola `LIVE_ROOT` por sessão de teste.
- **Validação:** 310 regressões Python (era 60); smoke multiplayer aprovado. +4.184 linhas, -178 linhas, 19 arquivos modificados em 8 commits (`097dabab` a `75fc2628`).

A matriz de cobertura em `engine/docs/quality/engine-coverage.md` reflete cada motor; os contratos detalhados vivem em `engine/docs/quality/motor-audit-2026-08-18.md` e `engine/docs/quality/world-ecology-afterlife-2026-08-18.md`.

A documentação de adaptação do MUD Vitalia Reborn permanece em `engine/docs/research/vitalia-adaptation.md` e `vitalia-reference.md`: as ideias foram remodeladas para os contratos de eventos, componentes, VNUMs, persistência e comandos em português do Aethernus, sem reutilizar código, dados, texto ou identidade do Vitalia.
