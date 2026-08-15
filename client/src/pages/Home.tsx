import { useAuth } from "@/_core/hooks/useAuth";
import { startLogin } from "@/const";
import { trpc } from "@/lib/trpc";
import { ArrowUpRight, BookOpen, ChevronRight, Globe2, Sparkles } from "lucide-react";
import { useLocation } from "wouter";

export default function Home() {
  const { isAuthenticated, loading, user } = useAuth();
  const [, navigate] = useLocation();
  const { data: presence } = trpc.world.presence.useQuery(undefined, { refetchInterval: 10_000 });
  const onlineCount = presence?.players.length ?? 0;

  const enterWorld = () => {
    if (isAuthenticated) navigate("/jogar");
    else startLogin();
  };

  return (
    <main className="landing">
      <nav className="landing-nav">
        <div><p className="brand-wordmark">AETHERNUS</p><p className="brand-subtitle">MUD WEB · V0.1</p></div>
        <div className="nav-status"><i /> {onlineCount === 1 ? "1 ALMA DESPERTA" : `${onlineCount} ALMAS DESPERTAS`}</div>
      </nav>
      <section className="landing-main">
        <div>
          <p className="eyebrow">O MUNDO RESPIRA EM TEXTO</p>
          <h1 className="landing-title">Atravesse o <em>limiar.</em></h1>
          <p className="landing-copy">Aethernus é um mundo persistente de ecos, matéria e escolha. Cada comando abre uma fresta: uma sala esquecida, uma criatura inquieta, um caminho que talvez nunca tenha sido percorrido.</p>
          <div className="landing-actions">
            <button className="aether-button" onClick={enterWorld}>{loading ? "PREPARANDO VÍNCULO" : isAuthenticated ? "CONTINUAR JORNADA" : "DESPERTAR NO MUNDO"}<ArrowUpRight size={15} /></button>
            <button className="aether-button ghost" onClick={() => document.getElementById("lore")?.scrollIntoView({ behavior: "smooth" })}>LER O PRÓLOGO <ChevronRight size={14} /></button>
          </div>
          {isAuthenticated && <p className="mt-5 font-mono text-[10px] tracking-[.12em] text-slate-500">VÍNCULO RECONHECIDO: {user?.name ?? "VIAJANTE"}</p>}
        </div>
        <article id="lore" className="lore-card">
          <p className="terminal-label">FRAGMENTO I · O LIMBO</p>
          <h2>Antes do primeiro passo, há apenas a escuta.</h2>
          <p>Você desperta no intervalo entre o nada e tudo o que ainda pode existir. O mundo não pede que você seja herói. Ele apenas responde ao que você ousa fazer.</p>
          <div className="lore-rule"><span><Sparkles size={12} /></span> ESCREVA. O MUNDO RESPONDE.</div>
        </article>
      </section>
      <footer className="landing-footer"><span>YGGDRASIL / BRIDGE ATIVA</span><span>ANSI · WEBSOCKET · MANUS OAUTH</span></footer>
    </main>
  );
}
