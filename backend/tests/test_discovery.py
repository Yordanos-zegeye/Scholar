from pathlib import Path
import yaml

from app.crawler.discovery import (
    infer_authority_tier,
    select_rotating_queries,
    should_skip_url,
)
from app.pipeline.dedup import canonicalize_url


def test_sources_yaml_is_valid_and_deduplicated():
    yaml_path = Path(__file__).resolve().parents[2] / "seeds" / "sources.yaml"
    data = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    seeds = data.get("seeds") or []
    queries = data.get("discovery_queries") or []

    assert len(seeds) >= 55
    assert len(queries) >= 30

    seen = set()
    valid_tiers = {"official_gov", "university", "foundation", "aggregator"}
    for s in seeds:
        assert s["name"]
        assert s["url"].startswith(("http://", "https://"))
        assert s["authority_tier"] in valid_tiers
        canon = canonicalize_url(s["url"])
        assert canon not in seen, f"Duplicate seed URL: {canon}"
        seen.add(canon)


def test_select_rotating_queries_wraps_cleanly():
    qs = [f"q{i}" for i in range(10)]
    b1, c1 = select_rotating_queries(qs, 0, 4)
    assert b1 == ["q0", "q1", "q2", "q3"] and c1 == 4
    b2, c2 = select_rotating_queries(qs, c1, 4)
    assert b2 == ["q4", "q5", "q6", "q7"] and c2 == 8
    b3, c3 = select_rotating_queries(qs, c2, 4)
    assert b3 == ["q8", "q9", "q0", "q1"] and c3 == 2


def test_infer_authority_tier_new_global_domains():
    assert infer_authority_tier("https://studyinitaly.esteri.it/") == "official_gov"
    assert infer_authority_tier("https://studyinsaudi.moe.gov.sa/") == "official_gov"
    assert infer_authority_tier("https://cerg1.ugc.edu.hk/hkpfs/") == "official_gov"
    assert infer_authority_tier("https://grants.at/en/") == "official_gov"
    assert infer_authority_tier("https://mbzuai.ac.ae/study/admissions/") == "university"
    assert infer_authority_tier("https://admissions.kaust.edu.sa/fellowship.html") == "university"
    assert infer_authority_tier("https://www.epfl.ch/education/master/excellence-fellowships/") == "university"
    assert infer_authority_tier("https://the.akdn/en/how-we-work/aga-khan-foundation") == "foundation"
    assert infer_authority_tier("https://www.scholars4dev.com/") == "aggregator"


def test_should_skip_url():
    assert should_skip_url("https://www.linkedin.com/posts/someone") is True
    assert should_skip_url("https://example.edu/login") is True
    assert should_skip_url("https://www.ox.ac.uk/clarendon") is False
    assert should_skip_url("https://example.gov/call-for-applications.pdf") is False
