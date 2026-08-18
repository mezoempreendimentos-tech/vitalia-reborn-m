import { and, asc, desc, eq, gte, inArray, ne, sql } from "drizzle-orm";
import { drizzle } from "drizzle-orm/mysql2";
import { randomBytes } from "crypto";
import { bountyClaims, bountyContracts, characterProfiles, parties, partyBountyClaims, partyMembers, type CharacterProfile, type InsertUser, type User, users } from "../drizzle/schema";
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

const VALID_HERITAGES = ["humano", "elfo", "anao", "orc", "halfling", "troll", "draconiano"] as const;
const VALID_VOCATIONS = ["mago", "clerigo", "ladrao", "guerreiro", "druida", "bardo", "ranger"] as const;
const NAME_PATTERN = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ' -]{2,31}$/;

export async function completeCharacterCreation(user: Pick<User, "id" | "name">, input: { displayName: string; heritage: string; vocation: string }): Promise<CharacterProfile> {
  if (!NAME_PATTERN.test(input.displayName.trim())) throw new Error("Escolha um nome entre 3 e 32 caracteres.");
  if (!VALID_HERITAGES.includes(input.heritage as (typeof VALID_HERITAGES)[number])) throw new Error("Espécie inválida.");
  if (!VALID_VOCATIONS.includes(input.vocation as (typeof VALID_VOCATIONS)[number])) throw new Error("Classe inválida.");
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
  const membership = await getActivePartyMembership(db, userId);
  const partyClaims = membership
    ? await db.select().from(partyBountyClaims).where(eq(partyBountyClaims.partyId, membership.partyId))
    : [];
  return contracts.map(contract => ({
    ...contract,
    claim: claims.find(item => item.contractId === contract.id) ?? null,
    partyClaim: partyClaims.find(item => item.contractId === contract.id) ?? null,
  }));
}

export async function acceptBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
  const profile = await getOrCreateCharacterProfile(user);
  if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de aceitar contratos.");
  const db = await ensureStarterContracts();
  const contract = await db.select().from(bountyContracts).where(eq(bountyContracts.id, contractId)).limit(1);
  if (!contract[0] || contract[0].status !== "active") throw new Error("Contrato indisponível.");
  const party = await getActivePartyMembership(db, user.id);
  if (party) {
    const cooperative = await db.select().from(partyBountyClaims).where(and(eq(partyBountyClaims.partyId, party.partyId), eq(partyBountyClaims.contractId, contractId), ne(partyBountyClaims.status, "claimed"))).limit(1);
    if (cooperative[0]) throw new Error("Este contrato já está ativo para o seu grupo.");
  }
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
  const party = await getActivePartyMembership(db, user.id);
  if (party) {
    const cooperative = await db.select().from(partyBountyClaims).where(and(eq(partyBountyClaims.partyId, party.partyId), eq(partyBountyClaims.contractId, contractId), ne(partyBountyClaims.status, "claimed"))).limit(1);
    if (cooperative[0]) throw new Error("Resgate o contrato pelo grupo que o aceitou.");
  }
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

const PARTY_CAPACITY = 4;

type DbConnection = NonNullable<Awaited<ReturnType<typeof getDb>>>;

async function requireReadyProfile(user: Pick<User, "id" | "name">) {
  const profile = await getOrCreateCharacterProfile(user);
  if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de formar ou entrar em um grupo.");
  return profile;
}

async function getActivePartyMembership(db: DbConnection, userId: number) {
  const result = await db.select({
    partyId: parties.id,
    joinCode: parties.joinCode,
    leaderUserId: parties.leaderUserId,
    status: parties.status,
    memberCount: parties.memberCount,
    role: partyMembers.role,
  }).from(partyMembers).innerJoin(parties, eq(partyMembers.partyId, parties.id))
    .where(and(eq(partyMembers.userId, userId), eq(parties.status, "active"))).limit(1);
  return result[0] ?? null;
}

function makePartyCode() {
  return randomBytes(4).toString("hex").toUpperCase();
}

async function loadPartyMembers(db: DbConnection, partyId: number) {
  return db.select({
    userId: partyMembers.userId,
    role: partyMembers.role,
    joinedAt: partyMembers.joinedAt,
    displayName: characterProfiles.displayName,
    characterKey: characterProfiles.characterKey,
    heritage: characterProfiles.heritage,
    vocation: characterProfiles.vocation,
  }).from(partyMembers).innerJoin(characterProfiles, eq(partyMembers.userId, characterProfiles.userId))
    .where(eq(partyMembers.partyId, partyId)).orderBy(asc(partyMembers.joinedAt));
}

export async function getPartyState(userId: number, onlineCharacterKeys = new Set<string>()) {
  const db = await getDb();
  if (!db) throw new Error("Database not available for parties");
  const membership = await getActivePartyMembership(db, userId);
  if (!membership) return null;
  const [members, claims] = await Promise.all([
    loadPartyMembers(db, membership.partyId),
    db.select({
      id: partyBountyClaims.id,
      status: partyBountyClaims.status,
      acceptedAt: partyBountyClaims.acceptedAt,
      claimedAt: partyBountyClaims.claimedAt,
      acceptedByUserId: partyBountyClaims.acceptedByUserId,
      contractId: bountyContracts.id,
      title: bountyContracts.title,
      description: bountyContracts.description,
      targetRank: bountyContracts.targetRank,
      rewardCopper: bountyContracts.rewardCopper,
      rewardPoints: bountyContracts.rewardPoints,
    }).from(partyBountyClaims).innerJoin(bountyContracts, eq(partyBountyClaims.contractId, bountyContracts.id))
      .where(eq(partyBountyClaims.partyId, membership.partyId)).orderBy(desc(partyBountyClaims.acceptedAt)),
  ]);
  return {
    id: membership.partyId,
    joinCode: membership.joinCode,
    leaderUserId: membership.leaderUserId,
    memberCount: membership.memberCount,
    capacity: PARTY_CAPACITY,
    isLeader: membership.role === "leader",
    members: members.map(member => ({ ...member, online: onlineCharacterKeys.has(member.characterKey) })),
    contracts: claims,
  };
}

export async function createParty(user: Pick<User, "id" | "name">) {
  await requireReadyProfile(user);
  const db = await getDb();
  if (!db) throw new Error("Database not available for parties");
  if (await getActivePartyMembership(db, user.id)) throw new Error("Você já pertence a um grupo ativo.");
  for (let attempt = 0; attempt < 6; attempt += 1) {
    const joinCode = makePartyCode();
    try {
      await db.insert(parties).values({ joinCode, leaderUserId: user.id, memberCount: 1 });
      const created = await db.select().from(parties).where(eq(parties.joinCode, joinCode)).limit(1);
      if (!created[0]) throw new Error("O grupo não pôde ser criado.");
      await db.insert(partyMembers).values({ partyId: created[0].id, userId: user.id, role: "leader" });
      return getPartyState(user.id);
    } catch (error) {
      if (attempt === 5) throw error;
    }
  }
  throw new Error("Não foi possível criar um código de grupo único.");
}

export async function joinParty(user: Pick<User, "id" | "name">, rawCode: string) {
  await requireReadyProfile(user);
  const db = await getDb();
  if (!db) throw new Error("Database not available for parties");
  if (await getActivePartyMembership(db, user.id)) throw new Error("Você já pertence a um grupo ativo.");
  const joinCode = rawCode.trim().toUpperCase();
  if (!/^[A-F0-9]{8}$/.test(joinCode)) throw new Error("O código do grupo deve ter oito caracteres hexadecimais.");
  const reserved = await db.update(parties).set({ memberCount: sql`${parties.memberCount} + 1` })
    .where(and(eq(parties.joinCode, joinCode), eq(parties.status, "active"), sql`${parties.memberCount} < ${PARTY_CAPACITY}`));
  if (!reserved[0]?.affectedRows) throw new Error("Grupo indisponível, cheio ou inexistente.");
  const party = await db.select().from(parties).where(eq(parties.joinCode, joinCode)).limit(1);
  if (!party[0]) throw new Error("Grupo inexistente.");
  try {
    await db.insert(partyMembers).values({ partyId: party[0].id, userId: user.id, role: "member" });
  } catch (error) {
    await db.update(parties).set({ memberCount: sql`GREATEST(${parties.memberCount} - 1, 0)` }).where(eq(parties.id, party[0].id));
    throw new Error("Não foi possível entrar neste grupo.");
  }
  return getPartyState(user.id);
}

export async function leaveParty(user: Pick<User, "id" | "name">) {
  const db = await getDb();
  if (!db) throw new Error("Database not available for parties");
  const membership = await getActivePartyMembership(db, user.id);
  if (!membership) throw new Error("Você não pertence a um grupo ativo.");
  const activeClaims = await db.select().from(partyBountyClaims).where(and(eq(partyBountyClaims.partyId, membership.partyId), ne(partyBountyClaims.status, "claimed"))).limit(1);
  if (activeClaims[0]) throw new Error("Finalize ou resgate os contratos cooperativos antes de sair do grupo.");
  const members = await loadPartyMembers(db, membership.partyId);
  const successors = members.filter(member => member.userId !== user.id);
  if (membership.role === "leader" && successors[0]) {
    await db.update(parties).set({ leaderUserId: successors[0].userId }).where(eq(parties.id, membership.partyId));
    await db.update(partyMembers).set({ role: "leader" }).where(and(eq(partyMembers.partyId, membership.partyId), eq(partyMembers.userId, successors[0].userId)));
  }
  await db.delete(partyMembers).where(and(eq(partyMembers.partyId, membership.partyId), eq(partyMembers.userId, user.id)));
  if (!successors.length) {
    await db.update(parties).set({ status: "dissolved", memberCount: 0 }).where(eq(parties.id, membership.partyId));
  } else {
    await db.update(parties).set({ memberCount: sql`GREATEST(${parties.memberCount} - 1, 0)` }).where(eq(parties.id, membership.partyId));
  }
  return { success: true } as const;
}

export async function acceptPartyBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
  await requireReadyProfile(user);
  const db = await ensureStarterContracts();
  const membership = await getActivePartyMembership(db, user.id);
  if (!membership || membership.role !== "leader") throw new Error("Somente a liderança de um grupo pode aceitar contratos cooperativos.");
  if (membership.memberCount < 2) throw new Error("Um contrato cooperativo exige ao menos duas pessoas no grupo.");
  const contract = await db.select().from(bountyContracts).where(and(eq(bountyContracts.id, contractId), eq(bountyContracts.status, "active"))).limit(1);
  if (!contract[0]) throw new Error("Contrato indisponível.");
  const memberRows = await loadPartyMembers(db, membership.partyId);
  const memberIds = memberRows.map(member => member.userId);
  const personalClaims = await db.select().from(bountyClaims).where(and(eq(bountyClaims.contractId, contractId), inArray(bountyClaims.userId, memberIds))).limit(1);
  if (personalClaims[0]) throw new Error("Uma integrante já possui este contrato individualmente.");
  const existing = await db.select().from(partyBountyClaims).where(and(eq(partyBountyClaims.partyId, membership.partyId), eq(partyBountyClaims.contractId, contractId))).limit(1);
  if (existing[0]) throw new Error("Este contrato já pertence ao registro do grupo.");
  await db.insert(partyBountyClaims).values({ partyId: membership.partyId, contractId, acceptedByUserId: user.id });
  return { contract: contract[0], status: "accepted" as const };
}

export async function claimPartyBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
  const profile = await requireReadyProfile(user);
  const db = await ensureStarterContracts();
  const membership = await getActivePartyMembership(db, user.id);
  if (!membership) throw new Error("Você precisa participar de um grupo para resgatar este contrato.");
  const claim = await db.select().from(partyBountyClaims).where(and(eq(partyBountyClaims.partyId, membership.partyId), eq(partyBountyClaims.contractId, contractId))).limit(1);
  if (!claim[0] || claim[0].status !== "accepted") throw new Error("Este contrato cooperativo não está pronto para resgate.");
  const contract = await db.select().from(bountyContracts).where(eq(bountyContracts.id, contractId)).limit(1);
  if (!contract[0]) throw new Error("Contrato inexistente.");
  const locked = await db.update(partyBountyClaims).set({ status: "claiming" }).where(and(eq(partyBountyClaims.id, claim[0].id), eq(partyBountyClaims.status, "accepted")));
  if (!locked[0]?.affectedRows) throw new Error("Outra pessoa já está resgatando este contrato.");
  const proof = await consumeBountyProof(profile.characterKey, contract[0].targetRank, user.id);
  if (!proof) {
    await db.update(partyBountyClaims).set({ status: "accepted" }).where(eq(partyBountyClaims.id, claim[0].id));
    throw new Error("Nenhuma prova válida de vitória foi encontrada para este contrato.");
  }
  const members = await loadPartyMembers(db, membership.partyId);
  if (members.length < 2) {
    await db.update(partyBountyClaims).set({ status: "accepted" }).where(eq(partyBountyClaims.id, claim[0].id));
    throw new Error("O grupo perdeu integrantes demais para receber a recompensa cooperativa.");
  }
  const memberIds = members.map(member => member.userId);
  await db.update(characterProfiles).set({
    bountyPoints: sql`${characterProfiles.bountyPoints} + ${contract[0].rewardPoints}`,
    bountiesClaimed: sql`${characterProfiles.bountiesClaimed} + 1`,
  }).where(inArray(characterProfiles.userId, memberIds));
  const wallets = await Promise.all(members.map(async member => ({
    characterKey: member.characterKey,
    copper: await rewardWallet(member.characterKey, contract[0].rewardCopper),
  })));
  await db.update(partyBountyClaims).set({ status: "claimed", proofId: proof.id, claimedAt: new Date() }).where(eq(partyBountyClaims.id, claim[0].id));
  return { contract: contract[0], proof, wallets };
}
