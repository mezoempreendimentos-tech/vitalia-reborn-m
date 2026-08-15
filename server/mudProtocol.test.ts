import { describe, expect, it } from "vitest";
import { MUD_STATUS_PREFIX, MUD_STATUS_SUFFIX, consumeMudFrames, parseMudCommand } from "./mudProtocol";

const status = {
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

  it("aceita somente comandos JSON seguros e limitados", () => {
    expect(parseMudCommand(JSON.stringify({ type: "command", command: " olhar " }))).toBe("olhar");
    expect(parseMudCommand(JSON.stringify({ type: "command", command: "\n" }))).toBeNull();
    expect(parseMudCommand(JSON.stringify({ type: "other", command: "olhar" }))).toBeNull();
  });
});
