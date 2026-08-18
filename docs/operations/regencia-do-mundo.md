# Regência do Mundo

O painel **Regência do Mundo** está disponível em [`/regencia`](/regencia) e exige perfil administrativo. Ele não é um simulador visual: cada alteração escreve estado de controle que o host do Yggdrasil consulta a cada tick, permitindo pausar ou reativar subsistemas sem alterar arquivos de jogo em produção.

| Área | Controle | Efeito operacional |
| --- | --- | --- |
| Motores | Ligar ou desligar os motores disponíveis | O host deixa de chamar o motor desativado até ele ser reativado. |
| Qualidade Angra | Habilitar qualidade normal ou Obra-prima | Spawn e forja respeitam a política persistida; Divino permanece protegido. |
| Premiações | Enfileirar uma concessão Divina | Apenas administradores podem registrar evento, destinatário e item; Angra realiza a concessão no runtime. |
| Observabilidade | Consultar estado e catálogo de qualidade | Mostra pesos, multiplicadores, estados e última atualização. |

O controle exige autenticação administrativa no servidor. O cliente não recebe capacidade de escrever diretamente no estado vivo, e nenhuma opção do painel permite conceder um item Divino fora da fila de evento. Pausar um motor interrompe apenas sua execução futura; não apaga estado persistido, inventário, calendário ou registros de autoria.
