import { ArrowLeft, ArrowRight, Check, Dna, Shield, Sparkles, Swords } from "lucide-react";
import { useState } from "react";
import { trpc } from "@/lib/trpc";

const HERITAGES = [
  { id: "humano", title: "Humano", detail: "Adaptável e resoluto; aprende a sobreviver em qualquer rota.", aptitude: "Tática e adaptação" },
  { id: "elfo", title: "Elfo", detail: "Sensível ao éter e à memória antiga dos lugares.", aptitude: "Arcana e percepção" },
  { id: "anao", title: "Anão", detail: "Robusto, paciente e ligado à matéria trabalhada.", aptitude: "Forja e resistência" },
  { id: "orc", title: "Orc", detail: "Força disciplinada, instinto de batalha e presença firme.", aptitude: "Armas e presença" },
  { id: "halfling", title: "Halfling", detail: "Ágil, atento e impossível de separar de uma boa trilha.", aptitude: "Sobrevivência e trilha" },
  { id: "troll", title: "Troll", detail: "Resistência extraordinária, mas uma relação difícil com o éter.", aptitude: "Vigor e armas" },
  { id: "draconiano", title: "Draconiano", detail: "Sangue antigo e afinidade inata com correntes arcanas.", aptitude: "Éter e disciplina" },
] as const;

const VOCATIONS = [
  { id: "mago", title: "Mago", icon: Sparkles, detail: "Estudo de Hécate, éter e efeitos arcanos.", focus: "Arcana" },
  { id: "clerigo", title: "Clérigo", icon: Shield, detail: "Proteção, rito e cuidado sob pressão.", focus: "Rito e amparo" },
  { id: "ladrao", title: "Ladrão", icon: Swords, detail: "Oportunidade, mobilidade e leitura de conflitos.", focus: "Tática e mobilidade" },
  { id: "guerreiro", title: "Guerreiro", icon: Shield, detail: "Armas, disciplina e domínio da linha de frente.", focus: "Armas e defesa" },
  { id: "druida", title: "Druida", icon: Dna, detail: "Ciclos sazonais, natureza e éter vivo.", focus: "Natureza e coleta" },
  { id: "bardo", title: "Bardo", icon: Sparkles, detail: "Memória, presença e a força de uma história bem contada.", focus: "Tática e arcana" },
  { id: "ranger", title: "Ranger", icon: Swords, detail: "Trilha, caça e proteção das fronteiras.", focus: "Trilha e armas" },
] as const;

type Heritage = (typeof HERITAGES)[number]["id"];
type Vocation = (typeof VOCATIONS)[number]["id"];
type CreationStep = "name" | "heritage" | "vocation";

const STEPS: Array<{ id: CreationStep; label: string }> = [
  { id: "name", label: "Nome" },
  { id: "heritage", label: "Espécie" },
  { id: "vocation", label: "Classe" },
];

export function CharacterCreation({ onComplete }: { onComplete: () => void }) {
  const [displayName, setDisplayName] = useState("");
  const [heritage, setHeritage] = useState<Heritage>("humano");
  const [vocation, setVocation] = useState<Vocation>("guerreiro");
  const [step, setStep] = useState<CreationStep>("name");
  const create = trpc.character.completeCreation.useMutation({ onSuccess: onComplete });
  const stepIndex = STEPS.findIndex(item => item.id === step);
  const selectedHeritage = HERITAGES.find(item => item.id === heritage)!;
  const selectedVocation = VOCATIONS.find(item => item.id === vocation)!;
  const canAdvance = step !== "name" || displayName.trim().length >= 3;

  const advance = () => {
    if (!canAdvance) return;
    const next = STEPS[stepIndex + 1];
    if (next) setStep(next.id);
  };

  return (
    <main className="h-[100dvh] overflow-hidden bg-[#080a0f] px-4 py-5 text-slate-100 sm:px-8 sm:py-7">
      <div className="mx-auto flex h-full max-w-5xl flex-col">
        <header className="flex shrink-0 items-center justify-between border-b border-white/[.08] pb-4">
          <div><p className="brand-wordmark">AETHERNUS</p><p className="brand-subtitle">RITO DE CHEGADA</p></div>
          <p className="font-mono text-[10px] tracking-[.15em] text-cyan-200">{String(stepIndex + 1).padStart(2, "0")} / 03 · {STEPS[stepIndex].label.toUpperCase()}</p>
        </header>

        <div className="grid min-h-0 flex-1 gap-8 py-5 lg:grid-cols-[.72fr_1.28fr] lg:items-center">
          <section className="hidden lg:block">
            <p className="eyebrow">A PERSONAGEM É UMA PROMESSA</p>
            <h1 className="mt-5 font-serif text-5xl leading-[.98] text-stone-100">Escolha sua <em className="text-[#cbdfa8]">origem</em> e seu ofício.</h1>
            <p className="mt-6 max-w-md leading-7 text-slate-400">Cada decisão estabelece uma afinidade inicial; sua jornada, as alianças e suas perícias continuam sendo definidas no mundo vivo.</p>
            <dl className="mt-8 space-y-3 border-l border-white/[.1] pl-4 font-mono text-[10px] tracking-[.1em] text-slate-500"><div><dt>ESPÉCIE</dt><dd className="mt-1 text-slate-200">{selectedHeritage.title.toUpperCase()} · {selectedHeritage.aptitude.toUpperCase()}</dd></div><div><dt>CLASSE</dt><dd className="mt-1 text-slate-200">{selectedVocation.title.toUpperCase()} · {selectedVocation.focus.toUpperCase()}</dd></div></dl>
          </section>

          <section className="flex min-h-0 flex-col rounded-2xl border border-white/[.1] bg-white/[.025] p-5 shadow-2xl sm:p-7">
            <div className="mb-5 flex shrink-0 gap-2" aria-label="Etapas de criação">{STEPS.map((item, index) => <div key={item.id} className="flex min-w-0 flex-1 items-center gap-2"><span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border font-mono text-[9px] ${index <= stepIndex ? "border-cyan-200/50 bg-cyan-200/10 text-cyan-100" : "border-white/[.1] text-slate-600"}`}>{index < stepIndex ? <Check size={12} /> : index + 1}</span><span className={`truncate font-mono text-[9px] tracking-[.12em] ${index === stepIndex ? "text-slate-100" : "text-slate-600"}`}>{item.label.toUpperCase()}</span></div>)}</div>
            {step === "name" && <div className="flex min-h-0 flex-1 flex-col justify-center"><p className="terminal-label">NOME NO MUNDO</p><h2 className="mt-3 font-serif text-3xl text-stone-100">Como o mundo deve chamá-lo?</h2><p className="mt-3 max-w-lg text-sm leading-6 text-slate-400">Este nome será visto por aliados, habitantes de Valedouro e outras personagens. Pode conter entre 3 e 32 caracteres.</p><input value={displayName} onChange={event => setDisplayName(event.target.value)} autoFocus placeholder="Escreva seu nome" className="mt-7 w-full rounded-lg border border-white/[.1] bg-black/20 px-4 py-3 font-serif text-xl text-stone-100 outline-none placeholder:text-slate-600 focus:border-cyan-200/50" /></div>}
            {step === "heritage" && <div className="min-h-0 flex-1"><p className="terminal-label">ESPÉCIE</p><h2 className="mt-2 font-serif text-2xl text-stone-100">Qual é sua origem?</h2><div className="mt-4 grid gap-2 sm:grid-cols-2">{HERITAGES.map(item => <button key={item.id} type="button" onClick={() => setHeritage(item.id)} className={`rounded-lg border p-3 text-left ${heritage === item.id ? "border-amber-200/60 bg-amber-200/[.08]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}><span className="flex items-center justify-between gap-3"><strong className="text-sm text-stone-100">{item.title}</strong>{heritage === item.id && <Check size={14} className="text-amber-200" />}</span><span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span></button>)}</div></div>}
            {step === "vocation" && <div className="min-h-0 flex-1"><p className="terminal-label">CLASSE INICIAL</p><h2 className="mt-2 font-serif text-2xl text-stone-100">Que ofício você domina primeiro?</h2><div className="mt-4 grid gap-2 sm:grid-cols-2">{VOCATIONS.map(item => { const Icon = item.icon; return <button key={item.id} type="button" onClick={() => setVocation(item.id)} className={`rounded-lg border p-3 text-left ${vocation === item.id ? "border-cyan-200/55 bg-cyan-200/[.07]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}><span className="flex items-center justify-between gap-2"><span className="flex items-center gap-2 text-sm text-stone-100"><Icon size={14} className="text-cyan-200" />{item.title}</span>{vocation === item.id && <Check size={14} className="text-cyan-200" />}</span><span className="mt-1 block text-xs leading-5 text-slate-500">{item.detail}</span></button>; })}</div></div>}
            {create.error && <p className="mt-3 text-sm text-rose-200">{create.error.message}</p>}
            <footer className="mt-5 flex shrink-0 items-center justify-between gap-3 border-t border-white/[.07] pt-4">
              {stepIndex > 0 ? <button type="button" className="inline-flex items-center gap-2 px-2 py-2 font-mono text-[10px] tracking-[.12em] text-slate-400 hover:text-slate-100" onClick={() => setStep(STEPS[stepIndex - 1].id)}><ArrowLeft size={14} />VOLTAR</button> : <span />}
              {step === "vocation" ? <button type="button" disabled={create.isPending} onClick={() => create.mutate({ displayName, heritage, vocation })} className="aether-button">{create.isPending ? "SELANDO O VÍNCULO" : "CONFIRMAR E DESPERTAR"}</button> : <button type="button" disabled={!canAdvance} onClick={advance} className="aether-button disabled:cursor-not-allowed disabled:opacity-40">CONTINUAR<ArrowRight size={15} /></button>}
            </footer>
          </section>
        </div>
      </div>
    </main>
  );
}
