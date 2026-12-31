from __future__ import annotations

import logging
import re
from datetime import date
from urllib.parse import urljoin, urlparse

from app.llm import provider as llm_provider
from app.pipeline.quote_verifier import verify_extraction_evidence
from app.pipeline.schemas import EXTRACTION_JSON_SCHEMA, ExtractedScholarship

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a precise scholarship data extractor.
Extract ONLY facts explicitly stated in the provided webpage/PDF content.
Rules:
1. NEVER invent or guess deadlines, GPA minimums, stipends, or eligible nationalities.
2. If a field is not stated in the source, leave it null, empty, or "unknown" / "tba".
3. Use ISO 3166-1 alpha-2 country codes (e.g., US, GB, DE, FR, JP, AU, CA, CH, SE, NL, HU, TR, CN, KR, SG, NZ, IE, ET, KE, NG, IN). Use "MULTIPLE" when a program spans multiple host countries.
4. Copy short VERBATIM quotes (10-35 words) from the source into evidence_quotes for deadline, eligibility, funding, requirements, and application_url.
5. Set all_nationalities_eligible=true ONLY if the page states it is open to all nationalities / international students worldwide (excluding any explicitly listed exclusions).
6. For application_url, pick the most direct official application URL mentioned in the source or Detected Application Links.
7. Set is_scholarship_page=false if the page is not about a scholarship, fellowship, grant, or academic funding opportunity.
"""


def _sanitize_date(val: str | None) -> date | None:
    if not val:
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(val).strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _normalize_codes(items: list[str]) -> list[str]:
    out = []
    seen = set()
    for x in items or []:
        code = str(x).strip().upper()
        if code and code not in seen:
            seen.add(code)
            out.append(code)
    return out


async def extract_scholarship(
    pruned_markdown: str,
    full_markdown: str,
    page_url: str,
    page_title: str = "",
    country_hint: str = "",
) -> tuple[ExtractedScholarship, date | None, dict, float, list[str]]:
    def _build_messages(content: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Source URL: {page_url}\n"
                    f"Page Title: {page_title}\n"
                    f"Country Hint (verify against text): {country_hint or 'none'}\n\n"
                    f"--- SOURCE CONTENT ---\n{content}\n--- END CONTENT ---"
                ),
            },
        ]

    # Use richer unpruned context when Gemini is primary
    primary_text = (
        (full_markdown or pruned_markdown)[:45000]
        if llm_provider.use_gemini_for_extraction()
        else pruned_markdown
    )
    raw = await llm_provider.extract_json(
        messages=_build_messages(primary_text),
        json_schema=EXTRACTION_JSON_SCHEMA,
    )

    def _finalize(raw_dict: dict) -> tuple[ExtractedScholarship, date | None, dict, float, list[str]]:
        parsed = ExtractedScholarship.model_validate(raw_dict)
        parsed.host_countries = _normalize_codes(parsed.host_countries)
        if not parsed.host_countries and country_hint:
            parsed.host_countries = [country_hint.upper()]
        parsed.eligible_nationalities = _normalize_codes(parsed.eligible_nationalities)
        parsed.excluded_nationalities = _normalize_codes(parsed.excluded_nationalities)
        parsed.degree_levels = list(dict.fromkeys(d.strip().lower() for d in (parsed.degree_levels or []) if d and d.strip()))
        parsed.fields_of_study = list(dict.fromkeys(f.strip() for f in (parsed.fields_of_study or []) if f and f.strip()))

        app_url = (parsed.application_url or "").strip()
        if app_url and not urlparse(app_url).scheme:
            app_url = urljoin(page_url, app_url)
        if not app_url or not app_url.startswith(("http://", "https://")):
            app_url = page_url
        parsed.application_url = app_url

        if not parsed.title.strip():
            parsed.title = page_title.strip() or urlparse(page_url).netloc

        deadline_dt = _sanitize_date(parsed.deadline_date)
        if parsed.deadline_date and deadline_dt is None and not parsed.deadline_note:
            parsed.deadline_note = parsed.deadline_date

        evidence, confidence, reasons = verify_extraction_evidence(
            parsed.model_dump(), full_markdown or pruned_markdown, page_url
        )
        return parsed, deadline_dt, evidence, confidence, reasons

    result = _finalize(raw)
    # In hybrid mode, escalate low-confidence local extractions to Gemini with broader context
    if llm_provider.should_escalate_to_gemini(result[3]):
        logger.info("Low local confidence (%.2f) on %s — escalating to Gemini.", result[3], page_url)
        try:
            wide_text = (full_markdown or pruned_markdown)[:45000]
            gem_raw = await llm_provider.extract_json(
                messages=_build_messages(wide_text),
                json_schema=EXTRACTION_JSON_SCHEMA,
                force_gemini=True,
            )
            gem_result = _finalize(gem_raw)
            if gem_result[3] >= result[3]:
                result = gem_result
        except Exception as exc:
            logger.warning("Gemini escalation failed for %s: %s", page_url, exc)

    return result
