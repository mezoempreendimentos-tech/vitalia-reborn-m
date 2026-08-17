export type AnsiStyle = {
  color?: string;
  backgroundColor?: string;
  fontWeight?: 400 | 700;
};

export type AnsiRun = { text: string; style: AnsiStyle };

const MUD_COLORS: Record<string, string> = {
  mob: "31", mob_friendly: "32", mob_neutral: "33", mob_boss: "1;91",
  node: "36", node_resource: "1;36", item: "37", item_rare: "95", item_quest: "33", item_corpse: "90",
  exit: "34", door: "35", player: "93", player_self: "1;93", header: "1;37", damage: "91",
  heal: "92", magic: "96", xp: "33", gold: "33", error: "1;91", info: "94", muted: "90",
  lightning: "1;33", earth: "38;5;130", reset: "0",
};

const ANSI_COLORS: Record<number, string> = {
  30: "#111827", 31: "#fb7185", 32: "#86efac", 33: "#fcd34d", 34: "#93c5fd", 35: "#f0abfc", 36: "#67e8f9", 37: "#e5e7eb",
  90: "#64748b", 91: "#fda4af", 92: "#bbf7d0", 93: "#fde68a", 94: "#bfdbfe", 95: "#f5d0fe", 96: "#a5f3fc", 97: "#f8fafc",
};

function xterm256(index: number): string {
  if (index < 16) return ANSI_COLORS[[30, 31, 32, 33, 34, 35, 36, 37, 90, 91, 92, 93, 94, 95, 96, 97][index]] ?? "#e2e8f0";
  if (index >= 232) {
    const gray = Math.round(8 + (index - 232) * 10);
    return `rgb(${gray}, ${gray}, ${gray})`;
  }
  const value = index - 16;
  const cube = [0, 95, 135, 175, 215, 255];
  const red = cube[Math.floor(value / 36)];
  const green = cube[Math.floor((value % 36) / 6)];
  const blue = cube[value % 6];
  return `rgb(${red}, ${green}, ${blue})`;
}

function expandMudColorTokens(value: string) {
  return value.replace(/\{c_([a-z_]+)\}/gi, (_, name: string) => {
    const codes = MUD_COLORS[name.toLowerCase()];
    return codes ? `\x1b[${codes}m` : "";
  });
}

function applyCodes(style: AnsiStyle, codes: number[]): AnsiStyle {
  const next = { ...style };
  for (let index = 0; index < codes.length; index += 1) {
    const code = codes[index];
    if (code === 0) { delete next.color; delete next.backgroundColor; delete next.fontWeight; }
    else if (code === 1) next.fontWeight = 700;
    else if (code === 22) delete next.fontWeight;
    else if (ANSI_COLORS[code]) next.color = ANSI_COLORS[code];
    else if (code === 39) delete next.color;
    else if (code >= 40 && code <= 47) next.backgroundColor = ANSI_COLORS[code - 10];
    else if (code === 49) delete next.backgroundColor;
    else if (code === 38 && codes[index + 1] === 5 && typeof codes[index + 2] === "number") { next.color = xterm256(codes[index + 2]); index += 2; }
    else if (code === 48 && codes[index + 1] === 5 && typeof codes[index + 2] === "number") { next.backgroundColor = xterm256(codes[index + 2]); index += 2; }
  }
  return next;
}

/** Transforma SGR ANSI e tokens {c_*} do Aethernus em trechos seguros para React. */
export function parseAnsiRuns(input: string): AnsiRun[] {
  const expanded = expandMudColorTokens(input);
  const expression = /\x1b\[([0-9;]*)m/g;
  const runs: AnsiRun[] = [];
  let style: AnsiStyle = {};
  let cursor = 0;
  let match: RegExpExecArray | null;

  while ((match = expression.exec(expanded)) !== null) {
    if (match.index > cursor) runs.push({ text: expanded.slice(cursor, match.index), style });
    const codes = match[1] ? match[1].split(";").map(value => Number(value)) : [0];
    style = applyCodes(style, codes);
    cursor = expression.lastIndex;
  }
  if (cursor < expanded.length) runs.push({ text: expanded.slice(cursor), style });
  return runs.length ? runs : [{ text: "", style: {} }];
}
