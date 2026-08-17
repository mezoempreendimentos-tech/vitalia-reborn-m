import { trpc } from "@/lib/trpc";
import { CheckCircle2, Coins, Copy, Crown, Crosshair, LogOut, Radio, UserPlus, UsersRound } from "lucide-react";
import { useState } from "react";

type PartyPanelProps = { preview?: boolean };

const PREVIEW_PARTY = {
  id: 0,
  joinCode: "A7E2C9D4",
  leaderUserId: 1,
  memberCount: 3,
  capacity: 4,
  isLeader: true,
  members: [
    { userId: 1, role: "leader" as const, displayName: "Ari do Limiar", characterKey: "PREVIEW-ARI", heritage: "auren", vocation: "vanguard", online: true, joinedAt: new Date() },
    { userId: 2, role: "member" as const, displayName: "Neris Vale", characterKey: "PREVIEW-NERIS", heritage: "nix", vocation: "arcanist", online: true, joinedAt: new Date() },
    { userId: 3, role: "member" as const, displayName: "Dara do Norte", characterKey: "PREVIEW-DARA", heritage: "silvano", vocation: "sentinel", online: false, joinedAt: new Date() },
  ],
  contracts: [{ id: 0, contractId: 1, title: "O Ferro do Limiar", description: "Contrato compartilhado enquanto o círculo permanece reunido.", targetRank: 1, rewardCopper: 80, rewardPoints: 12, status: "accepted" as const, acceptedAt: new Date(), claimedAt: null, acceptedByUserId: 1 }],
};

export function PartyPanel({ preview = false }: PartyPanelProps) {
  const utils = trpc.useUtils();
  const [joinCode, setJoinCode] = useState("");
  const party = trpc.party.me.useQuery(undefined, { enabled: !preview, refetchInterval: preview ? false : 10_000 });
  const bounties = trpc.bounty.list.useQuery(undefined, { enabled: !preview && Boolean(party.data) });
  const refresh = () => {
    void utils.party.me.invalidate();
    void utils.bounty.list.invalidate();
    void utils.bounty.leaderboard.invalidate();
  };
  const create = trpc.party.create.useMutation({ onSuccess: refresh });
  const join = trpc.party.join.useMutation({ onSuccess: () => { setJoinCode(""); refresh(); } });
  const leave = trpc.party.leave.useMutation({ onSuccess: refresh });
  const accept = trpc.party.acceptBounty.useMutation({ onSuccess: refresh });
  const claim = trpc.party.claimBounty.useMutation({ onSuccess: refresh });
  const error = create.error ?? join.error ?? leave.error ?? accept.error ?? claim.error;

  if (!preview && party.isLoading) return <div className="empty-panel"><UsersRound size={18} /> Consultando os vínculos cooperativos…</div>;
  const state = preview ? PREVIEW_PARTY : party.data;
  if (!state) {
    return (
      <div className="space-y-5">
        <div><p className="terminal-label">CÍRCULO DE EXPEDIÇÃO</p><p className="mt-2 text-xs leading-5 text-slate-500">Forme até quatro personagens para assumir contratos cooperativos e dividir crédito de caçada.</p></div>
        <div className="rounded-xl border border-cyan-200/15 bg-cyan-200/[.025] p-4">
          <p className="text-sm text-stone-100">Abrir um círculo</p><p className="mt-1 text-xs leading-5 text-slate-500">Você se torna a liderança e recebe um código para convidar companheiras.</p>
          <button className="bounty-action mt-4" disabled={create.isPending} onClick={() => create.mutate()}>CRIAR GRUPO</button>
        </div>
        <div className="rounded-xl border border-white/[.07] bg-white/[.025] p-4">
          <p className="text-sm text-stone-100">Unir-se a um círculo</p><p className="mt-1 text-xs leading-5 text-slate-500">Peça à liderança o código de oito caracteres do grupo ativo.</p>
          <div className="mt-3 flex gap-2"><input value={joinCode} onChange={event => setJoinCode(event.target.value.toUpperCase().replace(/[^A-F0-9]/g, "").slice(0, 8))} placeholder="A1B2C3D4" maxLength={8} className="min-w-0 flex-1 rounded-md border border-white/10 bg-black/20 px-3 py-2 font-mono text-xs uppercase tracking-[.16em] text-slate-100 outline-none focus:border-cyan-200/50" aria-label="Código de grupo" /><button className="bounty-action" disabled={join.isPending || joinCode.length !== 8} onClick={() => join.mutate({ joinCode })}>ENTRAR</button></div>
        </div>
        {error && <p className="rounded-lg border border-rose-300/20 bg-rose-300/[.04] p-3 text-xs leading-5 text-rose-100">{error.message}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-3"><div><p className="terminal-label">CÍRCULO DE EXPEDIÇÃO</p><p className="mt-2 text-xs leading-5 text-slate-500">A recompensa cooperativa é concedida a cada integrante presente no registro do grupo.</p></div><span className="rounded-full border border-cyan-200/15 bg-cyan-200/[.05] px-2 py-1 font-mono text-[9px] text-cyan-100">{state.memberCount}/{state.capacity}</span></div>
      <div className="rounded-xl border border-cyan-200/15 bg-cyan-200/[.025] p-4"><div className="flex items-center justify-between gap-2"><div><p className="text-xs text-slate-400">CÓDIGO DO CÍRCULO</p><p className="mt-1 font-mono text-xl tracking-[.2em] text-cyan-100">{state.joinCode}</p></div><button type="button" className="grid h-9 w-9 place-items-center rounded-lg border border-white/10 text-slate-300 transition hover:border-cyan-200/40 hover:text-cyan-100" onClick={() => void navigator.clipboard?.writeText(state.joinCode)} aria-label="Copiar código do grupo"><Copy size={14} /></button></div></div>
      <div className="space-y-2"><p className="terminal-label flex items-center gap-2"><UsersRound size={12} /> INTEGRANTES</p>{state.members.map(member => <div key={member.userId} className="flex items-center justify-between rounded-lg border border-white/[.06] bg-white/[.02] px-3 py-2.5"><span className="flex min-w-0 items-center gap-2 text-xs text-slate-200"><span className={`h-2 w-2 shrink-0 rounded-full ${member.online ? "bg-emerald-300 shadow-[0_0_10px_rgba(110,231,183,.65)]" : "bg-slate-700"}`} /><span className="truncate">{member.displayName}</span>{member.role === "leader" && <Crown size={12} className="shrink-0 text-amber-200" />}</span><span className="font-mono text-[9px] uppercase text-slate-500">{member.online ? "NO MUNDO" : "AFASTADA"}</span></div>)}</div>
      <button className="flex items-center gap-2 font-mono text-[10px] text-slate-500 transition hover:text-rose-200" disabled={preview || leave.isPending} onClick={() => leave.mutate()}><LogOut size={12} /> {preview ? "SESSÃO REAL PARA ALTERAR" : "SAIR DO CÍRCULO"}</button>
      <div className="space-y-2"><p className="terminal-label flex items-center gap-2"><Crosshair size={12} /> CONTRATOS COOPERATIVOS</p>{state.contracts.length ? state.contracts.map(contract => <div key={contract.id} className="rounded-xl border border-amber-200/10 bg-amber-200/[.025] p-3"><div className="flex items-start justify-between gap-3"><div><p className="text-sm text-stone-100">{contract.title}</p><p className="mt-1 text-xs leading-5 text-slate-500">{contract.description}</p></div><span className="font-mono text-[9px] text-rose-200">RANK {contract.targetRank}</span></div><div className="mt-3 flex items-center justify-between gap-2"><span className="flex items-center gap-1 font-mono text-[10px] text-amber-200"><Coins size={12} /> {contract.rewardCopper} CADA · {contract.rewardPoints} PTS</span>{preview ? <span className="font-mono text-[9px] text-slate-500">REQUER SESSÃO</span> : contract.status === "accepted" ? <button className="bounty-action" disabled={claim.isPending} onClick={() => claim.mutate({ contractId: contract.contractId })}>RESGATAR</button> : contract.status === "claiming" ? <span className="font-mono text-[9px] text-cyan-200">RESGATANDO</span> : <span className="flex items-center gap-1 font-mono text-[9px] text-emerald-200"><CheckCircle2 size={11} /> CONCLUÍDO</span>}</div></div>) : <p className="rounded-lg border border-dashed border-white/[.1] p-3 text-xs leading-5 text-slate-500">A liderança pode abrir contratos cooperativos na lista abaixo.</p>}</div>
      {state.isLeader && <div className="space-y-2"><p className="terminal-label flex items-center gap-2"><UserPlus size={12} /> ABRIR PARA O CÍRCULO</p>{preview ? <p className="rounded-lg border border-dashed border-white/[.1] p-3 text-xs leading-5 text-slate-500">Em uma sessão real, a liderança abre aqui qualquer contrato ainda livre para o grupo.</p> : bounties.data?.map(contract => <div key={contract.id} className="flex items-center justify-between gap-3 rounded-lg border border-white/[.06] bg-white/[.02] px-3 py-2.5"><span className="min-w-0 text-xs text-slate-200"><span className="block truncate">{contract.title}</span><span className="font-mono text-[9px] text-slate-500">RANK {contract.targetRank} · {contract.rewardPoints} PTS CADA</span></span>{contract.partyClaim ? <span className="font-mono text-[9px] text-cyan-200">NO REGISTRO</span> : contract.claim ? <span className="font-mono text-[9px] text-slate-500">PESSOAL</span> : <button className="bounty-action" disabled={accept.isPending || state.memberCount < 2} onClick={() => accept.mutate({ contractId: contract.id })}>ABRIR</button>}</div>)}</div>}
      {error && <p className="rounded-lg border border-rose-300/20 bg-rose-300/[.04] p-3 text-xs leading-5 text-rose-100">{error.message}</p>}
      <p className="flex items-center gap-2 font-mono text-[9px] tracking-[.08em] text-slate-600"><Radio size={11} /> {preview ? "DADOS DE INSPEÇÃO — SEM PERSISTÊNCIA" : "PRESENÇA ATUALIZADA A CADA 10 SEGUNDOS"}</p>
    </div>
  );
}
