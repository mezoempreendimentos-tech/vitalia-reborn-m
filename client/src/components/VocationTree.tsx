import { Check, LockKeyhole, Sparkles } from "lucide-react";

export type VocationTreeNode = {
  key: string;
  title: string;
  detail: string;
  tier: number;
  trainingSkill: string;
  requiredLevel: number;
  currentLevel: number;
  prerequisite: string | null;
  unlocked: boolean;
};

const TITLES: Record<string, string> = { mago: "Mago", clerigo: "Clérigo", ladrao: "Ladrão", guerreiro: "Guerreiro", druida: "Druida", bardo: "Bardo", ranger: "Ranger" };

export function VocationTree({ vocation, nodes = [] }: { vocation?: string; nodes?: VocationTreeNode[] }) {
  const title = TITLES[vocation ?? "guerreiro"] ?? "Classe";
  return <div className="space-y-5"><div><p className="terminal-label">ÁRVORE DE CLASSE</p><h3 className="mt-2 font-serif text-xl text-stone-100">{title}</h3><p className="mt-1 text-xs leading-5 text-slate-500">Cada nó nasce de uma proficiência real. Treine a técnica indicada no terminal para cumprir os pré-requisitos.</p></div>{nodes.length ? <><div className="relative space-y-3 before:absolute before:bottom-8 before:left-[21px] before:top-8 before:w-px before:bg-cyan-200/15">{nodes.map(node => <div key={node.key} className={`relative flex gap-3 rounded-xl border p-3 ${node.unlocked ? "border-cyan-200/20 bg-cyan-200/[.035]" : "border-white/[.07] bg-white/[.02]"}`}><span className={`relative z-10 grid h-8 w-8 shrink-0 place-items-center rounded-full border ${node.unlocked ? "border-cyan-200/50 bg-cyan-200/10 text-cyan-100" : "border-white/10 bg-black/20 text-slate-600"}`}>{node.unlocked ? <Sparkles size={14} /> : <LockKeyhole size={13} />}</span><div className="min-w-0"><div className="flex flex-wrap items-center gap-x-2 gap-y-1"><p className="text-sm text-stone-100">{node.title}</p><span className="font-mono text-[9px] text-slate-500">T{node.tier}</span>{node.unlocked && <span className="flex items-center gap-1 font-mono text-[9px] text-emerald-200"><Check size={11} /> DESPERTO</span>}</div><p className="mt-1 text-xs leading-5 text-slate-500">{node.detail}</p><p className={`mt-2 font-mono text-[9px] ${node.unlocked ? "text-cyan-200/80" : "text-slate-500"}`}>{node.unlocked ? "REQUISITO CUMPRIDO" : `REQUER ${node.trainingSkill.toUpperCase()} ${node.currentLevel}/${node.requiredLevel}`}</p></div></div>)}</div><p className="font-mono text-[9px] tracking-[.12em] text-slate-500">USE <code>skills</code> E <code>train &lt;técnica&gt;</code>. NOVOS NÓS LIBERAM TÉCNICAS TREINÁVEIS.</p></> : <p className="empty-panel">Lendo a progressão persistida da personagem…</p>}</div>;
}
