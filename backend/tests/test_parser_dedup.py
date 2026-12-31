from app.crawler.parser import prune_for_extraction
from app.pipeline.chunker import chunk_markdown
from app.pipeline.dedup import authority_score, canonicalize_url, normalized_key


def test_canonicalize_url_strips_tracking_and_www():
    u1 = "https://www.chevening.org/scholarships/?utm_source=twitter&b=2&a=1"
    u2 = "https://chevening.org/scholarships?a=1&b=2"
    assert canonicalize_url(u1) == canonicalize_url(u2)


def test_authority_ranking():
    assert authority_score("official_gov") > authority_score("university") > authority_score("foundation") > authority_score("aggregator")


def test_normalized_key_groups_variants():
    k1 = normalized_key("Fulbright Foreign Student Program", "IIE", 2027)
    k2 = normalized_key("The Fulbright Foreign Student Scholarship", "IIE", 2027)
    assert k1 == k2


def test_prune_prefers_high_signal_sections():
    big = (
        "# About\n" + ("General background filler. " * 200)
        + "\n\n# Eligibility Requirements\nOpen to international students with a bachelor degree.\n"
        + "\n\n# History\n" + ("Historical trivia paragraph. " * 250)
        + "\n\n# Deadlines\nApply before 2027-01-15.\n"
    )
    pruned = prune_for_extraction(big, ["Apply -> https://example.org/apply"], max_chars=2000)
    assert "Eligibility Requirements" in pruned
    assert "Deadlines" in pruned
    assert "https://example.org/apply" in pruned


def test_chunk_markdown_preserves_headings():
    md = "# Eligibility\n" + ("Must hold a bachelor's degree. " * 10) + "\n\n# Funding\nFull tuition and monthly stipend."
    chunks = chunk_markdown(md, max_chars=200, overlap_chars=40)
    assert len(chunks) >= 2
    assert any(c.section_heading == "Funding" for c in chunks)
