import { describe, expect, it } from "vitest";
import type { MudStatus } from "./mudProtocol";
import { MUD_STATUS_PREFIX, MUD_STATUS_SUFFIX, consumeMudFrames, parseMudCommand } from "./mudProtocol";

const status: MudStatus = {
  characterName: "Ardent",
  characterKey: "PWEB00000001",
  hp: 90,
  maxHp: 100,
  mana: 60,
  maxMana: 100,
  stamina: 100,
  maxStamina: 100,
  level: 1,
  xp: 0,
  xpToNext: 100,
  location: { id: "R010101010001", name: "Limbo", exits: ["norte"] },
  inventory: [],
  systems: {
    wallet: 0,
    timePhase: "aurora",
    calendar: {
      year: 1, dayOfYear: 1, day: 1, month: "Elarin", monthNumber: 1,
      monthEpithet: "da Primeira Brasa", season: "ashfall", seasonName: "A Queda das Cinzas",
      seasonClimate: "calor severo e tempestades de cobre", seasonLore: "O céu racha.", dayOfSeason: 1, hour: 0,
      moons: {
        vael: { name: "Vael", phase: "new", phaseName: "nova", day: 1 },
        dusca: { name: "Dusca", phase: "full", phaseName: "cheia", day: 1 },
      },
    },
    className: "Errante",
    quests: [],
    factions: {},
    mutation: {},
    combat: {
      states: ["corrupted", "silenced"],
      effects: [{ id: "miasma_khar", remainingTicks: 3, damageType: "shadow", modifier: -9 }],
      corruption: { amount: 18, expiresAt: 1_726_000_000_000, source: "veio_de_khar" },
    },
    citadel: {
      cycle: 42,
      population: { citizens: 340, morale: 76 },
      mayor: { name: "Aurelia Varo", legitimacy: 68 },
      campaign: { status: "mobilizing", target: "marca_de_tior", committed_units: 12 },
    },
  },
  updatedAt: 1,
};

describe("mudProtocol", () => {
  it("separa saída de terminal e status fora de banda", () => {
    const frame = `${MUD_STATUS_PREFIX}${JSON.stringify(status)}${MUD_STATUS_SUFFIX}`;
    const result = consumeMudFrames(`Bem-vindo\r\n${frame}> `);

    expect(result.output).toBe("Bem-vindo\r\n> ");
    expect(result.statuses).toEqual([status]);
    expect(result.remainder).toBe("");
  });

  it("preserva um frame fragmentado para o próximo pacote", () => {
    const frame = `${MUD_STATUS_PREFIX}${JSON.stringify(status)}${MUD_STATUS_SUFFIX}`;
    const split = Math.floor(frame.length / 2);
    const first = consumeMudFrames(`texto${frame.slice(0, split)}`);
    const second = consumeMudFrames(`${first.remainder}${frame.slice(split)}`);

    expect(first.output).toBe("texto");
    expect(first.statuses).toHaveLength(0);
    expect(second.statuses).toEqual([status]);
  });

  it("mantém corrupção e efeitos de combate no contrato AET_STATUS", () => {
    const frame = `${MUD_STATUS_PREFIX}${JSON.stringify(status)}${MUD_STATUS_SUFFIX}`;
    const result = consumeMudFrames(frame);
    const combat = result.statuses[0]?.systems.combat;

    expect(combat?.states).toContain("corrupted");
    expect(combat?.corruption).toEqual({
      amount: 18,
      expiresAt: 1_726_000_000_000,
      source: "veio_de_khar",
    });
    expect(combat?.effects[0]).toMatchObject({ id: "miasma_khar", damageType: "shadow" });
  });

  it("preserva o resumo cívico da Cidadela no contrato AET_STATUS", () => {
    const frame = `${MUD_STATUS_PREFIX}${JSON.stringify(status)}${MUD_STATUS_SUFFIX}`;
    const result = consumeMudFrames(frame);
    const citadel = result.statuses[0]?.systems.citadel;

    expect(citadel).toMatchObject({
      cycle: 42,
      population: { citizens: 340 },
      mayor: { name: "Aurelia Varo" },
      campaign: { status: "mobilizing", committed_units: 12 },
    });
  });

  it("preserva o calendário de treze meses e as duas luas no contrato AET_STATUS", () => {
    const result = consumeMudFrames(`${MUD_STATUS_PREFIX}${JSON.stringify(status)}${MUD_STATUS_SUFFIX}`);
    expect(result.statuses[0]?.systems.calendar).toMatchObject({
      year: 1,
      month: "Elarin",
      season: "ashfall",
      moons: { vael: { phase: "new" }, dusca: { phase: "full" } },
    });
  });

  it("aceita somente comandos JSON seguros e limitados", () => {
    expect(parseMudCommand(JSON.stringify({ type: "command", command: " olhar " }))).toBe("olhar");
    expect(parseMudCommand(JSON.stringify({ type: "command", command: "\n" }))).toBeNull();
    expect(parseMudCommand(JSON.stringify({ type: "other", command: "olhar" }))).toBeNull();
  });
});
