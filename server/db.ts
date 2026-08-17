import { and, desc, eq, gte } from "drizzle-orm";
import { drizzle } from "drizzle-orm/mysql2";
import { bountyClaims, bountyContracts, characterProfiles, type CharacterProfile, type InsertUser, type User, users } from "../drizzle/schema";
import { consumeBountyProof, rewardWallet } from "./bountyState";
import { ENV } from "./_core/env";

let _db: ReturnType<typeof drizzle> | null = null;

export async function getDb() {
  if (!_db && process.env.DATABASE_URL) {
    try {
      _db = drizzle(process.env.DATABASE_URL);
    } catch (error) {
      console.warn("[Database] Failed to connect:", error);
      _db = null;
    }
  }
  return _db;
}

export async function upsertUser(user: InsertUser): Promise<void> {
  if (!user.openId) throw new Error("User openId is required for upsert");
  const db = await getDb();
  if (!db) throw new Error("Database not available");

  const values: InsertUser = { openId: user.openId };
  const updateSet: Record<string, unknown> = {};
  (["name", "email", "loginMethod"] as const).forEach(field => {
    if (user[field] !== undefined) {
      values[field] = user[field] ?? null;
      updateSet[field] = user[field] ?? null;
    }
  });
  if (user.lastSignedIn !== undefined) { values.lastSignedIn = user.lastSignedIn; updateSet.lastSignedIn = user.lastSignedIn; }
  if (user.role !== undefined) { values.role = user.role; updateSet.role = user.role; }
  else if (user.openId === ENV.ownerOpenId) { values.role = "admin"; updateSet.role = "admin"; }
  if (!values.lastSignedIn) values.lastSignedIn = new Date();
  if (!Object.keys(updateSet).length) updateSet.lastSignedIn = new Date();
  await db.insert(users).values(values).onDuplicateKeyUpdate({ set: updateSet });
}

export async function getUserByOpenId(openId: string) {
  const db = await getDb();
  if (!db) return undefined;
  const result = await db.select().from(users).where(eq(users.openId, openId)).limit(1);
  return result[0];
}

function makeDisplayName(user: Pick<User, "id" | "name">) {
  const cleaned = (user.name ?? "Viajante").replace(/[^a-zA-Z0-9 ' -]/g, "").trim().slice(0, 64);
  return cleaned || `Viajante ${user.id}`;
}

export async function getOrCreateCharacterProfile(user: Pick<User, "id" | "name">): Promise<CharacterProfile> {
  const db = await getDb();
  if (!db) throw new Error("Database not available for character profile");

  const existing = await db.select().from(characterProfiles).where(eq(characterProfiles.userId, user.id)).limit(1);
  if (existing[0]) return existing[0];

  const characterKey = `PWEB${String(user.id).padStart(10, "0")}`;
  await db.insert(characterProfiles).values({ userId: user.id, characterKey, displayName: makeDisplayName(user) });
  const created = await db.select().from(characterProfiles).where(eq(characterProfiles.userId, user.id)).limit(1);
  if (!created[0]) throw new Error("Character profile was not created");
  return created[0];
}

const VALID_HERITAGES = ["auren", "silvano", "ferrum", "nix"] as const;
const VALID_VOCATIONS = ["wanderer", "vanguard", "arcanist", "pathfinder", "sentinel"] as const;
const NAME_PATTERN = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ' -]{2,31}$/;

export async function completeCharacterCreation(user: Pick<User, "id" | "name">, input: { displayName: string; heritage: string; vocation: string }): Promise<CharacterProfile> {
  if (!NAME_PATTERN.test(input.displayName.trim())) throw new Error("Escolha um nome entre 3 e 32 caracteres.");
  if (!VALID_HERITAGES.includes(input.heritage as (typeof VALID_HERITAGES)[number])) throw new Error("Herança inválida.");
  if (!VALID_VOCATIONS.includes(input.vocation as (typeof VALID_VOCATIONS)[number])) throw new Error("Vocação inválida.");
  const profile = await getOrCreateCharacterProfile(user);
  if (profile.creationComplete) throw new Error("A personagem já concluiu sua criação.");
  const db = await getDb();
  if (!db) throw new Error("Database not available for character creation");
  await db.update(characterProfiles).set({
    displayName: input.displayName.trim(), heritage: input.heritage, vocation: input.vocation, creationComplete: 1,
  }).where(eq(characterProfiles.userId, user.id));
  const created = await db.select().from(characterProfiles).where(eq(characterProfiles.userId, user.id)).limit(1);
  if (!created[0]) throw new Error("Character profile was not updated");
  return created[0];
}

const STARTER_CONTRACTS = [
  { slug: "limiar-cobre", title: "O Ferro do Limiar", description: "Derrube um caçador de rank 1 e prove que pode sobreviver fora do Limbo.", targetRank: 1, rewardCopper: 80, rewardPoints: 12 },
  { slug: "rastro-cinzas", title: "Rastro de Cinzas", description: "Interrompa um caçador de rank 2 antes que ele fortaleça sua presa.", targetRank: 2, rewardCopper: 160, rewardPoints: 28 },
  { slug: "juramento-obsidiana", title: "Juramento de Obsidiana", description: "Enfrente um caçador de rank 3 e retorne com uma prova de vitória.", targetRank: 3, rewardCopper: 280, rewardPoints: 50 },
];

async function ensureStarterContracts() {
  const db = await getDb();
  if (!db) throw new Error("Database not available for contracts");
  const existing = await db.select().from(bountyContracts).limit(1);
  if (!existing.length) await db.insert(bountyContracts).values(STARTER_CONTRACTS);
  return db;
}

export async function listBountyContracts(userId: number) {
  const db = await ensureStarterContracts();
  const contracts = await db.select().from(bountyContracts).where(eq(bountyContracts.status, "active"));
  const claims = await db.select().from(bountyClaims).where(eq(bountyClaims.userId, userId));
  return contracts.map(contract => ({ ...contract, claim: claims.find(item => item.contractId === contract.id) ?? null }));
}

export async function acceptBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
  const profile = await getOrCreateCharacterProfile(user);
  if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de aceitar contratos.");
  const db = await ensureStarterContracts();
  const contract = await db.select().from(bountyContracts).where(eq(bountyContracts.id, contractId)).limit(1);
  if (!contract[0] || contract[0].status !== "active") throw new Error("Contrato indisponível.");
  const existing = await db.select().from(bountyClaims).where(eq(bountyClaims.userId, user.id));
  if (existing.some(item => item.contractId === contractId)) throw new Error("Esse contrato já está no seu registro.");
  await db.insert(bountyClaims).values({ contractId, userId: user.id });
  return { contract: contract[0], status: "accepted" as const };
}

export async function claimBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
  const profile = await getOrCreateCharacterProfile(user);
  const db = await ensureStarterContracts();
  const claims = await db.select().from(bountyClaims).where(eq(bountyClaims.userId, user.id));
  const claim = claims.find(item => item.contractId === contractId);
  if (!claim || claim.status !== "accepted") throw new Error("Aceite o contrato antes de resgatar sua recompensa.");
  const contract = await db.select().from(bountyContracts).where(eq(bountyContracts.id, contractId)).limit(1);
  if (!contract[0]) throw new Error("Contrato inexistente.");
  const proof = await consumeBountyProof(profile.characterKey, contract[0].targetRank, user.id);
  if (!proof) throw new Error("Nenhuma prova válida de vitória foi encontrada para este contrato.");
  await db.update(bountyClaims).set({ status: "claimed", proofId: proof.id, claimedAt: new Date() }).where(eq(bountyClaims.id, claim.id));
  await db.update(characterProfiles).set({
    bountyPoints: profile.bountyPoints + contract[0].rewardPoints,
    bountiesClaimed: profile.bountiesClaimed + 1,
  }).where(eq(characterProfiles.userId, user.id));
  const wallet = await rewardWallet(profile.characterKey, contract[0].rewardCopper);
  return { contract: contract[0], wallet, proof };
}

export type BountyLeaderboardFilters = {
  heritage?: (typeof VALID_HERITAGES)[number];
  vocation?: (typeof VALID_VOCATIONS)[number];
  activity?: "all" | "7d" | "30d";
};

export async function getBountyLeaderboard(filters: BountyLeaderboardFilters = {}, limit = 20) {
  const db = await getDb();
  if (!db) throw new Error("Database not available for leaderboard");
  const filtersToApply = [eq(characterProfiles.creationComplete, 1)];
  if (filters.heritage) filtersToApply.push(eq(characterProfiles.heritage, filters.heritage));
  if (filters.vocation) filtersToApply.push(eq(characterProfiles.vocation, filters.vocation));
  const activityDays = filters.activity === "7d" ? 7 : filters.activity === "30d" ? 30 : null;
  if (activityDays) filtersToApply.push(gte(characterProfiles.updatedAt, new Date(Date.now() - activityDays * 86_400_000)));
  return db.select({
    characterKey: characterProfiles.characterKey,
    displayName: characterProfiles.displayName,
    heritage: characterProfiles.heritage,
    vocation: characterProfiles.vocation,
    bountyPoints: characterProfiles.bountyPoints,
    bountiesClaimed: characterProfiles.bountiesClaimed,
  }).from(characterProfiles).where(and(...filtersToApply)).orderBy(desc(characterProfiles.bountyPoints), desc(characterProfiles.bountiesClaimed)).limit(limit);
}
