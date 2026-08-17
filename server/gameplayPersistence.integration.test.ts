import { eq } from "drizzle-orm";
import { describe, expect, it, vi } from "vitest";
import { bountyClaims, characterProfiles, users } from "../drizzle/schema";

vi.mock("./bountyState", () => ({
  consumeBountyProof: vi.fn(async (playerId: string, rank: number, userId: number) => ({ id: `proof-${userId}`, playerId, hunterId: "ATHENA_TEST", rank, createdAt: Date.now() })),
  rewardWallet: vi.fn(async () => 120),
}));

import {
  acceptBountyContract,
  claimBountyContract,
  completeCharacterCreation,
  getBountyLeaderboard,
  getDb,
  getUserByOpenId,
  listBountyContracts,
  upsertUser,
} from "./db";

const databaseIt = process.env.DATABASE_URL ? it : it.skip;

describe("persistência real de criação e recompensas", () => {
  databaseIt("persiste criação, contrato aceito, resgate e filtros do placar", async () => {
    const db = await getDb();
    if (!db) throw new Error("A conexão de banco não está disponível para o teste de integração.");
    const openId = `aethernus-integration-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    let userId: number | undefined;

    try {
      await upsertUser({ openId, name: "Neris Integração", loginMethod: "test" });
      const user = await getUserByOpenId(openId);
      if (!user) throw new Error("O usuário de integração não foi criado.");
      userId = user.id;

      const created = await completeCharacterCreation(user, { displayName: "Neris Integração", heritage: "ferrum", vocation: "vanguard" });
      expect(created.creationComplete).toBe(1);
      expect(created.heritage).toBe("ferrum");
      expect(created.vocation).toBe("vanguard");
      await expect(completeCharacterCreation(user, { displayName: "Outra Neris", heritage: "auren", vocation: "wanderer" })).rejects.toThrow("já concluiu");

      const contracts = await listBountyContracts(user.id);
      expect(contracts.length).toBeGreaterThan(0);
      const target = contracts[0];
      await expect(acceptBountyContract(user, target.id)).resolves.toMatchObject({ status: "accepted", contract: { id: target.id } });
      await expect(acceptBountyContract(user, target.id)).rejects.toThrow("já está no seu registro");

      const claimed = await claimBountyContract(user, target.id);
      expect(claimed.wallet).toBe(120);
      const persistedContracts = await listBountyContracts(user.id);
      expect(persistedContracts.find(contract => contract.id === target.id)?.claim?.status).toBe("claimed");

      const filtered = await getBountyLeaderboard({ heritage: "ferrum", vocation: "vanguard", activity: "all" });
      expect(filtered.find(row => row.characterKey === created.characterKey)).toMatchObject({ bountyPoints: target.rewardPoints, bountiesClaimed: 1 });
      const excluded = await getBountyLeaderboard({ heritage: "auren", vocation: "vanguard", activity: "all" });
      expect(excluded.some(row => row.characterKey === created.characterKey)).toBe(false);
    } finally {
      if (userId !== undefined) {
        await db.delete(bountyClaims).where(eq(bountyClaims.userId, userId));
        await db.delete(characterProfiles).where(eq(characterProfiles.userId, userId));
        await db.delete(users).where(eq(users.id, userId));
      }
    }
  }, 20_000);

  databaseIt("isola contratos e reflete o placar de duas identidades concorrentes", async () => {
    const db = await getDb();
    if (!db) throw new Error("A conexão de banco não está disponível para o teste de integração.");
    const suffix = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const openIds = [`aethernus-alpha-${suffix}`, `aethernus-beta-${suffix}`];
    const userIds: number[] = [];

    try {
      await Promise.all(openIds.map((openId, index) => upsertUser({ openId, name: index === 0 ? "Ari Integração" : "Bela Integração", loginMethod: "test" })));
      const resolvedUsers = await Promise.all(openIds.map(openId => getUserByOpenId(openId)));
      if (resolvedUsers.some(user => !user)) throw new Error("As identidades concorrentes não foram criadas.");
      const [alpha, beta] = resolvedUsers as [NonNullable<typeof resolvedUsers[0]>, NonNullable<typeof resolvedUsers[1]>];
      userIds.push(alpha.id, beta.id);

      await Promise.all([
        completeCharacterCreation(alpha, { displayName: "Ari Integração", heritage: "auren", vocation: "wanderer" }),
        completeCharacterCreation(beta, { displayName: "Bela Integração", heritage: "nix", vocation: "pathfinder" }),
      ]);
      const alphaContracts = await listBountyContracts(alpha.id);
      const betaContracts = await listBountyContracts(beta.id);
      const alphaTarget = alphaContracts[0];
      const betaTarget = betaContracts[1] ?? betaContracts[0];

      await Promise.all([
        acceptBountyContract(alpha, alphaTarget.id),
        acceptBountyContract(beta, betaTarget.id),
      ]);
      await Promise.all([
        claimBountyContract(alpha, alphaTarget.id),
        claimBountyContract(beta, betaTarget.id),
      ]);

      const board = await getBountyLeaderboard({ activity: "all" });
      const alphaPosition = board.findIndex(row => row.characterKey === `PWEB${String(alpha.id).padStart(10, "0")}`);
      const betaPosition = board.findIndex(row => row.characterKey === `PWEB${String(beta.id).padStart(10, "0")}`);
      expect(alphaPosition).toBeGreaterThanOrEqual(0);
      expect(betaPosition).toBeGreaterThanOrEqual(0);
      expect((await listBountyContracts(alpha.id)).find(contract => contract.id === alphaTarget.id)?.claim?.status).toBe("claimed");
      expect((await listBountyContracts(beta.id)).find(contract => contract.id === betaTarget.id)?.claim?.status).toBe("claimed");
      if (betaTarget.rewardPoints > alphaTarget.rewardPoints) expect(betaPosition).toBeLessThan(alphaPosition);
    } finally {
      for (const userId of userIds) {
        await db.delete(bountyClaims).where(eq(bountyClaims.userId, userId));
        await db.delete(characterProfiles).where(eq(characterProfiles.userId, userId));
        await db.delete(users).where(eq(users.id, userId));
      }
    }
  }, 20_000);
});
