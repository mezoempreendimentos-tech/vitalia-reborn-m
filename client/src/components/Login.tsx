// =============================================================================
// Login.tsx — Tela de autenticação da ponte séria (componente controlado)
// =============================================================================
// O Game.tsx é dono do estado de auth (mode, name, password, error). O Login
// é puramente apresentacional: dispara callbacks (onSubmit*) e renderiza
// conforme o `mode` recebido. A bridge envia `auth_state` e `auth_result`
// que o Game.tsx traduz em mudança de `mode`.
//
// Modos:
//   askName    — campo único de nome; envia auth_check
//   askPassword— nome já validado, pede senha (existe no DB)
//   create     — nome já validado, pede senha + herança + vocação (novo)
//   submitting — esperando auth_result
//   checking   — esperando auth_check
// =============================================================================

import { ArrowRight, Check, Dna, Shield, Sparkles, Swords, Lock, UserRound } from "lucide-react";
import { useEffect, useRef } from "react";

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

export type HeritageId = (typeof HERITAGES)[number]["id"];
export type VocationId = (typeof VOCATIONS)[number]["id"];

export type AuthenticatedUser = {
  name: string;
  characterKey: string;
  displayName: string;
  heritage: HeritageId;
  vocation: VocationId;
  createdAt: string;
};

export type AuthMode = "askName" | "checking" | "askPassword" | "create" | "submitting";

export type LoginState = {
  mode: AuthMode;
  name: string;
  password: string;
  heritage: HeritageId;
  vocation: VocationId;
  error: string | null;
};

export type LoginActions = {
  setName: (v: string) => void;
  setPassword: (v: string) => void;
  setHeritage: (v: HeritageId) => void;
  setVocation: (v: VocationId) => void;
  onSubmitName: () => void;
  onSubmitLogin: () => void;
  onSubmitCreate: () => void;
  onBackFromCreate: () => void;
  onRetry: () => void;
};

export type LoginProps = {
  ready: boolean;
  state: LoginState;
  actions: LoginActions;
};

export function Login({ ready, state, actions }: LoginProps) {
  const { mode, name, password, heritage, vocation, error } = state;
  const nameRef = useRef<HTMLInputElement | null>(null);
  const passRef = useRef<HTMLInputElement | null>(null);
  const selectedHeritage = HERITAGES.find(h => h.id === heritage)!;
  const selectedVocation = VOCATIONS.find(v => v.id === vocation)!;

  useEffect(() => {
    if (mode === "askName") nameRef.current?.focus();
    if (mode === "askPassword" || mode === "create") passRef.current?.focus();
  }, [mode]);

  return (
    <main className="h-[100dvh] overflow-hidden bg-[#080a0f] px-4 py-5 text-slate-100 sm:px-8 sm:py-7">
      <div className="mx-auto flex h-full max-w-5xl flex-col">
        <header className="flex shrink-0 items-center justify-between border-b border-white/[.08] pb-4">
          <div><p className="brand-wordmark">AETHERNUS</p><p className="brand-subtitle">LIMIAR · PONTE</p></div>
          <p className="font-mono text-[10px] tracking-[.15em] text-cyan-200">
            {!ready ? "ESTABILIZANDO" : mode === "checking" ? "VERIFICANDO" : mode === "submitting" ? "AUTENTICANDO" : mode === "create" ? "INVOCAÇÃO" : mode === "askPassword" ? "ACESSO" : "IDENTIFICAÇÃO"}
          </p>
        </header>

        <div className="grid min-h-0 flex-1 gap-8 py-5 lg:grid-cols-[.72fr_1.28fr] lg:items-center">
          <section className="hidden lg:block">
            <p className="eyebrow">A PORTE É SUA</p>
            <h1 className="mt-5 font-serif text-5xl leading-[.98] text-stone-100">Diga seu <em className="text-[#cbdfa8]">nome</em>.</h1>
            <p className="mt-6 max-w-md leading-7 text-slate-400">
              Você já tem personagem? A ponte pede só a senha. Ainda não? Ela invoca uma nova com a herança e a vocação que escolher aqui.
            </p>
            <dl className="mt-8 space-y-3 border-l border-white/[.1] pl-4 font-mono text-[10px] tracking-[.1em] text-slate-500">
              <div><dt>VÍNCULO</dt><dd className="mt-1 text-slate-200">{name ? `${name.toUpperCase()} · ${mode === "create" ? "INVOCAÇÃO PENDENTE" : mode === "askPassword" ? "AUTENTICAÇÃO" : "AGUARDANDO"}` : "AGUARDANDO NOME"}</dd></div>
              <div><dt>MODO</dt><dd className="mt-1 text-slate-200">{mode === "create" ? `${selectedHeritage.title.toUpperCase()} · ${selectedVocation.title.toUpperCase()}` : "—"}</dd></div>
            </dl>
          </section>

          <section className="flex min-h-0 flex-col rounded-2xl border border-white/[.1] bg-white/[.025] p-5 shadow-2xl sm:p-7">
            {mode === "askName" && (
              <form onSubmit={e => { e.preventDefault(); actions.onSubmitName(); }} className="flex min-h-0 flex-1 flex-col">
                <p className="terminal-label">QUEM O MUNDO RECONHECE</p>
                <h2 className="mt-2 font-serif text-2xl text-stone-100">Diga seu nome.</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">A ponte procura no mundo. Se ninguém responder, ela invoca uma nova personagem pra você escolher a origem.</p>
                <label className="mt-5 block">
                  <span className="font-mono text-[10px] tracking-[.12em] text-slate-500">NOME NO MUNDO</span>
                  <div className="mt-1 flex items-center gap-2 rounded-lg border border-white/[.1] bg-black/20 px-3 py-2.5 focus-within:border-cyan-200/50">
                    <UserRound size={14} className="shrink-0 text-slate-500" />
                    <input ref={nameRef} type="text" autoFocus value={name} onChange={e => actions.setName(e.target.value)} className="w-full bg-transparent font-serif text-base text-stone-100 outline-none placeholder:text-slate-600" placeholder="Como o mundo deve chamá-lo" />
                  </div>
                </label>
                {error && <p className="mt-3 text-sm text-rose-200">{error}</p>}
                <footer className="mt-5 flex shrink-0 items-center justify-end gap-3 border-t border-white/[.07] pt-4">
                  <button type="submit" disabled={name.trim().length < 3} className="aether-button disabled:cursor-not-allowed disabled:opacity-40">CONTINUAR<ArrowRight size={15} /></button>
                </footer>
              </form>
            )}

            {mode === "checking" && (
              <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 text-center">
                <p className="terminal-label">VERIFICANDO VÍNCULO</p>
                <p className="font-mono text-xs text-slate-400">A ponte procura <em className="text-slate-200">{name}</em> no mundo...</p>
                {error && (
                  <div className="mt-3 rounded-lg border border-rose-300/20 bg-rose-300/[.04] p-3 text-sm text-rose-200">
                    {error}
                    <button type="button" onClick={actions.onRetry} className="mt-2 block text-xs underline">Tentar outro nome</button>
                  </div>
                )}
              </div>
            )}

            {mode === "askPassword" && (
              <form onSubmit={e => { e.preventDefault(); actions.onSubmitLogin(); }} className="flex min-h-0 flex-1 flex-col">
                <p className="terminal-label">VOLTAR AO MUNDO</p>
                <h2 className="mt-2 font-serif text-2xl text-stone-100">Olá, {name}. Sua senha?</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">A senha não fica salva neste navegador. Você digita toda vez que volta.</p>
                <div className="mt-5 space-y-3">
                  <label className="block">
                    <span className="font-mono text-[10px] tracking-[.12em] text-slate-500">SENHA</span>
                    <div className="mt-1 flex items-center gap-2 rounded-lg border border-white/[.1] bg-black/20 px-3 py-2.5 focus-within:border-cyan-200/50">
                      <Lock size={14} className="shrink-0 text-slate-500" />
                      <input ref={passRef} type="password" autoFocus value={password} onChange={e => actions.setPassword(e.target.value)} className="w-full bg-transparent font-serif text-base text-stone-100 outline-none placeholder:text-slate-600" placeholder="A senha que você definiu" />
                    </div>
                  </label>
                </div>
                {error && <p className="mt-3 text-sm text-rose-200">{error}</p>}
                <footer className="mt-5 flex shrink-0 items-center justify-between gap-3 border-t border-white/[.07] pt-4">
                  <button type="button" onClick={actions.onRetry} className="inline-flex items-center gap-2 px-2 py-2 font-mono text-[10px] tracking-[.12em] text-slate-400 hover:text-slate-100">OUTRO NOME</button>
                  <button type="submit" disabled={!password} className="aether-button disabled:cursor-not-allowed disabled:opacity-40">ENTRAR<ArrowRight size={15} /></button>
                </footer>
              </form>
            )}

            {mode === "create" && (
              <form onSubmit={e => { e.preventDefault(); actions.onSubmitCreate(); }} className="flex min-h-0 flex-1 flex-col">
                <p className="terminal-label">INVOCAÇÃO</p>
                <h2 className="mt-2 font-serif text-2xl text-stone-100">{name}, escolha sua origem.</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">A senha abre a porta quando você voltar. Herança e vocação definem afinidades iniciais.</p>
                <div className="mt-5 space-y-4 overflow-y-auto pr-1">
                  <label className="block">
                    <span className="font-mono text-[10px] tracking-[.12em] text-slate-500">SENHA</span>
                    <div className="mt-1 flex items-center gap-2 rounded-lg border border-white/[.1] bg-black/20 px-3 py-2.5 focus-within:border-cyan-200/50">
                      <Lock size={14} className="shrink-0 text-slate-500" />
                      <input ref={passRef} type="password" autoFocus value={password} onChange={e => actions.setPassword(e.target.value)} className="w-full bg-transparent font-serif text-base text-stone-100 outline-none placeholder:text-slate-600" placeholder="Pelo menos 6 caracteres" />
                    </div>
                  </label>
                  <div>
                    <p className="terminal-label">ESPÉCIE</p>
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      {HERITAGES.map(h => (
                        <button key={h.id} type="button" onClick={() => actions.setHeritage(h.id)} className={`rounded-lg border p-3 text-left ${heritage === h.id ? "border-amber-200/60 bg-amber-200/[.08]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}>
                          <span className="flex items-center justify-between gap-3"><strong className="text-sm text-stone-100">{h.title}</strong>{heritage === h.id && <Check size={14} className="text-amber-200" />}</span>
                          <span className="mt-1 block text-xs leading-5 text-slate-500">{h.detail}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="terminal-label">CLASSE INICIAL</p>
                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      {VOCATIONS.map(v => { const Icon = v.icon; return (
                        <button key={v.id} type="button" onClick={() => actions.setVocation(v.id)} className={`rounded-lg border p-3 text-left ${vocation === v.id ? "border-cyan-200/55 bg-cyan-200/[.07]" : "border-white/[.08] bg-white/[.02] hover:border-white/[.18]"}`}>
                          <span className="flex items-center justify-between gap-2"><span className="flex items-center gap-2 text-sm text-stone-100"><Icon size={14} className="text-cyan-200" />{v.title}</span>{vocation === v.id && <Check size={14} className="text-cyan-200" />}</span>
                          <span className="mt-1 block text-xs leading-5 text-slate-500">{v.detail}</span>
                        </button>
                      ); })}
                    </div>
                  </div>
                </div>
                {error && <p className="mt-3 text-sm text-rose-200">{error}</p>}
                <footer className="mt-5 flex shrink-0 items-center justify-between gap-3 border-t border-white/[.07] pt-4">
                  <button type="button" onClick={actions.onBackFromCreate} className="inline-flex items-center gap-2 px-2 py-2 font-mono text-[10px] tracking-[.12em] text-slate-400 hover:text-slate-100">VOLTAR</button>
                  <button type="submit" disabled={password.length < 6} className="aether-button disabled:cursor-not-allowed disabled:opacity-40">INVOCAR<Sparkles size={15} /></button>
                </footer>
              </form>
            )}

            {mode === "submitting" && (
              <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 text-center">
                <p className="terminal-label">SELANDO O VÍNCULO</p>
                <p className="font-mono text-xs text-slate-400">A ponte fala com o mundo...</p>
                {error && <p className="mt-2 text-sm text-rose-200">{error}</p>}
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
