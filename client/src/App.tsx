import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import Game from "@/pages/Game";
import GameplayPreview from "@/pages/GameplayPreview";
import Home from "@/pages/Home";
import NotFound from "@/pages/NotFound";
import WorldControl from "@/pages/WorldControl";
import { Route, Switch } from "wouter";
import ErrorBoundary from "./components/ErrorBoundary";
import { ThemeProvider } from "./contexts/ThemeContext";

function Router() {
  return (
    <Switch>
      <Route path="/" component={Home} />
      <Route path="/jogar" component={Game} />
      <Route path="/regencia" component={WorldControl} />
      {import.meta.env.DEV && <Route path="/_ui/gameplay-panels" component={GameplayPreview} />}
      <Route path="/404" component={NotFound} />
      <Route component={NotFound} />
    </Switch>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider defaultTheme="dark">
        <TooltipProvider><Toaster /><Router /></TooltipProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;
