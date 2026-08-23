// =============================================================================
// env.ts — Configuração do Aethernus Web
// =============================================================================
// Aethernus é Manus-free: o login é character_key direto via WebSocket, sem
// OAuth hospedado, sem dependência de terceiros. O "user" no backend é sempre
// o local stub (id=1, openId="local-user") usado pra satisfazer o schema
// mínimo de auth em db.ts. O vínculo de personagem real é via
// `character_key` enviado no frame @AETHERNUS_WEB (ver server/mudBridge.ts).
//
// Não há mais flag de bypass — Manus nunca é chamado.

export const ENV = {
  appId: process.env.VITE_APP_ID ?? "aethernus-local",
  cookieSecret: process.env.JWT_SECRET ?? "",
  isProduction: process.env.NODE_ENV === "production",
};
