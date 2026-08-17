# Fabricação por categorias e composição de ingredientes

As receitas de Aethernus são **globais por categoria**, não por zona de origem. Cada receita é identificada canonicamente por um VNUM `E` na mesma cartografia dos demais blueprints — por exemplo, `E010101020001`. Identificadores textuais antigos existem somente como aliases de leitura para estados já persistidos; receitas novas, pergaminhos e personagens registram o VNUM.

> A receita descreve a técnica; o ingrediente descreve a matéria empregada. O item criado reúne ambos.

## Contrato de um slot de receita

Cada entrada de `inputs` usa `slot`, `category` e `qty` como contrato mínimo. `role`, `weight` e `quality_bonus` qualificam a contribuição do ingrediente, sem limitar sua proveniência.

| Campo | Responsabilidade | Exemplo |
| --- | --- | --- |
| `slot` | Identifica a escolha do jogador e o placeholder narrativo. | `fruta_primaria` |
| `category` | Aceita qualquer material mundial desta categoria. | `fruit` |
| `qty` | Define a quantidade agregada exigida. | `1` |
| `role` | Explica a função culinária, estrutural ou alquímica do slot. | `primary` |
| `weight` | Determina quanto os efeitos do ingrediente alteram o resultado. | `1.0` |
| `quality_bonus` | Multiplica a contribuição conforme a qualidade do material. | `0.2` |

Os VNUMs permanecem identificadores de itens concretos. Eles não são uma cláusula de exclusividade da receita. Por exemplo, uma torta pode exigir um `grain`, uma `fruit` primária e uma `fruit` secundária; o cereal pode vir da Várzea de Salgueiros e cada fruta de qualquer outra zona ou continente. A mesma fruta pode preencher dois slots quando a quantidade total estiver disponível.

## Efeito final e proveniência

O efeito de um item fabricado é calculado com `recipe.effects` — o efeito base da técnica — e os materiais efetivamente selecionados. O blueprint de saída é usado apenas como fallback de compatibilidade para receitas legadas que ainda não tenham `recipe.effects`. Quando o jogador escolhe um estilo conhecido, seus multiplicadores são aplicados **depois** da composição dos materiais e seus bônus declarativos são somados em seguida:

```text
efeito_final = efeito_base_da_receita
             + Σ(efeito_do_material × peso_do_slot × fator_de_qualidade)
efeito_estilizado = (efeito_final × multiplicador_do_estilo) + bônus_do_estilo
```

A procedência é preservada em `tags` como `sarn.zone.XX`, em `flavor` e na própria escolha salva no item fabricado. Ela informa disponibilidade, comércio, rastreabilidade e lore. A validação de uma receita considera apenas a categoria, a quantidade, a estação, a ferramenta, a proficiência e as demais regras explícitas da técnica.

## Exemplo: torta de smurfrutas

| Slot | Categoria | Papel | Peso | Material possível |
| --- | --- | --- | --- | --- |
| `cereal` | `grain` | massa | 0,25 | cevada de várzea, de qualquer fornecedor que a comercialize |
| `fruta_primaria` | `fruit` | sabor dominante | 1,00 | smurfruta azul da zona 60 |
| `fruta_secundaria` | `fruit` | nota complementar | 0,50 | smurfruta rubra de outra zona |
| `ligante` | `reagent` | preparo | 0,10 | mel, calda, resina comestível ou outro reagente compatível |

Uma receita regional pode ensinar a técnica e fornecer sua estação, mas não monopoliza os seus insumos. A diferença entre duas tortas nasce dos efeitos, qualidade e nomes dos ingredientes escolhidos.

## Cobertura de objetos e estilos

Todo objeto marcado como `crafted` ou `recipe-capable` no catálogo zonal precisa ser a saída de pelo menos uma receita canônica. Cada receita declara um `default_style`; esse estilo sempre está disponível. Estilos adicionais são aprendidos em cadernos próprios e só podem ser escolhidos pelo jogador que os conhece. O VNUM, o estilo e a proveniência de cada ingrediente são persistidos nos metadados do item criado.

O contrato completo e a receita-modelo de espada longa estão em [Receitas e estilos de fabricação](crafting-recipes-and-styles.md).
