# Cartografia inaugural de Aetherion

## Contrato geográfico

O namespace de mundo é autoritativo e deriva tanto o caminho em disco quanto a VNUM de cada entidade.

```text
<TIPO><MM><CC><RR><ZZ><NNNN>
```

| Nível | Código inaugural | Nome | Responsabilidade |
|---|---:|---|---|
| Mundo | `01` | Aetherion | Calendário, ciclo de estações e estados globais. |
| Continente | `01` | Thariel | Cartografia continental e contraste sazonal entre litorais, serra e interior. |
| Região | `01` | Marca de Sarn | Macroclima de vale fluvial, costa de neblina e contrafortes vulcânicos; política, comércio e história regional. |
| Zonas | `01`–`20` | Arco de Sarn | Microclima, salas, ecologia, recursos, habitantes e conflitos locais. |

Portanto, todas as áreas públicas desta primeira campanha residem em `data/world/01/01/01/<ZZ>/`. O Limbo já ocupa `01/01/01/01`; ele continua **exclusivo a testes**. As vinte zonas jogáveis usam `02` a `21`, sem consumir novos continentes ou regiões por conveniência.

## Forma regional

A Marca de Sarn é uma região de fronteira sustentada pelo rio Sarna, que desce da Serra de Khar e encontra o Mar Velado. A antiga Cidade de Sarn controla a ponte, a fundição e o cais; campos, salinas, bosques e pântanos a abastecem; a serra concentra pedreiras, minas, ruínas de vigia e a cratera vulcânica. A progressão segue a geografia, não uma lista de biomas isolados.

| Zona | Código | Área | Microclima e função | Recurso principal |
|---:|---:|---|---|---|
| 1 | `02` | Portão de Brasa | muralha urbana, fumaça seca, acesso inicial | lenha de braseiro |
| 2 | `03` | Bairro dos Caldeireiros | oficinas quentes e becos de fuligem | cobre reprocessado |
| 3 | `04` | Feira das Sete Amarras | praça mercantil coberta, ponto de receitas | fibra de linho |
| 4 | `05` | Cais de Vareta | maré fria, armazéns e barcos | peixe-curado |
| 5 | `06` | Várzea de Salgueiros | alagado fértil e canais de irrigação | cevada de várzea |
| 6 | `07` | Bosque de Tior | mata úmida de madeira de obra | madeira de tior |
| 7 | `08` | Pedreira da Lua Baixa | encosta calcária e poeira mineral | calcário de liga |
| 8 | `09` | Pântano de Neral | turfa, névoa e água ácida | junco de neral |
| 9 | `10` | Ponte de Lodo | vila fluvial e travessia comercial | couro de enguia |
| 10 | `11` | Campos de Avelã | pradaria ventosa e apiários | mel de avelã |
| 11 | `12` | Passo de Rask | serra exposta e trilhas de mula | minério de cobre |
| 12 | `13` | Mina da Veia Rubra | galerias ferruginosas e água mineral | ferro rubro |
| 13 | `14` | Mosteiro de Alva Funda | terraço frio, sinos e herbário | sálvia de sino |
| 14 | `15` | Ruínas de Orsen | aqueduto imperial tomado por raízes | tessela antiga |
| 15 | `16` | Mata de Viga Negra | floresta fechada de resina e predadores | resina de viga |
| 16 | `17` | Garganta de Teral | cânion de vento, ninhos e cordas | corda de cânhamo |
| 17 | `18` | Salinas do Véu | lagoas rasas, sal e neblina marítima | sal de véu |
| 18 | `19` | Enseada da Vigia | costa rochosa e naufrágios recentes | pérola cinzenta |
| 19 | `20` | Observatório de Dhor | altitude seca e instrumentos astronômicos | vidro-estelar |
| 20 | `21` | Cratera de Khar | cinza vulcânica, calor instável e corrupção | obsidiana de khar |

## Regras de autoria

Cada zona deve conter, no mínimo, seis salas com topologia não linear, duas entidades vivas, dois nós funcionais e uma cadeia econômica explícita. Cada descrição precisa oferecer situação concreta, detalhe sensorial e uma pista de lore que não explique tudo. Materiais só existem quando podem ser coletados, usados numa receita, empregados por uma estação ou vendidos como insumo reconhecível.

As flags pertencem ao contrato de dados já carregado pelo núcleo: mobs recebem `is_hostile`, `is_npc`, `aggressive`, `aliases` e `tags`; nós usam somente `gatherable`, `drinkable` ou `station`, com seus campos próprios; receitas declaram estação, ferramenta, insumos, níveis, dificuldade, saída e VNUM `E` além do identificador semântico.
