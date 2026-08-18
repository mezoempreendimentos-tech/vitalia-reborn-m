# Calendário de Aetherion

> O calendário não é decoração. Jörð publica uma única fotografia temporal, e Tlaloc, Hécate, Angra, Citadel, o terminal e o cliente a consomem sem recalcular estações ou luas em paralelo.

## Estrutura do ano

Um tick dura três segundos reais; vinte ticks formam uma hora de mundo; vinte e quatro horas formam um dia. Cada mês possui 28 dias, e os treze meses formam um ano de 364 dias. As sete estações duram 52 dias, de modo que seus limites cruzam meses e impedem um calendário excessivamente mecânico.

| Ordem | Estação | Ritmo e efeito-base |
| --- | --- | --- |
| 1 | **Queda das Cinzas** | Calor severo e tempestades de cobre; colheita cai, consumo e corrupção sobem. |
| 2 | **Sol Alto** | Verão pleno, rios baixos e estrada ativa; calor e escassez moderada pressionam estoques. |
| 3 | **Folha Cadente** | Outono de ventos dourados; colheitas e comércio recebem o melhor ritmo anual. |
| 4 | **Geada Pálida** | Inverno de névoa e gelo; comida e deslocamento tornam-se mais caros. |
| 5 | **Longa Noite** | Super-inverno de nevasca; a colheita quase cessa, consumo aumenta e magia ganha leve ressonância. |
| 6 | **Maré do Degelo** | Primavera de chuva e enxurrada; rebrote e reparos de rota voltam a ser possíveis. |
| 7 | **Fogo Verde** | Explosão vegetal; a melhor janela de coleta prepara o retorno das cinzas. |

Os meses são **Elarin, Thaelor, Nharovel, Calanor, Serevan, Mellareth, Dunharel, Hithor, Foren, Morvael, Laeriel, Esgaril e Galaven**. Cada um possui epíteto próprio no frame de estado e nos comandos temporais.

## Duas luas

| Lua | Ciclo | Caráter | Influência |
| --- | ---: | --- | --- |
| **Vael, a Lua de Prata** | 28 dias | Caminhos, juramentos e marés. | Em cheia, fortalece feitiços; em nova, marca limiares entre vida e morte. |
| **Dusca, a Lua Velada** | 35 dias | Túneis, sonhos e coisas esquecidas. | Em nova, favorece coleta e rebrote; em cheia, reforça corrupção e névoa. |

Os ciclos possuem deslocamento inicial deliberado: no começo do ano Vael nasce enquanto Dusca está cheia. Como os ciclos são diferentes, sua relação deriva naturalmente durante o ano.

## Contrato e persistência

O relógio global é salvo de forma atômica e recupera ticks transcorridos ao reiniciar a execução local. Jörð converte o relógio em `calendar` e `influences`; estes campos são a fonte única de modificadores para Tlaloc, Hécate, Angra e Citadel. O frame `AET_STATUS` expõe data, estação, nomes e fases lunares ao navegador. Os comandos de mundo e Jörð apresentam a mesma informação no terminal.

Os modificadores são intencionalmente moderados: alteram o ritmo de colheita, consumo alimentar, corrupção, magia e viés de tempo sem invalidar receitas, atributos de personagem ou a economia já persistida.
