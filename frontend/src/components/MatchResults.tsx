import type { MatchCard } from "../lib/types";
import JobCard from "./JobCard";

export default function MatchResults({ cards }: { cards: MatchCard[] }) {
  if (!cards.length) return null;
  return (
    <section className="space-y-4 max-w-3xl mx-auto">
      {cards.map((c) => (
        <JobCard key={c.job_id} card={c} />
      ))}
    </section>
  );
}
