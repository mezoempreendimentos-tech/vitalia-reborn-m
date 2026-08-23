/* DB module — Aethernus é Manus-free. Store 100% in-memory (devDb).
 *
 * Não há MySQL/Drizzle em runtime. Não há OAuth de usuário. O vínculo real
 * do personagem é o `character_key` enviado no frame @AETHERNUS_WEB.
 */
import { devDb } from "./devStore";

export async function upsertUser(user: Parameters<typeof devDb.upsertUser>[0]): Promise<void> {
  return devDb.upsertUser(user);
}

export async function getUserByOpenId(openId: string) {
  return devDb.getUserByOpenId(openId);
}

export async function getOrCreateCharacterProfile(user: Parameters<typeof devDb.getOrCreateCharacterProfile>[0]) {
  return devDb.getOrCreateCharacterProfile(user);
}

export async function completeCharacterCreation(
  user: Parameters<typeof devDb.completeCharacterCreation>[0],
  input: Parameters<typeof devDb.completeCharacterCreation>[1]
) {
  return devDb.completeCharacterCreation(user, input);
}

export async function listBountyContracts(userId: number) {
  return devDb.listBountyContracts(userId);
}

export async function acceptBountyContract(user: Parameters<typeof devDb.acceptBountyContract>[0], contractId: number) {
  return devDb.acceptBountyContract(user, contractId);
}

export async function claimBountyContract(user: Parameters<typeof devDb.claimBountyContract>[0], contractId: number) {
  return devDb.claimBountyContract(user, contractId);
}

export type BountyLeaderboardFilters = Parameters<typeof devDb.getBountyLeaderboard>[0];

export async function getBountyLeaderboard(filters: BountyLeaderboardFilters = {}, limit = 20) {
  return devDb.getBountyLeaderboard(filters, limit);
}

export async function getPartyState(userId: number, onlineCharacterKeys: Set<string> = new Set()) {
  return devDb.getPartyState(userId, onlineCharacterKeys);
}

export async function createParty(user: Parameters<typeof devDb.createParty>[0]) {
  return devDb.createParty(user);
}

export async function joinParty(user: Parameters<typeof devDb.joinParty>[0], rawCode: string) {
  return devDb.joinParty(user, rawCode);
}

export async function leaveParty(user: Parameters<typeof devDb.leaveParty>[0]) {
  return devDb.leaveParty(user);
}

export async function acceptPartyBountyContract(user: Parameters<typeof devDb.acceptPartyBountyContract>[0], contractId: number) {
  return devDb.acceptPartyBountyContract(user, contractId);
}

export async function claimPartyBountyContract(user: Parameters<typeof devDb.claimPartyBountyContract>[0], contractId: number) {
  return devDb.claimPartyBountyContract(user, contractId);
}

export async function getDb() {
  return null;
}
