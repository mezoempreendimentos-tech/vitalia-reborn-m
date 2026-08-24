// =============================================================================
// mudBridge.ts — Ponte "séria" entre o cliente React e o núcleo Aethernus
// =============================================================================
// Manus-free: autenticação por nome+senha via authStore (engine/live/auth/users.json).
// O engine Python só recebe o characterKey resolvido via @AETHERNUS_WEB — não
// sabe que senha existe.
//
// Protocolo WS:
//   1) bridge → client { type: "auth_required" }            (ao abrir)
//   2) client → bridge { type: "auth_check", name }          (consulta leve)
//      bridge → client { type: "auth_state", state: "exists"|"new" }
//   3a) client → bridge { type: "auth_login", name, password }
//       bridge → client { type: "auth_result", state: "ok"|"error", user?, error? }
//   3b) client → bridge { type: "auth_create", name, password, heritage, vocation }
//       bridge → client { type: "auth_result", state: "ok"|"error", user?, error? }
//   4) client → bridge { type: "connect" }                    (após auth_result.ok)
//      bridge → client { type: "connection", state: "connecting"|"connected"|"closed"|"error", character? }
//   5) client → bridge { type: "command", command }           (gameplay)
//      bridge → client { type: "output", output }             (telnet stdout)
//      bridge → client { type: "status", status }             (frame @AETHERNUS_WEB)
// =============================================================================

import { spawn, type ChildProcess } from "child_process";
import type { IncomingMessage, Server } from "http";
import net from "net";
import path from "path";
import { existsSync } from "fs";
import { randomUUID } from "crypto";
import { WebSocket, WebSocketServer } from "ws";
import { findByName, loginUser, registerUser, type PublicAuthUser } from "./authStore";
import { consumeMudFrames, parseMudCommand, type MudStatus } from "./mudProtocol";

const MUD_WS_PATH = "/api/mud";
const TELNET_HOST = "127.0.0.1";
const TELNET_PORT = Number(process.env.AETHERNUS_TELNET_PORT ?? "4010");
const ENGINE_ROOT = path.join(process.cwd(), "engine");

type ActiveSession = {
  id: string;
  characterKey: string;
  displayName: string;
  socket: net.Socket;
};

export type OnlinePlayer = {
  characterKey: string;
  displayName: string;
};

export type MudSession = {
  send(command: string): void;
  close(): void;
};

class AethernusBridge {
  private process: ChildProcess | null = null;
  private starting: Promise<void> | null = null;
  private readonly sessions = new Map<string, ActiveSession>();
  private lastEngineIssue: string | null = null;

  getOnlinePlayers(): OnlinePlayer[] {
    return Array.from(this.sessions.values()).map(({ characterKey, displayName }) => ({ characterKey, displayName }));
  }

  /**
   * Abre um socket telnet dedicado para o characterKey e envia o frame
   * @AETHERNUS_WEB. O engine já trata de restaurar/criar a personagem e
   * começar a mandar output. A bridge só retransmite entre telnet e WS.
   */
  private async openTelnetForCharacter(
    user: PublicAuthUser,
    onOutput: (output: string) => void,
    onStatus: (status: MudStatus) => void,
    onClosed: (reason?: string) => void,
  ): Promise<MudSession> {
    await this.ensureWorld();
    return new Promise((resolve, reject) => {
      const socket = net.createConnection({ host: TELNET_HOST, port: TELNET_PORT });
      const sessionId = randomUUID();
      let statusBuffer = "";
      let settled = false;

      const connectionDeadline = setTimeout(() => {
        if (!settled) socket.destroy(new Error("Tempo esgotado ao abrir a sessão telnet."));
      }, 15_000);

      const rejectOnce = (error: Error) => {
        if (settled) return;
        settled = true;
        reject(error);
      };

      socket.setNoDelay(true);
      socket.setTimeout(15_000, () => {
        socket.destroy(new Error("Tempo esgotado ao conectar ao núcleo Aethernus."));
      });

      socket.once("connect", () => {
        clearTimeout(connectionDeadline);
        socket.setTimeout(0);
        const session: ActiveSession = {
          id: sessionId,
          characterKey: user.characterKey,
          displayName: user.displayName,
          socket,
        };
        this.sessions.set(sessionId, session);
        socket.write(`@AETHERNUS_WEB ${JSON.stringify({
          userId: 0,
          characterKey: user.characterKey,
          displayName: user.displayName,
          heritage: user.heritage,
          vocation: user.vocation,
        })}\n`);
        setTimeout(() => {
          if (!socket.destroyed) socket.write("olhar\n");
        }, 150);
        settled = true;
        resolve({
          send: command => socket.write(`${command}\n`),
          close: () => socket.destroy(),
        });
      });

      socket.on("data", chunk => {
        const frame = consumeMudFrames(statusBuffer + chunk.toString("utf8"));
        statusBuffer = frame.remainder;
        if (frame.output) onOutput(frame.output);
        frame.statuses.forEach(onStatus);
      });

      socket.on("error", error => {
        clearTimeout(connectionDeadline);
        console.error("[Aethernus] Falha na conexão telnet da sessão:", error.message);
        if (!settled) rejectOnce(error);
      });

      socket.on("close", () => {
        clearTimeout(connectionDeadline);
        this.sessions.delete(sessionId);
        if (!settled) rejectOnce(new Error("A conexão inicial com o mundo foi encerrada."));
        onClosed("A sessão com o mundo foi encerrada.");
      });
    });
  }

  async shutdown(): Promise<void> {
    Array.from(this.sessions.values()).forEach(session => session.socket.destroy());
    this.sessions.clear();
    if (this.process && !this.process.killed) {
      this.process.kill("SIGTERM");
    }
    this.process = null;
  }

  private async ensureWorld(): Promise<void> {
    if (this.process && !this.process.killed) return;
    if (this.starting) return this.starting;

    const start = new Promise<void>((resolve, reject) => {
      if (!existsSync(ENGINE_ROOT)) {
        reject(new Error(`O diretório do núcleo Aethernus não foi encontrado: ${ENGINE_ROOT}`));
        return;
      }
      console.info(`[Aethernus] Iniciando núcleo Python em ${ENGINE_ROOT} na porta ${TELNET_PORT}.`);
      const child = spawn(process.env.AETHERNUS_PYTHON_BIN ?? "python3", ["main.py"], {
        cwd: ENGINE_ROOT,
        env: {
          ...process.env,
          YGGDRASIL_TELNET_HOST: TELNET_HOST,
          YGGDRASIL_TELNET_PORT: String(TELNET_PORT),
          YGGDRASIL_TICK_SECONDS: process.env.AETHERNUS_TICK_SECONDS ?? "3",
          YGGDRASIL_DEV: process.env.NODE_ENV === "production" ? "0" : "1",
        },
        stdio: ["ignore", "pipe", "pipe"],
      });

      this.process = child;
      let diagnostic = "";
      const retainDiagnostic = (data: Buffer) => {
        diagnostic = `${diagnostic}${data.toString("utf8")}`.slice(-1_500);
      };
      child.stdout.on("data", data => {
        retainDiagnostic(data);
        const text = data.toString("utf8").trim();
        if (text) console.info(`[Yggdrasil] ${text}`);
      });
      child.stderr.on("data", data => {
        retainDiagnostic(data);
        const text = data.toString("utf8").trim();
        if (text) console.info(`[Yggdrasil] ${text}`);
      });
      child.once("error", error => {
        this.lastEngineIssue = error.message;
        this.process = null;
        reject(new Error("Não foi possível iniciar o núcleo Python do Aethernus."));
      });
      child.once("exit", () => {
        if (this.process === child) this.process = null;
        if (diagnostic) this.lastEngineIssue = diagnostic.replace(/[\r\n]+/g, " ").slice(-500);
        console.warn("[Aethernus] O processo Python foi encerrado.", this.lastEngineIssue ?? "");
      });

      void this.waitForWorld().then(resolve).catch(error => {
        child.kill("SIGTERM");
        this.process = null;
        this.lastEngineIssue = error.message;
        console.error("[Aethernus] O núcleo Python não iniciou:", diagnostic || error.message);
        reject(error);
      });
    }).finally(() => {
      this.starting = null;
    });

    this.starting = start;
    return start;
  }

  private async waitForWorld(): Promise<void> {
    const startedAt = Date.now();
    while (Date.now() - startedAt < 12_000) {
      const reachable = await new Promise<boolean>(resolve => {
        const probe = net.createConnection({ host: TELNET_HOST, port: TELNET_PORT });
        const deadline = setTimeout(() => {
          probe.destroy();
          resolve(false);
        }, 1_000);
        probe.once("connect", () => {
          clearTimeout(deadline);
          probe.destroy();
          resolve(true);
        });
        probe.once("error", () => {
          clearTimeout(deadline);
          resolve(false);
        });
      });
      if (reachable) {
        console.info(`[Aethernus] Mundo disponível em ${TELNET_HOST}:${TELNET_PORT}.`);
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 180));
    }
    throw new Error("O mundo Aethernus não respondeu durante a inicialização.");
  }
}

const bridge = new AethernusBridge();

export function getOnlinePlayers(): OnlinePlayer[] {
  return bridge.getOnlinePlayers();
}

export function registerMudWebSocket(server: Server): void {
  const wss = new WebSocketServer({ noServer: true, clientTracking: false });

  server.on("upgrade", (request, socket, head) => {
    const url = new URL(request.url ?? "/", `http://${request.headers.host ?? "localhost"}`);
    if (url.pathname !== MUD_WS_PATH) return;
    // Ponte é Manus-free: aceita upgrade sem auth. A auth real (nome+senha)
    // acontece dentro do protocolo, depois do upgrade.
    wss.handleUpgrade(request, socket, head, ws => {
      void handleClient(ws);
    });
  });
}

type ClientState =
  | { kind: "auth_pending"; user: null }
  | { kind: "authenticated"; user: PublicAuthUser }
  | { kind: "in_game"; user: PublicAuthUser };

async function handleClient(ws: WebSocket): Promise<void> {
  let state: ClientState = { kind: "auth_pending", user: null };
  let mudSession: MudSession | null = null;
  let didClose = false;

  const safeSend = (value: unknown) => {
    if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(value));
  };
  const close = (reason?: string) => {
    if (didClose) return;
    didClose = true;
    mudSession?.close();
    if (reason) safeSend({ type: "connection", state: "closed", reason });
    if (ws.readyState === WebSocket.OPEN) ws.close();
  };

  safeSend({ type: "auth_required" });

  ws.on("message", async raw => {
    if (didClose) return;
    let msg: { type?: unknown; [k: string]: unknown };
    try {
      msg = JSON.parse(raw.toString()) as { type?: unknown; [k: string]: unknown };
    } catch {
      // Se o cliente mandar JSON malformado durante a gameplay, tenta tratar
      // como comando cru (modo telnet-like). Em estado de auth, ignora.
      if (state.kind === "in_game") {
        const text = raw.toString().replace(/[\u0000\r\n]/g, "").trim();
        if (text) mudSession?.send(text);
      }
      return;
    }

    if (msg.type === "auth_check" && typeof msg.name === "string") {
      const exists = !!findByName(msg.name);
      safeSend({ type: "auth_state", state: exists ? "exists" : "new" });
      return;
    }

    if (msg.type === "auth_login" && typeof msg.name === "string" && typeof msg.password === "string") {
      const result = await loginUser({ name: msg.name, password: msg.password });
      if ("error" in result) {
        safeSend({ type: "auth_result", state: "error", error: result.error });
        return;
      }
      state = { kind: "authenticated", user: result.user };
      safeSend({ type: "auth_result", state: "ok", user: result.user });
      return;
    }

    if (
      msg.type === "auth_create" &&
      typeof msg.name === "string" &&
      typeof msg.password === "string" &&
      typeof msg.heritage === "string" &&
      typeof msg.vocation === "string"
    ) {
      const result = await registerUser({
        name: msg.name,
        password: msg.password,
        heritage: msg.heritage as Parameters<typeof registerUser>[0]["heritage"],
        vocation: msg.vocation as Parameters<typeof registerUser>[0]["vocation"],
      });
      if ("error" in result) {
        safeSend({ type: "auth_result", state: "error", error: result.error });
        return;
      }
      state = { kind: "authenticated", user: result.user };
      safeSend({ type: "auth_result", state: "ok", user: result.user });
      return;
    }

    if (msg.type === "connect") {
      if (state.kind !== "authenticated") {
        safeSend({ type: "connection", state: "error", reason: "Autentique-se antes de conectar ao mundo." });
        return;
      }
      const user = state.user;
      safeSend({ type: "connection", state: "connecting", character: user });
      try {
        mudSession = await bridge["openTelnetForCharacter"](
          user,
          output => safeSend({ type: "output", output }),
          status => safeSend({ type: "status", status }),
          reason => close(reason),
        );
        state = { kind: "in_game", user };
        safeSend({ type: "connection", state: "connected", character: user });
      } catch (error) {
        console.error("[Aethernus] Falha ao abrir sessão do jogador:", error);
        safeSend({ type: "connection", state: "error", reason: "Não foi possível abrir sua sessão no mundo." });
        close();
      }
      return;
    }

    if (msg.type === "command" && state.kind === "in_game") {
      const cmd = parseMudCommand(JSON.stringify(msg));
      if (cmd) mudSession?.send(cmd);
      return;
    }
  });

  ws.on("close", () => close());
  ws.on("error", () => close());
}

export async function shutdownMudBridge(): Promise<void> {
  await bridge.shutdown();
}
