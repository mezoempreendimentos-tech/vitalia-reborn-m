# Project TODO

- [x] Auditar o servidor Python Aethernus, suas mensagens de sessão e os protocolos atuais de telnet.
- [x] Definir um contrato JSON de WebSocket entre o cliente web, a bridge Node.js e o processo Python.
- [x] Modelar a persistência de perfis de personagem vinculados ao usuário do Manus OAuth.
- [x] Implementar a bridge Node.js que inicia, supervisiona e encerra sessões isoladas do processo Python.
- [x] Implementar o gateway WebSocket autenticado para I/O bidirecional do MUD.
- [x] Implementar procedimentos tRPC para perfil de personagem, dados iniciais do mundo e jogadores conectados.
- [x] Criar testes Vitest para o protocolo de mensagens, serialização ANSI/MUDCOLOR e regras de sessão.
- [x] Criar landing page de Aethernus com lore, estado de jogadores conectados e acesso autenticado ao jogo.
- [x] Construir terminal responsivo em dark mode com fonte monoespaçada, parsing ANSI/MUDCOLOR e rolagem de saída.
- [x] Implementar entrada de comandos com envio por Enter, histórico navegável e autocompletar básico.
- [x] Implementar painel de status em tempo real com HP, mana, stamina, nível, XP e localização.
- [x] Implementar painéis por abas ou redimensionáveis para inventário, minimapa textual e log de combate.
- [x] Implementar estados de conexão, reconexão, carregamento, erro e encerramento de sessão.
- [x] Validar a interface em desktop e dispositivo móvel, corrigindo problemas visuais e funcionais.
- [x] Registrar a arquitetura, as limitações de implantação e o procedimento de publicação.
- [x] Gerar, revisar e aplicar a migration do perfil de personagem vinculado ao OAuth.
- [x] Corrigir o registro incompatível dos comandos Jordh que bloqueava a inicialização do núcleo Python.
- [x] Validar uma sessão autenticada ao vivo, incluindo o terminal, o status em tempo real e os painéis em desktop e mobile.
