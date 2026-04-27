import { Briefcase, Code2, MapPin, User } from "lucide-react";
import type { Profile } from "../lib/types";

export default function ProfileSummary({ profile }: { profile: Profile }) {
  const tags = profile.skills.slice(0, 12);
  return (
    <section className="card p-6 max-w-3xl mx-auto">
      <div className="flex items-start gap-4">
        <div className="rounded-xl bg-accent-500/10 border border-accent-500/20 p-3">
          <User className="h-5 w-5 text-accent-400" />
        </div>
        <div className="flex-1 min-w-0">
          <h3 className="text-lg font-semibold text-white truncate">
            {profile.name || "Candidate"}
          </h3>
          {profile.headline && (
            <p className="text-sm text-ink-200 mt-0.5">{profile.headline}</p>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            {profile.years_experience > 0 && (
              <span className="pill-meta">
                <Briefcase className="h-3 w-3" />
                {profile.years_experience} yrs
              </span>
            )}
            {profile.location_preference && (
              <span className="pill-meta">
                <MapPin className="h-3 w-3" />
                {profile.location_preference}
              </span>
            )}
            {tags.length > 0 && (
              <span className="pill-meta">
                <Code2 className="h-3 w-3" />
                {profile.skills.length} skills
              </span>
            )}
          </div>
          {tags.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {tags.map((s) => (
                <span
                  key={s}
                  className="text-xs px-2 py-0.5 rounded-md bg-white/5 text-ink-200 border border-white/5"
                >
                  {s}
                </span>
              ))}
              {profile.skills.length > tags.length && (
                <span className="text-xs px-2 py-0.5 rounded-md bg-white/5 text-ink-300 border border-white/5">
                  +{profile.skills.length - tags.length} more
                </span>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
