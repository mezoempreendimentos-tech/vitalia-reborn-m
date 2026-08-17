import { trpc } from "@/lib/trpc";
import { Dna, Shield, Sparkles, Swords } from "lucide-react";
import { useState } from "react";

const HERITAGES = [
  { id: "auren", title: "Auren", detail: "Sangue antigo; afinidade com o éter e os pactos." },
  { id: "silvano", title: "Silvano", detail: "Instinto de trilha; leitura de terreno e sobrevivência." },
  { id: "ferrum", title: "Ferrum", detail: "Corpo forjado; firmeza, defesa e força disciplinada." },
  { id: "nix", title: "Nix", detail: "Olhar crepuscular; furtividade e percepção de ameaças." },
];

const VOCATIONS = [
  { id: "wanderer", title: "Errante", icon: Sparkles, detail: "Versatilidade para descobrir seu próprio caminho." },
  { id: "vanguard", title: "Vanguarda", icon: Shield, detail: "Pressão frontal, resistência e controle de combate." },
  { id: "arcanist", title: "Arcanista", icon: Dna, detail: "Domínio de Hécate, éter e efeitos arcanos." },
  { id: "pathfinder", title: "Rastreador", icon: Swords, detail: "Mobilidade, precisão e perseguição de presas." },
  { id: "sentinel", title: "Sentinela", icon: Shield, detail: "Proteção, vigília e respostas defensivas." },
];

export function CharacterCreation({ onComplete }: { onComplete: () => void }) {
  const [displayName, setDisplayName] = useState("");
  const [heritage, setHeritage] = useState("auren");
  const [vocation, setVocation] = useState("wanderer");
  const create = trpc.character.completeCreation.useMutation({ onSuccess: onComplete });

  return (
    <main className="min-h-screen bg-[#080a0f] px-4 py-8 text-slate-100 sm:px-8">
      <div className="mx-auto max-w-5xl">
        <div className="mb-10 flex items-center justify-between border-b border-white/[.08] pb-5"><div><p className="brand-wordmark">AETHERNUS</p><p className="brand-subtitle">RITO DE CHEGADA</p></div><span className="font-mono text-[10px] tracking-[.15em] text-cyan-200">01 / 01 · IDENTIDADE</span></div>
        <div className="grid gap-10 lg:grid-cols-[.72fr_1.28fr]">
          <section><p className="eyebrow">A PERSONAGEM É UMA PROMESSA</p><h1 className="mt-5 font-serif text-4xl leading-[.98] text-stone-100 sm:text-6xl">Dê forma ao seu <em className="text-[#cbdfa8]">primeiro eco.</em></h1><p className="mt-6 max-w-md leading-7 text-slate-400">Estas escolhas vinculam sua conta ao mundo. Herança e vocação definem os primeiros caminhos, mas a jornada continua aberta.</p></section>
          <section className="rounded-2xl border border-white/[.1] bg-white/[.025] p-5 shadow-2xl sm:p-7">
            <label className="terminal-label">NOME NO MUNDO</label><input value={displayName} onChange={event => setDisplayName(event.target.value)} placeholder="3 a 32 caracteres" className="mt-3 w-full rounded-lg border border-white/[.1] bg-black/20 px-4 py-3 font-serif text-xl text-stone-100 outline-none placeholder:text-slate-600 focus:border-cyan-200/50" />
            <div className="mt-7"><p className="terminal-label">HERANÇA</p><div className="mt-3 grid gap-2 sm:grid-cols-2">{HERITAGES.map(item => <button key={item.id} type="button" onClick={() => setHeritage(item.id)} className={`rounded-lg border p-3 text-left ${heritage === item.id ? "border-amber-200/60 bg-amber-200/[.08]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}><strong className="block text-sm text-stone-100">{item.title}</strong><span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span></button>)}</div></div>
            <div className="mt-7"><p className="terminal-label">VOCAÇÃO INICIAL</p><div className="mt-3 grid gap-2 sm:grid-cols-2">{VOCATIONS.map(item => { const Icon = item.icon; return <button key={item.id} type="button" onClick={() => setVocation(item.id)} className={`rounded-lg border p-3 text-left ${vocation === item.id ? "border-cyan-200/55 bg-cyan-200/[.07]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}><span className="flex items-center gap-2 text-sm text-stone-100"><Icon size={14} className="text-cyan-200" />{item.title}</span><span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span></button>; })}</div></div>
            {create.error && <p className="mt-4 text-sm text-rose-200">{create.error.message}</p>}
            <button type="button" disabled={create.isPending || displayName.trim().length < 3} onClick={() => create.mutate({ displayName, heritage, vocation })} className="aether-button mt-8 w-full">{create.isPending ? "SELANDO O VÍNCULO" : "CONFIRMAR E DESPERTAR"}</button>
          </section>
        </div>
      </div>
    </main>
  );
}
