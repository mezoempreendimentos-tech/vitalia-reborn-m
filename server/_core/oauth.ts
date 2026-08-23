// =============================================================================
// oauth.ts — Manus-free
// =============================================================================
// Aethernus não tem OAuth. A rota /api/oauth/callback não existe mais.
// O login é character_key direto via WebSocket (ver server/mudBridge.ts).

import type { Express } from "express";

export function registerOAuthRoutes(_app: Express) {
  // No-op. Manus OAuth removed.
}
