import { beforeEach, describe, expect, it, vi } from "vitest";

const methods = vi.hoisted(() => ({
  getOrCreateCharacterProfile: vi.fn(),
  completeCharacterCreation: vi.fn(),
  listBountyContracts: vi.fn(),
  acceptBountyContract: vi.fn(),
  claimBountyContract: vi.fn(),
  getBountyLeaderboard: vi.fn(),
  getPartyState: vi.fn(),
  createParty: vi.fn(),
  joinParty: vi.fn(),
  leaveParty: vi.fn(),
  acceptPartyBountyContract: vi.fn(),
  claimPartyBountyContract: vi.fn(),
}));

vi.mock("./db", () => methods);
vi.mock("./mudBridge", () => ({ getOnlinePlayers: vi.fn(() => []) }));

import { appRouter } from "./routers";

const user = { id: 42, openId: "test-open-id", name: "Neris", role: "user" };
const caller = () => appRouter.createCaller({ user } as never);

describe("procedimentos de criação e recompensas", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    methods.completeCharacterCreation.mockResolvedValue({ displayName: "Neris", creationComplete: 1 });
    methods.listBountyContracts.mockResolvedValue([]);
    methods.acceptBountyContract.mockResolvedValue({ status: "accepted" });
    methods.claimBountyContract.mockResolvedValue({ wallet: 120 });
    methods.getBountyLeaderboard.mockResolvedValue([]);
    methods.getPartyState.mockResolvedValue(null);
    methods.createParty.mockResolvedValue({ joinCode: "A1B2C3D4" });
    methods.joinParty.mockResolvedValue({ joinCode: "A1B2C3D4" });
    methods.leaveParty.mockResolvedValue({ success: true });
    methods.acceptPartyBountyContract.mockResolvedValue({ status: "accepted" });
    methods.claimPartyBountyContract.mockResolvedValue({ wallets: [] });
  });

  it("rejeita nomes de criação curtos antes de acessar a persistência", async () => {
    await expect(caller().character.completeCreation({ displayName: "Al", heritage: "auren", vocation: "wanderer" })).rejects.toThrow();
    expect(methods.completeCharacterCreation).not.toHaveBeenCalled();
  });

  it("encaminha uma criação completa para o perfil autenticado", async () => {
    await caller().character.completeCreation({ displayName: "Neris Vale", heritage: "silvano", vocation: "arcanist" });
    expect(methods.completeCharacterCreation).toHaveBeenCalledWith(user, { displayName: "Neris Vale", heritage: "silvano", vocation: "arcanist" });
  });

  it("mantém a identidade autenticada ao aceitar e resgatar contratos", async () => {
    await caller().bounty.accept({ contractId: 3 });
    await caller().bounty.claim({ contractId: 3 });
    expect(methods.acceptBountyContract).toHaveBeenCalledWith(user, 3);
    expect(methods.claimBountyContract).toHaveBeenCalledWith(user, 3);
  });

  it("encaminha filtros reais de herança, vocação e atividade ao placar", async () => {
    await caller().bounty.leaderboard({ heritage: "ferrum", vocation: "vanguard", activity: "7d" });
    expect(methods.getBountyLeaderboard).toHaveBeenCalledWith({ heritage: "ferrum", vocation: "vanguard", activity: "7d" });
  });

  it("mantém a identidade autenticada em todas as ações do grupo cooperativo", async () => {
    await caller().party.create();
    await caller().party.join({ joinCode: "A1B2C3D4" });
    await caller().party.acceptBounty({ contractId: 2 });
    await caller().party.claimBounty({ contractId: 2 });
    await caller().party.leave();
    expect(methods.createParty).toHaveBeenCalledWith(user);
    expect(methods.joinParty).toHaveBeenCalledWith(user, "A1B2C3D4");
    expect(methods.acceptPartyBountyContract).toHaveBeenCalledWith(user, 2);
    expect(methods.claimPartyBountyContract).toHaveBeenCalledWith(user, 2);
    expect(methods.leaveParty).toHaveBeenCalledWith(user);
  });

  it("rejeita um código cooperativo malformado antes de acessar a persistência", async () => {
    await expect(caller().party.join({ joinCode: "inválido" })).rejects.toThrow();
    expect(methods.joinParty).not.toHaveBeenCalled();
  });
});
