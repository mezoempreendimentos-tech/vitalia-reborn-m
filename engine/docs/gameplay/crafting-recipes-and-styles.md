# Receitas e estilos de fabricação

O sistema de fabricação separa três responsabilidades. A **receita** descreve a técnica, os slots, as quantidades e os multiplicadores; o **material** transporta efeitos e proveniência; e o **estilo** é conhecimento adicional que transforma o resultado sem substituir a técnica nem apagar a história dos ingredientes.

> O VNUM da receita identifica a técnica. O VNUM do material identifica a matéria. O estilo identifica a escola que organizou ambas.

| Elemento | Campo canônico | Regra de persistência |
| --- | --- | --- |
| Receita | `vnum: E<MM><CC><RR><ZZ><NNNN>` | A chave do catálogo e o conhecimento do personagem usam o mesmo VNUM. |
| Objeto fabricável | `output.vnum` | Todo objeto com tag `crafted` ou `recipe-capable` deve ser saída de uma receita. |
| Ingrediente | `inputs[].category` e `qty` | Categoria e quantidade validam o slot; origem não bloqueia o uso. |
| Material | `effects`, `origin`, `quality` | Efeitos são ponderados pelo slot; origem é preservada no item. |
| Estilo | `styles.<id>` | O padrão é livre; estilos alternativos exigem conhecimento persistido. |

## Forma replicável

```json
{
  "vnum": "E010101ZZNNNN",
  "output": {"vnum": "O010101ZZNNNN", "qty": 1},
  "inputs": [
    {"slot": "materia", "category": "metal", "qty": 1, "weight": 1.0}
  ],
  "ingredient_policy": {"scope": "worldwide", "matching": "category", "provenance": "metadata_only"},
  "effects": {"damage": 1},
  "default_style": "sarn_standard",
  "styles": {
    "sarn_standard": {"effect_multipliers": {}, "effects": {}},
    "school_example": {"effect_multipliers": {"damage": 1.2}, "effects": {"accuracy": 1}}
  }
}
```

O motor compõe `recipe.effects` com `material.effects × weight × quality_factor` de cada slot. Em seguida, ele aplica `effect_multipliers` do estilo aos efeitos já compostos e soma `effects` do próprio estilo. Por fim, persiste `recipe_vnum`, `style_id`, os VNUMs dos ingredientes e suas origens no item criado.

## Modelo: Espada Longa de Sarn

A receita `E010101020002` é a referência para armas equivalentes. Ela produz `O010101020003` no Portão de Brasa e pede exatamente cinco barras de metal, uma madeira, um couro e uma gema. Isto força a lâmina a refletir a escolha material em vez de ser somente um blueprint estático.

| Slot | Categoria | Quantidade | Peso | Função |
| --- | --- | ---: | ---: | --- |
| `metal` | `metal` | 5 | 1,00 | Lâmina e contribuição dominante de dano. |
| `madeira` | `wood` | 1 | 0,25 | Núcleo e equilíbrio da empunhadura. |
| `couro` | `leather` | 1 | 0,25 | Pega e resiliência. |
| `gema` | `gem` | 1 | 0,50 | Foco e afinidade especial. |

O estilo `sarn_standard` é o padrão. O estilo `elfic_longblade`, aprendido pelo caderno `O010101020005`, multiplica dano em `1,20`, penetração de armadura em `1,15` e magia em `1,30`; também concede `accuracy: 2` e `magic: 1`. A escolha altera o nome e a descrição, mas os materiais e suas zonas de origem permanecem visíveis nos metadados.
