# Auditoria de motores — 18 de agosto de 2026

> **Conclusão executiva:** não há motor "previsto" que esteja ausente do catálogo atual: os **15 motores** definidos em `src/yggdrasil/engines.toml` possuem pacote em `src/engines/` e são carregáveis pelo host. Há, contudo, cinco motores com cobertura direta insuficiente ou com partes explicitamente incompletas no próprio código. O principal risco não é ausência de pacote; é a diferença entre um contrato básico existente e um sistema de gameplay integral.

## Método e limites

A auditoria comparou o manifesto de carregamento, pacotes de implementação, arquitetura, matriz de cobertura e a única suíte automatizada do núcleo, `engine/tests/test_world_expansion.py`. Para cada motor, foram verificados os métodos de ciclo (`on_start`, `on_tick`, `on_event`, `on_stop`), a presença de operações de domínio e a importação direta pela regressão.

O resultado **não substitui** teste de carga, revisão de economia em produção local, nem playtest humano. "Cobertura direta" significa que o motor é instanciado ou exercitado explicitamente na suíte atual; uma funcionalidade pode estar ativa por integração indireta e ainda precisar de teste próprio.

## Inventário canônico

| Motor | Manifesto | Pacote | Situação de auditoria | Evidência e lacuna principal |
| --- | --- | --- | --- | --- |
| **Tláloc** | Sim | Sim | **Parcial — prioridade alta** | Seleciona clima sazonal/lunar, mas escreve `Environment.weather` somente na `room_vnum` configurada; não possui teste direto nem propagação zonal comprovada. |
| **Ares** | Sim | Sim | **Implementado — cobertura direta** | Combate, mitigação, efeitos e dano de Hécate aparecem na regressão. Falta suite focada de cenários longos de combate, não um motor ausente. |
| **Izanami** | Sim | Sim | **Parcial — prioridade alta** | Morte, cadáver, alma, fantasma e auto-ressurreição existem; o próprio cabeçalho declara julgamento, ressurreição por ritual, morte permanente e Limbo como futuro. Sem teste direto. |
| **Interactions** | Sim | Sim | **Parcial — prioridade alta** | Carrega nós, consumo e modificadores ambientais; não há teste direto para coleta, exaustão, regeneração ou efeitos de clima por nó. |
| **Angra** | Sim | Sim | **Implementado — cobertura direta** | Corrupção, coleta, fabricação, receitas, estilos e qualidade estão exercitados; a qualidade Divina depende de fila administrativa por desenho. |
| **Hermes** | Sim | Sim | **Parcial — prioridade média** | Canais, compreensão, garbling e registro de sessão existem; não há teste direto de chat, idioma, privacidade de canal ou reconexão. |
| **Hécate** | Sim | Sim | **Implementado — cobertura direta** | Custo, recarga, dano, resistência, silêncio e influência lunar são exercitados. Falta matriz combinatória de magias, não contrato faltante. |
| **Jörð** | Sim | Sim | **Implementado — cobertura direta** | Biomas, reações, luas, estações e calendário persistente são publicados ao mundo. A nova taxonomia cósmica possui regressão. |
| **Kairós** | Sim | Sim | **Implementado — cobertura direta** | Fases temporais e transições são consumidas por passagens e calendário; cobertura é integrada a segredos e estado temporal. |
| **Midas** | Sim | Sim | **Parcial — prioridade média** | Carteira, crédito, débito, cotação e persistência existem; `on_tick` é vazio e a economia de jogador não tem teste de transação, loja ou integração direta com o mercado de Valedouro. |
| **Moiras** | Sim | Sim | **Parcial — prioridade média** | Aceite, objetivos orientados a evento e persistência existem; não há teste direto de ciclo completo de missão, expiração, falha e recompensa individual. |
| **Athena** | Sim | Sim | **Implementado — cobertura direta** | Intenções, patrulha, caçadores, agendas e respostas cívicas são exercitados. Falta teste de caça multizona prolongada. |
| **Týr** | Sim | Sim | **Parcial — prioridade média** | Juramento, reputação persistida e consulta de acesso existem; `on_event` é vazio, logo não há reputação comprovadamente ganha/perdida por ações de gameplay. |
| **Kali** | Sim | Sim | **Parcial — prioridade média** | Aplica e expira mutações, mas `on_event` é vazio e não há fonte de mutação orgânica ligada a combate, item, ambiente ou quest. |
| **Citadel** | Sim | Sim | **Implementado — cobertura direta** | Logística, obras, líderes, hordas, rotinas e recuperação offline têm regressões e smoke integrados. |

## Motores previstos, mas não implantados integralmente

| Prioridade | Motor / fatia ausente | Impacto | Definição de pronto |
| --- | --- | --- | --- |
| P0 | **Tláloc zonal** | O clima cósmico ainda pode afetar apenas uma sala configurada, em vez de afetar zonas, nós e rotas de maneira distribuída. | Perfil de clima por zona, propagação para salas ativas, eventos de transição e testes de coleta/movimento/visibilidade sob cada clima. |
| P0 | **Izanami v0.2+** | A morte termina em fantasma/auto-ressurreição básica; faltam escolhas significativas de pós-vida. | Ritos de ressurgimento, julgamento, Limbo, custo/perda, cadáver recuperável e regras claras para NPC versus personagem. |
| P0 | **Interactions ecológicas** | Há estado de nó, mas o ciclo completo de recurso vivo não possui prova automatizada própria. | Exaustão, regeneração, clima, solo, estação, ferramenta e drop verificados em teste de ponta a ponta. |
| P1 | **Týr reativo** | Reputação pode existir como livro-caixa sem ser consequência consistente de ações. | Mapeamento declarativo de eventos para reputação, limites anti-farm e telemetria por facção. |
| P1 | **Kali orgânico** | Mutações expiram, porém sua origem no mundo não está conectada de forma verificável. | Gatilhos por Angra, Hécate, bioma, item e Moiras; resistência, cura e feedback de UI. |
| P1 | **Midas de mercado de jogador** | Cotação e saldo não comprovam comércio jogável. | Compra, venda, estoque, impostos, recibo e consistência entre Midas e Citadel. |
| P1 | **Moiras de ciclo completo** | Aceitar objetivo não garante uma cadeia de missão acabada. | Catálogo declarativo, objetivos, falha/expiração, recompensa, reentrada e integração com contratos web. |
| P2 | **Hermes confiabilidade social** | Chat existe no motor mas carece de regressão e de contrato de moderação/auditoria. | Testes de canal, whisper, ignorar, idioma, desconexão e limites de spam. |

## Lacunas transversais

1. **Cobertura unitária concentrada.** Existe uma única suíte Python; Tláloc, Izanami, Interactions e Hermes não são importados diretamente por ela. A suíte funciona como regressão de expansão, não como substituta de testes por domínio.
2. **Eventos vazios onde deveriam produzir consequência.** `on_event` vazio em Týr e Kali é uma evidência concreta de integração ainda incompleta. Em Midas, o ciclo também está vazio; a persistência acontece ao parar.
3. **Telemetria desigual.** Calendário, Citadel, combate e qualidade chegam ao cliente, mas não há contrato consolidado de status para pós-vida, economia pessoal, missão e conversação.
4. **Mistura entre estado mundial e comportamento local.** Tláloc e Interactions precisam de um contrato zonal compartilhado para evitar que um efeito global seja representado por uma única sala.

## Ordem recomendada de implantação

1. **Tláloc zonal + Interactions ecológicas**: fechar a base ambiental sobre a qual estações, luas, coleta e economia dependem.
2. **Izanami de pós-vida**: transformar morte em gameplay coerente, antes de multiplicar o risco de combate e eventos sazonais.
3. **Týr reativo + Kali orgânico**: fazer reputação e mutação serem consequências do mundo, não apenas APIs.
4. **Midas de mercado + Moiras de ciclo completo**: fechar os loops econômicos e de objetivos que dão razão para explorar as zonas.
5. **Hermes e telemetria transversal**: endurecer socialização, observabilidade e qualidade operacional.

## Decisão de escopo

Nenhum novo motor deve ser adicionado antes de fechar os três itens P0. O manifesto atual já tem as abstrações corretas; criar um décimo sexto motor para clima zonal, ecologia ou pós-vida duplicaria responsabilidades que pertencem, respectivamente, a Tláloc, Interactions/Jörð e Izanami.
