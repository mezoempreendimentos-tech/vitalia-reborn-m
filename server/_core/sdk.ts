// =============================================================================
// sdk.ts — Auth Manus-free do Aethernus
// =============================================================================
// Aethernus não depende de OAuth hospedado. Toda "autenticação" do lado web
// retorna um usuário local fixo (id=1, openId="local-user") — o vínculo
// real do personagem é o `character_key` enviado no frame @AETHERNUS_WEB
// (ver server/mudBridge.ts).
//
// O `AuthenticatedUser` é mantido apenas para satisfazer o schema mínimo
// usado por routers e procedure callers.

import type { User } from "../../drizzle/schema";

export type SessionPayload = {
  openId: string;
  appId: string;
  name: string;
};

export type AuthenticatedUser = User & {
  taskUid?: string;
  isCron?: boolean;
};

class SDKServer {
  /** Sempre retorna o usuário local fixo. Não há OAuth. */
  async authenticateRequest(_req: unknown): Promise<AuthenticatedUser> {
    return {
      id: 1,
      openId: "local-user",
      name: "Viajante Local",
      email: null,
      loginMethod: "aethernus-local",
      role: "admin",
      createdAt: new Date(),
      updatedAt: new Date(),
      lastSignedIn: new Date(),
    } as AuthenticatedUser;
  }
}

export const sdk = new SDKServer();
