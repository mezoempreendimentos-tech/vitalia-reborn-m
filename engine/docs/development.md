# Desenvolvimento do núcleo Aethernus

> **Última sincronização:** 2026-08-17. Este guia descreve a execução e a validação vigentes. Os números e comandos de versões anteriores pertencem ao histórico em [`architecture.md`](architecture.md).

O núcleo é um runtime Python `asyncio` sem dependências externas. Ele pode ser executado isoladamente por Telnet ou supervisionado pela camada web Node.js, que autentica o jogador e conecta o navegador ao mundo por WebSocket.

## Execução local

| Cenário | Comando | Resultado |
| --- | --- | --- |
| Núcleo isolado | `cd engine && python3 main.py` | Inicia o servidor Telnet na porta padrão `4000`. |
| Aplicação integrada | `pnpm dev` na raiz do projeto | Inicia a camada web; a bridge sobe o Python e usa a porta interna `4010`. |
| Porta alternativa isolada | `YGGDRASIL_TELNET_PORT=5000 python3 engine/main.py` | Sobrescreve a porta Telnet sem alterar o código. |

> A porta `4010` existe apenas na topologia integrada Node.js–Python. O navegador se conecta a `/api/mud` por WebSocket autenticado, e não diretamente ao Telnet.

## Validação obrigatória

Rode os comandos a partir da raiz do repositório. A suíte do núcleo verifica o mundo expandido, os motores novos, Hécate, progressão e persistência; o smoke confirma duas identidades concorrentes no mesmo mundo asyncio.

```bash
# Núcleo Python: 26 testes de regressão atuais
python3 -m unittest discover -s engine/tests -p 'test_*.py' -v

# Sessões concorrentes, Omphália, fabricação, status OSC e reconexão
python3 scripts/smoke_multiplayer.py

# Camada web e contratos cooperativos
pnpm test
pnpm check
pnpm build
```

| Alteração | Validação mínima |
| --- | --- |
| Motor, comando ou persistência Python | `unittest discover` e smoke multiplayer. |
| Protocolo de status ou bridge | Smoke multiplayer e `pnpm check`. |
| Interface, contratos ou grupos | `pnpm test`, `pnpm check` e `pnpm build`. |
| Dados do mundo | Teste Python, smoke e inspeção do `world_manifest.json`. |

## Arquitetura de execução

O catálogo em `src/yggdrasil/engines.toml` é a fonte de verdade para os 15 motores carregados. O `PlayerSession` aplica a identidade recebida no handshake web, restaura o estado por personagem, processa comandos e emite o frame `ESC]9;AET_STATUS;JSON BEL`. A bridge consome esse frame para alimentar terminal, painéis e presença.

O live state usa `src/shared/live_state.py`: as escritas são atômicas (`arquivo temporário` seguido de `os.replace`) e o caminho da personagem é derivado em `live/players/<entity>.json`. Omphália usa o mesmo contrato em `live/citadel/sarn.json`, incluindo `last_processed_at` para recuperar de modo determinístico os pulsos offline. Não escreva JSON de sessão ou da cidade diretamente fora desse helper.

## Progressão e vocações

O catálogo de heranças e vocações reside em `src/yggdrasil/heritage.py`. `src/commands/progression.py` registra `heritage`, `vocation`, `skills`, `score` e `train`. O treino respeita técnicas liberadas, aplica recarga por habilidade, concede XP e recalcula a árvore de vocação; novos nós persistem no estado vivo e reaparecem após reconexão.

## Mundo e motores

O Limbo continua reservado a ensaios. O conteúdo jogável começa em `R010101020001` (Portão do Eixo, Omphália) e percorre vinte zonas públicas, detalhadas em [`planning/world-expansion.md`](planning/world-expansion.md). A matriz de responsabilidade dos 15 motores está em [`quality/engine-coverage.md`](quality/engine-coverage.md); o contrato urbano está em [`design/cidadela-viva.md`](design/cidadela-viva.md).

## Convenções

- Mantenha motores isolados, com eventos no barramento e configuração declarada em TOML.
- Use `shared.live_state` para qualquer persistência viva do núcleo.
- Preserve VNUMs e atualize `world_manifest.json` quando alterar a malha pública.
- Adicione ou ajuste testes em `engine/tests/test_world_expansion.py` para mudanças no núcleo atual.
- Não trate a bridge como fonte de regras do mundo: ela transporta identidade, comandos e status; a validação de gameplay fica no núcleo ou no servidor protegido.

## Documentação relacionada

Leia [`architecture.md`](architecture.md) para decisões e histórico, [`quality/engine-coverage.md`](quality/engine-coverage.md) para responsabilidades de runtime, [`design/cidadela-viva.md`](design/cidadela-viva.md) para Omphália e [`../../docs/gameplay/cooperative-parties.md`](../../docs/gameplay/cooperative-parties.md) para a regra de contratos cooperativos da camada web.
