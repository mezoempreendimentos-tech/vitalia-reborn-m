# Logística de Ofícios e Encomendas

## Princípio de simulação

As oficinas de Valedouro não criam mercadorias nem materiais diretamente. O motor urbano só despacha uma rota quando uma reserva chega ao limiar definido. O tesouro paga a compra e registra uma carga em trânsito; a origem, o modo de aquisição, o custo e os ciclos de despacho e chegada permanecem no estado persistente da Cidadela. Somente a chegada da carga credita o armazém urbano.

| Etapa | Estado persistido | Efeito econômico |
| --- | --- | --- |
| Reposição necessária | Estoque abaixo do limiar da rota | A cidade avalia uma compra de guilda ou caravana contratada. |
| Despacho | Carga com origem, custo e chegada prevista | Cobres deixam o tesouro; nenhum recurso entra ainda. |
| Trânsito | Carga em `in_transit` | Artesãos podem ficar em espera por insumos. |
| Chegada | Carga recebida e origem contabilizada | Reserva urbana é creditada e a oficina pode voltar a trabalhar. |
| Fabricação | Instância fabricada por Angra | Materiais saem da reserva e a autoria, qualidade e ingredientes são preservados. |

## Uso no terminal

O catálogo do artesão determina os nomes das ofertas; os comandos não conhecem produtos específicos. É necessário falar com o profissional da sala antes de solicitar a peça.

```text
falar Beren 1
encomendar grampos de muralha
encomendas
retirar encomenda EC000001
cancelar encomenda EC000001
```

| Comando | Resultado |
| --- | --- |
| `encomendar <oferta>` | Reserva o preço na carteira e insere uma encomenda na fila da oficina contextual. |
| `encomendas` | Exibe apenas as encomendas do jogador, com identificador, balcão, oferta, estado e ciclo previsto. |
| `retirar encomenda <EC...>` | Transfere a instância fabricada para o inventário e credita o pagamento reservado ao tesouro urbano. |
| `cancelar encomenda <EC...>` | Devolve o pagamento apenas enquanto a peça ainda não começou a ser fabricada. |
| `cidade rotas` | Resume reservas e cargas de caravana ativas, para observar a logística que abastece a cidade. |

> Uma encomenda pronta não desaparece se o inventário do solicitante estiver cheio. Ela permanece reservada na oficina até que o jogador consiga retirá-la.

## Estados de encomenda

| Estado | Significado |
| --- | --- |
| `scheduled` | Pedido aceito e aguardando a cadência da oficina. |
| `awaiting_supplies` | A oficina tentou trabalhar, mas as reservas ainda não comportam a receita. |
| `ready` | A instância foi fabricada por Angra e está reservada ao solicitante. |
| `claimed` | A peça foi entregue e o pagamento reservado foi creditado à cidade. |
| `cancelled` | O jogador cancelou antes do início da fabricação e recebeu o reembolso. |
