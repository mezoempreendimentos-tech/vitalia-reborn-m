# Aethernus — Expansão do Mundo Inicial

## Escopo operacional concluído

O **Limbo** (`01/01/01/01`) é preservado como uma zona exclusiva de ensaio. Ele continua disponível para smoke tests e desenvolvimento, mas não recebe ligações da rota pública e não é mais o ponto de surgimento padrão. Personagens novos começam em `R010201010001`, a Porta Calcinada.

Os VNUMs de conteúdo obedecem a `TIPO<MM><CC><RR><ZZ><NNNN>`, onde `MM` é o mundo, `CC` o continente, `RR` a região, `ZZ` a zona e `NNNN` o serial interno. As zonas públicas vivem em `data/world/01/<continente>/<região>/<zona>/`, e cada uma possui salas, manifesto de spawn, mob, node, material e objeto próprios.

| Motor | Implementação entregue |
| --- | --- |
| Kairós | Fases determinísticas do dia e eventos `time_phase` sem bloqueio do tick. |
| Midas | Carteira persistente em cobre, preços, compra e venda local vinculadas ao inventário. |
| Moiras | Catálogo de quests, aceitação, progresso dirigido por eventos e recompensa econômica. |
| Athena | Intenções assíncronas de NPC (`guard` e `patrol`) a cada intervalo de tick. |
| Týr | Reputação persistente e juramento às facções iniciais. |
| Kali | Componente de mutação com expiração dirigida pelo tick. |
| Estado vivo | Snapshot atômico de posição e componentes para a identidade persistente da personagem web. |
| Hécate | Conjuração integrada a Ares, com resolução automática de alvo hostil, dano real, DoT e salvaguardas. |
| Progressão | Heranças, vocações, treino com recarga e nós desbloqueáveis persistem por personagem. |

## Catálogo das vinte zonas públicas

| Nº | Caminho | Entrada | Zona | Bioma |
| --- | --- | --- | --- | --- |
| 01 | `01/02/01/01` | `R010201010001` | Porta Calcinada | Ruínas |
| 02 | `01/02/01/02` | `R010201020001` | Mercado das Lanternas | Urbano |
| 03 | `01/02/01/03` | `R010201030001` | Jardins de Aster | Jardim |
| 04 | `01/02/01/04` | `R010201040001` | Pedreira de Vidro | Pedreira |
| 05 | `01/02/01/05` | `R010201050001` | Pântano de Sal | Pântano |
| 06 | `01/02/02/01` | `R010202010001` | Bosque de Vellum | Floresta |
| 07 | `01/02/02/02` | `R010202020001` | Mosteiro do Sino Partido | Mosteiro |
| 08 | `01/02/02/03` | `R010202030001` | Ravina das Pontes Mortas | Ravina |
| 09 | `01/02/02/04` | `R010202040001` | Vila de Ferrugem | Industrial |
| 10 | `01/02/02/05` | `R010202050001` | Campos de Íris Cinzenta | Planícies |
| 11 | `01/03/01/01` | `R010301010001` | Estação Abandonada | Ferrovia |
| 12 | `01/03/01/02` | `R010301020001` | Catedral Submersa | Inundado |
| 13 | `01/03/01/03` | `R010301030001` | Deserto das Agulhas | Deserto |
| 14 | `01/03/01/04` | `R010301040001` | Fenda do Trovão | Tempestade |
| 15 | `01/03/01/05` | `R010301050001` | Arquivo de Osso | Catacumba |
| 16 | `01/03/02/01` | `R010302010001` | Porto de Nhal | Costa |
| 17 | `01/03/02/02` | `R010302020001` | Floresta de Cobre | Floresta metálica |
| 18 | `01/03/02/03` | `R010302030001` | Observatório de Vael | Montanha |
| 19 | `01/03/02/04` | `R010302040001` | Cripta das Marés | Costa funerária |
| 20 | `01/03/02/05` | `R010302050001` | Coroa de Khar | Vulcânico |

Cada zona contém quatro salas interligadas, um encontro, um recurso e uma relíquia local. As transições entre zonas são bidirecionais e formam uma rota contínua de oitenta salas jogáveis. O gerador `scripts/generate_world_zones.py` é idempotente; ele deve ser executado sempre que a matriz de zonas for alterada, antes de rodar os testes de integridade. A regressão atual está em `engine/tests/test_world_expansion.py`; o smoke de duas identidades em `scripts/smoke_multiplayer.py` confirma a travessia pública e o status estruturado da sessão web.
