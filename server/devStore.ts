/* Store in-memory para modo DEV_BYPASS_MANUS.
 *
 * Substitui drizzle/MySQL por dicts + arrays em memória. Não persiste entre
 * restart do processo. Projetado pra rodar o client React local sem MySQL.
 */
import type {
  User,
  InsertUser,
  CharacterProfile,
  BountyContract,
  BountyClaim,
  Party,
  PartyMember,
  PartyBountyClaim,
} from "../drizzle/schema";

type AuthenticatedUser = User & { taskUid?: string; isCron?: boolean };

const users = new Map<number, User>();
const usersByOpenId = new Map<string, number>();
const profiles = new Map<number, CharacterProfile>();
let userSeq = 0;
let bountyContractSeq = 0;
let bountyClaimSeq = 0;
let partySeq = 0;
let partyMemberSeq = 0;

const bountyContracts = new Map<number, BountyContract>();
const bountyClaims: BountyClaim[] = [];
const parties = new Map<number, Party>();
const partyMembers: PartyMember[] = [];
const partyBountyClaims: PartyBountyClaim[] = [];

function nowDate(): Date { return new Date(); }
function makeUserId(): number { userSeq += 1; return userSeq; }

const STARTER_CONTRACTS = [
  { slug: "limiar-cobre", title: "O Ferro do Limiar", description: "Derrube um caçador de rank 1 e prove que pode sobreviver fora do Limbo.", targetRank: 1, rewardCopper: 80, rewardPoints: 12 },
  { slug: "rastro-cinzas", title: "Rastro de Cinzas", description: "Interrompa um caçador de rank 2 antes que ele fortaleça sua presa.", targetRank: 2, rewardCopper: 160, rewardPoints: 28 },
  { slug: "juramento-obsidiana", title: "Juramento de Obsidiana", description: "Enfrente um caçador de rank 3 e retorne com uma prova de vitória.", targetRank: 3, rewardCopper: 280, rewardPoints: 50 },
];

function ensureStarterContracts(): void {
  if (bountyContracts.size === 0) {
    for (const c of STARTER_CONTRACTS) {
      bountyContractSeq += 1;
      const id = bountyContractSeq;
      bountyContracts.set(id, {
        id, slug: c.slug, title: c.title, description: c.description,
        targetRank: c.targetRank, rewardCopper: c.rewardCopper, rewardPoints: c.rewardPoints,
        status: "active", createdAt: nowDate(),
      });
    }
  }
}

const VALID_HERITAGES = ["humano", "elfo", "anao", "orc", "halfling", "troll", "draconiano"] as const;
const VALID_VOCATIONS = ["mago", "clerigo", "ladrao", "guerreiro", "druida", "bardo", "ranger"] as const;
const NAME_PATTERN = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ' -]{2,31}$/;

function getMembership(userId: number) {
  return partyMembers.find(m => m.userId === userId && parties.get(m.partyId)?.status === "active") ?? null;
}

// ============================================================
// Auth
// ============================================================

export const devAuth = {
  user(): AuthenticatedUser {
    return {
      id: 1,
      openId: "local-user",
      name: "Viajante Local",
      email: null,
      loginMethod: "dev-bypass",
      role: "admin",
      createdAt: nowDate(),
      updatedAt: nowDate(),
      lastSignedIn: nowDate(),
    } as AuthenticatedUser;
  },
};

// ============================================================
// DB (espelha a interface de server/db.ts)
// ============================================================

export const devDb = {
  // -- users --
  async upsertUser(input: InsertUser): Promise<void> {
    if (!input.openId) throw new Error("User openId is required for upsert");
    const existingId = usersByOpenId.get(input.openId);
    if (existingId !== undefined) {
      const u = users.get(existingId)!;
      if (input.name !== undefined) u.name = input.name ?? null;
      if (input.email !== undefined) u.email = input.email ?? null;
      if (input.loginMethod !== undefined) u.loginMethod = input.loginMethod ?? null;
      if (input.role !== undefined) u.role = input.role;
      u.lastSignedIn = input.lastSignedIn ?? nowDate();
      u.updatedAt = nowDate();
      return;
    }
    const id = makeUserId();
    const user: User = {
      id, openId: input.openId, name: input.name ?? null, email: input.email ?? null,
      loginMethod: input.loginMethod ?? null, role: input.role ?? "user",
      createdAt: nowDate(), updatedAt: nowDate(), lastSignedIn: input.lastSignedIn ?? nowDate(),
    };
    users.set(id, user);
    usersByOpenId.set(input.openId, id);
  },

  async getUserByOpenId(openId: string): Promise<User | undefined> {
    const id = usersByOpenId.get(openId);
    return id !== undefined ? users.get(id) : undefined;
  },

  // -- character profile --
  async getOrCreateCharacterProfile(user: Pick<User, "id" | "name">): Promise<CharacterProfile> {
    const existing = profiles.get(user.id);
    if (existing) return existing;
    const characterKey = `PWEB${String(user.id).padStart(10, "0")}`;
    const displayName = (user.name ?? "Viajante").replace(/[^a-zA-Z0-9 ' -]/g, "").trim().slice(0, 64) || `Viajante ${user.id}`;
    const profile: CharacterProfile = {
      id: user.id, userId: user.id, characterKey, displayName,
      lastRoom: "R010101010001", heritage: "auren", vocation: "wanderer",
      creationComplete: 0, bountyPoints: 0, bountiesClaimed: 0,
      createdAt: nowDate(), updatedAt: nowDate(),
    };
    profiles.set(user.id, profile);
    return profile;
  },

  async completeCharacterCreation(
    user: Pick<User, "id" | "name">,
    input: { displayName: string; heritage: string; vocation: string }
  ): Promise<CharacterProfile> {
    const profile = await this.getOrCreateCharacterProfile(user);
    if (profile.creationComplete) throw new Error("A personagem já concluiu sua criação.");
    if (!NAME_PATTERN.test(input.displayName.trim())) throw new Error("Escolha um nome entre 3 e 32 caracteres.");
    if (!(VALID_HERITAGES as readonly string[]).includes(input.heritage)) throw new Error("Espécie inválida.");
    if (!(VALID_VOCATIONS as readonly string[]).includes(input.vocation)) throw new Error("Classe inválida.");
    profile.displayName = input.displayName.trim();
    profile.heritage = input.heritage;
    profile.vocation = input.vocation;
    profile.creationComplete = 1;
    profile.updatedAt = nowDate();
    return profile;
  },

  // -- bounty contracts --
  async listBountyContracts(userId: number) {
    ensureStarterContracts();
    const contracts = Array.from(bountyContracts.values()).filter(c => c.status === "active");
    const userClaims = bountyClaims.filter(c => c.userId === userId);
    const membership = getMembership(userId);
    const partyClaims = membership ? partyBountyClaims.filter(c => c.partyId === membership.partyId) : [];
    return contracts.map(contract => ({
      ...contract,
      claim: userClaims.find(item => item.contractId === contract.id) ?? null,
      partyClaim: partyClaims.find(item => item.contractId === contract.id) ?? null,
    }));
  },

  async acceptBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
    const profile = await this.getOrCreateCharacterProfile(user);
    if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de aceitar contratos.");
    ensureStarterContracts();
    const contract = bountyContracts.get(contractId);
    if (!contract || contract.status !== "active") throw new Error("Contrato indisponível.");
    if (bountyClaims.some(c => c.userId === user.id && c.contractId === contractId)) {
      throw new Error("Esse contrato já está no seu registro.");
    }
    bountyClaimSeq += 1;
    bountyClaims.push({
      id: bountyClaimSeq, contractId, userId: user.id, status: "accepted",
      proofId: null, acceptedAt: nowDate(), claimedAt: null,
    });
    return { contract, status: "accepted" as const };
  },

  async claimBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
    const profile = await this.getOrCreateCharacterProfile(user);
    ensureStarterContracts();
    const claim = bountyClaims.find(c => c.userId === user.id && c.contractId === contractId);
    if (!claim || claim.status !== "accepted") throw new Error("Aceite o contrato antes de resgatar sua recompensa.");
    const contract = bountyContracts.get(contractId);
    if (!contract) throw new Error("Contrato inexistente.");
    // DEV BYPASS: aceita direto, sem prova real
    claim.status = "claimed";
    claim.proofId = `dev-proof-${claim.id}`;
    claim.claimedAt = nowDate();
    profile.bountyPoints += contract.rewardPoints;
    profile.bountiesClaimed += 1;
    profile.updatedAt = nowDate();
    const wallet = profile.bountyPoints * 10;
    return { contract, wallet, proof: { id: claim.proofId, playerId: profile.characterKey, hunterId: "dev", rank: contract.targetRank, createdAt: nowDate().getTime(), claimedBy: user.id } };
  },

  async getBountyLeaderboard(filters: { heritage?: string; vocation?: string; activity?: "all" | "7d" | "30d" } = {}, limit = 20) {
    let list = Array.from(profiles.values()).filter(p => p.creationComplete);
    if (filters.heritage) list = list.filter(p => p.heritage === filters.heritage);
    if (filters.vocation) list = list.filter(p => p.vocation === filters.vocation);
    list.sort((a, b) => b.bountyPoints - a.bountyPoints || b.bountiesClaimed - a.bountiesClaimed);
    return list.slice(0, limit).map(p => ({
      characterKey: p.characterKey, displayName: p.displayName,
      heritage: p.heritage, vocation: p.vocation,
      bountyPoints: p.bountyPoints, bountiesClaimed: p.bountiesClaimed,
    }));
  },

  // -- parties --
  async getPartyState(userId: number, onlineCharacterKeys: Set<string> = new Set()) {
    const membership = getMembership(userId);
    if (!membership) return null;
    const party = parties.get(membership.partyId)!;
    const members = partyMembers.filter(m => m.partyId === party.id).map(m => {
      const profile = profiles.get(m.userId);
      return {
        userId: m.userId, role: m.role, joinedAt: m.joinedAt,
        displayName: profile?.displayName ?? "?",
        characterKey: profile?.characterKey ?? "?",
        heritage: profile?.heritage ?? "?", vocation: profile?.vocation ?? "?",
      };
    });
    const claims = partyBountyClaims
      .filter(c => c.partyId === party.id)
      .map(c => {
        const contract = bountyContracts.get(c.contractId);
        if (!contract) return null;
        return {
          id: c.id, status: c.status, acceptedAt: c.acceptedAt, claimedAt: c.claimedAt,
          acceptedByUserId: c.acceptedByUserId,
          contractId: contract.id, title: contract.title, description: contract.description,
          targetRank: contract.targetRank, rewardCopper: contract.rewardCopper, rewardPoints: contract.rewardPoints,
        };
      })
      .filter((c): c is NonNullable<typeof c> => c !== null);
    return {
      id: party.id, joinCode: party.joinCode, leaderUserId: party.leaderUserId,
      memberCount: party.memberCount, capacity: 4,
      isLeader: membership.role === "leader",
      members: members.map(m => ({ ...m, online: onlineCharacterKeys.has(m.characterKey) })),
      contracts: claims,
    };
  },

  async createParty(user: Pick<User, "id" | "name">) {
    const profile = await this.getOrCreateCharacterProfile(user);
    if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de formar ou entrar em um grupo.");
    if (getMembership(user.id)) throw new Error("Você já pertence a um grupo ativo.");
    const code = Math.floor(Math.random() * 0xFFFFFFFF).toString(16).toUpperCase().padStart(8, "0").slice(0, 8);
    partySeq += 1;
    const id = partySeq;
    parties.set(id, {
      id, joinCode: code, leaderUserId: user.id, status: "active",
      memberCount: 1, createdAt: nowDate(), updatedAt: nowDate(),
    });
    partyMemberSeq += 1;
    partyMembers.push({ id: partyMemberSeq, partyId: id, userId: user.id, role: "leader", joinedAt: nowDate() });
    return this.getPartyState(user.id);
  },

  async joinParty(user: Pick<User, "id" | "name">, rawCode: string) {
    const profile = await this.getOrCreateCharacterProfile(user);
    if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de entrar em um grupo.");
    if (getMembership(user.id)) throw new Error("Você já pertence a um grupo ativo.");
    const code = rawCode.trim().toUpperCase();
    if (!/^[A-F0-9]{8}$/.test(code)) throw new Error("O código do grupo deve ter oito caracteres hexadecimais.");
    const party = Array.from(parties.values()).find(p => p.joinCode === code && p.status === "active");
    if (!party) throw new Error("Grupo indisponível ou inexistente.");
    if (party.memberCount >= 4) throw new Error("Grupo cheio.");
    party.memberCount += 1;
    party.updatedAt = nowDate();
    partyMemberSeq += 1;
    partyMembers.push({ id: partyMemberSeq, partyId: party.id, userId: user.id, role: "member", joinedAt: nowDate() });
    return this.getPartyState(user.id);
  },

  async leaveParty(user: Pick<User, "id" | "name">) {
    const membership = getMembership(user.id);
    if (!membership) throw new Error("Você não pertence a um grupo ativo.");
    const party = parties.get(membership.partyId)!;
    const activeClaims = partyBountyClaims.filter(c => c.partyId === party.id && c.status !== "claimed");
    if (activeClaims.length > 0) throw new Error("Finalize ou resgate os contratos cooperativos antes de sair do grupo.");
    const members = partyMembers.filter(m => m.partyId === party.id);
    const successors = members.filter(m => m.userId !== user.id);
    if (membership.role === "leader" && successors[0]) {
      party.leaderUserId = successors[0].userId;
      const succ = partyMembers.find(m => m.partyId === party.id && m.userId === successors[0].userId);
      if (succ) succ.role = "leader";
    }
    const remaining = partyMembers.filter(m => !(m.partyId === party.id && m.userId === user.id));
    partyMembers.length = 0;
    partyMembers.push(...remaining);
    if (successors.length === 0) {
      party.status = "dissolved";
      party.memberCount = 0;
    } else {
      party.memberCount = Math.max(0, party.memberCount - 1);
    }
    return { success: true } as const;
  },

  async acceptPartyBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
    const profile = await this.getOrCreateCharacterProfile(user);
    if (!profile.creationComplete) throw new Error("Conclua a criação da personagem antes de aceitar contratos.");
    ensureStarterContracts();
    const membership = getMembership(user.id);
    if (!membership || membership.role !== "leader") throw new Error("Somente a liderança de um grupo pode aceitar contratos cooperativos.");
    const party = parties.get(membership.partyId)!;
    if (party.memberCount < 2) throw new Error("Um contrato cooperativo exige ao menos duas pessoas no grupo.");
    const contract = bountyContracts.get(contractId);
    if (!contract || contract.status !== "active") throw new Error("Contrato indisponível.");
    if (partyBountyClaims.some(c => c.partyId === party.id && c.contractId === contractId)) {
      throw new Error("Este contrato já pertence ao registro do grupo.");
    }
    partyBountyClaims.push({
      id: partyBountyClaims.length + 1, partyId: party.id, contractId,
      acceptedByUserId: user.id, status: "accepted", proofId: null,
      acceptedAt: nowDate(), claimedAt: null,
    });
    return { contract, status: "accepted" as const };
  },

  async claimPartyBountyContract(user: Pick<User, "id" | "name">, contractId: number) {
    const profile = await this.getOrCreateCharacterProfile(user);
    ensureStarterContracts();
    const membership = getMembership(user.id);
    if (!membership) throw new Error("Você precisa participar de um grupo para resgatar este contrato.");
    const party = parties.get(membership.partyId)!;
    const claim = partyBountyClaims.find(c => c.partyId === party.id && c.contractId === contractId);
    if (!claim || claim.status !== "accepted") throw new Error("Este contrato cooperativo não está pronto para resgate.");
    const contract = bountyContracts.get(contractId);
    if (!contract) throw new Error("Contrato inexistente.");
    if (party.memberCount < 2) throw new Error("O grupo perdeu integrantes demais para receber a recompensa cooperativa.");
    claim.status = "claimed";
    claim.proofId = `dev-proof-party-${claim.id}`;
    claim.claimedAt = nowDate();
    const members = partyMembers.filter(m => m.partyId === party.id);
    const wallets: { characterKey: string; copper: number }[] = [];
    for (const m of members) {
      const p = profiles.get(m.userId);
      if (!p) continue;
      p.bountyPoints += contract.rewardPoints;
      p.bountiesClaimed += 1;
      p.updatedAt = nowDate();
      wallets.push({ characterKey: p.characterKey, copper: p.bountyPoints * 10 });
    }
    return { contract, proof: { id: claim.proofId, playerId: profile.characterKey, hunterId: "dev", rank: contract.targetRank, createdAt: nowDate().getTime(), claimedBy: user.id }, wallets };
  },
};
