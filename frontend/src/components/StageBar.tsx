import { CheckCircle2, Loader2 } from "lucide-react";
import clsx from "clsx";
import type { Stage } from "../lib/types";

const STEPS: { id: Stage; label: string }[] = [
  { id: "parsing_resume", label: "Reading resume" },
  { id: "shortlisting", label: "Shortlisting jobs" },
  { id: "matching", label: "Generating reasoning" },
  { id: "done", label: "Ready" },
];

const ORDER: Stage[] = ["parsing_resume", "shortlisting", "matching", "done"];

export default function StageBar({ stage }: { stage: Stage }) {
  if (stage === "idle" || stage === "uploading") return null;
  const idx = ORDER.indexOf(stage);

  return (
    <div className="card px-5 py-4 max-w-3xl mx-auto">
      <div className="flex items-center justify-between gap-4">
        {STEPS.map((step, i) => {
          const done = i < idx || stage === "done";
          const active = i === idx && stage !== "done";
          return (
            <div key={step.id} className="flex items-center gap-2 flex-1 min-w-0">
              <div
                className={clsx(
                  "flex h-7 w-7 items-center justify-center rounded-full border transition-colors",
                  done && "bg-emerald-500/15 border-emerald-500/40 text-emerald-300",
                  active && "bg-accent-500/15 border-accent-500/50 text-accent-400",
                  !done && !active && "bg-white/5 border-white/10 text-ink-300"
                )}
              >
                {done ? (
                  <CheckCircle2 className="h-4 w-4" />
                ) : active ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <span className="text-xs">{i + 1}</span>
                )}
              </div>
              <span
                className={clsx(
                  "text-xs md:text-sm truncate",
                  done || active ? "text-white" : "text-ink-300"
                )}
              >
                {step.label}
              </span>
              {i < STEPS.length - 1 && (
                <div className="hidden md:block flex-1 h-px bg-white/10 mx-2" />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
