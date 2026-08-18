import { BountyPanel } from "@/components/BountyPanel";
import { PartyPanel } from "@/components/PartyPanel";
import { VocationTree, type VocationTreeNode } from "@/components/VocationTree";

const previewNodes: VocationTreeNode[] = [
  { key: "postura_firme", title: "Postura firme", detail: "Estabelece a maestria de armas como fundação.", tier: 1, trainingSkill: "weapon_mastery", requiredLevel: 0, currentLevel: 4, prerequisite: null, unlocked: true },
  { key: "impacto", title: "Impacto", detail: "Desbloqueia táticas após três níveis de maestria.", tier: 2, trainingSkill: "weapon_mastery", requiredLevel: 3, currentLevel: 4, prerequisite: "postura_firme", unlocked: true },
  { key: "bastiao", title: "Bastião", detail: "Desbloqueia fundição defensiva após consolidar táticas.", tier: 3, trainingSkill: "tactics", requiredLevel: 5, currentLevel: 1, prerequisite: "impacto", unlocked: false },
];

export default function GameplayPreview() {
  return <main className="min-h-screen bg-[#090a0f] px-4 py-8 text-slate-100"><div className="mx-auto max-w-5xl"><p className="terminal-label">INSPEÇÃO LOCAL DE INTERFACE</p><h1 className="mt-2 font-serif text-3xl text-stone-100">Progressão, contratos e cooperação</h1><p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">Rota disponível apenas durante o desenvolvimento para validação visual; não cria perfis, pontos, contratos ou grupos.</p><div className="mt-8 grid gap-6 lg:grid-cols-2"><section className="rounded-2xl border border-white/[.08] bg-white/[.02] p-5"><VocationTree vocation="guerreiro" nodes={previewNodes} /></section><section className="rounded-2xl border border-white/[.08] bg-white/[.02] p-5"><BountyPanel preview /></section><section className="rounded-2xl border border-white/[.08] bg-white/[.02] p-5 lg:col-span-2"><PartyPanel preview /></section></div></div></main>;
}
