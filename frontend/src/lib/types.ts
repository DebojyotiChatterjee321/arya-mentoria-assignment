export type Job = {
  id: string;
  title: string;
  company: string;
  location: string;
  remote: string;
  experience_min_years: number;
  experience_max_years: number;
  salary: string;
  skills_required: string[];
  description: string;
  apply_url: string;
};

export type Profile = {
  name: string;
  headline: string;
  summary: string;
  skills: string[];
  years_experience: number;
  role_keywords: string[];
  top_bullets: string[];
  location_preference: string;
};

export type CandidatePreview = {
  job_id: string;
  title: string;
  company: string;
  matched_skills: string[];
  missing_skills: string[];
  pre_score: number;
};

export type MatchCard = {
  rank: number;
  job_id: string;
  job: Job;
  matched_skills: string[];
  missing_skills: string[];
  reasoning: string;
  highlight_bullet: string;
  score: number;
  status: "pending" | "streaming" | "done";
};

export type Stage =
  | "idle"
  | "uploading"
  | "parsing_resume"
  | "shortlisting"
  | "matching"
  | "done"
  | "error";
