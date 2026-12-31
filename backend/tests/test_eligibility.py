from datetime import date, timedelta

from app.eligibility.engine import evaluate_eligibility


def test_eligible_all_criteria_pass():
    scholarship = {
        "host_countries": ["GB"],
        "eligible_nationalities": ["ET", "KE", "GH"],
        "excluded_nationalities": [],
        "all_nationalities_eligible": False,
        "degree_levels": ["masters"],
        "fields_of_study": ["Computer Science", "Engineering"],
        "all_fields_eligible": False,
        "deadline_date": (date.today() + timedelta(days=30)).isoformat(),
        "deadline_type": "fixed",
        "requirements": {
            "min_gpa_4scale": 3.2,
            "max_age": 35,
            "min_work_experience_years": 2,
            "english_min": {"ielts": 6.5, "toefl_ibt": 90},
        },
    }
    profile = {
        "nationalities": ["ET"],
        "target_degrees": ["masters"],
        "fields_of_study": ["Computer Science"],
        "gpa_4scale": 3.7,
        "age": 25,
        "work_experience_years": 3,
        "ielts_score": 7.5,
    }
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "eligible"
    assert all(c.status == "pass" for c in res.checks)


def test_not_eligible_wrong_nationality():
    scholarship = {
        "eligible_nationalities": ["US", "CA"],
        "all_nationalities_eligible": False,
        "degree_levels": ["masters"],
        "deadline_type": "rolling",
        "requirements": {},
    }
    profile = {"nationalities": ["ET"], "target_degrees": ["masters"]}
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "not_eligible"
    assert any(c.rule == "nationality" and c.status == "fail" for c in res.checks)


def test_not_eligible_excluded_nationality_overrides_all():
    scholarship = {
        "all_nationalities_eligible": True,
        "excluded_nationalities": ["XX"],
        "degree_levels": ["phd"],
        "deadline_type": "rolling",
        "requirements": {},
    }
    profile = {"nationalities": ["XX"], "target_degrees": ["phd"]}
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "not_eligible"


def test_not_eligible_deadline_passed():
    scholarship = {
        "all_nationalities_eligible": True,
        "degree_levels": ["masters"],
        "deadline_date": (date.today() - timedelta(days=2)).isoformat(),
        "deadline_type": "fixed",
        "requirements": {},
    }
    profile = {"nationalities": ["ET"], "target_degrees": ["masters"]}
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "not_eligible"
    assert any(c.rule == "deadline" and c.status == "fail" for c in res.checks)


def test_check_details_when_gpa_missing():
    scholarship = {
        "all_nationalities_eligible": True,
        "degree_levels": ["masters"],
        "deadline_type": "rolling",
        "requirements": {"min_gpa_4scale": 3.5},
    }
    profile = {"nationalities": ["ET"], "target_degrees": ["masters"], "gpa_4scale": None}
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "check_details"
    assert any(c.rule == "gpa" and c.status == "unknown" for c in res.checks)


def test_english_pass_if_any_test_meets_threshold():
    scholarship = {
        "all_nationalities_eligible": True,
        "degree_levels": ["masters"],
        "deadline_type": "rolling",
        "requirements": {"english_min": {"ielts": 7.0, "toefl_ibt": 95}},
    }
    profile = {"nationalities": ["ET"], "target_degrees": ["masters"], "toefl_ibt_score": 100}
    res = evaluate_eligibility(scholarship, profile)
    assert res.overall == "eligible"
    assert any(c.rule == "language" and c.status == "pass" for c in res.checks)
