import { describe, expect, it } from "vitest";
import { parseAnsiRuns } from "./ansi";

describe("parseAnsiRuns", () => {
  it("interpreta cores ANSI 16-color e reset", () => {
    const runs = parseAnsiRuns("\x1b[31mperigo\x1b[0m seguro");
    expect(runs).toEqual([
      { text: "perigo", style: { color: "#fb7185" } },
      { text: " seguro", style: {} },
    ]);
  });

  it("converte MUDCOLOR e ANSI 256-color em estilos seguros", () => {
    const mud = parseAnsiRuns("{c_node}cristal{c_reset}");
    const xterm = parseAnsiRuns("\x1b[38;5;130mterra");
    expect(mud[0]).toEqual({ text: "cristal", style: { color: "#67e8f9" } });
    expect(xterm[0]?.style.color).toBe("rgb(175, 95, 0)");
  });
});
