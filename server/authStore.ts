// =============================================================================
// authStore.ts — Auth DB do Aethernus (name + password, Manus-free)
// =============================================================================
// A "ponte séria" mora aqui. O bridge usa este store para validar login e
// provisionar personagens. O engine Python NÃO sabe que senha existe —
// ele só recebe o `characterKey` resolvido via `@AETHERNUS_WEB`.
//
// Persistência: engine/live/auth/users.json (JSON, single file, escrita atômica
// via tmp + rename). Cache em memória. Sem MySQL, sem OAuth.
//
// Hash: scrypt (node:crypto) com salt de 16 bytes. timingSafeEqual na verify.
// =============================================================================

import { randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import path from "node:path";

const ENGINE_ROOT = path.join(process.cwd(), "engine");
const AUTH_DIR = path.join(ENGINE_ROOT, "live", "auth");
const USERS_FILE = path.join(AUTH_DIR, "users.json");

// Tuning scrypt. N=16384 é o default do Node; seguro o bastante pra
// senhas de um jogo single-machine. Leva ~80ms por hash, ok pra auth
// interativa (1 chamada por login).
const SCRYPT_KEYLEN = 64;
const SCRYPT_SALT_BYTES = 16;
const SCRYPT_COST = 16384;

export const NAME_PATTERN = /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9 '_,-]{2,31}$/;
export const PASSWORD_MIN = 6;
export const PASSWORD_MAX = 128;
export const HERITAGES = ["humano", "elfo", "anao", "orc", "halfling", "troll", "draconiano"] as const;
export const VOCATIONS = ["mago", "clerigo", "ladrao", "guerreiro", "druida", "bardo", "ranger"] as const;

export type Heritage = (typeof HERITAGES)[number];
export type Vocation = (typeof VOCATIONS)[number];

export type AuthUser = {
  name: string;
  characterKey: string;
  displayName: string;
  passwordHash: string;
  salt: string;
  heritage: Heritage;
  vocation: Vocation;
  createdAt: string;
};

type AuthDB = {
  users: AuthUser[];
  nextSeq: number;
};

let cache: AuthDB | null = null;

function ensureLoaded(): AuthDB {
  if (cache) return cache;
  if (!existsSync(AUTH_DIR)) mkdirSync(AUTH_DIR, { recursive: true });
  if (!existsSync(USERS_FILE)) {
    cache = { users: [], nextSeq: 1 };
    persist();
    return cache;
  }
  try {
    const raw = readFileSync(USERS_FILE, "utf8");
    const parsed = JSON.parse(raw) as Partial<AuthDB>;
    cache = {
      users: Array.isArray(parsed.users) ? parsed.users.map(normalizeUser) : [],
      nextSeq: typeof parsed.nextSeq === "number" && parsed.nextSeq > 0 ? parsed.nextSeq : deriveNextSeq(parsed.users ?? []),
    };
    return cache;
  } catch (err) {
    // Arquivo corrompido: começa do zero, loga. Single-machine, fácil de inspecionar.
    console.error("[authStore] users.json corrompido, recriando do zero:", err);
    cache = { users: [], nextSeq: 1 };
    persist();
    return cache;
  }
}

function normalizeUser(u: Partial<AuthUser>): AuthUser {
  if (!u.name || !u.characterKey) throw new Error("Registro de usuário inválido (sem name/characterKey).");
  return {
    name: u.name,
    characterKey: u.characterKey,
    displayName: u.displayName ?? u.name,
    passwordHash: u.passwordHash ?? "",
    salt: u.salt ?? "",
    heritage: (HERITAGES as readonly string[]).includes(u.heritage ?? "") ? (u.heritage as Heritage) : "humano",
    vocation: (VOCATIONS as readonly string[]).includes(u.vocation ?? "") ? (u.vocation as Vocation) : "guerreiro",
    createdAt: u.createdAt ?? new Date().toISOString(),
  };
}

function deriveNextSeq(users: Partial<AuthUser>[]): number {
  let max = 0;
  for (const u of users) {
    const m = /^PWEB(\d+)$/.exec(u.characterKey ?? "");
    if (m) {
      const n = Number(m[1]);
      if (n > max) max = n;
    }
  }
  return max + 1;
}

function persist(): void {
  if (!cache) return;
  if (!existsSync(AUTH_DIR)) mkdirSync(AUTH_DIR, { recursive: true });
  const tmp = `${USERS_FILE}.tmp`;
  writeFileSync(tmp, JSON.stringify(cache, null, 2), "utf8");
  renameSync(tmp, USERS_FILE);
}

function sanitizeName(raw: string): string {
  return raw.trim().replace(/\s+/g, " ");
}

export function isValidName(raw: string): boolean {
  return NAME_PATTERN.test(raw.trim());
}

export function isValidPassword(raw: string): boolean {
  return raw.length >= PASSWORD_MIN && raw.length <= PASSWORD_MAX;
}

export function isValidHeritage(v: string): v is Heritage {
  return (HERITAGES as readonly string[]).includes(v);
}

export function isValidVocation(v: string): v is Vocation {
  return (VOCATIONS as readonly string[]).includes(v);
}

function hashPassword(password: string, salt: Buffer): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    scrypt(password, salt, SCRYPT_KEYLEN, { N: SCRYPT_COST }, (err, key) => {
      if (err) reject(err);
      else resolve(key);
    });
  });
}

export async function hashNewPassword(password: string): Promise<{ salt: string; hash: string }> {
  const salt = randomBytes(SCRYPT_SALT_BYTES);
  const key = await hashPassword(password, salt);
  return { salt: salt.toString("base64"), hash: key.toString("base64") };
}

export async function verifyPassword(password: string, saltB64: string, hashB64: string): Promise<boolean> {
  if (!saltB64 || !hashB64) return false;
  const salt = Buffer.from(saltB64, "base64");
  const expected = Buffer.from(hashB64, "base64");
  if (expected.length !== SCRYPT_KEYLEN) return false;
  const got = await hashPassword(password, salt);
  return timingSafeEqual(got, expected);
}

export function findByName(rawName: string): AuthUser | null {
  const db = ensureLoaded();
  const name = sanitizeName(rawName).toLowerCase();
  return db.users.find(u => u.name.toLowerCase() === name) ?? null;
}

export type PublicAuthUser = Omit<AuthUser, "passwordHash" | "salt">;

export function toPublic(u: AuthUser): PublicAuthUser {
  const { passwordHash, salt, ...rest } = u;
  return rest;
}

export type RegisterInput = {
  name: string;
  password: string;
  heritage: Heritage;
  vocation: Vocation;
};

export type RegisterError =
  | { kind: "invalid_name"; message: string }
  | { kind: "invalid_password"; message: string }
  | { kind: "invalid_heritage"; message: string }
  | { kind: "invalid_vocation"; message: string }
  | { kind: "name_taken"; message: string };

export async function registerUser(input: RegisterInput): Promise<{ user: PublicAuthUser } | { error: RegisterError }> {
  const cleanName = sanitizeName(input.name);
  if (!isValidName(cleanName)) {
    return { error: { kind: "invalid_name", message: "O nome deve ter entre 3 e 32 caracteres válidos." } };
  }
  if (!isValidPassword(input.password)) {
    return { error: { kind: "invalid_password", message: `A senha deve ter entre ${PASSWORD_MIN} e ${PASSWORD_MAX} caracteres.` } };
  }
  if (!isValidHeritage(input.heritage)) {
    return { error: { kind: "invalid_heritage", message: "Espécie desconhecida." } };
  }
  if (!isValidVocation(input.vocation)) {
    return { error: { kind: "invalid_vocation", message: "Classe desconhecida." } };
  }
  const db = ensureLoaded();
  const lower = cleanName.toLowerCase();
  if (db.users.some(u => u.name.toLowerCase() === lower)) {
    return { error: { kind: "name_taken", message: "Esse nome já foi invocado no mundo." } };
  }
  const { salt, hash } = await hashNewPassword(input.password);
  const seq = db.nextSeq;
  const user: AuthUser = {
    name: cleanName,
    characterKey: `PWEB${String(seq).padStart(10, "0")}`,
    displayName: cleanName,
    passwordHash: hash,
    salt,
    heritage: input.heritage,
    vocation: input.vocation,
    createdAt: new Date().toISOString(),
  };
  db.users.push(user);
  db.nextSeq = seq + 1;
  persist();
  return { user: toPublic(user) };
}

export type LoginError =
  | { kind: "invalid_name"; message: string }
  | { kind: "invalid_password"; message: string }
  | { kind: "no_such_user"; message: string }
  | { kind: "wrong_password"; message: string };

export async function loginUser(input: { name: string; password: string }): Promise<{ user: PublicAuthUser } | { error: LoginError }> {
  const cleanName = sanitizeName(input.name);
  if (!isValidName(cleanName)) {
    return { error: { kind: "invalid_name", message: "O nome deve ter entre 3 e 32 caracteres válidos." } };
  }
  if (!isValidPassword(input.password)) {
    return { error: { kind: "invalid_password", message: `A senha deve ter entre ${PASSWORD_MIN} e ${PASSWORD_MAX} caracteres.` } };
  }
  const user = findByName(cleanName);
  if (!user) {
    return { error: { kind: "no_such_user", message: "Nenhuma personagem com esse nome habita o mundo." } };
  }
  const ok = await verifyPassword(input.password, user.salt, user.passwordHash);
  if (!ok) {
    return { error: { kind: "wrong_password", message: "A senha não confere." } };
  }
  return { user: toPublic(user) };
}

export function listUsers(): PublicAuthUser[] {
  return ensureLoaded().users.map(toPublic);
}

/** Reset programático — usado por testes. Não expor na UI.
 *  Apaga o users.json e o cache pra começar do zero entre testes. */
export function _resetForTests(): void {
  cache = null;
  if (existsSync(USERS_FILE)) {
    const tmp = `${USERS_FILE}.bak`;
    if (existsSync(tmp)) renameSync(tmp, `${tmp}.old`);
    renameSync(USERS_FILE, tmp);
  }
  if (existsSync(`${USERS_FILE}.tmp`)) {
    const tmp = `${USERS_FILE}.tmp.bak`;
    if (existsSync(tmp)) renameSync(tmp, `${tmp}.old`);
    renameSync(`${USERS_FILE}.tmp`, tmp);
  }
}

/** Simula restart do processo: mantém users.json, só limpa cache. */
export function _simulateRestart(): void {
  cache = null;
}
