// =============================================================================
// storageProxy.ts — Manus-free
// =============================================================================
// Manus-free: a rota /manus-storage/* não existe mais. Servidor responde 404.

import type { Express } from "express";

export function registerStorageProxy(_app: Express) {
  // No-op. Manus storage removed.
}
