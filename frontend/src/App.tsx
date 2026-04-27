import { useCallback, useState } from "react";
import { AlertTriangle, RotateCw } from "lucide-react";

import Hero from "./components/Hero";
import ResumeDropzone from "./components/ResumeDropzone";
import StageBar from "./components/StageBar";
import ProfileSummary from "./components/ProfileSummary";
import MatchResults from "./components/MatchResults";
import { streamMatch } from "./lib/sse";
import type { CandidatePreview, MatchCard, Profile, Stage } from "./lib/types";

export default function App() {
  const [stage, setStage] = useState<Stage>("idle");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cards, setCards] = useState<MatchCard[]>([]);
  const [error, setError] = useState<string | null>(null);

  const reset = () => {
    setStage("idle");
    setProfile(null);
    setCards([]);
    setError(null);
  };

  const handleSubmit = useCallback(async (file: File | null, text: string | null) => {
    setError(null);
    setProfile(null);
    setCards([]);
    setStage("uploading");

    const fd = new FormData();
    if (file) fd.append("resume", file);
    else if (text) fd.append("resume_text", text);

    await streamMatch(
      fd,
      (event, data) => {
        switch (event) {
          case "status":
            if (data.stage === "parsing_resume") setStage("parsing_resume");
            else if (data.stage === "shortlisting") setStage("shortlisting");
            break;
          case "profile":
            setProfile(data as Profile);
            break;
          case "candidates": {
            setStage("matching");
            const initial: MatchCard[] = (data as CandidatePreview[]).map((c, i) => ({
              rank: i + 1,
              job_id: c.job_id,
              job: {
                id: c.job_id,
                title: c.title,
                company: c.company,
                location: "",
                remote: "",
                experience_min_years: 0,
                experience_max_years: 0,
                salary: "",
                skills_required: [],
                description: "",
                apply_url: "",
              },
              matched_skills: c.matched_skills,
              missing_skills: c.missing_skills,
              reasoning: "",
              highlight_bullet: "",
              score: c.pre_score,
              status: "pending",
            }));
            setCards(initial);
            break;
          }
          case "match_start":
            setCards((prev) =>
              prev.map((card) =>
                card.rank === data.rank
                  ? { ...card, status: "streaming", job: { ...card.job, ...data.job } }
                  : card
              )
            );
            break;
          case "match_delta":
            setCards((prev) =>
              prev.map((card) =>
                card.rank === data.rank
                  ? { ...card, reasoning: card.reasoning + data.text }
                  : card
              )
            );
            break;
          case "match_complete":
            setCards((prev) =>
              prev.map((card) =>
                card.rank === data.rank
                  ? {
                      ...card,
                      status: "done",
                      reasoning: data.reasoning,
                      highlight_bullet: data.highlight_bullet,
                      score: data.score,
                      job: data.job,
                      matched_skills: data.matched_skills,
                      missing_skills: data.missing_skills,
                    }
                  : card
              )
            );
            break;
          case "done":
            setStage("done");
            break;
          case "error":
            setError(data.message || "Something went wrong");
            setStage("error");
            break;
        }
      },
      (err) => {
        setError(err.message);
        setStage("error");
      }
    );
  }, []);

  const showInput = stage === "idle" || stage === "error";

  return (
    <main className="relative max-w-5xl mx-auto px-5 pb-24">
      <Hero />

      {showInput && (
        <ResumeDropzone disabled={false} onSubmit={handleSubmit} />
      )}

      {error && (
        <div className="card p-5 mt-5 max-w-3xl mx-auto border-rose-500/30 bg-rose-500/5">
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-rose-400 mt-0.5" />
            <div className="flex-1">
              <p className="font-medium text-rose-200">{error}</p>
              <p className="text-sm text-rose-200/70 mt-1">
                Check the backend is running and GEMINI_API_KEY is set.
              </p>
            </div>
            <button onClick={reset} className="btn-ghost text-sm">
              <RotateCw className="h-3.5 w-3.5" />
              Reset
            </button>
          </div>
        </div>
      )}

      {!showInput && (
        <div className="mt-2 space-y-5">
          <StageBar stage={stage} />
          {profile && <ProfileSummary profile={profile} />}
          <MatchResults cards={cards} />

          {stage === "done" && (
            <div className="text-center pt-2">
              <button onClick={reset} className="btn-ghost">
                <RotateCw className="h-4 w-4" />
                Try another resume
              </button>
            </div>
          )}
        </div>
      )}

      <footer className="mt-20 text-center text-xs text-ink-400">
        Built for the Mentoria / Arya take-home. FastAPI + Postgres + Gemini.
      </footer>
    </main>
  );
}
