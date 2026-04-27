import { Sparkles } from "lucide-react";

export default function Hero() {
  return (
    <header className="relative pt-16 pb-10 text-center">
      <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs text-ink-200">
        <Sparkles className="h-3.5 w-3.5 text-accent-400" />
        Powered by Gemini
      </div>
      <h1 className="mt-6 text-5xl md:text-6xl font-bold tracking-tight gradient-text leading-[1.05]">
        Your resume,<br />five sharp matches.
      </h1>
      <p className="mt-5 max-w-xl mx-auto text-ink-300 text-base md:text-lg leading-relaxed">
        Drop in a resume. We read it, scan a curated job pool, and stream back the
        five jobs worth your time with reasoning you can actually use.
      </p>
    </header>
  );
}
