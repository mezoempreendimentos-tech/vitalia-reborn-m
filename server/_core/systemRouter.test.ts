import { describe, expect, it } from "vitest";
import { normalizeWorldControls } from "./systemRouter";

describe("controles do mundo", () => {
  it("preserva defaults seguros e aceita somente chaves conhecidas", () => {
    const controls = normalizeWorldControls({ engines: { angra: false, inexistente: false }, quality: { craft: false } });
    expect(controls.engines.angra).toBe(false);
    expect(controls.engines.jordh).toBe(true);
    expect(controls.quality.craft).toBe(false);
    expect(controls.quality.masterpiece).toBe(true);
    expect("inexistente" in controls.engines).toBe(false);
  });
});
