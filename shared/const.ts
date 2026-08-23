export const COOKIE_NAME = "app_session_id";
export const ONE_YEAR_MS = 1000 * 60 * 60 * 24 * 365;
export const AXIOS_TIMEOUT_MS = 30_000;
export const UNAUTHED_ERR_MSG = 'Please login (10001)';
export const NOT_ADMIN_ERR_MSG = 'You do not have required permission (10002)';

// Aethernus é Manus-free desde 2026-08-23. O login é character_key direto via
// WebSocket: o cliente envia `@AETHERNUS_WEB {characterKey}` no primeiro frame
// e o engine cria/restaura o personagem. Não há OAuth hospedado, cookies de
// sessão Manus, nem state cookie de callback. Este arquivo mantém apenas as
// constantes utilitárias (cookie de app, mensagens de erro) usadas pela bridge.
