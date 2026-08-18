import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { trpc } from "@/lib/trpc";
import { Crown, Flame, Moon, Settings2, ShieldCheck, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link } from "wouter";

const engineLabels: Record<string, { title: string; detail: string; icon: typeof Moon }> = {
  jordh: { title: "Jörð · calendário", detail: "Meses, estações, luas e ecossistema.", icon: Moon },
  tlaloc: { title: "Tlaloc · clima", detail: "Frentes, tempestades e previsão.", icon: Flame },
  hecate: { title: "Hécate · magia", detail: "Conjuração e ressonância lunar.", icon: Sparkles },
  angra: { title: "Angra · criação", detail: "Forja, corrupção, spawns e premiações.", icon: Settings2 },
  citadel: { title: "Valedouro · cidade", detail: "Economia, obras, líderes e campanhas.", icon: Crown },
};
const qualityLabels: Record<string, string> = { spawn: "Qualidade em spawns", craft: "Qualidade em forjas", masterpiece: "Obras-primas críticas" };

export default function WorldControl() {
  const utils = trpc.useUtils();
  const controls = trpc.system.worldControls.useQuery();
  const grants = trpc.system.divineGrants.useQuery();
  const setControl = trpc.system.setWorldControl.useMutation({ onSuccess: () => utils.system.worldControls.invalidate() });
  const grant = trpc.system.grantDivine.useMutation({ onSuccess: () => { utils.system.divineGrants.invalidate(); setRecipient(""); setVnum(""); setEventId(""); } });
  const [recipient, setRecipient] = useState("");
  const [vnum, setVnum] = useState("");
  const [eventId, setEventId] = useState("");
  const data = controls.data;
  return <main className="min-h-screen bg-[#0a0d12] px-4 py-8 text-slate-100 md:px-8">
    <div className="mx-auto max-w-6xl space-y-7">
      <header className="flex flex-col justify-between gap-4 border-b border-white/[0.08] pb-6 sm:flex-row sm:items-end"><div><p className="terminal-label">SALA DO REGENTE</p><h1 className="mt-2 font-serif text-3xl text-amber-100">Controles do Mundo</h1><p className="mt-2 max-w-2xl text-sm text-slate-400">Interruptores persistidos para o processo local. Desligar um motor pausa seus ticks; não apaga estado nem inventário.</p></div><Link href="/jogar" className="font-mono text-xs tracking-wide text-cyan-300 hover:text-cyan-100">← VOLTAR AO MUNDO</Link></header>
      {controls.error ? <div className="rounded-xl border border-red-400/30 bg-red-400/10 p-4 text-sm text-red-100">Acesso administrativo necessário para consultar estes controles.</div> : <>
        <section><div className="mb-3 flex items-center gap-2"><ShieldCheck size={16} className="text-emerald-300" /><h2 className="font-serif text-xl">Motores vivos</h2></div><div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{data?.engines.map(key => { const item = engineLabels[key]; const Icon = item.icon; const enabled = data.controls.engines[key]; return <article key={key} className="rounded-xl border border-white/[0.08] bg-white/[0.025] p-4"><div className="flex justify-between gap-3"><div className="flex gap-3"><Icon size={18} className="mt-0.5 text-amber-300" /><div><h3 className="text-sm text-slate-100">{item.title}</h3><p className="mt-1 text-xs leading-5 text-slate-500">{item.detail}</p></div></div><button aria-label={`Alternar ${item.title}`} onClick={() => setControl.mutate({ group: "engines", key, enabled: !enabled })} className={`h-6 w-11 shrink-0 rounded-full p-0.5 transition ${enabled ? "bg-emerald-400/80" : "bg-slate-700"}`}><span className={`block h-5 w-5 rounded-full bg-white transition ${enabled ? "translate-x-5" : "translate-x-0"}`} /></button></div><p className={`mt-4 font-mono text-[10px] tracking-[0.16em] ${enabled ? "text-emerald-300" : "text-slate-500"}`}>{enabled ? "ATIVO" : "PAUSADO"}</p></article>; })}</div></section>
        <section className="grid gap-5 lg:grid-cols-[1fr_1.15fr]"><article className="rounded-xl border border-amber-300/[0.13] bg-amber-300/[0.025] p-5"><p className="terminal-label">QUALIDADE DE ANGRA</p><h2 className="mt-2 font-serif text-xl text-amber-100">Forja e surgimento</h2><div className="mt-5 space-y-3">{data?.qualityKeys.map(key => { const enabled = data.controls.quality[key]; return <div key={key} className="flex items-center justify-between rounded-lg border border-white/[0.06] px-3 py-3"><span className="text-sm text-slate-300">{qualityLabels[key]}</span><Button size="sm" variant={enabled ? "default" : "outline"} onClick={() => setControl.mutate({ group: "quality", key, enabled: !enabled })}>{enabled ? "Ligado" : "Desligado"}</Button></div>; })}</div><p className="mt-4 text-xs leading-5 text-slate-500">Divino não tem interruptor de chance: somente a concessão auditada por evento abaixo pode criá-lo.</p></article>
          <article className="rounded-xl border border-violet-300/[0.14] bg-violet-300/[0.025] p-5"><p className="terminal-label">CONCESSÃO DIVINA</p><h2 className="mt-2 font-serif text-xl text-violet-100">Premiação de evento</h2><div className="mt-4 grid gap-2 sm:grid-cols-3"><Input value={recipient} onChange={e => setRecipient(e.target.value)} placeholder="Entidade / personagem" /><Input value={vnum} onChange={e => setVnum(e.target.value)} placeholder="O010101020001" /><Input value={eventId} onChange={e => setEventId(e.target.value)} placeholder="evento-aurora" /></div><Button className="mt-3" disabled={grant.isPending || !recipient || !vnum || !eventId} onClick={() => grant.mutate({ recipientEntityId: recipient, objectVnum: vnum, eventId })}>Enfileirar item Divino</Button><div className="mt-5 space-y-2">{grants.data?.grants.length ? grants.data.grants.map(grant => <div key={String(grant.id)} className="rounded-lg border border-white/[0.06] px-3 py-2 font-mono text-[11px] text-slate-400"><span className="text-violet-200">{String(grant.status).toUpperCase()}</span> · {String(grant.object_vnum)} → {String(grant.recipient_entity_id)} <span className="text-slate-600">[{String(grant.event_id)}]</span></div>) : <p className="text-xs text-slate-500">Nenhuma concessão recente.</p>}</div></article></section>
      </>}
    </div>
  </main>;
}
