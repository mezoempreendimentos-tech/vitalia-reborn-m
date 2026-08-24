// =============================================================================
// authStore.test.ts — Cobertura do auth store (registro, login, persistência)
// =============================================================================

import assert from "node:assert/strict";
import { afterEach, beforeEach, describe, it } from "node:test";
import {
  findByName,
  hashNewPassword,
  isValidName,
  isValidPassword,
  listUsers,
  loginUser,
  registerUser,
  toPublic,
  verifyPassword,
  _resetForTests,
  _simulateRestart,
} from "./authStore";

describe("authStore: password hashing", () => {
  it("hash + verify (round trip)", async () => {
    const { salt, hash } = await hashNewPassword("minha-senha-123");
    assert.ok(salt.length > 0);
    assert.ok(hash.length > 0);
    assert.equal(await verifyPassword("minha-senha-123", salt, hash), true);
  });

  it("verify rejeita senha errada", async () => {
    const { salt, hash } = await hashNewPassword("correta");
    assert.equal(await verifyPassword("errada", salt, hash), false);
  });

  it("verify rejeita salt/hash corrompidos", async () => {
    assert.equal(await verifyPassword("x", "", ""), false);
    assert.equal(await verifyPassword("x", "AAAA", "BBBB"), false);
  });
});

describe("authStore: validators", () => {
  it("isValidName: aceita pt-BR com acentos", () => {
    assert.equal(isValidName("Aurora"), true);
    assert.equal(isValidName("João da Silva"), true);
    assert.equal(isValidName("Ana-Clara"), true);
    assert.equal(isValidName("Kael_42"), true);
  });
  it("isValidName: rejeita vazio, curto, muito longo, caracteres ilegais", () => {
    assert.equal(isValidName(""), false);
    assert.equal(isValidName("a"), false);
    assert.equal(isValidName("a".repeat(33)), false);
    assert.equal(isValidName("<script>"), false);
    assert.equal(isValidName("1abc"), false);
    assert.equal(isValidName("foo;bar"), false);
  });
  it("isValidPassword: aceita faixa ok, rejeita curto e longo", () => {
    assert.equal(isValidPassword("12345"), false);
    assert.equal(isValidPassword("123456"), true);
    assert.equal(isValidPassword("a".repeat(129)), false);
    assert.equal(isValidPassword("a".repeat(128)), true);
  });
});

describe("authStore: registerUser / loginUser", () => {
  beforeEach(() => _resetForTests());
  afterEach(() => _resetForTests());

  it("registra e autentica com nome+senha", async () => {
    const reg = await registerUser({ name: "Aurora", password: "segredo-1", heritage: "humano", vocation: "guerreiro" });
    assert.ok("user" in reg, "registro deve retornar user");
    if (!("user" in reg)) return;
    assert.equal(reg.user.name, "Aurora");
    assert.equal(reg.user.characterKey, "PWEB0000000001");
    assert.equal(reg.user.heritage, "humano");
    assert.equal(reg.user.vocation, "guerreiro");

    const login = await loginUser({ name: "aurora", password: "segredo-1" });
    assert.ok("user" in login);
    if (!("user" in login)) return;
    assert.equal(login.user.name, "Aurora");
    assert.equal(login.user.characterKey, "PWEB0000000001");
  });

  it("rejeita nome duplicado (case-insensitive)", async () => {
    const r1 = await registerUser({ name: "Kael", password: "segredo-1", heritage: "elfo", vocation: "mago" });
    assert.ok("user" in r1);
    const r2 = await registerUser({ name: "kael", password: "outra-1", heritage: "elfo", vocation: "mago" });
    assert.ok("error" in r2);
    if ("error" in r2) assert.equal(r2.error.kind, "name_taken");
  });

  it("atribui characterKey sequencial", async () => {
    const a = await registerUser({ name: "Anao", password: "segredo-1", heritage: "anao", vocation: "guerreiro" });
    const b = await registerUser({ name: "Barbara", password: "segredo-1", heritage: "anao", vocation: "guerreiro" });
    if (!("user" in a) || !("user" in b)) throw new Error("registro falhou");
    assert.equal(a.user.characterKey, "PWEB0000000001");
    assert.equal(b.user.characterKey, "PWEB0000000002");
  });

  it("login rejeita senha errada (sem revelar se o nome existe)", async () => {
    await registerUser({ name: "Test", password: "correta-1", heritage: "humano", vocation: "guerreiro" });
    const r = await loginUser({ name: "Test", password: "errada-1" });
    assert.ok("error" in r);
    if ("error" in r) assert.equal(r.error.kind, "wrong_password");
  });

  it("login rejeita nome inexistente", async () => {
    const r = await loginUser({ name: "Fantasma", password: "qualquer-1" });
    assert.ok("error" in r);
    if ("error" in r) assert.equal(r.error.kind, "no_such_user");
  });

  it("register valida senha curta", async () => {
    const r = await registerUser({ name: "Xavier", password: "123", heritage: "humano", vocation: "guerreiro" });
    assert.ok("error" in r);
    if ("error" in r) assert.equal(r.error.kind, "invalid_password");
  });

  it("register valida heritage/vocation", async () => {
    const r1 = await registerUser({ name: "Ygrane", password: "ok-12345", heritage: "klingon" as never, vocation: "guerreiro" });
    assert.ok("error" in r1);
    if ("error" in r1) assert.equal(r1.error.kind, "invalid_heritage");
    const r2 = await registerUser({ name: "Yolanda", password: "ok-12345", heritage: "humano", vocation: "jedi" as never });
    assert.ok("error" in r2);
    if ("error" in r2) assert.equal(r2.error.kind, "invalid_vocation");
  });

  it("public projection não vaza hash/salt", async () => {
    const r = await registerUser({ name: "Priv", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    if (!("user" in r)) throw new Error("registro falhou");
    assert.equal((r.user as Record<string, unknown>).passwordHash, undefined);
    assert.equal((r.user as Record<string, unknown>).salt, undefined);
  });
});

describe("authStore: persistência", () => {
  beforeEach(() => _resetForTests());
  afterEach(() => _resetForTests());

  it("registro persiste em users.json e sobrevive ao cache reload", async () => {
    const r1 = await registerUser({ name: "Persistente", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    if (!("user" in r1)) throw new Error("registro falhou");
    _simulateRestart(); // limpa cache, mantém o arquivo no disco
    const found = findByName("Persistente");
    assert.ok(found);
    assert.equal(found?.characterKey, "PWEB0000000001");
    const login = await loginUser({ name: "Persistente", password: "ok-12345" });
    assert.ok("user" in login);
  });

  it("nextSeq persiste e continua sequência após restart", async () => {
    await registerUser({ name: "Perseu", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    await registerUser({ name: "Penelope", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    _simulateRestart();
    const r3 = await registerUser({ name: "Pandora", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    if (!("user" in r3)) throw new Error("registro falhou");
    assert.equal(r3.user.characterKey, "PWEB0000000003");
  });
});

describe("authStore: utilitários", () => {
  beforeEach(() => _resetForTests());
  afterEach(() => _resetForTests());

  it("findByName é case-insensitive", async () => {
    await registerUser({ name: "Misto", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    assert.ok(findByName("misto"));
    assert.ok(findByName("MISTO"));
    assert.ok(findByName("Misto"));
  });

  it("listUsers retorna projeção pública", async () => {
    await registerUser({ name: "Lior", password: "ok-12345", heritage: "humano", vocation: "guerreiro" });
    const list = listUsers();
    assert.equal(list.length, 1);
    assert.equal(list[0].name, "Lior");
    assert.equal((list[0] as Record<string, unknown>).passwordHash, undefined);
  });

  it("toPublic omite hash e salt", () => {
    const u = {
      name: "X", characterKey: "PWEB0000000099", displayName: "X",
      passwordHash: "h", salt: "s", heritage: "humano" as const, vocation: "guerreiro" as const,
      createdAt: new Date().toISOString(),
    };
    const pub = toPublic(u);
    assert.equal((pub as Record<string, unknown>).passwordHash, undefined);
    assert.equal((pub as Record<string, unknown>).salt, undefined);
    assert.equal(pub.name, "X");
  });
});
