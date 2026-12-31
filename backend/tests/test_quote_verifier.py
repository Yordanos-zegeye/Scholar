from app.pipeline.quote_verifier import quote_exists_in_source, verify_extraction_evidence


def test_quote_exists_exact_and_normalized():
    src = "## Eligibility\nApplicants must hold an **undergraduate degree** and submit their application by 5 November 2026."
    assert quote_exists_in_source("Applicants must hold an undergraduate degree and submit their application", src)
    assert not quote_exists_in_source("Applicants must be under 18 years old with a PhD degree", src)


def test_verify_extraction_flags_hallucinated_quote():
    src = "The Chevening Scholarship covers full tuition fees, a monthly stipend, and return flights."
    extracted = {
        "title": "Chevening Scholarship",
        "host_countries": ["GB"],
        "degree_levels": ["masters"],
        "funding_type": "full",
        "deadline_date": "2026-11-05",
        "all_nationalities_eligible": True,
        "evidence_quotes": {
            "funding": "covers full tuition fees, a monthly stipend, and return flights",
            "deadline": "Applications strictly close on February 30 every single year",
            "eligibility": "",
            "requirements": "",
            "application_url": "",
        },
    }
    evidence, confidence, reasons = verify_extraction_evidence(extracted, src, "https://chevening.org/")
    assert evidence["funding"]["verified_in_source"] is True
    assert evidence["deadline"]["verified_in_source"] is False
    assert any("deadline" in r for r in reasons)
    assert 0.0 < confidence < 0.9
