export const MUD_STATUS_PREFIX = "\u001b]9;AET_STATUS;";
export const MUD_STATUS_SUFFIX = "\u0007";

export type MudInventoryItem = {
  name: string;
  quantity: number;
  vnum?: string;
};

export type MudStatus = {
  characterName: string;
  characterKey: string;
  hp: number;
  maxHp: number;
  mana: number;
  maxMana: number;
  stamina: number;
  maxStamina: number;
  level: number;
  xp: number;
  xpToNext: number;
  location: {
    id: string;
    name: string;
    zoneId: string;
    zoneName: string;
    continentName: string;
    regionName: string;
    districtName: string;
    exits: string[];
  };
  inventory: MudInventoryItem[];
  systems: {
    wallet: number;
    timePhase: string;
    calendar?: {
      year: number;
      dayOfYear: number;
      day: number;
      month: string;
      monthNumber: number;
      monthEpithet: string;
      season: string;
      seasonName: string;
      seasonClimate: string;
      seasonLore: string;
      dayOfSeason: number;
      hour: number;
      moons: Record<string, { name: string; phase: string; phaseName: string; day: number }>;
    };
    className: string;
    heritage?: Record<string, unknown>;
    abilities?: Record<string, unknown>;
    vocationTree?: Array<{
      key: string;
      title: string;
      detail: string;
      tier: number;
      trainingSkill: string;
      requiredLevel: number;
      currentLevel: number;
      prerequisite: string | null;
      unlocked: boolean;
    }>;
    quests: Array<{ id: string; progress: number; done: boolean }>;
    factions: Record<string, number>;
    mutation: { name?: string; expires_at?: number };
    combat?: {
      states: string[];
      effects: Array<{
        id: string;
        remainingTicks: number;
        damageType: string;
        modifier: number;
      }>;
      corruption?: { amount: number; expiresAt: number; source: string } | null;
    };
    soul?: {
      isGhost: boolean;
      room: string;
      expiresAt: number;
      remainingTicks: number;
      spheres: Array<{
        key: string;
        name: string;
        level: number;
        effect: string;
        value: number;
      } | null>;
      bonuses: Record<string, number>;
    };
    citadel?: {
      cityId?: string;
      name?: string;
      cycle?: number;
      population?: { citizens?: number; morale?: number };
      mayor?: { name?: string; legitimacy?: number };
      market?: { scarcity?: number };
      defense?: { garrison?: number; readiness?: number; horde_units?: number };
      campaign?: { status?: string; target?: string | null; committed_units?: number };
      projects?: Record<string, { name?: string; status?: string; progress?: number }>;
      relations?: Record<string, { stance?: string; trust?: number; trade?: number; tension?: number }>;
    };
  };
  updatedAt: number;
};

export type MudFrameResult = {
  output: string;
  statuses: MudStatus[];
  remainder: string;
};

/**
 * Removes Aethernus' out-of-band status frames from telnet output while
 * preserving incomplete frames for the next network chunk.
 */
export function consumeMudFrames(input: string): MudFrameResult {
  const output: string[] = [];
  const statuses: MudStatus[] = [];
  let cursor = 0;

  while (cursor < input.length) {
    const frameStart = input.indexOf(MUD_STATUS_PREFIX, cursor);
    if (frameStart === -1) {
      const remaining = input.slice(cursor);
      const suffixLength = longestPrefixSuffix(remaining, MUD_STATUS_PREFIX);
      output.push(remaining.slice(0, remaining.length - suffixLength));
      return {
        output: output.join(""),
        statuses,
        remainder: suffixLength ? remaining.slice(-suffixLength) : "",
      };
    }

    output.push(input.slice(cursor, frameStart));
    const payloadStart = frameStart + MUD_STATUS_PREFIX.length;
    const frameEnd = input.indexOf(MUD_STATUS_SUFFIX, payloadStart);

    if (frameEnd === -1) {
      return {
        output: output.join(""),
        statuses,
        remainder: input.slice(frameStart),
      };
    }

    const rawPayload = input.slice(payloadStart, frameEnd);
    try {
      const status = JSON.parse(rawPayload) as MudStatus;
      if (typeof status.characterKey === "string" && typeof status.hp === "number") {
        statuses.push(status);
      }
    } catch {
      // A malformed status frame must never hide a real terminal message.
      output.push(input.slice(frameStart, frameEnd + MUD_STATUS_SUFFIX.length));
    }
    cursor = frameEnd + MUD_STATUS_SUFFIX.length;
  }

  return { output: output.join(""), statuses, remainder: "" };
}

function longestPrefixSuffix(value: string, prefix: string): number {
  const maximum = Math.min(value.length, prefix.length - 1);
  for (let length = maximum; length > 0; length -= 1) {
    if (value.endsWith(prefix.slice(0, length))) return length;
  }
  return 0;
}

export function parseMudCommand(payload: string): string | null {
  try {
    const message = JSON.parse(payload) as { type?: string; command?: unknown };
    if (message.type !== "command" || typeof message.command !== "string") return null;

    const command = message.command.replace(/[\u0000\r\n]/g, "").trim();
    if (!command || command.length > 512) return null;
    return command;
  } catch {
    return null;
  }
}

export const MUD_COMMAND_HINTS = [
  "olhar",
  "norte",
  "sul",
  "leste",
  "oeste",
  "inventario",
  "necessidades",
  "atacar",
  "coletar",
  "examinar",
  "quests",
  "aceitar",
  "facção",
  "jurar",
  "mutações",
  "classe",
  "carteira",
  "comprar",
  "vender",
  "hora",
  "ajuda",
  "sair",
];
