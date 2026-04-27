from pydantic import BaseModel, Field


class ResumeProfile(BaseModel):
    name: str = ""
    headline: str = ""
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    years_experience: float = 0.0
    role_keywords: list[str] = Field(default_factory=list)
    top_bullets: list[str] = Field(default_factory=list)
    location_preference: str = ""


class JobOut(BaseModel):
    id: str
    title: str
    company: str
    location: str
    remote: str
    experience_min_years: int
    experience_max_years: int
    salary: str
    skills_required: list[str]
    description: str
    apply_url: str

    class Config:
        from_attributes = True


class CandidateScore(BaseModel):
    job: JobOut
    pre_score: float
    matched_skills: list[str]
    missing_skills: list[str]
