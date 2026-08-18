import { promises as fs } from "node:fs";
import path from "node:path";
import { z } from "zod";
import { notifyOwner } from "./notification";
import { adminProcedure, publicProcedure, router } from "./trpc";

const adminDir = path.join(process.cwd(), "engine", "live", "admin");
const controlsPath = path.join(adminDir, "controls.json");
const grantsPath = path.join(adminDir, "divine_grants.json");
const engines = ["jordh", "tlaloc", "hecate", "angra", "citadel"] as const;
const qualityKeys = ["spawn", "craft", "masterpiece"] as const;

export type WorldControls = { engines: Record<string, boolean>; quality: Record<string, boolean> };
export const defaultWorldControls = (): WorldControls => ({
  engines: Object.fromEntries(engines.map(engine => [engine, true])),
  quality: Object.fromEntries(qualityKeys.map(key => [key, true])),
});

export function normalizeWorldControls(value: unknown): WorldControls {
  const defaults = defaultWorldControls();
  if (!value || typeof value !== "object") return defaults;
  const raw = value as Partial<WorldControls>;
  for (const key of engines) if (typeof raw.engines?.[key] === "boolean") defaults.engines[key] = raw.engines[key];
  for (const key of qualityKeys) if (typeof raw.quality?.[key] === "boolean") defaults.quality[key] = raw.quality[key];
  return defaults;
}

async function readControls() {
  try { return normalizeWorldControls(JSON.parse(await fs.readFile(controlsPath, "utf8"))); }
  catch { return defaultWorldControls(); }
}
async function writeControls(controls: WorldControls) {
  await fs.mkdir(adminDir, { recursive: true });
  const temp = `${controlsPath}.tmp`;
  await fs.writeFile(temp, JSON.stringify(controls, null, 2), "utf8");
  await fs.rename(temp, controlsPath);
  return controls;
}
async function readGrants(): Promise<Record<string, unknown>[]> {
  try { const value: unknown = JSON.parse(await fs.readFile(grantsPath, "utf8")); return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object") : []; }
  catch { return []; }
}

export const systemRouter = router({
  health: publicProcedure.input(z.object({ timestamp: z.number().min(0, "timestamp cannot be negative") })).query(() => ({ ok: true })),
  notifyOwner: adminProcedure.input(z.object({ title: z.string().min(1, "title is required"), content: z.string().min(1, "content is required") })).mutation(async ({ input }) => ({ success: await notifyOwner(input) } as const)),
  worldControls: adminProcedure.query(async () => ({ controls: await readControls(), engines, qualityKeys })),
  setWorldControl: adminProcedure.input(z.object({ group: z.enum(["engines", "quality"]), key: z.string(), enabled: z.boolean() })).mutation(async ({ input }) => {
    const allowed = input.group === "engines" ? engines : qualityKeys;
    if (!(allowed as readonly string[]).includes(input.key)) throw new Error("Controle desconhecido");
    const controls = await readControls();
    controls[input.group][input.key] = input.enabled;
    return { controls: await writeControls(controls) };
  }),
  grantDivine: adminProcedure.input(z.object({ recipientEntityId: z.string().min(1).max(120), objectVnum: z.string().regex(/^O\d{14}$/), eventId: z.string().min(3).max(80) })).mutation(async ({ input, ctx }) => {
    const queue = await readGrants();
    const id = `grant_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
    queue.push({ id, status: "pending", recipient_entity_id: input.recipientEntityId, object_vnum: input.objectVnum, event_id: input.eventId, granted_by: ctx.user.id, requested_at: Date.now() });
    await fs.mkdir(adminDir, { recursive: true });
    await fs.writeFile(grantsPath, JSON.stringify(queue, null, 2), "utf8");
    return { id, status: "pending" as const };
  }),
  divineGrants: adminProcedure.query(async () => ({ grants: (await readGrants()).slice(-20).reverse() })),
});
