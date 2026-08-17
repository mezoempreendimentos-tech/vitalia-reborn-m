import { afterEach, describe, expect, it } from "vitest";
import { mkdir, rm, writeFile } from "fs/promises";
import path from "path";

const liveRoot = path.join(process.cwd(), "engine", "live");

describe("bounty proofs", () => {
  afterEach(async () => {
    await rm(path.join(liveRoot, "nemesis"), { recursive: true, force: true });
  });

  it("consumes a valid proof only once", async () => {
    await mkdir(path.join(liveRoot, "nemesis"), { recursive: true });
    await writeFile(path.join(liveRoot, "nemesis", "bounty_completions.json"), JSON.stringify([
      { id: "proof-1", playerId: "PWEB0000000001", hunterId: "MHUNTER", rank: 2, createdAt: 1 },
    ]));
    const { consumeBountyProof } = await import("./bountyState");

    expect((await consumeBountyProof("PWEB0000000001", 2, 42))?.id).toBe("proof-1");
    expect(await consumeBountyProof("PWEB0000000001", 2, 99)).toBeNull();
  });
});
