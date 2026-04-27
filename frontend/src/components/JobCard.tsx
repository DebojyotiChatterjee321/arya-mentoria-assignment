import { Building2, ExternalLink, MapPin, Sparkles, TrendingUp } from "lucide-react";
import clsx from "clsx";
import type { MatchCard } from "../lib/types";

const SKELETON_LINES = ["w-full", "w-11/12", "w-9/12"];

export default function JobCard({ card }: { card: MatchCard }) {
  const { rank, job, status, reasoning, highlight_bullet, score, matched_skills, missing_skills } = card;

  return (
    <article
      className={clsx(
        "card p-6 relative overflow-hidden transition-all",
        status === "done" && "shadow-glow"
      )}
    >
      <div
        className={clsx(
          "absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent-400/40 to-transparent transition-opacity",
          status === "streaming" ? "opacity-100" : "opacity-0"
        )}
      />

      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3 min-w-0">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-accent-500/10 border border-accent-500/20 text-accent-400 font-bold">
            #{rank}
          </div>
          <div className="min-w-0">
            <h3 className="text-lg font-semibold text-white leading-tight">{job.title}</h3>
            <div className="mt-1 flex flex-wrap items-center gap-3 text-sm text-ink-300">
              <span className="inline-flex items-center gap-1">
                <Building2 className="h-3.5 w-3.5" />
                {job.company}
              </span>
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5" />
                {job.location}
              </span>
              <span className="pill-meta capitalize">{job.remote}</span>
            </div>
          </div>
        </div>
        <ScoreBadge score={score} status={status} />
      </div>

      <div className="mt-5">
        <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-ink-300 mb-2">
          <Sparkles className="h-3.5 w-3.5 text-accent-400" />
          Why this fits you
        </div>
        {status === "pending" || (status === "streaming" && !reasoning) ? (
          <div className="space-y-2">
            {SKELETON_LINES.map((w, i) => (
              <div key={i} className={clsx("skeleton h-3", w)} />
            ))}
          </div>
        ) : (
          <p
            className={clsx(
              "text-ink-100 text-[15px] leading-relaxed",
              status === "streaming" && "caret"
            )}
          >
            {reasoning || "..."}
          </p>
        )}
      </div>

      {highlight_bullet && status === "done" && (
        <div className="mt-5 rounded-xl bg-accent-500/[0.06] border border-accent-500/20 p-4">
          <div className="flex items-center gap-2 text-xs uppercase tracking-wider text-accent-300 mb-1.5">
            <TrendingUp className="h-3.5 w-3.5" />
            Cover letter bullet
          </div>
          <p className="text-sm text-ink-100 italic leading-relaxed">"{highlight_bullet}"</p>
        </div>
      )}

      <div className="mt-5 flex flex-wrap gap-1.5">
        {matched_skills.slice(0, 8).map((s) => (
          <span key={s} className="pill-match">{s}</span>
        ))}
        {missing_skills.slice(0, 4).map((s) => (
          <span key={s} className="pill-miss">{s}</span>
        ))}
      </div>

      {job.apply_url && status === "done" && (
        <div className="mt-5 flex items-center justify-between border-t border-white/5 pt-4">
          <span className="text-xs text-ink-300">{job.salary || "Compensation on application"}</span>
          <a
            href={job.apply_url}
            target="_blank"
            rel="noreferrer"
            className="btn-ghost text-sm"
          >
            View role <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      )}
    </article>
  );
}

function ScoreBadge({ score, status }: { score: number; status: MatchCard["status"] }) {
  if (status === "pending") {
    return <div className="skeleton h-9 w-16 rounded-xl" />;
  }
  const tone =
    score >= 80 ? "from-emerald-500/20 to-emerald-500/5 text-emerald-300 border-emerald-500/30"
    : score >= 60 ? "from-accent-500/20 to-accent-500/5 text-accent-300 border-accent-500/30"
    : "from-amber-500/20 to-amber-500/5 text-amber-200 border-amber-500/30";
  return (
    <div className={clsx("rounded-xl border bg-gradient-to-br px-3 py-1.5 text-right", tone)}>
      <div className="text-lg font-bold leading-none">{Math.round(score)}</div>
      <div className="text-[10px] uppercase tracking-wider opacity-80">match</div>
    </div>
  );
}
