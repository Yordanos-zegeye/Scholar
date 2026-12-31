from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass
class RuleCheck:
    rule: str
    status: str  # pass | fail | unknown
    detail: str


@dataclass
class EligibilityResult:
    overall: str  # eligible | check_details | not_eligible
    summary: str
    checks: list[RuleCheck] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall": self.overall,
            "summary": self.summary,
            "checks": [
                {"rule": c.rule, "status": c.status, "detail": c.detail}
                for c in self.checks
            ],
        }


def _norm_codes(items: list[str] | None) -> set[str]:
    return {str(x).strip().upper() for x in (items or []) if str(x).strip()}


def _norm_tags(items: list[str] | None) -> set[str]:
    return {str(x).strip().lower() for x in (items or []) if str(x).strip()}


def evaluate_eligibility(
    scholarship: dict[str, Any],
    profile: dict[str, Any] | None,
    today: date | None = None,
) -> EligibilityResult:
    """
    Deterministic eligibility evaluator.
    Returns:
      - not_eligible: at least one hard requirement fails
      - eligible: all known requirements pass and no critical field is unknown
      - check_details: no failures, but some criteria are unspecified on either side
    """
    ref_date = today or date.today()
    checks: list[RuleCheck] = []

    # 1. Deadline check
    deadline_date = scholarship.get("deadline_date")
    if isinstance(deadline_date, str) and deadline_date:
        try:
            deadline_date = date.fromisoformat(deadline_date[:10])
        except ValueError:
            deadline_date = None
    deadline_type = str(scholarship.get("deadline_type") or "tba").lower()

    if deadline_type == "closed":
        checks.append(RuleCheck("deadline", "fail", "Scholarship cycle is currently closed."))
    elif isinstance(deadline_date, date):
        days_left = (deadline_date - ref_date).days
        if days_left < 0:
            checks.append(
                RuleCheck("deadline", "fail", f"Deadline passed on {deadline_date.isoformat()}.")
            )
        else:
            checks.append(
                RuleCheck("deadline", "pass", f"Open — {days_left} days left ({deadline_date.isoformat()}).")
            )
    elif deadline_type == "rolling":
        checks.append(RuleCheck("deadline", "pass", "Rolling admissions — open year-round."))
    else:
        checks.append(
            RuleCheck("deadline", "unknown", "Exact deadline not specified — confirm on official page.")
        )

    if not profile:
        checks.append(
            RuleCheck("profile", "unknown", "Set up your profile to check personal eligibility.")
        )
        return _finalize(checks)

    user_nats = _norm_codes(profile.get("nationalities"))
    sch_nats = _norm_codes(scholarship.get("eligible_nationalities"))
    excl_nats = _norm_codes(scholarship.get("excluded_nationalities"))
    all_nats = bool(scholarship.get("all_nationalities_eligible"))

    # 2. Nationality check
    if not user_nats:
        checks.append(RuleCheck("nationality", "unknown", "Add your nationality in Profile."))
    elif excl_nats and user_nats.issubset(excl_nats):
        checks.append(
            RuleCheck(
                "nationality",
                "fail",
                f"Your nationality ({', '.join(sorted(user_nats))}) is excluded by this program.",
            )
        )
    elif all_nats:
        checks.append(RuleCheck("nationality", "pass", "Open to all nationalities."))
    elif sch_nats:
        overlap = user_nats.intersection(sch_nats)
        if overlap:
            checks.append(
                RuleCheck("nationality", "pass", f"Eligible nationality: {', '.join(sorted(overlap))}.")
            )
        else:
            checks.append(
                RuleCheck(
                    "nationality",
                    "fail",
                    f"Restricted to: {', '.join(sorted(sch_nats)[:12])}"
                    + ("..." if len(sch_nats) > 12 else ""),
                )
            )
    else:
        checks.append(
            RuleCheck(
                "nationality",
                "unknown",
                "Eligible nationalities not explicitly listed — verify on official page.",
            )
        )

    # 3. Degree level check
    user_degrees = _norm_tags(profile.get("target_degrees"))
    sch_degrees = _norm_tags(scholarship.get("degree_levels"))
    if not user_degrees:
        checks.append(RuleCheck("degree", "unknown", "Add your target degree level in Profile."))
    elif not sch_degrees:
        checks.append(RuleCheck("degree", "unknown", "Degree level not specified."))
    elif user_degrees.intersection(sch_degrees):
        matched = sorted(user_degrees.intersection(sch_degrees))
        checks.append(RuleCheck("degree", "pass", f"Matches target degree: {', '.join(matched)}."))
    else:
        checks.append(
            RuleCheck(
                "degree",
                "fail",
                f"Program offers {', '.join(sorted(sch_degrees))}, not {', '.join(sorted(user_degrees))}.",
            )
        )

    reqs = scholarship.get("requirements") or {}

    # 4. GPA check
    min_gpa = reqs.get("min_gpa_4scale")
    user_gpa = profile.get("gpa_4scale")
    if min_gpa is not None:
        if user_gpa is None:
            checks.append(RuleCheck("gpa", "unknown", f"Requires GPA >= {min_gpa:.2f}/4.0; add yours in Profile."))
        elif float(user_gpa) >= float(min_gpa):
            checks.append(RuleCheck("gpa", "pass", f"GPA {user_gpa:.2f} meets minimum {min_gpa:.2f}/4.0."))
        else:
            checks.append(RuleCheck("gpa", "fail", f"GPA {user_gpa:.2f} is below minimum {min_gpa:.2f}/4.0."))

    # 5. Age check
    max_age = reqs.get("max_age")
    min_age = reqs.get("min_age")
    user_age = profile.get("age")
    if max_age is not None or min_age is not None:
        if user_age is None:
            bounds = []
            if min_age is not None:
                bounds.append(f">= {min_age}")
            if max_age is not None:
                bounds.append(f"<= {max_age}")
            checks.append(RuleCheck("age", "unknown", f"Age requirement ({', '.join(bounds)}); add age in Profile."))
        else:
            failed_age = False
            if max_age is not None and int(user_age) > int(max_age):
                checks.append(RuleCheck("age", "fail", f"Age {user_age} exceeds maximum {max_age}."))
                failed_age = True
            if min_age is not None and int(user_age) < int(min_age):
                checks.append(RuleCheck("age", "fail", f"Age {user_age} is below minimum {min_age}."))
                failed_age = True
            if not failed_age:
                checks.append(RuleCheck("age", "pass", f"Age {user_age} satisfies age requirement."))

    # 6. Work experience check
    min_exp = reqs.get("min_work_experience_years")
    user_exp = profile.get("work_experience_years")
    if min_exp is not None and float(min_exp) > 0:
        if user_exp is None:
            checks.append(
                RuleCheck("work_experience", "unknown", f"Requires >= {min_exp} yrs work experience.")
            )
        elif float(user_exp) >= float(min_exp):
            checks.append(
                RuleCheck("work_experience", "pass", f"{user_exp} yrs meets minimum {min_exp} yrs.")
            )
        else:
            checks.append(
                RuleCheck("work_experience", "fail", f"{user_exp} yrs is below required {min_exp} yrs.")
            )

    # 7. English test check (pass if ANY listed test meets minimum)
    lang_reqs = reqs.get("english_min") or {}
    if isinstance(lang_reqs, dict) and any(v is not None for v in lang_reqs.values()):
        tests = [
            ("ielts", "IELTS", lang_reqs.get("ielts"), profile.get("ielts_score")),
            ("toefl_ibt", "TOEFL iBT", lang_reqs.get("toefl_ibt"), profile.get("toefl_ibt_score")),
            ("duolingo", "Duolingo", lang_reqs.get("duolingo"), profile.get("duolingo_score")),
        ]
        provided_any = False
        passed_any = False
        details = []
        for _, label, req_val, usr_val in tests:
            if req_val is None:
                continue
            if usr_val is not None:
                provided_any = True
                if float(usr_val) >= float(req_val):
                    passed_any = True
                    details.append(f"{label} {usr_val} >= {req_val}")
                else:
                    details.append(f"{label} {usr_val} < {req_val}")
            else:
                details.append(f"{label} >= {req_val} (not set)")
        if passed_any:
            checks.append(RuleCheck("language", "pass", f"English score met ({'; '.join(details)})."))
        elif provided_any:
            checks.append(RuleCheck("language", "fail", f"English score below requirement ({'; '.join(details)})."))
        else:
            checks.append(RuleCheck("language", "unknown", f"English test required ({'; '.join(details)})."))

    # 8. Field of study check
    all_fields = bool(scholarship.get("all_fields_eligible"))
    sch_fields = _norm_tags(scholarship.get("fields_of_study"))
    user_fields = _norm_tags(profile.get("fields_of_study"))
    if all_fields:
        checks.append(RuleCheck("field", "pass", "Open to all fields of study."))
    elif sch_fields and user_fields:
        match = any(
            uf in sf or sf in uf for uf in user_fields for sf in sch_fields
        )
        if match:
            checks.append(RuleCheck("field", "pass", "Matches your field of study."))
        else:
            checks.append(
                RuleCheck(
                    "field",
                    "unknown",
                    f"Program lists {', '.join(sorted(sch_fields)[:6])} — check if your field qualifies.",
                )
            )

    return _finalize(checks)


def _finalize(checks: list[RuleCheck]) -> EligibilityResult:
    statuses = [c.status for c in checks]
    fails = [c for c in checks if c.status == "fail"]
    unknowns = [c for c in checks if c.status == "unknown"]

    if fails:
        return EligibilityResult(
            overall="not_eligible",
            summary=fails[0].detail,
            checks=checks,
        )
    if unknowns:
        return EligibilityResult(
            overall="check_details",
            summary=f"{len(unknowns)} requirement(s) need verification: {unknowns[0].detail}",
            checks=checks,
        )
    return EligibilityResult(
        overall="eligible",
        summary="Meets all verified criteria from your profile.",
        checks=checks,
    )
