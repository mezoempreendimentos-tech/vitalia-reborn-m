import { trpc } from "@/lib/trpc";
import { Coins, Crosshair, Medal, Trophy } from "lucide-react";
import { useMemo, useState } from "react";

type BountyPanelProps = { preview?: boolean };

const PREVIEW_CONTRACTS = [
  { id: 1, title: "O Ferro do Limiar", description: "Derrube um caçador de rank 1 e prove que pode sobreviver fora do Limbo.", targetRank: 1, rewardCopper: 80, rewardPoints: 12, claim: null, partyClaim: null },
  { id: 2, title: "Rastro de Cinzas", description: "Interrompa um caçador de rank 2 antes que ele fortaleça sua presa.", targetRank: 2, rewardCopper: 160, rewardPoints: 28, claim: null, partyClaim: null },
];

export function BountyPanel({ preview = false }: BountyPanelProps) {
  const utils = trpc.useUtils();
  const [heritage, setHeritage] = useState<"" | "humano" | "elfo" | "anao" | "orc" | "halfling" | "troll" | "draconiano">("");
  const [vocation, setVocation] = useState<"" | "mago" | "clerigo" | "ladrao" | "guerreiro" | "druida" | "bardo" | "ranger">("");
  const [activity, setActivity] = useState<"all" | "7d" | "30d">("all");
  const filters = useMemo(() => ({ heritage: heritage || undefined, vocation: vocation || undefined, activity }), [activity, heritage, vocation]);
  const contracts = trpc.bounty.list.useQuery();
  const leaderboard = trpc.bounty.leaderboard.useQuery(filters, { refetchInterval: 15_000 });
  const accept = trpc.bounty.accept.useMutation({ onSuccess: () => void utils.bounty.list.invalidate() });
  const claim = trpc.bounty.claim.useMutation({ onSuccess: () => { void utils.bounty.list.invalidate(); void utils.bounty.leaderboard.invalidate(); } });
  const contractRows = preview ? PREVIEW_CONTRACTS : contracts.data;
  const leaderboardRows = preview ? [] : leaderboard.data;
  return (
    <div className="space-y-6">
      <div><p className="terminal-label">MESA DE RECOMPENSAS</p><p className="mt-2 text-xs leading-5 text-slate-500">Caçadores de Athena perseguem presas pelo mundo. Derrote-os e resgate a prova aqui.</p></div>
      <div className="space-y-2">{contractRows?.map(contract => <div key={contract.id} className="rounded-xl border border-white/[.07] bg-white/[.025] p-3"><div className="flex items-start justify-between gap-3"><div><p className="text-sm text-stone-100">{contract.title}</p><p className="mt-1 text-xs leading-5 text-slate-500">{contract.description}</p></div><span className="shrink-0 font-mono text-[10px] text-rose-200">RANK {contract.targetRank}</span></div><div className="mt-3 flex items-center justify-between gap-2"><span className="flex items-center gap-1 font-mono text-[10px] text-amber-200"><Coins size={12} /> {contract.rewardCopper} · {contract.rewardPoints} PTS</span>{preview ? <span className="font-mono text-[9px] text-slate-500">REQUER SESSÃO</span> : contract.partyClaim && contract.partyClaim.status !== "claimed" ? <span className="font-mono text-[9px] text-cyan-200">CÍRCULO ATIVO</span> : !contract.claim ? <button className="bounty-action" disabled={accept.isPending} onClick={() => accept.mutate({ contractId: contract.id })}>ACEITAR</button> : contract.claim.status === "accepted" ? <button className="bounty-action" disabled={claim.isPending} onClick={() => claim.mutate({ contractId: contract.id })}>RESGATAR</button> : <span className="font-mono text-[9px] text-emerald-200">CONCLUÍDO</span>}</div></div>) ?? <p className="empty-panel">Carregando contratos…</p>}</div>
      {(accept.error || claim.error) && <p className="rounded-lg border border-rose-300/20 bg-rose-300/[.04] p-3 text-xs leading-5 text-rose-100">{accept.error?.message ?? claim.error?.message}</p>}
      <div><p className="terminal-label flex items-center gap-2"><Trophy size={12} /> PLACAR DE CAÇADAS</p><div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3"><label className="font-mono text-[9px] text-slate-500">ESPÉCIE<select aria-label="Filtrar placar por espécie" value={heritage} onChange={event => setHeritage(event.target.value as typeof heritage)} className="mt-1 w-full rounded-md border border-white/10 bg-black/20 px-2 py-1.5 font-sans text-xs text-slate-200 outline-none focus:border-cyan-200/50"><option value="">Todas</option><option value="humano">Humano</option><option value="elfo">Elfo</option><option value="anao">Anão</option><option value="orc">Orc</option><option value="halfling">Halfling</option><option value="troll">Troll</option><option value="draconiano">Draconiano</option></select></label><label className="font-mono text-[9px] text-slate-500">CLASSE<select aria-label="Filtrar placar por classe" value={vocation} onChange={event => setVocation(event.target.value as typeof vocation)} className="mt-1 w-full rounded-md border border-white/10 bg-black/20 px-2 py-1.5 font-sans text-xs text-slate-200 outline-none focus:border-cyan-200/50"><option value="">Todas</option><option value="mago">Mago</option><option value="clerigo">Clérigo</option><option value="ladrao">Ladrão</option><option value="guerreiro">Guerreiro</option><option value="druida">Druida</option><option value="bardo">Bardo</option><option value="ranger">Ranger</option></select></label><label className="font-mono text-[9px] text-slate-500">ATIVIDADE<select aria-label="Filtrar placar por atividade" value={activity} onChange={event => setActivity(event.target.value as typeof activity)} className="mt-1 w-full rounded-md border border-white/10 bg-black/20 px-2 py-1.5 font-sans text-xs text-slate-200 outline-none focus:border-cyan-200/50"><option value="all">Histórico</option><option value="7d">Últimos 7 dias</option><option value="30d">Últimos 30 dias</option></select></label></div><div className="mt-3 space-y-1">{leaderboardRows?.length ? leaderboardRows.map((row, index) => <div key={row.characterKey} className="flex items-center justify-between rounded-lg border border-white/[.06] bg-white/[.02] px-3 py-2"><span className="flex min-w-0 items-center gap-2 text-xs text-slate-200"><span className="font-mono text-amber-200">{String(index + 1).padStart(2, "0")}</span><span className="truncate">{row.displayName}</span></span><span className="font-mono text-[10px] text-cyan-200">{row.bountyPoints} PTS</span></div>) : <p className="empty-panel"><Medal size={16} /> Nenhuma personagem corresponde aos filtros.</p>}</div></div>
    </div>
  );
}
