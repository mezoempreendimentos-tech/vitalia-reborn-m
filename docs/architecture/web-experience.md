# Aethernus — Arquitetura da experiência web

O site executa uma única instância do mundo Python por instância do servidor Node.js. Aethernus é **Manus-free** desde 2026-08-23: o login é character_key direto via WebSocket — quando o jogador abre `/jogar`, o cliente abre `ws(s)://host/api/mud`, o servidor valida o upgrade e entrega a sessão para a bridge, que conecta ao telnet do núcleo Aethernus e envia `@AETHERNUS_WEB {characterKey}` no primeiro frame. O engine cria ou restaura o personagem pelo `characterKey`; depois de 150ms a bridge auto-envia `olhar`. A ponte mantém a saída ANSI intacta para o terminal e remove apenas os frames de status fora de banda que alimentam os painéis da interface.

| Camada | Responsabilidade | Limite de confiança |
| --- | --- | --- |
| Navegador | Terminal, histórico, autocompletar, renderização e abas de dados | Nunca acessa o telnet diretamente |
| Node.js | OAuth, associação conta–personagem, WebSocket e supervisão do processo Python | Escuta o WebSocket público e expõe o telnet somente em `127.0.0.1` |
| Python / Aethernus | Regras do mundo, comandos, ticks, estado e texto ANSI | Não conhece cookies nem credenciais OAuth |
| Banco | Perfil persistente e chave estável de personagem por conta | Não armazena bytes de sessão nem saída de terminal |

> O protocolo de status usa sequências OSC privadas (`ESC ] 9 ; AET_STATUS ; JSON BEL`). Clientes telnet convencionais continuam recebendo a narrativa normal; a bridge Node.js consome esses frames antes de enviá-los ao navegador.

## Hospedagem

Para desenvolvimento, o processo Python é iniciado sob demanda pelo servidor Node.js. Para uma publicação de jogo real, é necessário usar hospedagem com instância única e contínua: o estado do mundo e as conexões WebSocket vivem em memória e não podem ser distribuídos com segurança entre réplicas que sobem e descem de forma independente. O `Dockerfile` inclui Python 3 para manter o núcleo e a bridge no mesmo contêiner.

## Procedimento de publicação

1. Execute `pnpm test`, `pnpm check` e `pnpm run build` antes de criar uma versão.
2. Salve um checkpoint do projeto e revise a prévia autenticada em desktop e mobile.
3. Para disponibilizar a versão, use o botão **Publish** da interface de gerenciamento.
4. Se a aplicação for atender jogadores reais, escolha uma modalidade com instância contínua. Um MUD mantém processos Python e sessões WebSocket de longa duração; a execução com escalonamento a zero pode encerrar o mundo quando não houver tráfego e não garante afinidade de sessão entre réplicas.
5. Após publicar, faça um login novo, verifique a criação do perfil do personagem, envie `olhar` e confirme a atualização do painel de status.
