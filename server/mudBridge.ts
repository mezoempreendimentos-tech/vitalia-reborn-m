import { spawn, type ChildProcess } from "child_process";
import type { IncomingMessage, Server } from "http";
import net from "net";
import path from "path";
import { existsSync } from "fs";
import { randomUUID } from "crypto";
import { WebSocket, WebSocketServer } from "ws";
import type { AuthenticatedUser } from "./_core/sdk";
import { sdk } from "./_core/sdk";
import { getOrCreateCharacterProfile } from "./db";
import { consumeMudFrames, parseMudCommand, type MudStatus } from "./mudProtocol";

const MUD_WS_PATH = "/api/mud";
const TELNET_HOST = "127.0.0.1";
const TELNET_PORT = Number(process.env.AETHERNUS_TELNET_PORT ?? "4010");
const ENGINE_ROOT = path.join(process.cwd(), "engine");

type ActiveSession = {
  id: string;
  userId: number;
  displayName: string;
  characterKey: string;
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

  async openSession(
    user: AuthenticatedUser,
    profile: { characterKey: string; displayName: string; heritage: string; vocation: string },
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
          userId: user.id,
          displayName: profile.displayName,
          characterKey: profile.characterKey,
          socket,
        };
        this.sessions.set(sessionId, session);
        socket.write(`@AETHERNUS_WEB ${JSON.stringify({ userId: user.id, characterKey: profile.characterKey, displayName: profile.displayName, heritage: profile.heritage, vocation: profile.vocation })}\n`);
        // Autolook: envia "olhar" automaticamente ao entrar, pra que a sala
        // atual apareça no terminal sem o jogador precisar digitar. Pequeno
        // delay (150ms) garante que o engine consumiu o @AETHERNUS_WEB antes.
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

    const previewToken = url.searchParams.get("session");
    if (previewToken && !request.headers.authorization) {
      request.headers.authorization = `Bearer ${previewToken}`;
    }

    void authenticateUpgrade(request)
      .then(user => {
        wss.handleUpgrade(request, socket, head, ws => {
          void attachClient(ws, user);
        });
      })
      .catch(() => {
        socket.end("HTTP/1.1 401 Unauthorized\r\nConnection: close\r\n\r\n");
      });
  });
}

async function authenticateUpgrade(request: IncomingMessage): Promise<AuthenticatedUser> {
  return sdk.authenticateRequest(request as unknown as Parameters<typeof sdk.authenticateRequest>[0]);
}

async function attachClient(ws: WebSocket, user: AuthenticatedUser): Promise<void> {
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
  };

  try {
    const profile = await getOrCreateCharacterProfile(user);
    safeSend({ type: "connection", state: "connecting", character: profile });
    mudSession = await bridge.openSession(
      user,
      profile,
      output => safeSend({ type: "output", output }),
      status => safeSend({ type: "status", status }),
      reason => close(reason),
    );
    safeSend({ type: "connection", state: "connected", character: profile });
  } catch (error) {
    console.error("[Aethernus] Não foi possível criar a sessão do jogador:", error);
    safeSend({ type: "connection", state: "error", reason: "Não foi possível abrir sua sessão no mundo." });
    ws.close();
    return;
  }

  ws.on("message", data => {
    const command = parseMudCommand(data.toString());
    if (command) mudSession?.send(command);
  });
  ws.on("close", () => close());
  ws.on("error", () => close());
}

export async function shutdownMudBridge(): Promise<void> {
  await bridge.shutdown();
}
