from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    quote: str = ""
    verified_in_source: bool = False


class EnglishMin(BaseModel):
    ielts: float | None = None
    toefl_ibt: int | None = None
    duolingo: int | None = None


class RequirementsExtracted(BaseModel):
    min_gpa_4scale: float | None = None
    min_gpa_text: str = ""
    min_age: int | None = None
    max_age: int | None = None
    min_work_experience_years: float | None = None
    english_min: EnglishMin = Field(default_factory=EnglishMin)
    required_documents: list[str] = Field(default_factory=list)
    other_notes: str = ""


class FundingDetails(BaseModel):
    covers_tuition: bool | None = None
    covers_living_stipend: bool | None = None
    stipend_amount_text: str = ""
    covers_travel: bool | None = None
    covers_insurance: bool | None = None
    summary: str = ""


class ExtractedScholarship(BaseModel):
    is_scholarship_page: bool = True
    title: str = ""
    provider: str = ""
    summary: str = ""
    host_countries: list[str] = Field(default_factory=list)  # ISO 2-letter codes or "MULTIPLE"
    eligible_nationalities: list[str] = Field(default_factory=list)
    excluded_nationalities: list[str] = Field(default_factory=list)
    all_nationalities_eligible: bool = False
    degree_levels: list[str] = Field(default_factory=list)  # undergraduate | masters | phd | postdoc | vocational | short_course
    fields_of_study: list[str] = Field(default_factory=list)
    all_fields_eligible: bool = False
    funding_type: str = "unknown"  # full | tuition_only | partial | stipend_only | unknown
    funding_details: FundingDetails = Field(default_factory=FundingDetails)
    requirements: RequirementsExtracted = Field(default_factory=RequirementsExtracted)
    deadline_date: str | None = None  # YYYY-MM-DD or null
    deadline_type: str = "tba"  # fixed | rolling | varies_by_uni | closed | tba
    deadline_note: str = ""
    cycle_year: int | None = None
    application_url: str = ""
    # Verbatim supporting quotes from source text for programmatic verification
    evidence_quotes: dict[str, str] = Field(default_factory=dict)


EXTRACTION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "is_scholarship_page": {"type": "boolean"},
        "title": {"type": "string"},
        "provider": {"type": "string"},
        "summary": {"type": "string"},
        "host_countries": {"type": "array", "items": {"type": "string"}},
        "eligible_nationalities": {"type": "array", "items": {"type": "string"}},
        "excluded_nationalities": {"type": "array", "items": {"type": "string"}},
        "all_nationalities_eligible": {"type": "boolean"},
        "degree_levels": {
            "type": "array",
            "items": {
                "type": "string",
                "enum": ["undergraduate", "masters", "phd", "postdoc", "vocational", "short_course"],
            },
        },
        "fields_of_study": {"type": "array", "items": {"type": "string"}},
        "all_fields_eligible": {"type": "boolean"},
        "funding_type": {
            "type": "string",
            "enum": ["full", "tuition_only", "partial", "stipend_only", "unknown"],
        },
        "funding_details": {
            "type": "object",
            "properties": {
                "covers_tuition": {"type": ["boolean", "null"]},
                "covers_living_stipend": {"type": ["boolean", "null"]},
                "stipend_amount_text": {"type": "string"},
                "covers_travel": {"type": ["boolean", "null"]},
                "covers_insurance": {"type": ["boolean", "null"]},
                "summary": {"type": "string"},
            },
            "required": ["summary"],
        },
        "requirements": {
            "type": "object",
            "properties": {
                "min_gpa_4scale": {"type": ["number", "null"]},
                "min_gpa_text": {"type": "string"},
                "min_age": {"type": ["integer", "null"]},
                "max_age": {"type": ["integer", "null"]},
                "min_work_experience_years": {"type": ["number", "null"]},
                "english_min": {
                    "type": "object",
                    "properties": {
                        "ielts": {"type": ["number", "null"]},
                        "toefl_ibt": {"type": ["integer", "null"]},
                        "duolingo": {"type": ["integer", "null"]},
                    },
                },
                "required_documents": {"type": "array", "items": {"type": "string"}},
                "other_notes": {"type": "string"},
            },
            "required": ["required_documents", "other_notes"],
        },
        "deadline_date": {"type": ["string", "null"]},
        "deadline_type": {
            "type": "string",
            "enum": ["fixed", "rolling", "varies_by_uni", "closed", "tba"],
        },
        "deadline_note": {"type": "string"},
        "cycle_year": {"type": ["integer", "null"]},
        "application_url": {"type": "string"},
        "evidence_quotes": {
            "type": "object",
            "properties": {
                "deadline": {"type": "string"},
                "eligibility": {"type": "string"},
                "funding": {"type": "string"},
                "requirements": {"type": "string"},
                "application_url": {"type": "string"},
            },
        },
    },
    "required": [
        "is_scholarship_page",
        "title",
        "provider",
        "summary",
        "host_countries",
        "all_nationalities_eligible",
        "degree_levels",
        "all_fields_eligible",
        "funding_type",
        "funding_details",
        "requirements",
        "deadline_type",
        "evidence_quotes",
    ],
}
