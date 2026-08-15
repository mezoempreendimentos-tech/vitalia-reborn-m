import { eq } from "drizzle-orm";
import { drizzle } from "drizzle-orm/mysql2";
import { characterProfiles, type CharacterProfile, type InsertUser, type User, users } from "../drizzle/schema";
import { ENV } from "./_core/env";

let _db: ReturnType<typeof drizzle> | null = null;

export async function getDb() {
  if (!_db && process.env.DATABASE_URL) {
    try {
      _db = drizzle(process.env.DATABASE_URL);
    } catch (error) {
      console.warn("[Database] Failed to connect:", error);
      _db = null;
    }
  }
  return _db;
}

export async function upsertUser(user: InsertUser): Promise<void> {
  if (!user.openId) throw new Error("User openId is required for upsert");
  const db = await getDb();
  if (!db) throw new Error("Database not available");

  const values: InsertUser = { openId: user.openId };
  const updateSet: Record<string, unknown> = {};
  (["name", "email", "loginMethod"] as const).forEach(field => {
    if (user[field] !== undefined) {
      values[field] = user[field] ?? null;
      updateSet[field] = user[field] ?? null;
    }
  });
  if (user.lastSignedIn !== undefined) { values.lastSignedIn = user.lastSignedIn; updateSet.lastSignedIn = user.lastSignedIn; }
  if (user.role !== undefined) { values.role = user.role; updateSet.role = user.role; }
  else if (user.openId === ENV.ownerOpenId) { values.role = "admin"; updateSet.role = "admin"; }
  if (!values.lastSignedIn) values.lastSignedIn = new Date();
  if (!Object.keys(updateSet).length) updateSet.lastSignedIn = new Date();
  await db.insert(users).values(values).onDuplicateKeyUpdate({ set: updateSet });
}

export async function getUserByOpenId(openId: string) {
  const db = await getDb();
  if (!db) return undefined;
  const result = await db.select().from(users).where(eq(users.openId, openId)).limit(1);
  return result[0];
}

function makeDisplayName(user: Pick<User, "id" | "name">) {
  const cleaned = (user.name ?? "Viajante").replace(/[^a-zA-Z0-9 ' -]/g, "").trim().slice(0, 64);
  return cleaned || `Viajante ${user.id}`;
}

export async function getOrCreateCharacterProfile(user: Pick<User, "id" | "name">): Promise<Pick<CharacterProfile, "characterKey" | "displayName" | "lastRoom">> {
  const db = await getDb();
  if (!db) throw new Error("Database not available for character profile");

  const existing = await db.select().from(characterProfiles).where(eq(characterProfiles.userId, user.id)).limit(1);
  if (existing[0]) return existing[0];

  const characterKey = `PWEB${String(user.id).padStart(10, "0")}`;
  await db.insert(characterProfiles).values({ userId: user.id, characterKey, displayName: makeDisplayName(user) });
  const created = await db.select().from(characterProfiles).where(eq(characterProfiles.userId, user.id)).limit(1);
  if (!created[0]) throw new Error("Character profile was not created");
  return created[0];
}
