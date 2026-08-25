import { BountyPanel } from "@/components/BountyPanel";
import { Login, type AuthenticatedUser, type AuthMode, type HeritageId, type LoginActions, type LoginState, type VocationId } from "@/components/Login";
import { PartyPanel } from "@/components/PartyPanel";
import { VocationTree, type VocationTreeNode } from "@/components/VocationTree";
import { parseAnsiRuns } from "../lib/ansi";
import {
  ArrowLeft,
  BookOpen,
  ChevronRight,
  Circle,
  Clock3,
  Crosshair,
  Coins,
  Dna,
  HeartPulse,
  Landmark,
  LogOut,
  Map as MapIcon,
  Package,
  UsersRound,
  Send,
  Sparkles,
  ScrollText,
  Swords,
  UserRound,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "wouter";

type ConnectionState = "connecting" | "connected" | "closed" | "error";
type GamePhase = "boot" | "auth" | "in_game";
type TerminalLine = { id: number; text: string; kind: "world" | "command" | "system" };
type Tab = "status" | "inventory" | "map" | "combat" | "systems" | "soul" | "citadel" | "vocation" | "bounty" | "party";
type MudInventoryItem = {
  name: string;
  quantity: number;
  vnum?: string;
  quality?: { key: string; label: string; multiplier: number; creatorName?: string };
};
type MudStatus = {
  characterName: string;
  characterKey: string;
  hp: number;
  maxHp: number;
  mana: number;
  maxMana: number;
  stamina: number;
  maxStamina: number;
  level: number;
  xp: number;
  xpToNext: number;
  location: {
    id: string;
    name: string;
    zoneId: string;
    zoneName: string;
    continentName: string;
    regionName: string;
    districtName: string;
    exits: string[];
  };
  inventory: MudInventoryItem[];
  systems: {
    wallet: number;
    timePhase: string;
    calendar?: {
      year: number;
      dayOfYear: number;
      day: number;
      month: string;
      monthNumber: number;
      monthEpithet: string;
      season: string;
      seasonName: string;
      seasonClimate: string;
      seasonLore: string;
      dayOfSeason: number;
      hour: number;
      moons: Record<string, { name: string; phase: string; phaseName: string; day: number }>;
    };
    className: string;
    quests: Array<{ id: string; progress: number; done: boolean }>;
    factions: Record<string, number>;
    mutation: { name?: string; expires_at?: number };
    heritage?: Record<string, unknown>;
    abilities?: Record<string, unknown>;
    vocationTree?: VocationTreeNode[];
    soul?: {
      isGhost: boolean;
      room: string;
      expiresAt: number;
      remainingTicks: number;
      spheres: Array<{ key: string; name: string; level: number; effect: string; value: number } | null>;
      bonuses: Record<string, number>;
    };
    citadel?: {
      cityId?: string;
      name?: string;
      cycle?: number;
      population?: { citizens?: number; morale?: number };
      mayor?: { name?: string; legitimacy?: number };
      market?: { scarcity?: number };
      defense?: { garrison?: number; readiness?: number; horde_units?: number };
      campaign?: { status?: string; target?: string | null; committed_units?: number };
      projects?: Record<string, { name?: string; status?: string; progress?: number }>;
      relations?: Record<string, { stance?: string; trust?: number; trade?: number; tension?: number }>;
    };
  };
  updatedAt: number;
};
const MUD_COMMAND_HINTS = ["olhar", "norte", "sul", "leste", "oeste", "inventario", "necessidades", "atacar", "coletar", "examinar", "quests", "aceitar", "facções", "jurar", "mutações", "alma", "esferas", "ressuscitar", "heritage", "vocation", "skills", "train", "contratos", "placar", "carteira", "comprar", "vender", "cidade", "hora", "ajuda", "sair"];

const STORAGE_NAME_KEY = "aethernus:auth:name";

function cleanTerminalText(value: string) {
  return value.replace(/\r/g, "");
}

function meterPercent(value?: number, total?: number) {
  if (!value || !total) return 0;
  return Math.max(0, Math.min(100, Math.round((value / total) * 100)));
}

function Meter({ label, value, total, tone }: { label: string; value?: number; total?: number; tone: "red" | "cyan" | "gold" }) {
  const percentage = meterPercent(value, total);
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between text-[10px] tracking-[0.16em] text-slate-400">
        <span>{label}</span>
        <span className="font-mono text-slate-200">{value ?? "—"}<span className="text-slate-600">/{total ?? "—"}</span></span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
        <div className={`h-full rounded-full transition-[width] duration-500 meter-${tone}`} style={{ width: `${percentage}%` }} />
      </div>
    </div>
  );
}

function StatusPanel({ status, character }: { status: MudStatus | null; character: AuthenticatedUser | null }) {
  return (
    <div className="space-y-6">
      <div className="terminal-label">ESSÊNCIA</div>
      <div className="rounded-xl border border-white/[0.06] bg-white/[0.025] p-4">
        <div className="mb-4 flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-amber-300/10 text-amber-200"><UserRound size={17} /></div>
          <div className="min-w-0">
            <p className="truncate font-serif text-lg text-stone-100">{status?.characterName ?? character?.displayName ?? "Conectando"}</p>
            <p className="font-mono text-[10px] tracking-[0.12em] text-slate-500">{status ? `NÍVEL ${status.level}` : "VÍNCULO DO ÉTER"}</p>
          </div>
        </div>
        <div className="space-y-3.5">
          <Meter label="VITALIDADE" value={status?.hp} total={status?.maxHp} tone="red" />
          <Meter label="ÉTER" value={status?.mana} total={status?.maxMana} tone="cyan" />
          <Meter label="FÔLEGO" value={status?.stamina} total={status?.maxStamina} tone="gold" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2">
        <div className="stat-cell"><span>XP ATUAL</span><strong>{status?.xp ?? "—"}</strong></div>
        <div className="stat-cell"><span>PRÓXIMO</span><strong>{status?.xpToNext ?? "—"}</strong></div>
      </div>
      <div className="terminal-label">LOCALIZAÇÃO</div>
      <div className="rounded-xl border border-white/[0.06] bg-white/[0.025] p-4">
        <p className="mb-1 flex items-center gap-2 text-xs text-amber-100"><MapIcon size={13} className="text-cyan-300" /> {status?.location.name ?? "Atravessando o limiar"}</p>
        <p className="font-mono text-[10px] tracking-[0.12em] text-slate-500">{status?.location.id ?? "R—"}</p>
      </div>
    </div>
  );
}

function InventoryPanel({ inventory }: { inventory?: MudInventoryItem[] }) {
  const qualityTone: Record<string, string> = {
    common: "border-slate-500/30 bg-slate-300/10 text-slate-300",
    uncommon: "border-emerald-400/30 bg-emerald-300/10 text-emerald-200",
    rare: "border-cyan-400/30 bg-cyan-300/10 text-cyan-200",
    epic: "border-violet-400/30 bg-violet-300/10 text-violet-200",
    legendary: "border-amber-400/35 bg-amber-300/10 text-amber-200",
    masterpiece: "border-rose-400/35 bg-rose-300/10 text-rose-200",
    divine: "border-sky-200/45 bg-sky-100/10 text-sky-100",
  };
  return (
    <div className="space-y-4">
      <div><p className="terminal-label">INVENTÁRIO</p><p className="mt-2 text-xs leading-5 text-slate-500">Objetos carregados por sua personagem nesta sessão.</p></div>
      {inventory?.length ? inventory.map((item, index) => (
        <div key={`${item.vnum}-${index}`} className="flex items-center justify-between gap-3 rounded-lg border border-white/[0.06] bg-white/[0.025] px-3 py-2.5">
          <span className="min-w-0">
            <span className="flex items-center gap-2 text-xs text-slate-200"><Package size={13} className="shrink-0 text-amber-300" /><span className="truncate">{item.name}</span></span>
            {item.quality ? <span className={`mt-1 inline-flex rounded border px-1.5 py-0.5 font-mono text-[9px] tracking-[0.08em] ${qualityTone[item.quality.key] ?? qualityTone.common}`} title={item.quality.creatorName ? `Criador: ${item.quality.creatorName}` : undefined}>{item.quality.label.toUpperCase()} · ×{item.quality.multiplier.toFixed(2)}{item.quality.creatorName ? ` · ${item.quality.creatorName}` : ""}</span> : null}
          </span>
          <span className="shrink-0 font-mono text-[11px] text-slate-500">×{item.quantity}</span>
        </div>
      )) : <div className="empty-panel"><Package size={18} /><span>Seu inventário será revelado após o primeiro estado do mundo.</span></div>}
    </div>
  );
}

function MapPanel({ status }: { status: MudStatus | null }) {
  const directions = ["norte", "oeste", "leste", "sul"];
  return (
    <div className="space-y-5">
      <div><p className="terminal-label">CARTOGRAFIA</p><p className="mt-2 text-xs leading-5 text-slate-500">Leitura textual das saídas reconhecidas na sala atual.</p></div>
      <div className="map-grid rounded-xl border border-white/[0.06] bg-black/20 p-5">
        {directions.map(direction => {
          const open = status?.location.exits.some(exitName => exitName.toLowerCase().includes(direction));
          return <div key={direction} className={`map-node map-${direction} ${open ? "map-open" : ""}`}><span>{direction.slice(0, 1).toUpperCase()}</span></div>;
        })}
        <div className="map-core"><Circle size={9} fill="currentColor" /> VOCÊ</div>
      </div>
      <p className="font-mono text-[10px] uppercase tracking-[0.12em] text-slate-500">Saídas: {status?.location.exits.length ? status.location.exits.join(" · ") : "nenhuma identificada"}</p>
    </div>
  );
}

function CombatPanel({ entries }: { entries: string[] }) {
  return (
    <div className="space-y-4">
      <div><p className="terminal-label">CRÔNICA DE COMBATE</p><p className="mt-2 text-xs leading-5 text-slate-500">Registros extraídos da narrativa viva do mundo.</p></div>
      {entries.length ? <div className="space-y-2">{entries.map((entry, index) => <p key={`${entry}-${index}`} className="rounded-lg border border-red-300/[0.08] bg-red-300/[0.025] px-3 py-2 font-mono text-[11px] leading-5 text-red-100/80">{entry}</p>)}</div> : <div className="empty-panel"><Swords size={18} /><span>Nenhum confronto registrado nesta sessão.</span></div>}
    </div>
  );
}

function SystemsPanel({ status }: { status: MudStatus | null }) {
  const systems = status?.systems;
  const calendar = systems?.calendar;
  const phaseLabels: Record<string, string> = { dawn: "Aurora", day: "Dia", dusk: "Crepúsculo", night: "Noite" };
  const questTitles: Record<string, string> = { first_steps: "Primeiros passos", witness_of_steel: "Testemunha do aço", hands_of_the_land: "Mãos da terra" };
  const questTitle = (id: string) => questTitles[id] ?? id.replaceAll("_", " ");
  return (
    <div className="space-y-5">
      <div><p className="terminal-label">SISTEMAS VIVOS</p><p className="mt-2 text-xs leading-5 text-slate-500">Estado sincronizado dos motores que moldam sua jornada.</p></div>
      <div className="grid grid-cols-2 gap-2">
        <div className="stat-cell"><span className="flex items-center gap-1"><Coins size={10} /> COBRE</span><strong>{systems?.wallet ?? "—"}</strong></div>
        <div className="stat-cell"><span className="flex items-center gap-1"><Clock3 size={10} /> KAIRÓS</span><strong>{systems ? phaseLabels[systems.timePhase] ?? systems.timePhase : "—"}</strong></div>
        <div className="stat-cell"><span className="flex items-center gap-1"><BookOpen size={10} /> CLASSE</span><strong className="truncate text-[11px]">{systems?.className ?? "—"}</strong></div>
        <div className="stat-cell"><span className="flex items-center gap-1"><Dna size={10} /> MUTAÇÃO</span><strong className="truncate text-[11px]">{systems?.mutation.name ?? "latente"}</strong></div>
      </div>
      <div className="rounded-xl border border-cyan-300/[0.09] bg-cyan-300/[0.025] p-4">
        <p className="terminal-label">CALENDÁRIO DE AETHERION</p>
        {calendar ? <>
          <p className="mt-2 font-serif text-base text-cyan-50">Ano {calendar.year} · {calendar.day} de {calendar.month}</p>
          <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.12em] text-cyan-200/70">{calendar.monthEpithet} · {calendar.seasonName}</p>
          <p className="mt-3 text-xs leading-5 text-slate-400">{calendar.seasonClimate}. {calendar.seasonLore}</p>
          <div className="mt-3 grid grid-cols-2 gap-2 border-t border-cyan-200/[0.08] pt-3 font-mono text-[10px] text-slate-300">
            {Object.values(calendar.moons).map(moon => <span key={moon.name}>{moon.name.toUpperCase()} · {moon.phaseName.toUpperCase()}</span>)}
          </div>
        </> : <p className="mt-2 text-xs leading-5 text-slate-500">O céu de Aetherion será revelado no próximo pulso do mundo.</p>}
      </div>
      <div className="space-y-2"><p className="terminal-label flex items-center gap-2"><ScrollText size={12} /> TRAMAS</p>{systems?.quests.length ? systems.quests.map(quest => <div key={quest.id} className="rounded-lg border border-white/[0.06] bg-white/[0.025] px-3 py-2.5"><p className="text-xs text-slate-200">{questTitle(quest.id)}</p><p className="mt-1 font-mono text-[9px] tracking-[.1em] text-slate-500">{quest.done ? "CONCLUÍDA" : `PROGRESSO ${quest.progress}`}</p></div>) : <p className="rounded-lg border border-dashed border-white/[0.1] p-3 text-xs text-slate-500">Use <code>quests</code> para conhecer as tramas disponíveis.</p>}</div>
      <div className="space-y-2"><p className="terminal-label flex items-center gap-2"><Landmark size={12} /> FACÇÕES</p>{systems && Object.keys(systems.factions).length ? Object.entries(systems.factions).map(([faction, standing]) => <div key={faction} className="flex items-center justify-between border-b border-white/[0.06] py-2 text-xs"><span className="capitalize text-slate-300">{faction}</span><span className="font-mono text-cyan-200">{standing > 0 ? `+${standing}` : standing}</span></div>) : <p className="rounded-lg border border-dashed border-white/[0.1] p-3 text-xs text-slate-500">Use <code>facções</code> e <code>jurar &lt;nome&gt;</code> para firmar um vínculo.</p>}</div>
    </div>
  );
}

function SoulPanel({ status }: { status: MudStatus | null }) {
  const soul = status?.systems.soul;
  const labels: Record<string, string> = {
    physical_damage: "dano físico", max_hp: "vida máxima", max_mana: "éter máximo", cooldown_reduction: "recarga", gather_yield: "coleta", quality_chance: "qualidade", drop_rarity: "raridade", healing_effectiveness: "cura", corruption_resistance: "resistência à corrupção", xp_gain: "experiência",
  };
  if (!soul?.isGhost) return <div className="empty-panel"><Sparkles size={18} /><span>Sua alma permanece ancorada no corpo.</span></div>;
  return <div className="space-y-5">
    <div><p className="terminal-label flex items-center gap-2"><Sparkles size={12} /> PÓS-VIDA DE IZANAMI</p><p className="mt-2 text-xs leading-5 text-slate-500">Seu corpo e seus pertences aguardam no Santuário das Três Chamas; explore como alma e fortaleça o próximo retorno.</p></div>
    <div className="rounded-xl border border-violet-300/[0.16] bg-violet-300/[0.04] p-4"><p className="font-serif text-base text-violet-100">Alma errante</p><p className="mt-1 font-mono text-[10px] tracking-[.12em] text-violet-200/70">RETORNO AUTOMÁTICO EM {soul.remainingTicks} CICLO(S)</p><p className="mt-3 text-xs leading-5 text-slate-400">Caçe almas hostis nas câmaras do limiar. Duplicatas evoluem a mesma esfera até o grau três; ao retornar, os bônus passam a operar em combate, coleta, forja, cura, corrupção e experiência.</p></div>
    <div className="space-y-2"><p className="terminal-label">ESFERAS VINCULADAS</p>{soul.spheres.map((sphere, index) => sphere ? <div key={`${sphere.key}-${index}`} className="rounded-lg border border-violet-200/[0.1] bg-white/[0.025] p-3"><div className="flex items-start justify-between gap-3"><div><p className="text-xs text-violet-100">{sphere.name}</p><p className="mt-1 font-mono text-[9px] tracking-[.1em] text-slate-500">GRAU {sphere.level}/3 · {labels[sphere.effect] ?? sphere.effect}</p></div><span className="font-mono text-sm text-violet-200">+{Math.round(sphere.value * 100)}%</span></div></div> : <div key={`empty-${index}`} className="rounded-lg border border-dashed border-white/[0.12] p-3 font-mono text-[10px] tracking-[.1em] text-slate-500">ESPAÇO {index + 1} · VAZIO</div>)}</div>
    <p className="rounded-lg border border-white/[0.06] bg-black/15 p-3 text-xs leading-5 text-slate-400">Use <code>alma</code> para conferir o retorno, <code>esferas</code> para listar seu legado e <code>ressuscitar &lt;nome&gt;</code> no templo para trazer outra alma de volta.</p>
  </div>;
}

function CitadelPanel({ status }: { status: MudStatus | null }) {
  const citadel = status?.systems.citadel;
  const projects = Object.values(citadel?.projects ?? {});
  const relations = Object.entries(citadel?.relations ?? {}).filter(([id]) => id !== "omphalia" && id !== "cidadela_de_sarn");
  const campaign = citadel?.campaign;
  if (!citadel?.cycle) {
    return <div className="empty-panel"><Landmark size={18} /><span>Valedouro se revelará quando o vínculo receber o próximo pulso do mundo.</span></div>;
  }
  return (
    <div className="space-y-5">
      <div><p className="terminal-label flex items-center gap-2"><Landmark size={12} /> {citadel.name?.toUpperCase() ?? "VALEDOURO"}</p><p className="mt-2 text-xs leading-5 text-slate-400">A cidade do dique: uma cidade que consome, negocia, delibera e guarda seus próprios limites.</p></div>
      <div className="grid grid-cols-2 gap-2">
        <div className="stat-cell"><span>CICLO</span><strong>{citadel.cycle}</strong></div>
        <div className="stat-cell"><span>MORAL</span><strong>{citadel.population?.morale ?? "—"}</strong></div>
        <div className="stat-cell"><span>CIDADÃOS</span><strong>{citadel.population?.citizens ?? "—"}</strong></div>
        <div className="stat-cell"><span>GUARNIÇÃO</span><strong>{citadel.defense?.garrison ?? "—"}</strong></div>
      </div>
      <div className="rounded-xl border border-amber-200/[0.12] bg-amber-300/[0.03] p-3.5"><p className="font-serif text-sm text-amber-100">{citadel.mayor?.name ?? "Prefeitura em transição"}</p><p className="mt-1 font-mono text-[10px] tracking-[.1em] text-slate-500">PREFEITURA · LEGITIMIDADE {citadel.mayor?.legitimacy ?? "—"} · ESCASSEZ {citadel.market?.scarcity?.toFixed(2) ?? "—"}</p></div>
      {campaign?.status && campaign.status !== "idle" && <div className="rounded-xl border border-red-300/[0.14] bg-red-400/[0.04] p-3"><p className="font-mono text-[10px] tracking-[.13em] text-red-200">CAMPANHA {campaign.status.toUpperCase()}</p><p className="mt-1 text-xs text-slate-300">Contra {campaign.target ?? "fronteira incerta"} · {campaign.committed_units ?? 0} coortes agregadas.</p></div>}
      <div className="space-y-2"><p className="terminal-label">OBRAS</p>{projects.length ? projects.map((project, index) => <div key={`${project.name}-${index}`} className="flex justify-between gap-3 text-xs"><span className="text-slate-200">{project.name}</span><span className="font-mono text-cyan-200">{project.progress ?? 0}%</span></div>) : <p className="text-xs text-slate-500">Nenhuma obra declarada.</p>}</div>
      <div className="space-y-2"><p className="terminal-label">FRONTEIRAS</p>{relations.map(([name, relation]) => <div key={name} className="flex items-center justify-between border-b border-white/[0.06] py-2 text-xs"><span className="capitalize text-slate-300">{name.replaceAll("_", " ")}</span><span className="font-mono text-slate-500">{relation.stance ?? "watch"} · T{relation.trust ?? 0} · X{relation.tension ?? 0}</span></div>)}</div>
      <p className="font-mono text-[9px] leading-5 tracking-[.08em] text-slate-600">TERMINAL: CIDADE STATUS · CIDADE RECURSOS · CIDADE GOVERNO · CIDADE ROTAS</p>
    </div>
  );
}

const initialLoginState: LoginState = {
  mode: "askName",
  name: "",
  password: "",
  heritage: "humano",
  vocation: "guerreiro",
  error: null,
};

export default function Game() {
  const [, navigate] = useLocation();
  const [phase, setPhase] = useState<GamePhase>("boot");
  const [character, setCharacter] = useState<AuthenticatedUser | null>(null);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [terminal, setTerminal] = useState<TerminalLine[]>([]);
  const [status, setStatus] = useState<MudStatus | null>(null);
  const [command, setCommand] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const [tab, setTab] = useState<Tab>("status");
  const [combatLog, setCombatLog] = useState<string[]>([]);
  const [loginState, setLoginState] = useState<LoginState>(() => {
    const saved = localStorage.getItem(STORAGE_NAME_KEY) ?? "";
    return { ...initialLoginState, name: saved, mode: saved ? "checking" : "askName" };
  });
  const [bootError, setBootError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const outputRef = useRef<HTMLDivElement | null>(null);
  const lineId = useRef(0);
  const reconnectTimer = useRef<number | null>(null);
  const intentClose = useRef(false);

  const send = useCallback((msg: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(msg));
    }
  }, []);

  const addLines = (raw: string, kind: TerminalLine["kind"] = "world") => {
    const lines = cleanTerminalText(raw).split("\n").filter(line => line.trim().length > 0);
    if (!lines.length) return;
    setTerminal(previous => [...previous, ...lines.map(text => ({ id: ++lineId.current, text, kind }))].slice(-500));
    const combat = lines.filter(line => /atinge|ataque|ataca|combate|dano|morre|foge|luta/i.test(line));
    if (combat.length) setCombatLog(previous => [...previous, ...combat].slice(-24));
  };

  useEffect(() => {
    outputRef.current?.scrollTo({ top: outputRef.current.scrollHeight, behavior: "smooth" });
  }, [terminal]);

  // Conexão WS única. Permanece aberta entre auth e in_game; só fechamos
  // quando o usuário desloga ou perde a conexão de fato.
  useEffect(() => {
    intentClose.current = false;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${protocol}://${window.location.host}/api/mud`);
    wsRef.current = socket;

    socket.onopen = () => {
      console.info("[Aethernus] WebSocket conectado; aguardando auth_required.");
    };
    socket.onmessage = event => {
      let message: { type: string; [k: string]: unknown };
      try { message = JSON.parse(event.data) as { type: string; [k: string]: unknown }; }
      catch { return; }
      switch (message.type) {
        case "auth_required":
          setPhase("auth");
          setLoginState(s => {
            const saved = localStorage.getItem(STORAGE_NAME_KEY);
            if (saved && s.name === saved) return { ...s, mode: "checking", error: null };
            return { ...s, mode: "askName", error: null };
          });
          break;
        case "auth_state": {
          const state = message.state === "exists" ? "askPassword" : message.state === "new" ? "createPassword" : null;
          if (state) setLoginState(s => ({ ...s, mode: state, error: null }));
          break;
        }
        case "auth_result":
          if (message.state === "ok" && message.user) {
            const user = message.user as AuthenticatedUser;
            setCharacter(user);
            localStorage.setItem(STORAGE_NAME_KEY, user.name);
            setLoginState(s => ({ ...s, mode: "submitting" }));
            socket.send(JSON.stringify({ type: "connect" }));
          } else {
            const err = (message.error as { message?: string } | undefined)?.message ?? "Falha na autenticação.";
            setLoginState(s => ({ ...s, mode: s.password ? "askPassword" : "askName", password: "", error: err }));
          }
          break;
        case "connection":
          if (message.state === "connected") setPhase("in_game");
          if (typeof message.state === "string") setConnection(message.state as ConnectionState);
          if (typeof message.reason === "string") addLines(`[sistema] ${message.reason}`, "system");
          break;
        case "output":
          if (typeof message.output === "string") addLines(message.output);
          break;
        case "status":
          if (message.status) setStatus(message.status as MudStatus);
          break;
      }
    };
    socket.onerror = () => {
      console.warn("[Aethernus] Falha de WebSocket.");
      setConnection("error");
    };
    socket.onclose = event => {
      console.warn(`[Aethernus] WebSocket encerrado (${event.code}).`);
      if (intentClose.current) return;
      setConnection("closed");
      setPhase("auth");
      setLoginState(s => ({ ...s, error: "A ponte foi encerrada. Reconectando..." }));
      if (reconnectTimer.current) window.clearTimeout(reconnectTimer.current);
      reconnectTimer.current = window.setTimeout(() => {
        // pequeno reload: força a re-criação do socket via location.reload
        // é o mais simples e robusto — recria o estado todo.
        window.location.reload();
      }, 1_500);
    };
    return () => {
      intentClose.current = true;
      if (reconnectTimer.current) window.clearTimeout(reconnectTimer.current);
      socket.close();
      wsRef.current = null;
    };
  }, []);

  // Auto-check assim que auth_required chega e temos nome salvo.
  useEffect(() => {
    if (phase !== "auth") return;
    if (loginState.mode !== "checking") return;
    send({ type: "auth_check", name: loginState.name });
  }, [phase, loginState.mode, loginState.name, send]);

  const loginActions: LoginActions = useMemo(() => ({
    setName: (v) => setLoginState(s => ({ ...s, name: v, error: null })),
    setPassword: (v) => setLoginState(s => ({ ...s, password: v, error: null })),
    setHeritage: (v) => setLoginState(s => ({ ...s, heritage: v as HeritageId })),
    setVocation: (v) => setLoginState(s => ({ ...s, vocation: v as VocationId })),
    onSubmitName: () => {
      const clean = loginState.name.trim();
      if (clean.length < 3) { setLoginState(s => ({ ...s, error: "O nome deve ter pelo menos 3 caracteres." })); return; }
      setLoginState(s => ({ ...s, name: clean, mode: "checking", error: null }));
      send({ type: "auth_check", name: clean });
    },
    onSubmitLogin: () => {
      if (!loginState.password) { setLoginState(s => ({ ...s, error: "Digite a senha." })); return; }
      setLoginState(s => ({ ...s, mode: "submitting", error: null }));
      send({ type: "auth_login", name: loginState.name.trim(), password: loginState.password });
    },
    onCreateNext: () => {
      // Passo 1→2: valida senha. Passo 2→3: já não precisa validar (heritage tem default).
      if (loginState.mode === "createPassword") {
        if (loginState.password.length < 6) {
          setLoginState(s => ({ ...s, error: "A senha deve ter pelo menos 6 caracteres." }));
          return;
        }
        setLoginState(s => ({ ...s, mode: "createHeritage", error: null }));
      } else if (loginState.mode === "createHeritage") {
        setLoginState(s => ({ ...s, mode: "createVocation", error: null }));
      }
    },
    onCreateSubmit: () => {
      if (loginState.password.length < 6) { setLoginState(s => ({ ...s, error: "A senha deve ter pelo menos 6 caracteres." })); return; }
      setLoginState(s => ({ ...s, mode: "submitting", error: null }));
      send({
        type: "auth_create",
        name: loginState.name.trim(),
        password: loginState.password,
        heritage: loginState.heritage,
        vocation: loginState.vocation,
      });
    },
    onCreateBack: () => {
      setLoginState(s => ({
        ...s,
        mode: s.mode === "createVocation" ? "createHeritage" : "createPassword",
        error: null,
      }));
    },
    onBackToAskName: () => {
      localStorage.removeItem(STORAGE_NAME_KEY);
      setLoginState({ ...initialLoginState, mode: "askName" });
    },
    onRetry: () => {
      localStorage.removeItem(STORAGE_NAME_KEY);
      setLoginState({ ...initialLoginState, mode: "askName" });
    },
  }), [loginState, send]);

  const logout = useCallback(() => {
    intentClose.current = true;
    localStorage.removeItem(STORAGE_NAME_KEY);
    setCharacter(null);
    setStatus(null);
    setTerminal([]);
    setCombatLog([]);
    setConnection("connecting");
    setLoginState({ ...initialLoginState, mode: "askName" });
    setPhase("auth");
    wsRef.current?.close();
    setTimeout(() => window.location.reload(), 50);
  }, []);

  const completion = useMemo(() => {
    const query = command.trim().toLowerCase();
    return query ? MUD_COMMAND_HINTS.find(hint => hint.startsWith(query) && hint !== query) : undefined;
  }, [command]);

  const sendCommand = () => {
    const value = command.trim();
    if (!value || connection !== "connected") return;
    send({ type: "command", command: value });
    addLines(`> ${value}`, "command");
    setHistory(previous => [value, ...previous.filter(item => item !== value)].slice(0, 60));
    setHistoryIndex(-1);
    setCommand("");
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") { event.preventDefault(); sendCommand(); }
    if (event.key === "Tab" && completion) { event.preventDefault(); setCommand(completion); }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      const next = Math.min(historyIndex + 1, history.length - 1);
      if (next >= 0) { setHistoryIndex(next); setCommand(history[next]); }
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      const next = historyIndex - 1;
      setHistoryIndex(next);
      setCommand(next >= 0 ? history[next] : "");
    }
  };

  useEffect(() => {
    if (!status?.systems.soul?.isGhost && tab === "soul") setTab("status");
  }, [status?.systems.soul?.isGhost, tab]);

  if (phase === "boot") return <div className="game-loader">Estabilizando a ponte…</div>;

  if (phase === "auth") {
    return (
      <Login
        ready={phase === "auth"}
        state={loginState}
        actions={loginActions}
      />
    );
  }

  const tabs: { id: Tab; label: string; icon: typeof HeartPulse }[] = [
    { id: "status", label: "Status", icon: HeartPulse },
    { id: "inventory", label: "Inventário", icon: Package },
    { id: "map", label: "Mapa", icon: MapIcon },
    { id: "combat", label: "Combate", icon: Swords },
    { id: "systems", label: "Sistemas", icon: Sparkles },
    ...(status?.systems.soul?.isGhost ? [{ id: "soul" as const, label: "Alma", icon: Sparkles }] : []),
    { id: "citadel", label: "Cidadela", icon: Landmark },
    { id: "vocation", label: "Classe", icon: Dna },
    { id: "bounty", label: "Contratos", icon: Crosshair },
    { id: "party", label: "Grupo", icon: UsersRound },
  ];

  return (
    <main className="game-shell">
      <header className="game-topbar">
        <div className="flex items-center gap-4">
          <Link href="/" className="topbar-back" aria-label="Voltar à página inicial"><ArrowLeft size={16} /></Link>
          <div><p className="brand-wordmark">AETHERNUS</p><p className="brand-subtitle">LIMIAR DO ÉTER</p></div>
        </div>
        <div className="flex items-center gap-3">
          <span className={`connection-pill connection-${connection}`}><span className="connection-dot" />{connection === "connected" ? "MUNDO VIVO" : connection === "connecting" ? "VINCULANDO" : "DESCONECTADO"}</span>
          <button className="topbar-user" onClick={logout} title="Encerrar vínculo"><span className="hidden sm:inline">{character?.displayName ?? "Viajante"}</span><LogOut size={14} /></button>
        </div>
      </header>

      <section className="game-stage">
        <div className="terminal-window">
          <div className="terminal-header">
          <div className="min-w-0">
            <div className="flex min-w-0 items-center gap-2"><span className="terminal-orb" /><span className="truncate" title={status ? `${status.location.continentName} › ${status.location.regionName} › ${status.location.zoneName}` : undefined}>CONSOLE · {status ? [status.location.continentName, status.location.regionName, status.location.zoneName].filter(Boolean).join(" › ").toUpperCase() : "YGGDRASIL"}</span></div>
            <div className="ml-5 mt-0.5 truncate font-mono text-[9px] tracking-[0.12em] text-slate-500" title={status ? `${status.location.districtName} · ${status.location.name}` : undefined}>{status ? `${status.location.districtName} · ${status.location.name}` : "AGUARDANDO VÍNCULO"}</div>
          </div>
            <div className="flex items-center gap-2 text-slate-600"><Wifi size={12} /> WS/UTF-8</div>
          </div>
          <div ref={outputRef} className="terminal-output" aria-live="polite">
            {terminal.length ? terminal.map(line => <p key={line.id} className={`terminal-line terminal-line-${line.kind}`}>{parseAnsiRuns(line.text).map((run, index) => <span key={`${line.id}-${index}`} style={run.style}>{run.text}</span>)}</p>) : <div className="terminal-wait"><Sparkles size={15} /> O éter se organiza ao redor do seu vínculo…</div>}
          </div>
          <div className="terminal-input-wrap">
            <span className="input-glyph"><ChevronRight size={17} /></span>
            <input value={command} onChange={event => setCommand(event.target.value)} onKeyDown={handleKeyDown} autoFocus disabled={connection !== "connected"} placeholder={connection === "connected" ? "escreva um comando" : "aguarde a conexão com o mundo"} aria-label="Comando do MUD" />
            {completion && <button type="button" className="completion" onClick={() => setCommand(completion)}><span>TAB</span>{completion}</button>}
            <button type="button" className="send-command" onClick={sendCommand} disabled={connection !== "connected"} aria-label="Enviar comando"><Send size={16} /></button>
          </div>
          <div className="terminal-footer"><span>↑↓ HISTÓRICO</span><span>TAB COMPLETAR</span><span>ENTER ENVIAR</span></div>
        </div>

        <aside className="game-sidebar">
          <div className="sidebar-tabs" role="tablist" style={{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))` }}>
            {tabs.map(item => { const Icon = item.icon; return <button key={item.id} type="button" role="tab" aria-selected={tab === item.id} className={tab === item.id ? "active" : ""} onClick={() => setTab(item.id)}><Icon size={14} /><span>{item.label}</span></button>; })}
          </div>
          <div className="sidebar-content">
            {tab === "status" && <StatusPanel status={status} character={character} />}
            {tab === "inventory" && <InventoryPanel inventory={status?.inventory} />}
            {tab === "map" && <MapPanel status={status} />}
            {tab === "combat" && <CombatPanel entries={combatLog} />}
            {tab === "systems" && <SystemsPanel status={status} />}
            {tab === "soul" && <SoulPanel status={status} />}
            {tab === "citadel" && <CitadelPanel status={status} />}
            {tab === "vocation" && <VocationTree vocation={status?.systems.className ?? character?.vocation} nodes={status?.systems.vocationTree} />}
            {tab === "bounty" && <BountyPanel />}
            {tab === "party" && <PartyPanel />}
          </div>
        </aside>
      </section>
    </main>
  );
}
