import { mkdir, readFile, rename, writeFile } from "fs/promises";
import path from "path";

export type BountyProof = {
  id: string;
  playerId: string;
  hunterId: string;
  rank: number;
  createdAt: number;
  claimedBy?: number;
};

const LIVE_ROOT = path.join(process.cwd(), "engine", "live");
const PROOFS_FILE = path.join(LIVE_ROOT, "nemesis", "bounty_completions.json");
const WALLETS_FILE = path.join(LIVE_ROOT, "midas", "wallets.json");

async function readJson<T>(file: string, fallback: T): Promise<T> {
  try {
    return JSON.parse(await readFile(file, "utf8")) as T;
  } catch {
    return fallback;
  }
}

async function writeJson(file: string, value: unknown): Promise<void> {
  await mkdir(path.dirname(file), { recursive: true });
  const temporary = `${file}.${process.pid}.tmp`;
  await writeFile(temporary, JSON.stringify(value, null, 2), "utf8");
  await rename(temporary, file);
}

export async function consumeBountyProof(characterKey: string, minimumRank: number, userId: number): Promise<BountyProof | null> {
  const proofs = await readJson<BountyProof[]>(PROOFS_FILE, []);
  const proof = proofs.find(item => item.playerId === characterKey && item.rank >= minimumRank && !item.claimedBy);
  if (!proof) return null;
  proof.claimedBy = userId;
  await writeJson(PROOFS_FILE, proofs);
  return proof;
}

export async function rewardWallet(characterKey: string, copper: number): Promise<number> {
  const wallets = await readJson<Record<string, number>>(WALLETS_FILE, {});
  const total = Math.max(0, Number(wallets[characterKey] ?? 40) + copper);
  wallets[characterKey] = total;
  await writeJson(WALLETS_FILE, wallets);
  return total;
}
